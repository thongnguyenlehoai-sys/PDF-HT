"""Tự cập nhật: hỏi GitHub có bản mới không, tải bộ cài về rồi cài thay bản đang dùng."""
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from PySide6.QtCore import QObject, QUrl, QTimer, QSettings, Qt
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkRequest, QNetworkReply
from PySide6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLabel, QTextBrowser, QMessageBox, QApplication, QCheckBox
from . import cuaso, nen, theme
from .phienban import VERSION, REPO
from .theme import PopButton, ProgressBar
from .progress import Banner

API = os.environ.get("PDFHT_CAPNHAT_API") or "https://api.github.com/repos/{}/releases/latest"
MOI_NGAY = 20 * 3600          # tự hỏi tối đa một lần mỗi ngày


def ver(t):
    return tuple(int(x) for x in re.findall(r"\d+", t or "")[:4]) or (0,)


def pick(assets):
    """Chọn bộ cài đúng loại máy trong danh sách tệp của bản phát hành."""
    for a in assets:
        n = a.get("name", "").lower()
        if (nen.MAC and n.endswith(".dmg")) or (nen.WIN and n.endswith("-windows.exe")):
            return a
    return None


def app_bundle():
    """Thư mục PDF-HT.app đang chạy (macOS), hoặc None khi chạy từ mã nguồn."""
    if not getattr(sys, "frozen", False):
        return None
    p = os.path.abspath(os.path.join(os.path.dirname(sys.executable), "..", ".."))
    return p if p.endswith(".app") else None


MAC_SCRIPT = r'''#!/bin/sh
# Chờ PDF-HT cũ thoát, chép bản mới từ tệp .dmg vào đúng chỗ, rồi mở lại.
PID="$1"; DMG="$2"; APP="$3"
i=0
while kill -0 "$PID" 2>/dev/null && [ $i -lt 900 ]; do sleep 0.2; i=$((i+1)); done
MNT="$(mktemp -d "${TMPDIR:-/tmp}/pdfht-capnhat.XXXXXX")"
if hdiutil attach -nobrowse -readonly -noautoopen -mountpoint "$MNT" "$DMG" >/dev/null; then
  rm -rf "$APP.moi" "$APP.cu"
  if [ -d "$MNT/PDF-HT.app" ] && ditto "$MNT/PDF-HT.app" "$APP.moi"; then
    if mv "$APP" "$APP.cu"; then
      if mv "$APP.moi" "$APP"; then rm -rf "$APP.cu"; else mv "$APP.cu" "$APP"; fi
    fi
  fi
  rm -rf "$APP.moi"
  hdiutil detach "$MNT" -quiet || hdiutil detach "$MNT" -force -quiet
fi
rmdir "$MNT" 2>/dev/null
rm -f "$DMG"
/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister -f "$APP" 2>/dev/null
open "$APP"
'''


