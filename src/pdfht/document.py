"""Một tệp PDF đang mở: dữ liệu, hoàn tác/làm lại, lưu."""
import os
import sys
import tempfile
import pymupdf as fitz
from PySide6.QtCore import QObject, Signal
from .textmodel import TextPage

fitz.TOOLS.mupdf_display_errors(False)
IMG = (".png", ".jpg", ".jpeg", ".bmp", ".gif", ".tif", ".tiff", ".webp", ".heic")


class NeedPassword(Exception):
    pass


class Locked(Exception):
    """Tác giả đặt mật khẩu quyền, không cho làm việc này."""


PERM = {"edit": (fitz.PDF_PERM_MODIFY, "sửa nội dung"), "copy": (fitz.PDF_PERM_COPY, "sao chép, chuyển đổi"), "print": (fitz.PDF_PERM_PRINT, "in")}
# thao tác viết bảng khi dạy vẫn dùng được trên tệp khoá quyền (chỉ trên màn hình, không lưu đè)
FREE = {"Vẽ", "Tô sáng", "Ghi chú", "Tẩy", "Xoá chú thích", "Con dấu", "Kẻ ô viết", "Đổi ô viết", "Xoá ô viết"}


def open_any(path, password=None):
    """Mở tệp thành fitz PDF nằm trong bộ nhớ."""
    with open(path, "rb") as f:
        data = f.read()
    ext = os.path.splitext(path)[1].lower()
    if ext in IMG:
        return images_to_pdf([path])
    d = fitz.open(stream=data, filetype="pdf" if ext == ".pdf" else ext.lstrip("."))
    auth, enc, lockp = 0, False, bool(d.needs_pass)
    if d.needs_pass:
        auth = d.authenticate(password) if password else 0
        if not auth:
            raise NeedPassword(path)
    if d.is_pdf:
        enc = bool((d.metadata or {}).get("encryption"))
    perm = d.permissions
    if not d.is_pdf:
        d = fitz.open(stream=d.convert_to_pdf(), filetype="pdf")
    if len(d) == 0:
        raise ValueError("Tệp không có trang nào.")
    # thông tin khoá của tệp: cần mật khẩu mở?, quyền được cấp, đã mở bằng mật khẩu chủ?
    d.ht = dict(enc=enc, open=lockp, perm=perm, pw=password if auth else None, owner=bool(auth & 4))
    return d


def images_to_pdf(paths, doc=None, a4=False):
    doc = doc or fitz.open()
    for p in paths:
        src = p
        if p.lower().endswith((".heic", ".webp")):
            import subprocess
            src = os.path.join(tempfile.gettempdir(), "pdfht_img.png")
            if sys.platform == "darwin":
                subprocess.run(["sips", "-s", "format", "png", p, "--out", src], capture_output=True)
            else:
                from PySide6.QtGui import QImage
                im = QImage(p)
                if im.isNull():
                    raise RuntimeError(f"Chưa đọc được ảnh “{os.path.basename(p)}” trên máy này. Hãy lưu ảnh thành JPG hoặc PNG rồi thử lại.")
                im.save(src)
        pm = fitz.open(src)
        r = pm[0].rect
        pm.close()
        if a4:
            w, h = (842, 595) if r.width > r.height else (595, 842)
            pg = doc.new_page(-1, width=w, height=h)
            pg.insert_image(fitz.Rect(24, 24, w - 24, h - 24), filename=src)
        else:
            k = min(1.0, 1191 / max(r.width, r.height, 1))
            pg = doc.new_page(-1, width=r.width * k, height=r.height * k)
            pg.insert_image(pg.rect, filename=src)
    return doc


