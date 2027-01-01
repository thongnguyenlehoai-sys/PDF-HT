"""Kẻ ô ly, dòng chấm để viết: lưu thành một chú thích (con dấu véc-tơ) nên in, gửi đi vẫn còn; tẩy nét bút không mất ô."""
import math
import pymupdf as fitz
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPen

MM = 72 / 25.4
KIEU = {"ly4": "Ô ly, mỗi ô 4 ly", "ly5": "Ô ly, mỗi ô 5 ly", "vuong": "Ô vuông", "cham": "Dòng chấm", "ke": "Dòng kẻ ngang", "ke4": "Dòng kẻ ngang, mỗi dòng 4 ly"}
CO = (0, 5, 8, 10, 12, 15, 20, 25, 30)                       # mm; 0 = tự động theo cỡ trang
MAU = {"xanh": ("Xanh dương", (.25, .50, .80)), "tim": ("Tím", (.50, .36, .76)), "hong": ("Hồng", (.86, .36, .52)), "la": ("Xanh lá", (.16, .58, .42)), "xam": ("Xám", (.45, .45, .48))}
O_KIN = {"ly4": 4, "ly5": 5, "vuong": 1}                     # kiểu có cả vạch dọc -> số ly trong một ô
KHOA = "PDFHTKe"


def co_tu_dong(pg):
    """Cỡ ô (mm) hợp với trang: giấy A4 là 10 mm như vở, bảng trắng và trang chiếu lớn hơn để cả lớp nhìn rõ."""
    r = pg.rect
    return 10 if r.width < 1.45 * r.height else 20 if r.width >= 900 else 15


def khop(kieu, o, W, H, tron=.5):
    """Khung W×H -> (số ô ngang, số dòng, rộng, cao) vừa khít ô. tron=0: không lấn ra ngoài khung."""
    n = max(1, int(H / o + tron + 1e-6))
    if kieu in O_KIN:
        m = max(1, int(W / o + tron + 1e-6))
        return m, n, m * o, n * o
    return 0, n, max(W, 10), n * o


def net(kieu, o, W, H):
    """Các lớp nét, gốc ở góc trên trái: [(độ đậm 0..1, bề dày, bước chấm hoặc None, [(x0, y0, x1, y1)])]."""
    k = max(.7, min(2.2, o / 28.35))
    ngang = lambda ys: [(0, y, W, y) for y in ys]
    doc = lambda xs: [(x, 0, x, H) for x in xs]
    m, n = round(W / o), round(H / o)
    if kieu in O_KIN:
        c = O_KIN[kieu]
        out = []
        if c > 1:
            ly = o / c
            out.append((.36, .4 * k, None, ngang(i * ly for i in range(1, n * c) if i % c) + doc(i * ly for i in range(1, m * c) if i % c)))
        out.append((.72, .8 * k, None, ngang(i * o for i in range(n + 1)) + doc(i * o for i in range(m + 1))))
        return out
    if kieu == "cham":
        return [(1.3, 1.4 * k, 3.8 * k, ngang(i * o for i in range(1, n + 1)))]
    if kieu == "ke4":
        return [(.36, .4 * k, None, ngang(i * o / 4 for i in range(1, n * 4) if i % 4)), (.72, .8 * k, None, ngang(i * o for i in range(n + 1)))]
    return [(1, .8 * k, None, ngang(i * o for i in range(1, n + 1)))]


def _nhat(c, d):
    return tuple(max(0, 1 - d * (1 - x)) for x in c)


def ve(p, r, kieu, o, mau, z):
    """Vẽ thử lên màn hình trong khung r; o tính bằng pt, z là độ phóng."""
    for d, w, ch, ds in net(kieu, o, r.width() / z, r.height() / z):
        pen = QPen(QColor.fromRgbF(*_nhat(MAU[mau][1], d)), max(.6, w * z))
        pen.setCapStyle(Qt.PenCapStyle.RoundCap if ch else Qt.PenCapStyle.FlatCap)
        if ch:
            pen.setDashPattern([.01, ch / w])
        p.setPen(pen)
        for x0, y0, x1, y1 in ds:
            p.drawLine(QPointF(r.x() + x0 * z, r.y() + y0 * z), QPointF(r.x() + x1 * z, r.y() + y1 * z))


