"""Việc nặng: ghép, tách, chuyển đổi, nén… Mỗi hàm là generator yield (xong, tổng, mô tả) để chạy thanh tiến độ."""
import os
import re
import subprocess
import sys
import tempfile
import time
import pymupdf as fitz
from . import nen
from .document import open_any, images_to_pdf, IMG, NeedPassword

WORD = (".doc", ".docx", ".rtf", ".docm", ".odt")
EXCEL = (".xls", ".xlsx", ".xlsm", ".csv")
PPT = (".ppt", ".pptx", ".pptm")
TXT = (".txt",)
OFFICE = WORD + EXCEL + PPT
ALL = (".pdf",) + IMG + OFFICE + TXT


def filt(*groups):
    """Chuỗi bộ lọc hộp chọn tệp."""
    return " ".join("*" + e for g in groups for e in g)


def uniq(path):
    if not os.path.exists(path):
        return path
    b, e = os.path.splitext(path)
    k = 2
    while os.path.exists(f"{b} ({k}){e}"):
        k += 1
    return f"{b} ({k}){e}"


def parse_ranges(s, n):
    """'1-3, 5, 8-' → [0,1,2,4,7,…]"""
    out = []
    for part in re.split(r"[,; ]+", s.strip()):
        if not part:
            continue
        m = re.fullmatch(r"(\d*)\s*[-–]\s*(\d*)", part)
        if m:
            a, b = int(m.group(1) or 1), int(m.group(2) or n)
        elif part.isdigit():
            a = b = int(part)
        else:
            raise ValueError(f"Không hiểu phạm vi trang: “{part}”. Ví dụ đúng: 1-3, 5, 8-")
        if a < 1 or b > n or a < 1 or b < 1:
            raise ValueError(f"Trang phải từ 1 đến {n}.")
        out += list(range(a - 1, b)) if a <= b else list(range(a - 1, b - 2, -1))
    return out


