"""Vẽ biểu tượng PDF-HT.icns từ theme.logo (chạy trong dong_goi.sh)."""
import os, subprocess, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QGuiApplication, QImage, QPainter
app = QGuiApplication(["x", "-platform", "offscreen"])
from pdfht import theme
d = sys.argv[1]
os.makedirs(d, exist_ok=True)
for s in (16, 32, 128, 256, 512):
    for k in (1, 2):
        n = s * k
        im = QImage(n, n, QImage.Format.Format_ARGB32_Premultiplied)
        im.fill(Qt.GlobalColor.transparent)
        p = QPainter(im)
        m = n * .09
        theme.logo(p, QRectF(m, m, n - 2 * m, n - 2 * m))
        p.end()
        im.save(f"{d}/icon_{s}x{s}{'@2x' if k == 2 else ''}.png")
if sys.argv[2].endswith(".ico"):          # Windows: một tệp .ico chứa nhiều cỡ
    from PIL import Image
    big = Image.open(f"{d}/icon_256x256@2x.png")
    big.save(sys.argv[2], sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
             append_images=[Image.open(f"{d}/icon_{s}x{s}.png") for s in (16, 32)] + [Image.open(f"{d}/icon_{s}x{s}@2x.png") for s in (16, 32, 128)])
else:
    subprocess.run(["iconutil", "-c", "icns", d, "-o", sys.argv[2]], check=True)
