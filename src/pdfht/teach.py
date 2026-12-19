"""Đồ dùng dạy học: máy tính Casio, thước kẻ, thước đo góc, đồng hồ đếm ngược, thanh bút nổi."""
import ast
import cmath
import math
import operator
import re
import time
from . import nen
from fractions import Fraction
from PySide6.QtCore import Qt, QRectF, QPointF, QTimer, Signal
from PySide6.QtGui import QPainter, QColor, QPen, QFont, QLinearGradient, QPolygonF, QPainterPath
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QFrame, QSpinBox, QApplication
from . import theme
from .theme import PopButton, ColorDot


# ------------------------------------------------------------------ máy tính
class CalcError(Exception):
    pass


def _rat(x):
    """Trả về Fraction gần nhất nếu x trông như số hữu tỉ."""
    if isinstance(x, Fraction):
        return x
    f = Fraction(x).limit_denominator(99999)
    return f if abs(float(f) - x) < 1e-12 * max(1, abs(x)) else None


def evaluate(expr, deg=True, ans=0, vars_=None):
    """Tính biểu thức kiểu Casio. Không dùng eval — chỉ nhận phép toán cho phép."""
    s = expr
    for a, b in (("×", "*"), ("÷", "/"), ("−", "-"), ("²", "^2"), ("³", "^3"), ("⁻¹", "^(-1)"), ("π", "pi"), ("√(", "sqrt("), ("∛(", "cbrt("),
                 (",", "."), (";", ","), ("sin⁻¹", "asin"), ("%", "/100")):
        s = s.replace(a, b)
    s = re.sub(r"(a?(?:sin|cos|tan))\^\(-1\)", r"a\1", s)
    s = re.sub(r"\bAns\b", "Ans", s)
    s = re.sub(r"(\d)\s*×10\^", r"\1*10^", s)
    s = re.sub(r"(?<=[\d)!])(?=[A-Za-z(√])", "*", s)       # nhân ẩn: 2pi, 3(…)
    s = re.sub(r"(pi|Ans|\))(?=[\d])", r"\1*", s)
    s = re.sub(r"\bpi(?=[A-Za-z(])", "pi*", s)
    s = re.sub(r"(\d+(?:\.\d+)?|\([^()]*\))!", r"fact(\1)", s)
    s = s.replace("^", "**")
    d = s.count("(") - s.count(")")
    s += ")" * max(0, d)
    ang = (lambda x: math.radians(x)) if deg else (lambda x: x)
    inv = (lambda x: math.degrees(x)) if deg else (lambda x: x)

    def clean(x):
        r = round(x, 14)
        return 0.0 if abs(r) < 1e-14 else (Fraction(1, 2) if abs(r - .5) < 1e-14 else (Fraction(-1, 2) if abs(r + .5) < 1e-14 else (Fraction(int(round(r))) if abs(r - round(r)) < 1e-13 else x)))

    def tan(x):
        if deg and abs((float(x) % 180) - 90) < 1e-12:
            raise CalcError("Không xác định")
        return clean(math.tan(ang(x)))

    def sqrt(x):
        if x < 0:
            raise CalcError("Căn số âm")
        if isinstance(x, Fraction):
            a, b = math.isqrt(x.numerator), math.isqrt(x.denominator)
            if a * a == x.numerator and b * b == x.denominator:
                return Fraction(a, b)
        return math.sqrt(x)

    def fact(x):
        if x != int(x) or not 0 <= x <= 69:
            raise CalcError("n! cần 0 ≤ n ≤ 69")
        return Fraction(math.factorial(int(x)))
    fn = dict(sin=lambda x: clean(math.sin(ang(x))), cos=lambda x: clean(math.cos(ang(x))), tan=tan, asin=lambda x: inv(math.asin(x)),
              acos=lambda x: inv(math.acos(x)), atan=lambda x: inv(math.atan(x)), sqrt=sqrt, cbrt=lambda x: clean(math.copysign(abs(float(x)) ** (1 / 3), x)),
              log=lambda x, b=None: clean(math.log10(x)) if b is None else clean(math.log(b) / math.log(x)), ln=lambda x: math.log(x), abs=abs, fact=fact,
              nCr=lambda n, r: Fraction(math.comb(int(n), int(r))), nPr=lambda n, r: Fraction(math.perm(int(n), int(r))),
              gcd=lambda a, b: Fraction(math.gcd(int(a), int(b))), lcm=lambda a, b: Fraction(math.lcm(int(a), int(b))), exp=lambda x: math.exp(x))
    names = dict(pi=math.pi, e=math.e, Ans=ans, **(vars_ or {}))

    def powr(a, b):
        if isinstance(a, Fraction) and isinstance(b, Fraction) and b.denominator == 1 and abs(b) <= 400:
            if abs(b) * max(abs(a.numerator), a.denominator, 1).bit_length() > 4000:
                return float(a) ** float(b)
            return a ** int(b)
        r = float(a) ** float(b)
        if isinstance(r, complex):
            raise CalcError("Không xác định")
        return r
    bop = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.Pow: powr}

    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool):
            return Fraction(str(n.value))
        if isinstance(n, ast.BinOp) and type(n.op) in bop:
            a, b = ev(n.left), ev(n.right)
            if isinstance(n.op, ast.Div) and b == 0:
                raise CalcError("Chia cho 0")
            return bop[type(n.op)](a, b)
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)):
            v = ev(n.operand)
            return -v if isinstance(n.op, ast.USub) else v
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in fn and not n.keywords:
            return fn[n.func.id](*[ev(a) for a in n.args])
        if isinstance(n, ast.Name) and n.id in names:
            return names[n.id]
        raise CalcError("Lỗi cú pháp")
    try:
        return ev(ast.parse(s.strip(), mode="eval"))
    except CalcError:
        raise
    except (SyntaxError, TypeError, RecursionError):
        raise CalcError("Lỗi cú pháp")
    except (ValueError, OverflowError, ZeroDivisionError):
        raise CalcError("Lỗi toán học")