class Updater(QObject):
    _chung = None

    @classmethod
    def chung(cls):
        """Một bộ cập nhật dùng chung cho mọi cửa sổ."""
        if cls._chung is None:
            cls._chung = cls(QApplication.instance())
        return cls._chung

    @property
    def win(self):
        return cuaso.truoc()

    def __init__(self, cha=None):
        super().__init__(cha)
        self.net = QNetworkAccessManager(self)
        # GitHub chuyển hướng tệp tải về sang máy chủ khác: phải đi theo (đặt trên từng yêu cầu thì PySide bỏ qua)
        self.net.setRedirectPolicy(QNetworkRequest.RedirectPolicy.NoLessSafeRedirectPolicy)
        self.s = QSettings("PDF-HT", "PDF-HT")
        self.busy = False

    def auto_on(self):
        return self.s.value("cn_tu_dong", True, type=bool)

    def auto(self):
        """Gọi lúc mở ứng dụng: lặng lẽ hỏi xem có bản mới không."""
        if not REPO or not getattr(sys, "frozen", False) or not self.auto_on():
            return
        if time.time() - float(self.s.value("cn_lan_cuoi", 0) or 0) < MOI_NGAY:
            return
        QTimer.singleShot(8000, lambda: self.check(quiet=True))

    def check(self, quiet=False):
        if self.busy:
            return
        if not REPO:
            if not quiet:
                QMessageBox.information(self.win, "PDF-HT", f"Thầy đang dùng PDF-HT {VERSION}.\n\nBản này chưa gắn nơi phát hành nên chưa tự cập nhật được.")
            return
        self.busy = True
        q = QNetworkRequest(QUrl(API.format(REPO)))
        q.setRawHeader(b"Accept", b"application/vnd.github+json")
        q.setRawHeader(b"User-Agent", b"PDF-HT")
        q.setTransferTimeout(15000)
        if not quiet:
            self.win.say("Đang kiểm tra bản mới…")
        r = self.net.get(q)
        r.finished.connect(lambda: self._got(r, quiet))

    def _got(self, r, quiet):
        self.busy = False
        r.deleteLater()
        if self.win is None:                     # đang thoát
            return
        if r.error() != QNetworkReply.NetworkError.NoError:
            if not quiet:
                QMessageBox.warning(self.win, "PDF-HT", "Chưa kiểm tra được bản mới. Thầy xem lại kết nối mạng rồi thử lại.\n\n" + r.errorString())
            return
        self.s.setValue("cn_lan_cuoi", time.time())
        try:
            j = json.loads(bytes(r.readAll()).decode("utf-8"))
        except ValueError:
            j = {}
        new = (j.get("tag_name") or "").lstrip("vV")
        a = pick(j.get("assets") or [])
        if not a or ver(new) <= ver(VERSION):
            if not quiet:
                self.win.say("")
                QMessageBox.information(self.win, "PDF-HT", f"Thầy đang dùng bản mới nhất (PDF-HT {VERSION}).")
            return
        if quiet and self.s.value("cn_bo_qua") == new:
            return
        self.win.say("")
        UpdateDialog(self.win, self, new, j.get("body") or "", a).exec()


