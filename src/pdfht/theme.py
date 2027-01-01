"""Màu sắc, nút bấm nổi, thanh tiến độ — phong cách PDF-HT (đỏ burgundy)."""
import math
from PySide6.QtCore import Qt, QDir, QRectF, QPointF, QSize, QVariantAnimation, QEasingCurve, QTimer, Property, Signal
from PySide6.QtGui import QPainter, QColor, QLinearGradient, QRadialGradient, QPen, QFont, QPainterPath, QPalette, QBrush, QPixmap
from PySide6.QtWidgets import QAbstractButton, QWidget, QGraphicsDropShadowEffect, QSizePolicy, QToolTip
from . import icons

BUR, BUR_D, BUR_DD, BUR_L, ROSE = "#7B1230", "#5A0B22", "#3D0616", "#A62B4E", "#C9748A"
GOLD, GOLD_L = "#E0A93B", "#FBE7BD"
BG, PANEL, LINE, TEXT, MUTED = "#F6EDEF", "#FCF6F7", "#E8D3D8", "#32141C", "#85636C"
from . import nen
FONT = nen.UI_FONT

QSS = f"""
* {{ color:{TEXT}; font-size:13px; }}
QMainWindow, QDialog {{ background:{BG}; }}
QToolTip {{ background:#fff; color:{TEXT}; border:1px solid {LINE}; border-radius:8px; padding:5px 8px; }}
QLabel {{ background:transparent; }}
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QPlainTextEdit, QTextEdit, QListWidget, QTreeWidget, QTableWidget {{
  background:#fff; border:1px solid {LINE}; border-radius:10px; padding:5px 9px; selection-background-color:{BUR}; selection-color:#fff; }}
QListWidget, QTreeWidget, QTableWidget {{ padding:4px; outline:0; }}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus, QPlainTextEdit:focus {{ border:1.5px solid {BUR_L}; }}
QSpinBox, QDoubleSpinBox {{ min-height:20px; padding-right:20px; }}
QSpinBox::up-button, QDoubleSpinBox::up-button {{ subcontrol-position:top right; width:18px; border:0; image:url(@up); padding-top:3px;}}
QSpinBox::down-button, QDoubleSpinBox::down-button {{ subcontrol-position:bottom right; width:18px; border:0; image:url(@down); padding-bottom:3px;}}
QComboBox {{ min-height:20px; padding-right:22px; }}
QComboBox::drop-down {{ border:0; width:22px; }} QComboBox::down-arrow {{ image:url(@down); width:12px; height:12px; }}
QComboBox QAbstractItemView {{ background:#fff; border:1px solid {LINE}; border-radius:8px; selection-background-color:{BUR}; selection-color:#fff; padding:4px; outline:0; }}
QListWidget::item, QTreeWidget::item {{ border-radius:8px; padding:5px 6px; }}
QListWidget::item:selected, QTreeWidget::item:selected {{ background:#F3D9E0; color:{BUR_D}; }}
QListWidget::item:hover, QTreeWidget::item:hover {{ background:#FAECEF; }}
QHeaderView::section {{ background:#F8E9EC; border:0; padding:6px; font-weight:600; color:{BUR}; }}
QGroupBox {{ border:1px solid {LINE}; border-radius:14px; margin-top:19px; padding:6px 10px 6px 10px; background:#fff; }}
QGroupBox::title {{ subcontrol-origin:margin; left:8px; padding:0 6px; color:{BUR}; font-weight:600; background:transparent; }}
QCheckBox, QRadioButton {{ spacing:8px; background:transparent; }}
QCheckBox::indicator, QRadioButton::indicator {{ width:20px; height:20px; border:0; background:transparent; }}
QCheckBox:disabled, QRadioButton:disabled {{ color:#B5949C; }}
QCheckBox::indicator {{ image:url(@tich0); }} QCheckBox::indicator:hover {{ image:url(@tich0h); }} QCheckBox::indicator:disabled {{ image:url(@tich0m); }}
QCheckBox::indicator:checked {{ image:url(@tich1); }} QCheckBox::indicator:checked:hover {{ image:url(@tich1h); }} QCheckBox::indicator:checked:disabled {{ image:url(@tich1m); }}
QRadioButton::indicator {{ image:url(@tron0); }} QRadioButton::indicator:hover {{ image:url(@tron0h); }} QRadioButton::indicator:disabled {{ image:url(@tron0m); }}
QRadioButton::indicator:checked {{ image:url(@tron1); }} QRadioButton::indicator:checked:hover {{ image:url(@tron1h); }} QRadioButton::indicator:checked:disabled {{ image:url(@tron1m); }}
QScrollBar:vertical {{ background:transparent; width:12px; margin:2px; }}
QScrollBar::handle:vertical {{ background:#D3A9B4; border-radius:4px; min-height:36px; }} QScrollBar::handle:vertical:hover {{ background:{BUR_L}; }}
QScrollBar:horizontal {{ background:transparent; height:12px; margin:2px; }}
QScrollBar::handle:horizontal {{ background:#D3A9B4; border-radius:4px; min-width:36px; }} QScrollBar::handle:horizontal:hover {{ background:{BUR_L}; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ background:none; border:0; width:0; height:0; }}
QMenu {{ background:#fff; border:1px solid {LINE}; border-radius:10px; padding:6px; }}
QMenu::item {{ padding:7px 26px 7px 14px; border-radius:7px; }} QMenu::item:selected {{ background:{BUR}; color:#fff; }}
QMenu::separator {{ height:1px; background:{LINE}; margin:5px 8px; }}
QSlider::groove:horizontal {{ height:5px; border-radius:2px; background:{LINE}; }}
QSlider::sub-page:horizontal {{ background:{BUR_L}; border-radius:2px; }}
QSlider::handle:horizontal {{ width:16px; height:16px; margin:-6px 0; border-radius:8px; background:{BUR}; border:2px solid #fff; }}
QSplitter::handle {{ background:{LINE}; }}
QTabBar {{ background:transparent; }}
QScrollArea {{ background:transparent; border:0; }}
"""


