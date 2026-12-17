"""Vẽ ảnh nền cho cửa sổ tệp cài .dmg."""
import os
import subprocess
import sys
os.environ["QT_QPA_PLATFORM"] = "offscreen"
from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import QGuiApplication, QImage, QPainter, QColor, QFont, QPen, QLinearGradient, QFontDatabase
a = QGuiApplication(sys.argv[:1])
out = sys.argv[1]
i = QFontDatabase.addApplicationFont("/System/Library/Fonts/Helvetica.ttc")
fam = QFontDatabase.applicationFontFamilies(i)[0] if i >= 0 else "Helvetica"
fs = []
for k in (1, 2):
    im = QImage(680 * k, 600 * k, QImage.Format.Format_RGB32)
    im.setDotsPerMeterX(2835 * k)
    im.setDotsPerMeterY(2835 * k)
    p = QPainter(im)
    p.scale(k, k)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.fillRect(0, 0, 680, 600, QColor("#F6ECEE"))
    g = QLinearGradient(0, 0, 680, 0)
    g.setColorAt(0, QColor("#3E0616"))
    g.setColorAt(1, QColor("#A32A4B"))
    p.fillRect(0, 0, 680, 76, g)
    f = QFont(fam)
    f.setPixelSize(23)
    f.setBold(True)
    p.setFont(f)
    p.setPen(Qt.GlobalColor.white)
    p.drawText(QRectF(0, 0, 680, 76), Qt.AlignmentFlag.AlignCenter, "Kéo PDF-HT vào thư mục Applications")
    p.setPen(QPen(QColor("#C8902C"), 5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.drawLine(QPointF(292, 186), QPointF(384, 186))
    p.drawPolyline([QPointF(366, 168), QPointF(386, 186), QPointF(366, 204)])
    p.setPen(QPen(QColor("#E3CBD1"), 1))
    p.drawLine(QPointF(60, 296), QPointF(620, 296))
    f.setPixelSize(13)
    f.setBold(False)
    p.setFont(f)
    p.setPen(QColor("#7B1230"))
    p.drawText(QRectF(0, 300, 680, 26), Qt.AlignmentFlag.AlignCenter, "Lần mở đầu tiên bị máy chặn? Hãy đọc tệp CÁCH CÀI.")
    p.end()
    n = f"{out}/nen{k}.png"
    im.save(n)
    fs.append(n)
subprocess.run(["tiffutil", "-cathidpicheck", *fs, "-out", out + "/nen.tiff"], check=True, capture_output=True)
