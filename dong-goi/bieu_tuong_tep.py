"""Vẽ biểu tượng cho tệp PDF (trang giấy có logo PDF-HT) → .icns."""
import os, subprocess, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from PySide6.QtCore import QRectF, QPointF, Qt
from PySide6.QtGui import QGuiApplication, QImage, QPainter, QPainterPath, QColor, QPen, QLinearGradient
app = QGuiApplication(["x", "-platform", "offscreen"])
from pdfht import theme
d = sys.argv[1]
os.makedirs(d, exist_ok=True)


def draw(p, n):
    small = n <= 32
    # trang giấy
    w = n * (.80 if small else .70)
    h = n * (.96 if small else .90)
    x, y = (n - w) / 2, (n - h) / 2 - (0 if small else n * .008)
    c, r = w * (.27 if small else .25), w * .06
    g = QPainterPath()
    g.moveTo(x + r, y)
    g.lineTo(x + w - c, y)
    g.lineTo(x + w, y + c)
    g.lineTo(x + w, y + h - r)
    g.quadTo(x + w, y + h, x + w - r, y + h)
    g.lineTo(x + r, y + h)
    g.quadTo(x, y + h, x, y + h - r)
    g.lineTo(x, y + r)
    g.quadTo(x, y, x + r, y)
    g.closeSubpath()
    if not small:
        for k in range(8, 0, -1):                     # bóng đổ mềm
            p.setPen(QPen(QColor(60, 0, 20, 7), n * .0045 * k, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            p.drawPath(g.translated(0, n * .008))
    f = QLinearGradient(0, y, 0, y + h)
    f.setColorAt(0, QColor("#FFFFFF"))
    f.setColorAt(1, QColor("#FBF1F3"))
    p.setPen(QPen(QColor("#B4697C") if small else QColor("#DDBBC4"), max(1.0, n * .006)))
    p.setBrush(f)
    p.drawPath(g)
    # góc gấp
    q = QPainterPath()
    q.moveTo(x + w - c, y)
    q.lineTo(x + w - c, y + c - r)
    q.quadTo(x + w - c, y + c, x + w - c + r, y + c)
    q.lineTo(x + w, y + c)
    q.closeSubpath()
    k = QLinearGradient(x + w - c, y + c, x + w - c / 2, y + c / 2)
    k.setColorAt(0, QColor("#B23A58"))
    k.setColorAt(1, QColor("#7B1230"))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(k)
    p.drawPath(q)
    # logo
    s = w * (.82 if small else .62)
    top = y + h - s - h * (.06 if small else .17)
    theme.logo(p, QRectF(x + (w - s) / 2, top, s, s))
    if not small:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#E3CBD1"))
        for j, m in ((0, .60), (1, .40)):
            p.drawRoundedRect(QRectF(x + w * .19, y + h * (.10 + .055 * j), w * m * .75, h * .02), h * .01, h * .01)


for s in (16, 32, 128, 256, 512):
    for k in (1, 2):
        n = s * k
        big = QImage(n * 4, n * 4, QImage.Format.Format_ARGB32_Premultiplied)
        big.fill(Qt.GlobalColor.transparent)
        p = QPainter(big)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.scale(4, 4)
        draw(p, n)
        p.end()
        big.scaled(n, n, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation).save(f"{d}/icon_{s}x{s}{'@2x' if k == 2 else ''}.png")
if sys.argv[2].endswith(".ico"):          # Windows: một tệp .ico chứa nhiều cỡ
    from PIL import Image
    big = Image.open(f"{d}/icon_256x256@2x.png")
    big.save(sys.argv[2], sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
             append_images=[Image.open(f"{d}/icon_{s}x{s}.png") for s in (16, 32)] + [Image.open(f"{d}/icon_{s}x{s}@2x.png") for s in (16, 32, 128)])
else:
    subprocess.run(["iconutil", "-c", "icns", d, "-o", sys.argv[2]], check=True)