def _hinh(doc, rot, kieu, o, mau, W, H):
    """Hình véc-tơ của khung kẻ, luôn đứng thẳng theo mắt nhìn dù trang bị xoay."""
    b = []
    for d, w, ch, ds in net(kieu, o, W, H):
        c = _nhat(MAU[mau][1], d)
        b.append("%.3f %.3f %.3f RG %.3f w %s" % (*c, w, f"1 J [0 {ch:.3f}] 0 d" if ch else "0 J [] 0 d"))
        b += ["%.3f %.3f m %.3f %.3f l" % (x0, H - y0, x1, H - y1) for x0, y0, x1, y1 in ds]
        b.append("S")
    e = 1.5                                                   # chừa mép để nét ngoài cùng không bị cắt nửa
    m = {0: "1 0 0 1", 90: "0 1 -1 0", 180: "-1 0 0 -1", 270: "0 -1 1 0"}[rot % 360]
    x = doc.get_new_xref()
    doc.update_object(x, f"<</Type/XObject/Subtype/Form/BBox[{-e} {-e} {W + e:.3f} {H + e:.3f}]/Matrix[{m} 0 0]/Resources<<>>>>")
    doc.update_stream(x, "\n".join(b).encode())
    return x, e


def _dat(pg, xref, r, kieu, o, mau):
    """Gắn hình và thông số; r: khung theo mắt nhìn, đã khít ô."""
    from .overlay import set_rect
    doc = pg.parent
    x, e = _hinh(doc, pg.rotation, kieu, o, mau, r.width, r.height)
    doc.xref_set_key(xref, "AP", f"<</N {x} 0 R>>")
    doc.xref_set_key(xref, KHOA, f"({kieu} {o:.4f} {mau} {r.width:.2f} {r.height:.2f})")
    q = (fitz.Rect(r) + (-e, -e, e, e)) * pg.derotation_matrix
    q.normalize()
    set_rect(pg, xref, q)
    return q


def tao(pg, r, kieu, o, mau, tron=.5):
    """Kẻ vào khung r (toạ độ theo mắt nhìn). Trả về số dòng."""
    _, n, W, H = khop(kieu, o, r.width, r.height, tron)
    a = pg.add_stamp_annot(fitz.Rect(10, 10, 60, 60))
    a.set_info(title="PDF-HT", subject="Ô viết")
    d = pg.parent
    d.xref_set_key(a.xref, "Contents", "null")
    d.xref_set_key(a.xref, "Name", "/PDFHT")
    d.xref_set_key(a.xref, "PDFHT", "/Stamp")
    _dat(pg, a.xref, fitz.Rect(r.x0, r.y0, r.x0 + W, r.y0 + H), kieu, o, mau)
    return n


def doc_ts(doc, xref):
    """Thông số của khung kẻ: (kiểu, cỡ ô pt, màu, rộng, cao); None nếu là chú thích khác."""
    t, v = doc.xref_get_key(xref, KHOA)
    if t != "string":
        return None
    try:
        k, o, m, W, H = v.strip("()").split()
        return (k, float(o), m, float(W), float(H)) if k in KIEU and m in MAU else None
    except ValueError:
        return None


def _mat(pg, annot):
    """Khung theo mắt nhìn của một khung kẻ đang có."""
    r = fitz.Rect(annot.rect) * pg.rotation_matrix
    r.normalize()
    return r + (1.5, 1.5, -1.5, -1.5)


def doi(pg, annot, kieu=None, o=None, mau=None):
    """Đổi kiểu, cỡ ô, màu; giữ góc trên trái, không lấn ra ngoài khung đang có."""
    k, o0, m, _, _ = doc_ts(pg.parent, annot.xref)
    r = _mat(pg, annot)
    k, o, m = kieu or k, o or o0, mau or m
    _, _, W, H = khop(k, o, r.width, r.height, .02)
    _dat(pg, annot.xref, fitz.Rect(r.x0, r.y0, r.x0 + W, r.y0 + H), k, o, m)