def show_num(v, frac=True):
    f = _rat(v)
    if f is not None:
        if f.denominator == 1 and abs(f) < 10 ** 12:
            return str(f.numerator)
        if frac and f.denominator < 10 ** 5 and abs(f.numerator) < 10 ** 8:
            return f"{f.numerator}/{f.denominator}"
    x = float(v)
    if frac:          # dạng a√b/c
        sq = _rat(x * x)
        if sq is not None and 0 < sq.numerator * sq.denominator < 10 ** 8:
            n = sq.numerator * sq.denominator
            a, k = 1, 2
            while k * k <= n and k < 2000:
                while n % (k * k) == 0:
                    n //= k * k
                    a *= k
                k += 1
            g = math.gcd(a, sq.denominator)
            a, d = a // g, sq.denominator // g
            if n > 1 and abs(a * math.sqrt(n) / d - abs(x)) < 1e-11 * max(1, abs(x)):
                return ("-" if x < 0 else "") + (str(a) if a > 1 else "") + f"√{n}" + (f"/{d}" if d > 1 else "")
        q = _rat(x / math.pi)
        if q is not None and q != 0 and q.denominator < 1000 and abs(q.numerator) < 1000:
            n, d = q.numerator, q.denominator
            return ("-" if n < 0 else "") + (str(abs(n)) if abs(n) != 1 else "") + "π" + (f"/{d}" if d > 1 else "")
    if x != 0 and (abs(x) >= 1e10 or abs(x) < 1e-6):
        m, e = f"{x:.9e}".split("e")
        return m.rstrip("0").rstrip(".") + f"×10^{int(e)}"
    return f"{x:.10g}"