class Document(QObject):
    pagesChanged = Signal(object)      # None = cấu trúc đổi (mọi trang), hoặc list chỉ số trang
    stateChanged = Signal()

    LIMIT = 600 * 1024 * 1024

    def __init__(self, doc, path=None, title=None):
        super().__init__()
        self.d = doc
        self.path = path
        self._title = title
        self.lock, self.sec, self.open_pw = set(), None, None
        h = getattr(doc, "ht", None)
        if h and h["enc"]:
            self.open_pw = h["pw"]
            if not h["owner"]:
                self.lock = {k for k, (b, _) in PERM.items() if not h["perm"] & b}
            if not self.lock and h["pw"]:
                self.sec = dict(user=h["pw"], owner=h["pw"], perm=-1)
        self.dirty = False
        self.undo_s, self.redo_s = [], []
        self.rev = 0
        self.prev = {}
        self.font_cache = {}
        self._tp = {}
        self._light = {}

    @property
    def title(self):
        return self._title or (os.path.basename(self.path) if self.path else "Tài liệu mới.pdf")

    def __len__(self):
        return len(self.d)

    def page_rev(self, i):
        return (self.rev, self.prev.get(i, 0))

    # ---- hoàn tác
    def snap(self):
        return self.d.tobytes(garbage=0, deflate=False, encryption=fitz.PDF_ENCRYPT_NONE)

    def begin(self, label=""):
        """Gọi TRƯỚC khi sửa."""
        if "edit" in self.lock and label not in FREE:
            raise Locked(self.why("edit"))
        self.undo_s.append((label, self.snap()))
        self.redo_s.clear()
        while len(self.undo_s) > 3 and sum(len(b) for _, b in self.undo_s) > self.LIMIT or len(self.undo_s) > 200:
            self.undo_s.pop(0)

    def cancel(self):
        """Bỏ lần begin() vừa rồi (không có gì đổi)."""
        if self.undo_s:
            self.undo_s.pop()

    def abort(self):
        """Lỗi giữa chừng: trở lại trạng thái trước begin()."""
        if self.undo_s:
            _, b = self.undo_s.pop()
            self._restore(b)

    def end(self, pages=None):
        """Gọi SAU khi sửa. pages=None nếu cấu trúc trang thay đổi."""
        self.dirty = True
        self._invalidate(pages)
        self.pagesChanged.emit(pages)
        self.stateChanged.emit()

    def _invalidate(self, pages):
        if pages is None:
            self.rev += 1
            self.prev.clear()
            self._tp.clear()
            self._light.clear()
        else:
            for i in pages:
                self.prev[i] = self.prev.get(i, 0) + 1
                self._tp.pop(i, None)
                self._light.pop(i, None)

    def _restore(self, b):
        self.d = fitz.open(stream=b, filetype="pdf")
        self.font_cache = {}
        self._invalidate(None)

    def undo(self):
        if not self.undo_s:
            return False
        label, b = self.undo_s.pop()
        self.redo_s.append((label, self.snap()))
        self._restore(b)
        self.dirty = True
        self.pagesChanged.emit(None)
        self.stateChanged.emit()
        return True

    def redo(self):
        if not self.redo_s:
            return False
        label, b = self.redo_s.pop()
        self.undo_s.append((label, self.snap()))
        self._restore(b)
        self.dirty = True
        self.pagesChanged.emit(None)
        self.stateChanged.emit()
        return True

    # ---- mật khẩu quyền
    def why(self, what):
        return f"Tác giả đã đặt mật khẩu quyền, không cho {PERM[what][1]}. Bấm “Nhập mật khẩu quyền” nếu thầy có mật khẩu."

    def allow(self, what):
        return what not in self.lock

    def unlock(self, pw):
        """Mở quyền bằng mật khẩu chủ (owner) của tệp."""
        t = fitz.open(self.path)
        need = t.needs_pass
        perm = t.permissions
        if not t.authenticate(pw) & 4:
            return False
        self.sec = dict(user=(self.open_pw or pw) if need else "", owner=pw, perm=perm)
        self.lock = set()
        self.stateChanged.emit()
        return True

    # ---- chữ
    def text(self, i) -> TextPage:
        """Mô hình chữ đầy đủ (để sửa)."""
        if i not in self._tp:
            if len(self._tp) > 6:
                self._tp.pop(next(iter(self._tp)))
            self._tp[i] = TextPage(self.d, self.d[i], self.font_cache)
        return self._tp[i]

    def fresh_text(self, i):
        """Mô hình mới tinh (mỗi lần ghi cần một cái)."""
        self._tp.pop(i, None)
        return self.text(i)

    def light(self, i) -> TextPage:
        if i not in self._light:
            if len(self._light) > 400:
                self._light.clear()
            self._light[i] = TextPage(self.d, self.d[i], light=True)
        return self._light[i]

    # ---- lưu
    def save(self, path, sec=None):
        """sec: {user, owner, perm} = mật khẩu mở, mật khẩu quyền, các quyền được cấp."""
        data = self.snap()
        t = fitz.open(stream=data, filetype="pdf")
        tmp = path + ".pdfht.tmp"
        kw = {}
        if sec:
            kw = dict(encryption=fitz.PDF_ENCRYPT_AES_256, user_pw=sec["user"], owner_pw=sec["owner"], permissions=sec["perm"])
        try:
            t.save(tmp, garbage=3, deflate=True, use_objstms=1, **kw)
            # kiểm tra tệp ghi ra mở được rồi mới thay tệp cũ
            c = fitz.open(tmp, filetype="pdf")
            ok = c.needs_pass or len(c) == len(self.d)
            c.close()
            if not ok:
                raise IOError("Tệp ghi ra bị lỗi, tệp gốc vẫn được giữ nguyên.")
            os.replace(tmp, path)
        finally:
            t.close()
            if os.path.exists(tmp):
                os.remove(tmp)

    def save_to(self, path):
        if self.lock:
            raise Locked("Tệp đang bị khoá quyền nên không lưu đè được. Bấm “Nhập mật khẩu quyền” nếu thầy có mật khẩu.")
        self.save(path, self.sec)      # tệp có mật khẩu thì lưu vẫn giữ mật khẩu
        self.path, self._title, self.dirty = path, None, False
        self.stateChanged.emit()
