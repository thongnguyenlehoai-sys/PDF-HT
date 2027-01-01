"""Nét vẽ, hình, tô sáng: lưu thành chú thích PDF chuẩn (mở bằng phần mềm nào cũng thấy)."""
import math
import pymupdf as fitz

MARK = {8, 9, 10, 11, 12}     # highlight, underline, squiggly, strikeout, vùng sẽ che


def create(page, s):
    k, col, w = s["kind"], tuple(s.get("color") or (0, 0, 0)), s.get("width", 1.5)
    fill = s.get("fill")
    P = [fitz.Point(*p) for p in s.get("pts", [])]
    if k == "ink":
        a = page.add_ink_annot([[tuple(map(float, p)) for p in st] for st in s["strokes"]])
    elif k == "line":
        a = page.add_line_annot(P[0], P[1])
        end = fitz.PDF_ANNOT_LE_OPEN_ARROW
        a.set_line_ends(end if s.get("start") else fitz.PDF_ANNOT_LE_NONE, end if s.get("end") else fitz.PDF_ANNOT_LE_NONE)
    elif k in ("rect", "oval"):
        r = fitz.Rect(P[0], P[1]).normalize()
        if r.width < 1:
            r.x1 += 1
        if r.height < 1:
            r.y1 += 1
        a = page.add_rect_annot(r) if k == "rect" else page.add_circle_annot(r)
    elif k == "poly":
        a = page.add_polygon_annot(P)
    elif k == "polyline":
        a = page.add_polyline_annot(P)
    else:
        raise ValueError(k)
    if k in ("rect", "oval", "poly") and fill:
        a.set_colors(stroke=col, fill=tuple(fill))
    else:
        a.set_colors(stroke=col)
    a.set_border(width=w, dashes=[max(2, int(w * 3)), max(2, int(w * 2))] if s.get("dash") else [])
    if s.get("opacity", 1) < 1:
        a.set_opacity(s["opacity"])
    a.set_info(title="PDF-HT")
    a.update()
    return a


def spec_of(a):
    """Đọc chú thích -> spec (để di chuyển, co giãn). None nếu loại không hỗ trợ."""
    t = a.type[0]
    c = a.colors or {}
    b = a.border or {}
    op = a.opacity
    s = dict(color=tuple(c.get("stroke") or (0, 0, 0)), width=b.get("width", 1) or 1, dash=bool(b.get("dashes")),
             opacity=op if 0 <= op <= 1 else 1, fill=tuple(c["fill"]) if c.get("fill") else None)
    v = a.vertices
    if t == fitz.PDF_ANNOT_INK:
        s.update(kind="ink", strokes=[list(x) for x in v or []])
    elif t == fitz.PDF_ANNOT_LINE:
        le = a.line_ends or (0, 0)
        s.update(kind="line", pts=list(v[:2]), start=bool(le[0]), end=bool(le[1]))
    elif t in (fitz.PDF_ANNOT_SQUARE, fitz.PDF_ANNOT_CIRCLE):
        r = fitz.Rect(a.rect)
        d = s["width"] / 2
        if r.width > 2 * d + 1 and r.height > 2 * d + 1:
            r = fitz.Rect(r.x0 + d, r.y0 + d, r.x1 - d, r.y1 - d)
        s.update(kind="rect" if t == fitz.PDF_ANNOT_SQUARE else "oval", pts=[(r.x0, r.y0), (r.x1, r.y1)])
    elif t == fitz.PDF_ANNOT_POLYGON:
        s.update(kind="poly", pts=list(v or []))
    elif t == fitz.PDF_ANNOT_POLY_LINE:
        s.update(kind="polyline", pts=list(v or []))
    else:
        return None
    return s


def transform(s, T):
    f = lambda p: tuple(fitz.Point(*p[:2]) * T)
    s = dict(s)
    if "pts" in s:
        s["pts"] = [f(p) for p in s["pts"]]
    if "strokes" in s:
        s["strokes"] = [[f(p) for p in st] for st in s["strokes"]]
    return s


def apply_T(page, annot, T):
    s = spec_of(annot)
    if s is None:
        if annot.type[0] in MARK:
            return False
        if annot.type[0] == fitz.PDF_ANNOT_STAMP:        # con dấu: chỉ đổi khung, giữ nguyên hình
            from .overlay import set_rect
            from . import oli
            if oli.doc_ts(page.parent, annot.xref) and (abs(T.a - 1) > 1e-4 or abs(T.d - 1) > 1e-4):
                oli.bien(page, annot, T)
                return True
            set_rect(page, annot.xref, fitz.Rect(annot.rect) * T)
            return True
        try:
            annot.set_rect(fitz.Rect(annot.rect) * T)
            annot.update()
            return True
        except Exception:
            return False
    page.delete_annot(annot)
    create(page, transform(s, T))
    return True