class Floating(QFrame):
    """Cửa sổ nhỏ nổi trên trang, kéo được."""

    def __init__(self, parent, title):
        super().__init__(parent)
        self.setObjectName("flt")
        self.setStyleSheet(f"#flt{{background:{theme.PANEL}; border:1.5px solid {theme.BUR}; border-radius:18px;}}")
        self.v = QVBoxLayout(self)
        self.v.setContentsMargins(12, 8, 12, 12)
        h = QHBoxLayout()
        t = QLabel(title)
        t.setStyleSheet(f"font-weight:700; color:{theme.BUR};")
        h.addWidget(t)
        h.addStretch()
        h.addWidget(PopButton("", "close", "icon", "Đóng", self.hide, size=14))
        self.v.addLayout(h)
        sh = theme.QGraphicsDropShadowEffect(self)
        sh.setBlurRadius(34)
        sh.setOffset(0, 8)
        sh.setColor(QColor(61, 6, 22, 120))
        self.setGraphicsEffect(sh)
        self._d = None

    def mousePressEvent(self, e):
        self._d = e.position()
        self.raise_()

    def mouseMoveEvent(self, e):
        if self._d is not None:
            p = self.mapToParent((e.position() - self._d).toPoint())
            par = self.parentWidget().rect()
            self.move(max(-self.width() + 60, min(par.width() - 60, p.x())), max(0, min(par.height() - 40, p.y())))

    def mouseReleaseEvent(self, e):
        self._d = None


class Key(PopButton):
    def __init__(self, t, on, kind="num", alt=""):
        super().__init__(t, None, "soft", on=on)
        self.k, self.alt = kind, alt
        self.setFixedSize(52, 38 if kind != "fn" else 34)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        c = QRectF(self.rect()).center()
        s = 1 + .07 * self._p
        p.translate(c.x(), c.y() - 1.2 * self._h - 1.2 * self._p)
        p.scale(s, s)
        p.translate(-c.x(), -c.y())
        r = QRectF(self.rect()).adjusted(3, 3, -3, -5)
        a, b, fg = {"num": ("#FFFFFF", "#EFE3E6", theme.TEXT), "fn": ("#5C3B44", "#3B222A", "#FFF3F5"), "op": ("#FFF1D0", "#F3CF85", "#5A3A05"),
                    "del": ("#E66A8A", theme.BUR_L, "#fff"), "eq": ("#A62B4E", theme.BUR_D, "#fff")}[self.k]
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(61, 6, 22, 60 + int(40 * self._h)))
        p.drawRoundedRect(r.translated(0, 2.5), 11, 11)
        g = QLinearGradient(r.topLeft(), r.bottomLeft())
        g.setColorAt(0, QColor(a))
        g.setColorAt(1, QColor(b))
        p.setBrush(g)
        p.drawRoundedRect(r, 11, 11)
        f = QFont(self.font())
        f.setPixelSize(16 if len(self.text()) < 3 else 12)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor(fg))
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, self.text())