# ---------------------------------------------------------------- Office → PDF
def _osa(script, *args):
    return subprocess.Popen(["osascript", "-e", script, *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


# Office chạy trong 'hộp cát': chỉ đọc/ghi tự do trong thư mục chung này. Để tệp ở đây thì Word không hỏi quyền từng tệp.
BOX = os.path.expanduser("~/Library/Group Containers/UBF8T346G9.Office/PDF-HT")

# Chỉ thao tác với đúng tài liệu mang tên vừa mở (tên ngẫu nhiên) — không bao giờ đụng tài liệu khác đang mở.
_HEAD = '''on run {src, dst, nm}
with timeout of 280 seconds
set wasOpen to application "%(app)s" is running
tell application "%(app)s"
  open (POSIX file src)
  set ok to false
  repeat 440 times
    if exists %(kind)s nm then
      set ok to true
      exit repeat
    end if
    delay 0.25
  end repeat
  if not ok then error "Không mở được tệp."
  %(save)s
  close %(kind)s %(after)s saving no
  if not wasOpen then
    if (count of %(kind)ss) is 0 then quit saving no
  end if
end tell
end timeout
end run'''
SCRIPTS = {
    "Word": _HEAD % dict(app="Microsoft Word", kind="document", after="nm", save="save as document nm file name dst file format format PDF"),
    # lưu thành RTF thì Word đổi tên tài liệu theo tệp mới
    "RTF": _HEAD % dict(app="Microsoft Word", kind="document", after='(text 1 thru -5 of nm & "rtf")', save="save as document nm file name dst file format format rtf"),
    "Excel": _HEAD % dict(app="Microsoft Excel", kind="workbook", after="nm", save="save workbook as workbook nm filename dst file format PDF file format"),
    "PowerPoint": _HEAD % dict(app="Microsoft PowerPoint", kind="presentation", after="nm", save="save presentation nm in (POSIX file dst) as save as PDF"),
}


def office_to_pdf(src, dst, rtf=False):
    """yield trạng thái; dùng Microsoft Office trong máy."""
    import shutil
    import uuid
    ext = os.path.splitext(src)[1].lower()
    app = "Word" if ext in WORD else "Excel" if ext in EXCEL else "PowerPoint"
    if not nen.has_office(app):
        raise RuntimeError(f"Cần có Microsoft {app} trong máy để chuyển tệp {ext}.")
    if not os.path.exists(src):
        raise RuntimeError(f"Không thấy tệp “{src}”.")
    if nen.WIN:
        return (yield from _office_win(app, src, dst, rtf))
    key = "PDF-HT-" + uuid.uuid4().hex[:8]
    os.makedirs(BOX, exist_ok=True)
    a, b = os.path.join(BOX, key + ext), os.path.join(BOX, key + (".rtf" if rtf else ".pdf"))
    shutil.copyfile(src, a)
    p = _osa(SCRIPTS["RTF" if rtf else app], a, b, key + ext)
    try:
        while p.poll() is None:
            yield
            time.sleep(.05)
        err = p.stderr.read().strip()
        if p.returncode or not os.path.exists(b):
            if "-1743" in err or "Not authorized" in err:
                raise RuntimeError(f"macOS chưa cho PDF-HT điều khiển {app}. Vào Cài đặt hệ thống → Quyền riêng tư & Bảo mật → Tự động hoá, "
                                   f"bật Microsoft {app} cho PDF-HT.")
            raise RuntimeError(f"Microsoft {app} chưa chuyển được “{os.path.basename(src)}”. {err[:200]}")
        shutil.copyfile(b, dst)
    finally:
        if p.poll() is None:
            p.kill()
        for f in (a, b, os.path.join(BOX, "~$" + key + ext)):
            if os.path.exists(f):
                os.remove(f)


def _office_win(app, src, dst, rtf):
    """Windows: nhờ Word/Excel/PowerPoint qua COM."""
    tmp = os.path.join(tempfile.mkdtemp(prefix="pdfht_"), "ra" + (".rtf" if rtf else ".pdf"))
    p = nen.office_proc(app, src, tmp, rtf)
    try:
        while p.poll() is None:
            yield
            time.sleep(.05)
        err = (p.stderr.read() or "").strip()
        if p.returncode or not os.path.exists(tmp):
            raise RuntimeError(f"Microsoft {app} chưa chuyển được “{os.path.basename(src)}”. {err[-200:]}")
        import shutil
        shutil.copyfile(tmp, dst)
    finally:
        if p.poll() is None:
            p.kill()
        if os.path.exists(tmp):
            os.remove(tmp)


def text_to_pdf(path):
    raw = open(path, "rb").read()
    for enc in ("utf-8-sig", "utf-16", "cp1258", "latin1"):
        try:
            t = raw.decode(enc)
            break
        except UnicodeError:
            continue
    import html
    story = fitz.Story("<pre style='font-family:sans-serif;font-size:11pt;white-space:pre-wrap'>" + html.escape(t) + "</pre>")
    tmp = tempfile.mktemp(suffix=".pdf")
    w = fitz.DocumentWriter(tmp)
    more = 1
    while more:
        dev = w.begin_page(fitz.Rect(0, 0, 595, 842))
        more, _ = story.place(fitz.Rect(56, 56, 539, 786))
        story.draw(dev)
        w.end_page()
    w.close()
    d = fitz.open(stream=open(tmp, "rb").read(), filetype="pdf")
    os.remove(tmp)
    return d


def load(path, k, n):
    """Generator con: mở bất kì tệp nào thành fitz PDF."""
    ext = os.path.splitext(path)[1].lower()
    if ext in OFFICE:
        out = os.path.join(tempfile.mkdtemp(prefix="pdfht_"), os.path.splitext(os.path.basename(path))[0] + ".pdf")
        for _ in office_to_pdf(path, out):
            yield k, n, f"Đang nhờ Office chuyển “{os.path.basename(path)}” sang PDF…"
        return open_any(out)
    if ext in TXT:
        return text_to_pdf(path)
    try:
        d = open_any(path)
        h = d.ht if hasattr(d, "ht") else None
        if h and h["enc"] and not h["owner"] and not (h["perm"] & fitz.PDF_PERM_COPY and h["perm"] & fitz.PDF_PERM_MODIFY):
            raise RuntimeError(f"Tệp “{os.path.basename(path)}” bị tác giả khoá quyền, không cho lấy trang hay chuyển đổi.")
        return d
    except NeedPassword:
        raise RuntimeError(f"Tệp “{os.path.basename(path)}” có mật khẩu. Mở tệp trong PDF-HT, lưu lại không mật khẩu rồi ghép.")


# ---------------------------------------------------------------- ghép / tách
def merge(items, out, bookmarks=True):
    """items: [(đường dẫn, chuỗi trang)]"""
    n = len(items)
    doc = fitz.open()
    toc = []
    for k, (path, rng) in enumerate(items):
        yield k, n, f"Đang ghép “{os.path.basename(path)}”"
        src = yield from load(path, k, n)
        pages = parse_ranges(rng, len(src)) if rng.strip() else None
        start = len(doc)
        name = os.path.splitext(os.path.basename(path))[0]
        toc.append([1, name, start + 1])
        if pages is None:
            for l, t, p in src.get_toc():
                if p > 0:
                    toc.append([l + 1, t, p + start])
            doc.insert_pdf(src)
        else:
            for p in pages:
                doc.insert_pdf(src, from_page=p, to_page=p)
        src.close()
    if bookmarks:
        last = 0
        for t in toc:
            t[0] = min(t[0], last + 1)
            last = t[0]
        doc.set_toc(toc)
    yield n, n, f"Đang lưu {len(doc)} trang vào “{os.path.basename(out)}”"
    doc.save(out, garbage=3, deflate=True)
    doc.close()
    return out


def split(data, parts, folder, base):
    """parts: [(tên phụ, [chỉ số trang])]"""
    src = fitz.open(stream=data, filetype="pdf")
    n = len(parts)
    outs = []
    for k, (suffix, pages) in enumerate(parts):
        name = re.sub(r'[/\\:*?"<>|]+', "-", f"{base} - {suffix}")[:120]
        out = uniq(os.path.join(folder, name + ".pdf"))
        yield k, n, f"Đang tách “{os.path.basename(out)}” ({len(pages)} trang)"
        d = fitz.open(stream=data, filetype="pdf")
        d.select(pages)
        d.save(out, garbage=4, deflate=True)
        d.close()
        outs.append(out)
    return outs


def extract(data, pages, out):
    yield 0, 2, f"Đang lấy {len(pages)} trang"
    d = fitz.open(stream=data, filetype="pdf")
    d.select(pages)
    yield 1, 2, f"Đang lưu “{os.path.basename(out)}”"
    d.save(out, garbage=4, deflate=True)
    d.close()
    return out


def compress(data, out, dpi=130, quality=70):
    d = fitz.open(stream=data, filetype="pdf")
    yield 0, 2, "Đang thu nhỏ ảnh trong tệp"
    try:
        d.rewrite_images(dpi_threshold=dpi + 30, dpi_target=dpi, quality=quality)
    except Exception:
        pass
    yield 1, 2, "Đang dọn đối tượng thừa, nén và lưu"
    d.save(out, garbage=4, deflate=True, deflate_images=True, deflate_fonts=True, use_objstms=1, clean=False)
    d.close()
    return out


# ---------------------------------------------------------------- chuyển đổi
def to_pdf_batch(files, folder=None, overwrite=False):
    n = len(files)
    outs, errs = [], []
    for k, f in enumerate(files):
        b = os.path.splitext(os.path.basename(f))[0] + ".pdf"
        out = os.path.join(folder or os.path.dirname(f), b)
        if not overwrite:
            out = uniq(out)
        yield k, n, f"Đang chuyển “{os.path.basename(f)}”"
        try:
            ext = os.path.splitext(f)[1].lower()
            if ext in OFFICE:
                for _ in office_to_pdf(f, out):
                    yield k + .5, n, f"Office đang xuất “{b}”…"
            else:
                d = yield from load(f, k, n)
                d.save(out, garbage=3, deflate=True)
                d.close()
            outs.append(out)
            yield k + 1, n, f"✓ Xong “{os.path.basename(out)}”"
        except Exception as ex:
            errs.append(f"{os.path.basename(f)}: {ex}")
            yield k + 1, n, f"✗ Lỗi “{os.path.basename(f)}”: {ex}"
    if errs and not outs:
        raise RuntimeError("\n".join(errs[:3]))
    return outs


def job_cmd(*args):
    if getattr(sys, "frozen", False):
        return [sys.executable, "--job", *args]
    return [sys.executable, "-m", "pdfht.main", "--job", *args]


def pdf_to_word(data, out, pages=None):
    tmp = tempfile.mktemp(suffix=".pdf")
    with open(tmp, "wb") as f:
        f.write(data)
    d = fitz.open(tmp)
    n = len(pages) if pages else len(d)
    d.close()
    env = dict(os.environ, PYTHONPATH=os.path.dirname(os.path.dirname(os.path.abspath(__file__))), PYTHONUNBUFFERED="1")
    p = subprocess.Popen(job_cmd("word", tmp, out, ",".join(map(str, pages or []))), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         text=True, env=env, encoding="utf-8", errors="replace", creationflags=nen.NO_WIN)
    rd = nen.Lines(p.stdout)
    msg, done, tail = "Đang phân tích bố cục", 0, []
    try:
        while True:
            yield done, n, msg
            ln = rd.get()
            if ln is None:
                break
            if ln:
                tail.append(ln.strip())
                tail[:] = tail[-6:]
                m = re.search(r"\((\d+)/(\d+)\) Page (\d+)", ln)
                if m:
                    done = int(m.group(1)) - 1
                    msg = f"Đang dựng Word trang {m.group(3)} ({m.group(1)}/{m.group(2)})"
        p.wait()
    finally:
        if p.poll() is None:
            p.kill()
        os.remove(tmp)
    if p.returncode or not os.path.exists(out):
        raise RuntimeError("Không chuyển được sang Word. " + " | ".join(tail[-2:]))
    return out


def pdf_to_images(data, folder, base, dpi=200, fmt="png", pages=None):
    d = fitz.open(stream=data, filetype="pdf")
    pages = pages if pages is not None else list(range(len(d)))
    outs = []
    for k, i in enumerate(pages):
        out = os.path.join(folder, f"{base} - trang {i + 1:02d}.{fmt}")
        yield k, len(pages), f"Đang xuất ảnh trang {i + 1}"
        pm = d[i].get_pixmap(dpi=dpi)
        pm.save(out, jpg_quality=92) if fmt == "jpg" else pm.save(out)
        outs.append(out)
    return outs


def add_spaces(raw):
    """Bù dấu cách mà thư viện làm rơi sau chữ có dấu (độcủa → độ của). Sửa tại chỗ dict 'rawdict'."""
    for b in raw["blocks"]:
        for L in b.get("lines", ()):
            if abs(L["dir"][1]) > .05:
                continue
            prev = None
            for s in L["spans"]:
                out = []
                for c in s["chars"]:
                    if prev and prev[0]["c"] != " " and c["c"] != " ":
                        x = prev[0]["bbox"][2]
                        z = min(prev[1], s["size"])
                        if c["bbox"][0] - x > .2 * z:
                            sp = dict(c, c=" ", bbox=(x, c["bbox"][1], c["bbox"][0], c["bbox"][3]), origin=(x, c["origin"][1]))
                            out.append(sp)
                    out.append(c)
                    prev = (c, s["size"])
                s["chars"] = out
    return raw


def page_text(pg):
    raw = add_spaces(pg.get_text("rawdict", flags=fitz.TEXT_PRESERVE_WHITESPACE | fitz.TEXT_MEDIABOX_CLIP))
    return "\n".join("\n".join("".join(c["c"] for s in L["spans"] for c in s["chars"]) for L in b.get("lines", ())) + "\n" for b in raw["blocks"])


def pdf_to_text(data, out):
    d = fitz.open(stream=data, filetype="pdf")
    parts = []
    for i in range(len(d)):
        yield i, len(d), f"Đang lấy chữ trang {i + 1}"
        parts.append(page_text(d[i]))
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n\n".join(parts))
    return out


def images_job(files, out, a4=True):
    doc = fitz.open()
    for k, f in enumerate(files):
        yield k, len(files), f"Đang thêm ảnh “{os.path.basename(f)}”"
        images_to_pdf([f], doc, a4)
    yield len(files), len(files), "Đang lưu"
    doc.save(out, garbage=3, deflate=True)
    return out


# ---------------------------------------------------------------- thao tác tại chỗ trên tài liệu
def number_pages(doc, pages, fmt, pos, size, color, start, fontfile, margin=26):
    """fmt: '{n}', 'Trang {n}', '{n}/{N}', 'Trang {n}/{N}'"""
    from .textmodel import put_texts, font_obj
    f = font_obj(fontfile)
    N = start + len(pages) - 1
    for k, i in enumerate(pages):
        yield k, len(pages), f"Đang đánh số trang {i + 1}"
        pg = doc[i]
        txt = fmt.replace("{n}", str(start + k)).replace("{N}", str(N))
        w = f.text_length(txt, size)
        W, H = pg.rect.width, pg.rect.height
        x = {"l": margin + 10, "c": (W - w) / 2, "r": W - margin - 10 - w}[pos[1]]
        y = margin + size * .5 if pos[0] == "t" else H - margin
        try:
            pg.wrap_contents()
        except Exception:
            pass
        if pg.rotation:
            p = fitz.Point(x, y) * pg.derotation_matrix
            from .textmodel import subset_file
            tag, file = subset_file(fontfile, set("0123456789/Trang "))
            pg.insert_text(p, txt, fontsize=size, fontname=tag, fontfile=file, color=color, rotate=pg.rotation)
        else:
            put_texts(pg, [(x, y, txt, fontfile, size, color)])


def autocrop(doc, pages, pad=14):
    """Cắt lề thừa: các trang cùng khổ dùng chung một khung, để cắt xong vẫn đều nhau."""
    import numpy as np
    box, s = {}, 72 / 50
    for k, i in enumerate(pages):
        yield k, len(pages), f"Đang dò lề trang {i + 1}"
        pg = doc[i]
        pm = pg.get_pixmap(dpi=50, colorspace=fitz.csGRAY)
        a = np.frombuffer(pm.samples, np.uint8).reshape(pm.height, pm.stride)[:, :pm.width] < 245
        if not a.any():
            continue
        ys, xs = np.where(a.any(1))[0], np.where(a.any(0))[0]
        r = fitz.Rect(xs[0] * s - pad, ys[0] * s - pad, (xs[-1] + 1) * s + pad, (ys[-1] + 1) * s + pad) & pg.rect
        key = (round(pg.rect.width), round(pg.rect.height), pg.rotation)
        box[key] = box[key] | r if key in box else r
    for i in pages:
        pg = doc[i]
        r = box.get((round(pg.rect.width), round(pg.rect.height), pg.rotation))
        if r:
            set_crop(pg, r * pg.derotation_matrix)


def set_crop(pg, r):
    """r trong toạ độ U của trang."""
    cb = pg.cropbox
    q = fitz.Rect(r.x0 + cb.x0, r.y0 + cb.y0, r.x1 + cb.x0, r.y1 + cb.y0) & pg.mediabox
    pg.set_cropbox(q)