def copy_stamp(page, annot, T):
    from .overlay import set_rect
    doc = page.parent
    ap, r = doc.xref_get_key(annot.xref, "AP"), fitz.Rect(annot.rect) * T
    b = page.add_stamp_annot(fitz.Rect(r.x0, r.y0, max(r.x1, r.x0 + 5), max(r.y1, r.y0 + 5)))
    b.set_info(title="PDF-HT", content="")
    doc.xref_set_key(b.xref, "AP", ap[1])
    doc.xref_set_key(b.xref, "PDFHT", "/Stamp")
    from . import oli
    if oli.doc_ts(doc, annot.xref):
        doc.xref_set_key(b.xref, oli.KHOA, "(%s)" % doc.xref_get_key(annot.xref, oli.KHOA)[1].strip("()"))
    set_rect(page, b.xref, r)


def _segd(p, a, b):
    ax, ay, bx, by = a[0], a[1], b[0], b[1]
    dx, dy = bx - ax, by - ay
    L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0, min(1, ((p[0] - ax) * dx + (p[1] - ay) * dy) / L))
    return math.hypot(p[0] - ax - t * dx, p[1] - ay - t * dy)


def outline(a):
    """Các đường gấp khúc của chú thích, để dò trúng."""
    t, v = a.type[0], a.vertices
    r = a.rect
    if t == fitz.PDF_ANNOT_INK:
        return [list(x) for x in v or []]
    if t in (fitz.PDF_ANNOT_LINE, fitz.PDF_ANNOT_POLY_LINE) and v:
        return [list(v)]
    if t == fitz.PDF_ANNOT_POLYGON and v:
        return [list(v) + [v[0]]]
    if t == fitz.PDF_ANNOT_CIRCLE:
        cx, cy, rx, ry = (r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2, r.width / 2, r.height / 2
        return [[(cx + rx * math.cos(k * math.pi / 20), cy + ry * math.sin(k * math.pi / 20)) for k in range(41)]]
    return [[(r.x0, r.y0), (r.x1, r.y0), (r.x1, r.y1), (r.x0, r.y1), (r.x0, r.y0)]]


def hit(a, p, tol=4.0):
    r = fitz.Rect(a.rect)
    if not (r.x0 - tol <= p[0] <= r.x1 + tol and r.y0 - tol <= p[1] <= r.y1 + tol):
        return False
    t = a.type[0]
    if t in MARK or t in (fitz.PDF_ANNOT_TEXT, fitz.PDF_ANNOT_FREE_TEXT, fitz.PDF_ANNOT_STAMP):
        return True
    if t in (fitz.PDF_ANNOT_SQUARE, fitz.PDF_ANNOT_CIRCLE, fitz.PDF_ANNOT_POLYGON) and (a.colors or {}).get("fill"):
        return True
    w = (a.border or {}).get("width", 1) or 1
    for line in outline(a):
        if len(line) == 1 and math.hypot(p[0] - line[0][0], p[1] - line[0][1]) < tol + w:
            return True
        for x, y in zip(line, line[1:]):
            if _segd(p, x, y) < tol + w / 2:
                return True
    return False


# ------------------------------------------------------------- nắn hình vẽ tay
def recognize(pts):
    """Giữ bút 0.6s cuối nét: đoán đoạn thẳng / tròn / tam giác / chữ nhật / tứ giác."""
    if len(pts) < 4:
        return None
    n = len(pts)
    L = sum(math.dist(pts[i], pts[i + 1]) for i in range(n - 1))
    if L < 12:
        return None
    a, b = pts[0], pts[-1]
    chord = math.dist(a, b)
    if chord > .9 * L and max(_segd(p, a, b) for p in pts) < .06 * L:
        dx, dy = b[0] - a[0], b[1] - a[1]
        ang = math.degrees(math.atan2(dy, dx))
        for k in range(-180, 181, 45):         # gần ngang / dọc / 45° thì nắn thẳng hẳn
            if abs(ang - k) < 4:
                r = math.radians(k)
                b = (a[0] + chord * math.cos(r), a[1] + chord * math.sin(r))
        return dict(kind="line", pts=[a, b])
    if chord > .25 * L:
        return None
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    cx, cy, rx, ry = (x0 + x1) / 2, (y0 + y1) / 2, max(1, (x1 - x0) / 2), max(1, (y1 - y0) / 2)
    dev = [abs(math.hypot((p[0] - cx) / rx, (p[1] - cy) / ry) - 1) for p in pts]
    if sum(dev) / n < .085:
        if abs(rx - ry) < .18 * max(rx, ry):
            rx = ry = (rx + ry) / 2
        return dict(kind="oval", pts=[(cx - rx, cy - ry), (cx + rx, cy + ry)])
    far = max(range(n), key=lambda i: math.dist(pts[i], (cx, cy)))
    loop = pts[far:] + pts[:far + 1]
    poly = _rdp(loop, .09 * max(x1 - x0, y1 - y0))[:-1]
    if len(poly) == 3:
        return dict(kind="poly", pts=poly)
    if len(poly) == 4:
        e = 0.0
        for i in range(4):
            p, q, r = poly[i - 1], poly[i], poly[(i + 1) % 4]
            u, v = (p[0] - q[0], p[1] - q[1]), (r[0] - q[0], r[1] - q[1])
            c = (u[0] * v[0] + u[1] * v[1]) / ((math.hypot(*u) * math.hypot(*v)) or 1)
            e = max(e, abs(math.degrees(math.acos(max(-1, min(1, c)))) - 90))
        ali = min(abs(poly[0][0] - poly[1][0]), abs(poly[0][1] - poly[1][1])) < .15 * max(x1 - x0, y1 - y0)
        if e < 18 and ali:
            return dict(kind="rect", pts=[(x0, y0), (x1, y1)])
        return dict(kind="poly", pts=poly)
    return None


def _rdp(p, eps):
    if len(p) < 3:
        return p
    a, b = p[0], p[-1]
    k, dm = 0, -1
    for i in range(1, len(p) - 1):
        d = _segd(p[i], a, b) if a != b else math.dist(p[i], a)
        if d > dm:
            k, dm = i, d
    if dm > eps:
        return _rdp(p[:k + 1], eps)[:-1] + _rdp(p[k:], eps)
    return [a, b]


def smooth(pts):
    """Làm mượt nét viết tay."""
    if len(pts) < 4:
        return pts
    out = [pts[0]]
    for i in range(1, len(pts) - 1):
        a, b, c = pts[i - 1], pts[i], pts[i + 1]
        out.append(((a[0] + 2 * b[0] + c[0]) / 4, (a[1] + 2 * b[1] + c[1]) / 4))
    out.append(pts[-1])
    res = [out[0]]
    for p, q in zip(out, out[1:]):
        res += [(.75 * p[0] + .25 * q[0], .75 * p[1] + .25 * q[1]), (.25 * p[0] + .75 * q[0], .25 * p[1] + .75 * q[1])]
    res.append(out[-1])
    return res


# ------------------------------------------------------------- kho hình đặc biệt (ô đơn vị 0..1)
def _curve(f, n=48):
    return [f(i / n) for i in range(n + 1)]


def _dash(a, b, n=9):
    return [[(a[0] + (b[0] - a[0]) * (i / n), a[1] + (b[1] - a[1]) * (i / n)),
             (a[0] + (b[0] - a[0]) * ((i + .55) / n), a[1] + (b[1] - a[1]) * ((i + .55) / n))] for i in range(n)]


def _dasharc(cx, cy, rx, ry, t0, t1, n=12):
    out = []
    for i in range(n):
        u0, u1 = t0 + (t1 - t0) * i / n, t0 + (t1 - t0) * (i + .55) / n
        out.append([(cx + rx * math.cos(u0 + (u1 - u0) * k / 3), cy + ry * math.sin(u0 + (u1 - u0) * k / 3)) for k in range(4)])
    return out


def _arc(cx, cy, rx, ry, t0, t1, n=30):
    return [(cx + rx * math.cos(t0 + (t1 - t0) * i / n), cy + ry * math.sin(t0 + (t1 - t0) * i / n)) for i in range(n + 1)]


def _arrow(a, b, s=.035):
    t = math.atan2(b[1] - a[1], b[0] - a[0])
    return [[a, b], [(b[0] - s * math.cos(t - .45), b[1] - s * math.sin(t - .45)), b, (b[0] - s * math.cos(t + .45), b[1] - s * math.sin(t + .45))]]


pi = math.pi
SHAPES = {
    "Hệ trục Oxy": _arrow((0, .55), (1, .55)) + _arrow((.45, 1), (.45, 0)),
    "Parabol": [_curve(lambda t: (t, 1 - 4 * (t - .5) ** 2))[::-1]],
    "Parabol (bề lõm lên)": [_curve(lambda t: (t, 4 * (t - .5) ** 2))],
    "Đồ thị sin": [_curve(lambda t: (t, .5 - .5 * math.sin(4 * pi * t)), 80)],
    "Hypebol y = a/x": [_curve(lambda t: (.04 + .42 * t, .55 + .45 * (.12 / (1 - t + .12))), 30), _curve(lambda t: (.54 + .42 * t, .45 - .45 * (.12 / (t + .12))), 30)],
    "Hình lập phương": [[(0, .3), (.7, .3), (.7, 1), (0, 1), (0, .3), (.3, 0), (1, 0), (.7, .3)], [(1, 0), (1, .7), (.7, 1)]]
    + _dash((.3, 0), (.3, .7)) + _dash((.3, .7), (1, .7)) + _dash((.3, .7), (0, 1), 6),
    "Hình chóp tứ giác": [[(.45, 0), (0, 1), (.65, 1), (1, .72), (.45, 0), (.65, 1)]] + _dash((.45, 0), (.35, .72)) + _dash((.35, .72), (0, 1), 6)
    + _dash((.35, .72), (1, .72)),
    "Hình chóp tam giác": [[(.4, 0), (0, .75), (.55, 1), (1, .7), (.4, 0), (.55, 1)]] + _dash((0, .75), (1, .7)),
    "Hình trụ": [_arc(.5, .12, .5, .12, 0, 2 * pi), [(0, .12), (0, .88)], [(1, .12), (1, .88)], _arc(.5, .88, .5, .12, 0, pi)] + _dasharc(.5, .88, .5, .12, pi, 2 * pi),
    "Hình nón": [[(0, .88), (.5, 0), (1, .88)], _arc(.5, .88, .5, .12, 0, pi)] + _dasharc(.5, .88, .5, .12, pi, 2 * pi),
    "Hình cầu": [_arc(.5, .5, .5, .5, 0, 2 * pi, 60), _arc(.5, .5, .5, .15, 0, pi)] + _dasharc(.5, .5, .5, .15, pi, 2 * pi),
    "Tam giác vuông": [[(0, 0), (0, 1), (1, 1), (0, 0)], [(0, .88), (.12, .88), (.12, 1)]],
    "Hình thang": [[(.25, 0), (.75, 0), (1, 1), (0, 1), (.25, 0)]],
    "Hình thoi": [[(.5, 0), (1, .5), (.5, 1), (0, .5), (.5, 0)]],
    "Lục giác đều": [[(.25, .07), (.75, .07), (1, .5), (.75, .93), (.25, .93), (0, .5), (.25, .07)]],
    "Lò xo": [[(0, .5), (.1, .5)] + _curve(lambda t: (.1 + .8 * t, .5 - .5 * math.sin(16 * pi * t)), 160) + [(.9, .5), (1, .5)]],
    "Điện trở": [[(0, .5), (.25, .5)], [(.25, .25), (.75, .25), (.75, .75), (.25, .75), (.25, .25)], [(.75, .5), (1, .5)]],
    "Dấu ngoặc nhọn": [[(1, 0), (.6, .05), (.55, .4), (.1, .5), (.55, .6), (.6, .95), (1, 1)]],
    "Ngôi sao": [[(.5 + .5 * (1 if i % 2 == 0 else .4) * math.sin(i * pi / 5), .5 - .5 * (1 if i % 2 == 0 else .4) * math.cos(i * pi / 5)) for i in range(11)]],
    "Trái tim": [_curve(lambda t: (.5 + .5 * math.sin(2 * pi * t) ** 3, .45 - (13 * math.cos(2 * pi * t) - 5 * math.cos(4 * pi * t) - 2 * math.cos(6 * pi * t) - math.cos(8 * pi * t)) / 32), 60)],
    "Dấu ✓": [[(0, .55), (.35, 1), (1, 0)]],
    "Dấu ✗": [[(0, 0), (1, 1)], [(1, 0), (0, 1)]],
}


def shape_strokes(name, r):
    return [[(r.x0 + x * r.width, r.y0 + y * r.height) for x, y in st] for st in SHAPES[name]]