class Casio(Floating):
    def __init__(self, parent):
        super().__init__(parent, "Máy tính PDF-HT")
        self.s, self.ans, self.res, self.frac, self.deg, self.shown, self.mem = "", Fraction(0), None, True, True, False, Fraction(0)
        self.scr = QLabel()
        self.scr.setFixedHeight(92)
        self.scr.setStyleSheet("background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #E4EBD9,stop:1 #CBD6BB); border:2px solid #3B222A; border-radius:12px; padding:6px 10px;")
        self.scr.setTextFormat(Qt.TextFormat.RichText)
        self.v.addWidget(self.scr)
        g = QGridLayout()
        g.setSpacing(1)
        self.v.addLayout(g)
        I = self.ins
        rows = [
            [("DEG", self.tog, "fn"), ("x²", lambda: I("²"), "fn"), ("xⁿ", lambda: I("^("), "fn"), ("√", lambda: I("√("), "fn"), ("∛", lambda: I("∛("), "fn"), ("x⁻¹", lambda: I("⁻¹"), "fn")],
            [("sin", lambda: I("sin("), "fn"), ("cos", lambda: I("cos("), "fn"), ("tan", lambda: I("tan("), "fn"), ("sin⁻¹", lambda: I("asin("), "fn"), ("cos⁻¹", lambda: I("acos("), "fn"), ("tan⁻¹", lambda: I("atan("), "fn")],
            [("(", lambda: I("("), "fn"), (")", lambda: I(")"), "fn"), ("log", lambda: I("log("), "fn"), ("ln", lambda: I("ln("), "fn"), ("n!", lambda: I("!"), "fn"), ("S⇔D", self.sd, "fn")],
            [("nCr", lambda: I("nCr("), "fn"), ("nPr", lambda: I("nPr("), "fn"), (";", lambda: I(";"), "fn"), ("|x|", lambda: I("abs("), "fn"), ("M+", self.madd, "fn"), ("M", lambda: I("M"), "fn")],
            [("7", None, "num"), ("8", None, "num"), ("9", None, "num"), ("DEL", self.bs, "del"), ("AC", self.ac, "del"), ("GCD", lambda: I("gcd("), "fn")],
            [("4", None, "num"), ("5", None, "num"), ("6", None, "num"), ("×", None, "op"), ("÷", None, "op"), ("LCM", lambda: I("lcm("), "fn")],
            [("1", None, "num"), ("2", None, "num"), ("3", None, "num"), ("+", None, "op"), ("−", None, "op"), ("π", None, "fn")],
            [("0", None, "num"), (",", None, "num"), ("×10ⁿ", lambda: I("×10^"), "num"), ("Ans", lambda: I("Ans"), "op"), ("=", self.eq, "eq"), ("PT 2", self.quad, "fn")],
        ]
        for r, row in enumerate(rows):
            for c, (t, fn, k) in enumerate(row):
                b = Key(t, fn or (lambda t=t: I(t)), k)
                g.addWidget(b, r, c)
                if t == "DEG":
                    self.bdeg = b
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.show_()
        self.adjustSize()

    def show_(self, msg=None):
        e = self.s.replace("&", "&amp;").replace("<", "&lt;") or "&nbsp;"
        top = f"<div style='font-size:17px; color:#26331c; font-family:{nen.MONO}'>{e}<span style='color:#7B1230'>{'' if self.shown else '▏'}</span></div>"
        r = msg or (show_num(self.res, self.frac) if self.shown and self.res is not None else "")
        self.scr.setText(top + f"<div align='right' style='font-size:24px; font-weight:700; color:#16200f'>{r}</div>")
        self.bdeg.setText("DEG" if self.deg else "RAD")
        self.bdeg.update()

    def ins(self, t):
        if self.shown:
            self.s = "Ans" if t in "+−×÷²!" or t in ("^(", "⁻¹", "×10^") else ""
            self.shown = False
        self.s += t
        self.show_()

    def bs(self):
        if self.shown:
            self.shown = False
        else:
            m = re.search(r"(a?(?:sin|cos|tan)\(|log\(|ln\(|abs\(|gcd\(|lcm\(|nCr\(|nPr\(|√\(|∛\(|\^\(|Ans|×10\^|⁻¹|.)$", self.s)
            if m:
                self.s = self.s[:m.start()]
        self.show_()

    def ac(self):
        self.s, self.shown, self.res = "", False, None
        self.show_()

    def tog(self):
        self.deg = not self.deg
        self.show_()

    def sd(self):
        self.frac = not self.frac
        self.show_()

    def eq(self):
        if not self.s:
            return
        try:
            self.res = evaluate(self.s, self.deg, self.ans, {"M": self.mem})
            self.ans, self.shown = self.res, True
            self.show_()
        except CalcError as ex:
            self.show_(str(ex))

    def madd(self):
        self.eq()
        if self.shown:
            self.mem += self.res if isinstance(self.mem, Fraction) == isinstance(self.res, Fraction) else float(self.res)

    def quad(self):
        """Nhập a;b;c rồi bấm PT 2."""
        try:
            a, b, c = [evaluate(x, self.deg, self.ans) for x in self.s.split(";")]
            if a == 0:
                raise CalcError("a ≠ 0")
        except (ValueError, CalcError):
            self.show_("<span style='font-size:13px'>Nhập a;b;c rồi bấm PT 2</span>")
            return
        d = b * b - 4 * a * c
        self.shown = True
        if d < 0:
            self.show_(f"<span style='font-size:15px'>Δ = {show_num(d)} &lt; 0: vô nghiệm</span>")
        elif d == 0:
            self.show_(f"<span style='font-size:17px'>x = {show_num(-b / (2 * a))} (kép)</span>")
        else:
            q = _rat(math.sqrt(d)) if _rat(math.sqrt(d)) is not None and _rat(math.sqrt(d)) ** 2 == d else math.sqrt(d)
            self.show_(f"<span style='font-size:15px'>x₁={show_num((-b + q) / (2 * a))} ; x₂={show_num((-b - q) / (2 * a))}</span>")

    def keyPressEvent(self, e):
        t = e.text()
        if e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Equal) and t != "+":
            self.eq()
        elif e.key() == Qt.Key.Key_Backspace:
            self.bs()
        elif e.key() == Qt.Key.Key_Escape:
            self.ac()
        elif t and t in "0123456789().,;+-*/^!":
            self.ins({"*": "×", "/": "÷", "-": "−", ".": ",", "^": "^("}.get(t, t))
        else:
            e.ignore()

    def mousePressEvent(self, e):
        super().mousePressEvent(e)
        self.setFocus()