class UpdateDialog(QDialog):
    def __init__(self, win, up, new, notes, asset):
        super().__init__(win)
        self.win, self.up, self.new, self.asset = win, up, new, asset
        self.reply, self.out, self.f = None, None, None
        self.setWindowTitle("Cập nhật PDF-HT")
        self.setMinimumWidth(560)
        v = QVBoxLayout(self)
        v.setContentsMargins(16, 16, 16, 14)
        v.setSpacing(10)
        v.addWidget(Banner(f"Có bản mới: PDF-HT {new}", f"Thầy đang dùng bản {VERSION}"))
        t = QTextBrowser()
        t.setOpenExternalLinks(False)
        t.setMarkdown(notes.strip() or "Sửa lỗi và cải thiện.")
        t.setMinimumHeight(170)
        v.addWidget(QLabel("<b>Có gì mới</b>"))
        v.addWidget(t, 1)
        self.bar = ProgressBar()
        self.bar.hide()
        v.addWidget(self.bar)
        self.lab = QLabel(f"Tải về khoảng {asset.get('size', 0) / 1e6:.0f} MB. Xong sẽ tự đóng PDF-HT, cài, rồi mở lại.")
        self.lab.setWordWrap(True)
        self.lab.setStyleSheet(f"color:{theme.MUTED};")
        v.addWidget(self.lab)
        self.auto = QCheckBox("Tự kiểm tra bản mới mỗi ngày")
        self.auto.setChecked(up.auto_on())
        self.auto.toggled.connect(lambda k: up.s.setValue("cn_tu_dong", k))
        v.addWidget(self.auto)
        h = QHBoxLayout()
        self.b_skip = PopButton("Bỏ qua bản này", None, "soft", on=self.skip)
        h.addWidget(self.b_skip)
        h.addStretch()
        self.b_later = PopButton("Để sau", None, "soft", on=self.cancel)
        h.addWidget(self.b_later)
        self.b_go = PopButton("Cập nhật ngay", "update", "primary", on=self.go)
        h.addWidget(self.b_go)
        v.addLayout(h)

    def skip(self):
        self.up.s.setValue("cn_bo_qua", self.new)
        self.reject()

    def cancel(self):
        if self.reply:
            self.reply.abort()
        self.reject()

    def closeEvent(self, e):
        if self.reply:
            self.reply.abort()
        super().closeEvent(e)

    # ---- tải về
    def go(self):
        self.b_go.setEnabled(False)
        self.b_skip.setEnabled(False)
        self.b_later.setText("Huỷ")
        self.bar.show()
        self.bar.set(0)
        self.lab.setText("Đang tải bản mới…")
        name = self.asset["name"]
        self.out = os.path.join(nen.cache_dir(), name)
        self.f = open(self.out + ".tai", "wb")
        self.sha = hashlib.sha256()
        q = QNetworkRequest(QUrl(self.asset["browser_download_url"]))
        q.setRawHeader(b"User-Agent", b"PDF-HT")
        self.reply = self.up.net.get(q)
        self.reply.readyRead.connect(self._chunk)
        self.reply.downloadProgress.connect(self._prog)
        self.reply.finished.connect(self._done)

    def _chunk(self):
        b = bytes(self.reply.readAll())
        self.sha.update(b)
        self.f.write(b)

    def _prog(self, got, total):
        total = total if total > 0 else self.asset.get("size", 0)
        if total > 0:
            self.bar.set(got / total)
            self.lab.setText(f"Đang tải bản mới… {got / 1e6:.0f} / {total / 1e6:.0f} MB")

    def _done(self):
        r, self.reply = self.reply, None
        self._chunk_rest(r)
        self.f.close()
        r.deleteLater()
        err = r.error()
        if err != QNetworkReply.NetworkError.NoError:
            os.remove(self.out + ".tai")
            if err == QNetworkReply.NetworkError.OperationCanceledError:
                return
            return self._fail("Tải chưa xong: " + r.errorString())
        size = os.path.getsize(self.out + ".tai")
        want = self.asset.get("size") or size
        dig = (self.asset.get("digest") or "").lower()
        if size != want or (dig.startswith("sha256:") and dig[7:] != self.sha.hexdigest()):
            os.remove(self.out + ".tai")
            return self._fail("Tệp tải về bị lỗi (không khớp). Thầy thử lại sau nhé.")
        os.replace(self.out + ".tai", self.out)
        self.bar.set(1)
        self.lab.setText("Đã tải xong. Đang chuẩn bị cài…")
        QTimer.singleShot(300, self.install)

    def _chunk_rest(self, r):
        b = bytes(r.readAll())
        if b:
            self.sha.update(b)
            self.f.write(b)

    def _fail(self, msg):
        self.bar.hide()
        self.lab.setText("⚠️ " + msg)
        self.b_go.setEnabled(True)
        self.b_go.setText("Thử lại")
        self.b_later.setText("Đóng")

    # ---- cài
    def install(self):
        if nen.MAC:
            app = app_bundle()
            if not app or not os.access(os.path.dirname(app), os.W_OK) or not os.access(app, os.W_OK):
                nen.open_file(self.out)
                QMessageBox.information(self, "PDF-HT", "Em đã mở bộ cài bản mới. Thầy thoát PDF-HT, rồi kéo biểu tượng PDF-HT vào thư mục Ứng dụng (chọn Thay thế).")
                return self.accept()
            sh = os.path.join(nen.cache_dir(), "cai_ban_moi.sh")
            with open(sh, "w") as o:
                o.write(MAC_SCRIPT)
            cmd = ["/bin/sh", sh, str(os.getpid()), self.out, app]
        elif nen.WIN:
            cmd = [self.out, "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS"]
        else:
            nen.open_file(self.out)
            return self.accept()
        self.accept()
        if not cuaso.dong_het():                 # Thầy bấm Huỷ khi được hỏi lưu tệp → thôi, để lần sau
            self.up.win.say("Đã tải bản mới nhưng chưa cài. Bấm Trợ giúp → Kiểm tra cập nhật để cài sau.")
            return
        log = open(os.path.join(nen.cache_dir(), "cap_nhat.log"), "w")
        if nen.WIN:
            subprocess.Popen(cmd, stdout=log, stderr=log, creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP)
        else:
            subprocess.Popen(cmd, stdout=log, stderr=log, start_new_session=True)
        QApplication.quit()
