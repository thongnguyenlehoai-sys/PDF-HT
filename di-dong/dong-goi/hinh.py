# Biểu tượng cho Android và màn hình chính, vẽ từ logo của bản máy tính.
import os, sys
G = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")); sys.path.insert(0, os.path.join(G, "src"))
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QGuiApplication, QImage, QPainter
app = QGuiApplication(["x", "-platform", "offscreen"])
from pdfht import theme
for ra, n, ti in (("android/res/mipmap-xxxhdpi/truoc.png", 432, .72), ("web/logo.png", 312, .98)):
    im = QImage(n, n, QImage.Format.Format_ARGB32_Premultiplied); im.fill(Qt.GlobalColor.transparent)
    p = QPainter(im); m = n * (1 - ti) / 2; theme.logo(p, QRectF(m, m, n * ti, n * ti)); p.end(); im.save(os.path.join(G, "di-dong", ra))