# ------------------------------------------------------------------ thước
class _Tool(QWidget):
    """Dụng cụ trong suốt: kéo để di chuyển, kéo chấm vàng để xoay, nháy đúp để cất."""

    def __init__(self, view, R):
        super().__init__(view.viewport())
        self.view, self.R, self.ang = view, R, 0.0
        self.resize(2 * R, 2 * R)
        self.m = None
        self.setMouseTracking(True)

    def local(self, p):
        x, y = p.x() - self.R, p.y() - self.R
        a = math.radians(-self.ang)
        return x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)

    def mousePressEvent(self, e):
        x, y = self.local(e.position())
        hx, hy = self.handle()
        if math.hypot(x - hx, y - hy) < 22:
            self.m = "r"
        elif self.inside(x, y):
            self.m = e.position()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
        else:
            e.ignore()

    def mouseMoveEvent(self, e):
        if self.m == "r":
            hx, hy = self.handle()
            a = math.degrees(math.atan2(e.position().y() - self.R, e.position().x() - self.R) - math.atan2(hy, hx))
            k = round(a / 15) * 15
            self.ang = k if abs(a - k) < 1.5 else round(a, 1)
            self.remask()
            self.update()
        elif self.m is not None:
            self.move(self.mapToParent((e.position() - self.m).toPoint()))
        else:
            x, y = self.local(e.position())
            hx, hy = self.handle()
            self.setCursor(Qt.CursorShape.CrossCursor if math.hypot(x - hx, y - hy) < 22 else Qt.CursorShape.OpenHandCursor)

    def mouseReleaseEvent(self, e):
        self.m = None
        self.setCursor(Qt.CursorShape.OpenHandCursor)

    def mouseDoubleClickEvent(self, e):
        self.hide()

    def remask(self):
        """Chỉ chặn chuột đúng phần thân thước; ngoài ra vẽ được bình thường."""
        from PySide6.QtGui import QRegion, QTransform
        t = QTransform().translate(self.R, self.R).rotate(self.ang)
        path = t.map(self.shape())
        self.setMask(QRegion(path.toFillPolygon().toPolygon()))

    def showEvent(self, e):
        c = self.parentWidget().rect().center()
        self.move(c.x() - self.R, c.y() - self.R)
        self.remask()
        self.raise_()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.translate(self.R, self.R)
        p.rotate(self.ang)
        self.draw(p)
        hx, hy = self.handle()
        p.setPen(QPen(QColor("#fff"), 2))
        p.setBrush(QColor(theme.GOLD))
        p.drawEllipse(QPointF(hx, hy), 9, 9)