def bien(pg, annot, T):
    """Kéo mép: thêm bớt ô chứ không kéo méo ô."""
    k, o, m, _, _ = doc_ts(pg.parent, annot.xref)
    a = _mat(pg, annot)
    b = (fitz.Rect(annot.rect) * T) * pg.rotation_matrix
    b.normalize()
    b = b + (1.5, 1.5, -1.5, -1.5)
    _, _, W, H = khop(k, o, b.width, b.height)
    x0 = b.x1 - W if abs(b.x1 - a.x1) < 1 and abs(b.x0 - a.x0) > 1 else b.x0        # kéo mép trái / mép trên: giữ mép đối diện
    y0 = b.y1 - H if abs(b.y1 - a.y1) < 1 and abs(b.y0 - a.y0) > 1 else b.y0
    return _dat(pg, annot.xref, fitz.Rect(x0, y0, x0 + W, y0 + H), k, o, m)


def cho_trong(pg, u):
    """Khoảng trống quanh điểm u (theo mắt nhìn), né chữ, hình, nét bút. None nếu u nằm ngay trên nội dung."""
    pm = pg.get_pixmap(matrix=fitz.Identity, colorspace=fitz.csGRAY, alpha=False)
    W, H, st = pm.width, pm.height, pm.stride
    nen = sorted(pm.samples[::max(1, len(pm.samples) // 4000)])
    ng = nen[int(len(nen) * .6)] - 60                        # tối hơn nền giấy 60 mức mới tính là nội dung
    den = pm.samples.translate(bytes(1 if v < ng else 0 for v in range(256)))
    le = 20 if W > H else 30
    x0, x1 = le, W - le
    ch = [fitz.Rect(b[:4]) * pg.rotation_matrix for b in pg.get_text("blocks") if b[6] == 0 and b[4].strip()]
    if ch:                                                   # thẳng hàng với lề chữ của trang
        a, b = min(r.x0 for r in ch), max(r.x1 for r in ch)
        if b - a > .5 * W:
            x0 = max(10, int(a))
            x1 = min(W - 10, max(int(b + .99), W - x0))      # chữ ngắn thì lề phải lấy bằng lề trái
    ux, uy = int(max(0, min(W - 1, u[0]))), int(max(0, min(H - 1, u[1])))
    dong = lambda y, a, b: sum(den[y * st + a:y * st + b])
    if any(dong(y, max(0, ux - 2), min(W, ux + 3)) for y in range(max(0, uy - 2), min(H, uy + 3))):
        return None
    x0, x1 = min(x0, ux), max(x1, ux)
    if any(dong(y, x0, x1) for y in range(max(0, uy - 3), min(H, uy + 4))):      # trong ô bảng, cạnh hình: bó hẹp theo hai bên
        cot = lambda x: any(den[y * st + x] for y in range(max(0, uy - 3), min(H, uy + 4)))
        a = ux
        while a > x0 and not cot(a - 1):
            a -= 1
        b = ux
        while b < x1 - 1 and not cot(b + 1):
            b += 1
        x0, x1 = (a + 4 if a > x0 else a), (b - 3 if b < x1 - 1 else b + 1)
    if x1 - x0 < 12:
        return None
    a = b = uy
    while a > le and not dong(a - 1, x0, x1):
        a -= 1
    while b < H - le and not dong(b, x0, x1):
        b += 1
    y0, y1 = (a + 7 if a > le else a), (b - 5 if b < H - le else b)
    return fitz.Rect(x0, y0, x1, y1) if y1 - y0 > 8 else None


def tu_ke(pg, u, kieu, o, mau):
    """Bấm một cái: kẻ đầy khoảng trống quanh u. Trả về số dòng; 0 nếu chỗ đó chật hoặc đang có nội dung."""
    r = cho_trong(pg, u)
    if r is None or r.height < o * .98 or r.width < o * (.98 if kieu in O_KIN else 2):
        return 0
    _, _, W, H = khop(kieu, o, r.width, r.height, .02)
    if not pg.get_text("words"):                             # trang trống, bảng trắng: canh giữa cho cân
        r = fitz.Rect(r.x0 + (r.width - W) / 2, r.y0 + (r.height - H) / 2, r.x1, r.y1)
    return tao(pg, fitz.Rect(r.x0, r.y0, r.x0 + W, r.y0 + H), kieu, o, mau)