def o_chon(tron, on, t):
    """Ô tích (✓) hoặc nút tròn (•) nền trắng. t: '' thường, 'h' đang rê chuột, 'm' mờ vì không dùng được."""
    px = QPixmap(80, 80)
    px.fill(Qt.GlobalColor.transparent)
    p = QPainter(px)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(4, 4)
    c = QColor("#D3B3BC" if t == "m" else BUR if on else BUR_L)
    p.setPen(QPen(c, 1.7))
    p.setBrush(QColor("#FAF4F5" if t == "m" else "#FBE9ED" if t == "h" else "#fff"))
    r = QRectF(1.5, 1.5, 17, 17)
    p.drawEllipse(r) if tron else p.drawRoundedRect(r, 4.5, 4.5)
    if on and tron:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(c)
        p.drawEllipse(QPointF(10, 10), 4.6, 4.6)
    elif on:
        p.setPen(QPen(c, 2.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawPolyline([QPointF(5.4, 10.4), QPointF(8.7, 13.7), QPointF(14.8, 6.4)])
    p.end()
    return px


def apply(app):
    import os
    import tempfile
    app.setStyle("Fusion")
    pal = QPalette()
    for role, c in ((QPalette.ColorRole.Window, BG), (QPalette.ColorRole.Base, "#ffffff"), (QPalette.ColorRole.Text, TEXT),
                    (QPalette.ColorRole.WindowText, TEXT), (QPalette.ColorRole.Button, PANEL), (QPalette.ColorRole.ButtonText, TEXT),
                    (QPalette.ColorRole.Highlight, BUR), (QPalette.ColorRole.HighlightedText, "#ffffff"),
                    (QPalette.ColorRole.PlaceholderText, "#B5949C"), (QPalette.ColorRole.AlternateBase, PANEL),
                    (QPalette.ColorRole.ToolTipBase, "#ffffff"), (QPalette.ColorRole.ToolTipText, TEXT)):
        pal.setColor(role, QColor(c))
    app.setPalette(pal)
    try:
        app.styleHints().setColorScheme(Qt.ColorScheme.Light)
    except Exception:
        pass
    q = QSS
    d = tempfile.mkdtemp(prefix="pdfht_")
    # Gọi ảnh qua tiền tố "pdfht:" chứ không ghi đường dẫn thật: dấu \\ của Windows trong QSS là kí tự thoát, ảnh sẽ không hiện
    QDir.setSearchPaths("pdfht", [d])
    anh = {n: icons.pixmap(n, 48, BUR, BUR, 1.0, 3.2) for n in ("up", "down")}
    for n in ("tich", "tron"):
        for on in (0, 1):
            for t in ("", "h", "m"):
                anh[f"{n}{on}{t}"] = o_chon(n == "tron", on, t)
    for n, px in anh.items():
        px.save(os.path.join(d, n + ".png"))
        q = q.replace(f"url(@{n})", f"url(pdfht:{n}.png)")
    app.setStyleSheet(q)


class PopButton(QAbstractButton):
    """Nút bo tròn có hiệu ứng nổi: rê chuột nhô lên, nhấn thì bật nổi kèm quầng sáng.

    kind: 'ribbon' (biểu tượng trên, chữ dưới) | 'primary' | 'soft' | 'icon' | 'tab'
    """

    def __init__(self, text="", icon=None, kind="soft", tip="", on=None, checkable=False, parent=None, menu=None, size=None):
        super().__init__(parent)
        self.setText(text)
        self.ic, self.kind, self._menu = icon, kind, menu
        self._h = self._p = 0.0
        self.isz = size or {"ribbon": 23, "icon": 18, "tab": 16, "mini": 17}.get(kind, 16)
        self.pad = 30
        self.gon = False            # kiểu gọn của thanh công cụ: chỉ biểu tượng, thấp hơn
        self.setCheckable(checkable)
        if tip:
            self.setToolTip(nen.keys(tip))
        if on:
            self.clicked.connect(lambda *_: on())
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus if kind in ("ribbon", "icon", "tab", "mini") else Qt.FocusPolicy.TabFocus)
        self.ah, self.ap = QVariantAnimation(self), QVariantAnimation(self)
        self.ah.setDuration(140)
        self.ah.valueChanged.connect(self._seth)
        self.ap.valueChanged.connect(self._setp)
        self.pressed.connect(lambda: self._anim(self.ap, 1.0, 110, QEasingCurve.Type.OutCubic))
        self.released.connect(lambda: self._anim(self.ap, 0.0, 380, QEasingCurve.Type.OutBack))
        if menu is not None:
            self.clicked.connect(lambda: menu.popup(self.mapToGlobal(self.rect().bottomLeft())))
        self.toggled.connect(lambda *_: self.update())
        self.setSizePolicy(QSizePolicy.Policy.Fixed if kind != "primary" else QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)

    def _seth(self, v):
        self._h = float(v)
        self.update()

    def _setp(self, v):
        self._p = float(v)
        self.update()

    def _anim(self, a, to, ms, ease):
        a.stop()
        a.setDuration(ms)
        a.setEasingCurve(ease)
        a.setStartValue(self._p if a is self.ap else self._h)
        a.setEndValue(float(to))
        a.start()

    def enterEvent(self, e):
        if self.isEnabled():
            self._anim(self.ah, 1, 140, QEasingCurve.Type.OutCubic)

    def leaveEvent(self, e):
        self._anim(self.ah, 0, 200, QEasingCurve.Type.OutCubic)

    def _font(self):
        f = QFont(self.font())
        f.setPixelSize({"ribbon": 11, "tab": 13, "mini": 12}.get(self.kind, 13))
        f.setWeight(QFont.Weight.DemiBold if self.kind in ("primary", "tab") else QFont.Weight.Medium)
        return f

    def sizeHint(self):
        from PySide6.QtGui import QFontMetrics
        fm = QFontMetrics(self._font())
        t = self.text()
        if self.kind == "ribbon" and self.gon and self.ic:
            return QSize(46, 46)
        if self.kind == "ribbon":
            ls = t.split("\n")
            return QSize(max(54, max(fm.horizontalAdvance(x) for x in ls) + 18), 70)
        if self.kind == "icon":
            s = self.isz + 18
            return QSize(s + (fm.horizontalAdvance(t) + 8 if t else 0), s)
        if self.kind == "tab":
            return QSize(fm.horizontalAdvance(t) + self.pad, 36)
        if self.kind == "mini":
            return QSize(fm.horizontalAdvance(t) + (24 if self.ic else 0) + (34 if self._menu is not None else 22), 31 if self.gon else 35)
        return QSize(fm.horizontalAdvance(t) + 34 + (22 if self.ic else 0), 40)

    minimumSizeHint = sizeHint

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        en, on = self.isEnabled(), self.isChecked()
        h, pr = (self._h, self._p) if en else (0, 0)
        c = QRectF(self.rect()).center()
        s = 1 + .055 * pr
        p.translate(c.x(), c.y() - 1.3 * h - 1.2 * pr)
        p.scale(s, s)
        p.translate(-c.x(), -c.y())
        m = 5 if self.kind in ("primary", "soft") else 3
        r = QRectF(self.rect()).adjusted(m, m, -m, -m - 1)
        rad = {"ribbon": 13, "icon": 11, "tab": 12, "mini": 11}.get(self.kind, r.height() / 2)
        raised = self.kind in ("primary", "soft") or h > .02 or on or pr > .02
        if raised and en:
            k = (1.0 if self.kind in ("primary", "soft") else 0) * .55 + .6 * h + .8 * max(pr, 0) + (.35 if on else 0)
            for i in range(5, 0, -1):
                col = QColor(BUR_D)
                col.setAlphaF(min(.16, .035 * k))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(col)
                p.drawRoundedRect(r.adjusted(-i * .7, -i * .2 + 1.2 * k, i * .7, i * .7 + 1.2 * k), rad + i * .6, rad + i * .6)
        if pr > .02:
            g = QColor(GOLD)
            g.setAlphaF(min(.55, .5 * pr))
            p.setPen(QPen(g, 2.2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(r.adjusted(-2, -2, 2, 2), rad + 2, rad + 2)
        gr = QLinearGradient(r.topLeft(), r.bottomLeft())
        fg, main, acc = QColor(TEXT), BUR, "#C98A1B"
        pen = Qt.PenStyle.NoPen
        if self.kind == "primary":
            gr.setColorAt(0, QColor(BUR_L if h > .3 else "#94203F"))
            gr.setColorAt(1, QColor(BUR_D))
            fg, main, acc = QColor("#fff"), "#ffffff", GOLD_L
            fill = QBrush(gr)
        elif self.kind == "tab":
            if on:
                fill = QBrush(QColor("#FFF9FA"))
                fg = QColor(BUR)
            else:
                w = QColor(255, 255, 255, int(38 * h))
                fill, fg = QBrush(w), QColor("#FDEDF1")
        elif on:
            gr.setColorAt(0, QColor("#FFF6E2"))
            gr.setColorAt(1, QColor("#F9DDA2"))
            fill, pen = QBrush(gr), QPen(QColor(GOLD), 1.3)
        elif self.kind == "soft" or h > .02:
            gr.setColorAt(0, QColor("#FFFFFF"))
            gr.setColorAt(1, QColor("#FBEEF1"))
            fill, pen = QBrush(gr), QPen(QColor(LINE), 1)
            if self.kind != "soft":
                p.setOpacity(min(1, h + pr))
        else:
            fill = QBrush(Qt.BrushStyle.NoBrush)
        p.setPen(pen)
        p.setBrush(fill)
        p.drawRoundedRect(r, rad, rad)
        if self.kind in ("primary", "soft") or (on and self.kind != "tab"):   # ánh sáng phía trên
            sh = QColor(255, 255, 255, 60 if self.kind == "primary" else 120)
            p.setPen(Qt.PenStyle.NoPen)
            path = QPainterPath()
            path.addRoundedRect(r.adjusted(2, 1.5, -2, -r.height() * .55), rad * .8, rad * .8)
            p.fillPath(path, sh if self.kind == "primary" else QColor(255, 255, 255, 90))
        p.setOpacity(1 if en else .38)
        p.setFont(self._font())
        p.setPen(fg)
        if self.kind == "ribbon" and self.gon and self.ic:
            p.drawPixmap(QPointF(r.center().x() - self.isz / 2, r.center().y() - self.isz / 2), icons.pixmap(self.ic, self.isz, main, acc))
            if self._menu is not None:
                p.setPen(QPen(QColor(BUR), 1.3))
                x, y = r.right() - 6, r.bottom() - 7
                p.drawPolyline([QPointF(x - 2.5, y), QPointF(x, y + 2.5), QPointF(x + 2.5, y)])
        elif self.kind == "ribbon":
            if self.ic:
                p.drawPixmap(QPointF(r.center().x() - self.isz / 2, r.top() + 7), icons.pixmap(self.ic, self.isz, main, acc))
            p.drawText(QRectF(r.left(), r.top() + 33, r.width(), r.height() - 34), Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter,
                       self.text())
            if self._menu is not None:
                p.setPen(QPen(QColor(BUR), 1.4))
                x, y = r.right() - 9, r.top() + 10
                p.drawPolyline([QPointF(x - 3, y), QPointF(x, y + 3), QPointF(x + 3, y)])
        else:
            from PySide6.QtGui import QFontMetrics
            tw = QFontMetrics(self._font()).horizontalAdvance(self.text())
            w = (self.isz if self.ic else 0) + (7 if self.ic and self.text() else 0) + tw
            x = r.center().x() - w / 2 if self.kind != "mini" else r.left() + 8
            if self.ic:
                cc = (main, acc) if self.kind != "tab" else (fg.name(), fg.name())
                p.drawPixmap(QPointF(x, r.center().y() - self.isz / 2), icons.pixmap(self.ic, self.isz, *cc))
                x += self.isz + 7
            if self.text():
                p.drawText(QRectF(x, r.top(), tw + 4, r.height()), Qt.AlignmentFlag.AlignVCenter, self.text())
            if self.kind == "mini" and self._menu is not None:
                p.setPen(QPen(QColor(BUR), 1.3))
                x, y = r.right() - 8, r.center().y() - 1
                p.drawPolyline([QPointF(x - 3, y), QPointF(x, y + 3), QPointF(x + 3, y)])


class ColorDot(QAbstractButton):
    def __init__(self, color, on=None, parent=None, d=24):
        super().__init__(parent)
        self.color = QColor(color)
        self.setCheckable(True)
        self.setFixedSize(d, d)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        if on:
            self.clicked.connect(lambda: on(self.color))

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(3, 3, -3, -3)
        if self.isChecked():
            p.setPen(QPen(QColor(GOLD), 2.4))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(r.adjusted(-1.4, -1.4, 1.4, 1.4))
            r = r.adjusted(1.5, 1.5, -1.5, -1.5)
        g = QLinearGradient(r.topLeft(), r.bottomRight())
        g.setColorAt(0, self.color.lighter(118))
        g.setColorAt(1, self.color)
        p.setPen(QPen(QColor(0, 0, 0, 40), 1))
        p.setBrush(g)
        p.drawEllipse(r)


class ProgressBar(QWidget):
    """Thanh tiến độ burgundy bo tròn, có vệt sáng chạy và phần trăm."""

    def __init__(self, parent=None, height=22, text=True):
        super().__init__(parent)
        self.v, self.t, self.show_text = 0.0, 0.0, text
        self.target = 0.0
        self.setFixedHeight(height)
        self.tm = QTimer(self)
        self.tm.timeout.connect(self._tick)

    def showEvent(self, e):
        self.tm.start(33)

    def hideEvent(self, e):
        self.tm.stop()

    def set(self, v):
        """0..1; âm = chưa biết tiến độ."""
        self.target = v
        if v < 0 or v < self.v:
            self.v = max(0, v)
        self.update()

    def _tick(self):
        self.t = (self.t + .016) % 1
        if self.target >= 0:
            self.v += (self.target - self.v) * .25
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(.5, .5, -.5, -.5)
        rad = r.height() / 2
        path = QPainterPath()
        path.addRoundedRect(r, rad, rad)
        p.fillPath(path, QColor("#F1DCE1"))
        p.setClipPath(path)
        if self.target < 0:
            w = r.width() * .3
            x = r.left() - w + (r.width() + w) * self.t
            f = QRectF(x, r.top(), w, r.height())
        else:
            f = QRectF(r.left(), r.top(), max(r.height() if self.v > 0 else 0, r.width() * self.v), r.height())
        g = QLinearGradient(f.topLeft(), f.topRight())
        g.setColorAt(0, QColor(BUR_D))
        g.setColorAt(1, QColor(BUR_L))
        fp = QPainterPath()
        fp.addRoundedRect(f, rad, rad)
        p.fillPath(fp, g)
        p.setClipPath(fp, Qt.ClipOperation.IntersectClip)
        x = f.left() - 80 + (f.width() + 160) * self.t
        s = QLinearGradient(x - 50, 0, x + 50, 0)
        s.setColorAt(0, QColor(255, 255, 255, 0))
        s.setColorAt(.5, QColor(255, 255, 255, 90))
        s.setColorAt(1, QColor(255, 255, 255, 0))
        p.fillRect(f, s)
        p.fillRect(QRectF(f.left(), f.top(), f.width(), f.height() * .42), QColor(255, 255, 255, 40))
        p.setClipping(False)
        if self.show_text and self.target >= 0 and r.height() >= 16:
            p.setFont(QFont(FONT, 11, QFont.Weight.Bold))
            p.setPen(QColor("#fff") if self.v > .53 else QColor(BUR_D))
            p.drawText(r, Qt.AlignmentFlag.AlignCenter, f"{round(self.target * 100)}%")


def logo(p, r, small=False):
    """Vẽ biểu trưng PDF-HT vào ô vuông r."""
    s = r.width()
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    g = QLinearGradient(r.topLeft(), r.bottomRight())
    g.setColorAt(0, QColor("#B0284F"))
    g.setColorAt(.55, QColor(BUR))
    g.setColorAt(1, QColor(BUR_DD))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(g)
    p.drawRoundedRect(r, s * .225, s * .225)
    x, y, w, h = r.x() + s * .25, r.y() + s * .15, s * .5, s * .7
    f = s * .16
    page = QPainterPath()
    page.moveTo(x + s * .05, y)
    page.lineTo(x + w - f, y)
    page.lineTo(x + w, y + f)
    page.lineTo(x + w, y + h - s * .05)
    page.quadTo(x + w, y + h, x + w - s * .05, y + h)
    page.lineTo(x + s * .05, y + h)
    page.quadTo(x, y + h, x, y + h - s * .05)
    page.lineTo(x, y + s * .05)
    page.quadTo(x, y, x + s * .05, y)
    p.fillPath(page.translated(0, s * .015), QColor(0, 0, 0, 60))
    p.fillPath(page, QColor("#FFFDFB"))
    fold = QPainterPath()
    fold.moveTo(x + w - f, y)
    fold.lineTo(x + w - f, y + f * .8)
    fold.quadTo(x + w - f, y + f, x + w - f * .8, y + f)
    fold.lineTo(x + w, y + f)
    fold.closeSubpath()
    p.fillPath(fold, QColor("#E9C4CE"))
    ft = QFont(FONT)
    ft.setWeight(QFont.Weight.Black)
    ft.setPixelSize(max(4, int(s * .165)))
    p.setFont(ft)
    p.setPen(QColor(BUR))
    p.drawText(QRectF(x, y + h * .24, w, h * .28), Qt.AlignmentFlag.AlignCenter, "PDF")
    b = QRectF(x - s * .07, y + h * .56, w + s * .14, h * .27)
    g2 = QLinearGradient(b.topLeft(), b.bottomLeft())
    g2.setColorAt(0, QColor("#F6CF73"))
    g2.setColorAt(1, QColor("#D4952A"))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(g2)
    p.drawRoundedRect(b, s * .05, s * .05)
    ft.setPixelSize(max(4, int(s * .165)))
    ft.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, s * .012)
    p.setFont(ft)
    p.setPen(QColor(BUR_DD))
    p.drawText(b, Qt.AlignmentFlag.AlignCenter, "HT")
    p.restore()