class Ruler(_Tool):
    L, W = 640, 74

    def __init__(self, view):
        super().__init__(view, 345)

    def handle(self):
        return self.L / 2 - 22, self.W / 2 - 18

    def inside(self, x, y):
        return abs(x) <= self.L / 2 and abs(y) <= self.W / 2

    def to_vp(self, x, y):
        """Toạ độ trên thước -> toạ độ trong khung xem."""
        a = math.radians(self.ang)
        return QPointF(self.x() + self.R + x * math.cos(a) - y * math.sin(a), self.y() + self.R + x * math.sin(a) + y * math.cos(a))

    def edge_at(self, vp):
        """Bấm bút sát mép thước -> hàm kéo mọi điểm về đúng mép đó (kẻ thẳng như thước thật). Không sát mép: None."""
        if not self.isVisible():
            return None
        x, y = self.local(vp - QPointF(self.pos()))
        if abs(x) > self.L / 2 + 12:
            return None
        for sg in (-1, 1):
            d = (y - sg * self.W / 2) * sg            # >0: phía ngoài mép
            if -10 < d < 34:
                off = sg * (self.W / 2 + 2.5)
                L = self.L / 2

                def proj(q, off=off, L=L):
                    qx, _ = self.local(q - QPointF(self.pos()))
                    return self.to_vp(max(-L, min(L, qx)), off)
                return proj
        return None

    def shape(self):
        p = QPainterPath()
        p.addRoundedRect(QRectF(-self.L / 2 - 4, -self.W / 2 - 4, self.L + 8, self.W + 8), 8, 8)
        return p

    def draw(self, p):
        r = QRectF(-self.L / 2, -self.W / 2, self.L, self.W)
        p.setPen(QPen(QColor(theme.BUR), 1.2))
        p.setBrush(QColor(255, 240, 205, 190))
        p.drawRoundedRect(r, 6, 6)
        mm = self.view.z * 72 / 25.4
        k = 0
        f = QFont(self.font())
        f.setPixelSize(10)
        p.setFont(f)
        while True:
            x = r.left() + 14 + k * mm
            if x > r.right() - 10:
                break
            h = 16 if k % 10 == 0 else (11 if k % 5 == 0 else 7)
            if mm > 2.2 or k % 5 == 0:
                p.drawLine(QPointF(x, r.top()), QPointF(x, r.top() + h))
            if k % 10 == 0:
                p.drawText(QRectF(x - 12, r.top() + 17, 24, 12), Qt.AlignmentFlag.AlignCenter, str(k // 10))
            k += 1
        f.setBold(True)
        f.setPixelSize(12)
        p.setFont(f)
        p.drawText(r.adjusted(14, 34, -50, -6), Qt.AlignmentFlag.AlignVCenter, f"PDF-HT   •   {abs(-self.ang % 360):.4g}°   •   cm")


class Protractor(_Tool):
    def __init__(self, view):
        super().__init__(view, 250)

    def handle(self):
        return 0, -222

    def inside(self, x, y):
        return -235 < y < 34 and math.hypot(x, y) < 236

    def shape(self):
        p = QPainterPath()
        p.addEllipse(QPointF(0, 0), 238, 238)
        q = QPainterPath()
        q.addRect(QRectF(-245, 36, 490, 260))
        return p.subtracted(q)

    def draw(self, p):
        R = 220
        path = QPainterPath()
        path.moveTo(-R, 30)
        path.lineTo(-R, 0)
        path.arcTo(QRectF(-R, -R, 2 * R, 2 * R), 180, -180)
        path.lineTo(R, 30)
        path.closeSubpath()
        p.setPen(QPen(QColor(theme.BUR), 1.3))
        p.setBrush(QColor(255, 240, 205, 150))
        p.drawPath(path)
        f = QFont(self.font())
        f.setPixelSize(11)
        f.setBold(True)
        p.setFont(f)
        for a in range(0, 181):
            t = math.radians(a)
            c, s = math.cos(t), -math.sin(t)
            L = 18 if a % 10 == 0 else (12 if a % 5 == 0 else 7)
            p.drawLine(QPointF(R * c, R * s), QPointF((R - L) * c, (R - L) * s))
            if a % 10 == 0:
                p.drawText(QRectF((R - 30) * c - 14, (R - 30) * s - 8, 28, 16), Qt.AlignmentFlag.AlignCenter, str(a))
                p.setPen(QColor(theme.ROSE))
                p.drawText(QRectF((R - 50) * c - 14, (R - 50) * s - 8, 28, 16), Qt.AlignmentFlag.AlignCenter, str(180 - a))
                p.setPen(QPen(QColor(theme.BUR), 1.3))
        p.drawLine(QPointF(-R, 0), QPointF(R, 0))
        p.drawLine(QPointF(0, 8), QPointF(0, -18))
        p.setBrush(QColor(theme.BUR))
        p.drawEllipse(QPointF(0, 0), 3, 3)
        p.drawText(QRectF(-100, 8, 200, 18), Qt.AlignmentFlag.AlignCenter, f"PDF-HT  •  xoay {abs(-self.ang % 360):.4g}°")


# ------------------------------------------------------------------ đồng hồ
class Timer(Floating):
    def __init__(self, parent):
        super().__init__(parent, "Đồng hồ làm bài")
        self.left, self.total, self.run = 15 * 60, 15 * 60, False
        self.lab = QLabel()
        self.lab.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.v.addWidget(self.lab)
        self.bar = theme.ProgressBar(height=12, text=False)
        self.v.addWidget(self.bar)
        h = QHBoxLayout()
        self.sp = QSpinBox()
        self.sp.setRange(1, 240)
        self.sp.setValue(15)
        self.sp.setSuffix(" phút")
        self.sp.valueChanged.connect(self.reset)
        h.addWidget(self.sp)
        for m in (5, 15, 45, 90):
            h.addWidget(PopButton(f"{m}'", None, "icon", on=lambda m=m: self.sp.setValue(m)))
        self.v.addLayout(h)
        h = QHBoxLayout()
        self.b = PopButton("Bắt đầu", "present", "primary", on=self.toggle)
        h.addWidget(self.b)
        h.addWidget(PopButton("Đặt lại", "undo", "soft", on=self.reset))
        self.v.addLayout(h)
        self.t = QTimer(self)
        self.t.timeout.connect(self.tick)
        self.reset()
        self.adjustSize()

    def reset(self, *_):
        self.total = self.left = self.sp.value() * 60
        self.run = False
        self.t.stop()
        self.upd()

    def toggle(self):
        if self.left <= 0:
            self.reset()
        self.run = not self.run
        self.end = time.time() + self.left
        self.t.start(200) if self.run else self.t.stop()
        self.upd()

    def tick(self):
        self.left = max(0, self.end - time.time())
        if self.left <= 0:
            self.run = False
            self.t.stop()
            QApplication.beep()
        self.upd()

    def upd(self):
        s = math.ceil(self.left)
        c = theme.BUR if s > 60 else "#E11D48"
        self.lab.setText(f"<span style='font-size:52px; font-weight:800; color:{c}'>{s // 60:02d}:{s % 60:02d}</span>" if s else
                         "<span style='font-size:34px; font-weight:800; color:#E11D48'>Hết giờ!</span>")
        self.bar.set(1 - self.left / max(1, self.total))
        self.b.setText("Tạm dừng" if self.run else ("Tiếp tục" if 0 < self.left < self.total else "Bắt đầu"))
        self.b.update()


# ------------------------------------------------------------------ thanh bút nổi
class PenBar(QFrame):
    """Thanh bút dọc nổi — dùng khi trình chiếu."""

    def __init__(self, win, parent):
        super().__init__(parent)
        self.win = win
        self.setObjectName("pb")
        self.setStyleSheet(f"#pb{{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 {theme.BUR_D},stop:1 {theme.BUR_DD}); border-radius:20px;}}")
        v = QVBoxLayout(self)
        v.setContentsMargins(6, 14, 6, 10)
        v.setSpacing(1)
        self.btn = {}

        def add(ic, tip, fn, key=None):
            b = _BarBtn("", ic, "icon", tip, fn, checkable=key is not None, size=19)
            v.addWidget(b, 0, Qt.AlignmentFlag.AlignHCenter)
            if key:
                self.btn[key] = b
        T = win.tool
        for k, ic, tip in (("select", "select", "Chọn (Q)"), ("hand", "hand", "Kéo trang (W)"), ("pen", "pen", "Bút (B)"), ("marker", "marker", "Tô sáng (M)"),
                           ("eraser", "eraser", "Tẩy (X)"), ("line", "line", "Đoạn thẳng"), ("arrow", "arrow", "Mũi tên"), ("rect", "rect", "Chữ nhật"),
                           ("oval", "oval", "Tròn"), ("laser", "laser", "Con trỏ laser (L)")):
            add(ic, tip, lambda k=k: T(k), k)
        cs = QHBoxLayout()
        cs.setSpacing(0)
        g = QGridLayout()
        g.setSpacing(0)
        self.dots = []
        for k, c in enumerate(("#0B57D0", "#D32F2F", "#111111", "#0E9F6E")):
            d = ColorDot(c, lambda c: win.set_color(c), d=20)
            self.dots.append(d)
            g.addWidget(d, k // 2, k % 2)
        v.addLayout(g)
        add("undo", "Hoàn tác (⌘Z)", lambda: win.undo())
        add("trash", "Xoá nét vẽ trang này", lambda: win.clear_drawing(False))
        add("prev", "Trang trước", lambda: win.view() and win.view().goto(win.view().cur - 1))
        add("next", "Trang sau", lambda: win.view() and win.view().goto(win.view().cur + 1))
        add("full", "Thoát / vào trình chiếu", lambda: win.present())
        self._d = None
        self.adjustSize()

    def sync(self, t):
        for k, b in self.btn.items():
            b.setChecked(k == t)
        c = self.win.o.qcolor.name()
        for d in self.dots:
            d.setChecked(d.color.name() == c)

    def mousePressEvent(self, e):
        self._d = e.position()

    def mouseMoveEvent(self, e):
        if self._d is not None:
            self.move(self.mapToParent((e.position() - self._d).toPoint()))

    def mouseReleaseEvent(self, e):
        self._d = None


class _BarBtn(PopButton):
    def paintEvent(self, e):
        from . import icons
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        c = QRectF(self.rect()).center()
        s = 1 + .12 * self._p + .04 * self._h
        p.translate(c.x(), c.y())
        p.scale(s, s)
        p.translate(-c.x(), -c.y())
        r = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        on = self.isChecked()
        p.setPen(QPen(QColor(theme.GOLD), 1.6) if on else Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, int(20 + 40 * self._h + (25 if on else 0))))
        p.drawRoundedRect(r, 11, 11)
        p.drawPixmap(QPointF(c.x() - self.isz / 2, c.y() - self.isz / 2), icons.pixmap(self.ic, self.isz, "#FFEFF3", theme.GOLD))
