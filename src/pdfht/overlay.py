"""Lớp phủ lên trang: con dấu, chữ kí, hình mờ, nền, đầu/chân trang; đổi khổ giấy; ô biểu mẫu."""
import datetime
import math
import re
import pymupdf as fitz
from . import fonts
from .textmodel import font_obj, put_texts

BUR = (.482, .071, .188)


# ---------------------------------------------------------------- dấu dạng chú thích (kéo, co giãn, xoá được)
def form_xobject(doc, src):
    """Đưa trang 1 của src vào doc thành Form XObject, trả về xref."""
    pg = doc.new_page(-1, width=src[0].rect.width, height=src[0].rect.height)
    x = pg.show_pdf_page(pg.rect, src, 0)
    doc.delete_page(-1)
    return x


def turned(src, rot):
    """Xoay sẵn nội dung để trên trang bị xoay vẫn thấy dấu đứng thẳng."""
    if not rot % 360:
        return src
    r = src[0].rect
    w, h = (r.height, r.width) if rot % 180 else (r.width, r.height)
    out = fitz.open()
    p = out.new_page(width=w, height=h)
    p.show_pdf_page(p.rect, src, 0, rotate=rot)
    return out


def _dung_thang(pg):
    """Trang mang cờ xoay (thường gặp ở bản scan) → xoay hẳn nội dung, bỏ cờ; nhìn vẫn y như cũ."""
    pg.wrap_contents()
    pg.remove_rotation()
    fitz.TOOLS._insert_contents(pg, b"q\n", False)        # khép kín phép xoay để nội dung thêm sau không bị xoay theo
    fitz.TOOLS._insert_contents(pg, b"\nQ\n", True)


def thu_dung_thang(doc, i):
    """Thử dựng thẳng trên bản sao của trang i. Trả về bản sao nếu hình không đổi, None nếu không nên làm."""
    pg = doc[i]
    if not pg.rotation or pg.cropbox != pg.mediabox or next(pg.widgets(), None) is not None:
        return None
    try:
        one = fitz.open()
        one.insert_pdf(doc, from_page=i, to_page=i)
        k = min(1, 900 / max(pg.rect.width, pg.rect.height))
        ve = lambda: one[0].get_pixmap(matrix=fitz.Matrix(k, k), colorspace=fitz.csGRAY, alpha=False)
        a = ve()
        _dung_thang(one[0])
        b = ve()
        if one[0].rotation or (a.width, a.height) != (b.width, b.height):
            return None
        lech = sum(abs(x - y) > 60 for x, y in zip(a.samples, b.samples))
        return one if lech <= .004 * len(a.samples) else None
    except Exception:
        return None


def dung_thang(doc, i):
    """Dựng thẳng trang i (đã thử được). Trả về ma trận đổi toạ độ U cũ → U mới."""
    m = fitz.Matrix(doc[i].rotation_matrix)
    _dung_thang(doc[i])
    return m


def set_rect(pg, xref, r):
    """Đặt vị trí chú thích/ô biểu mẫu (toạ độ U) mà không vẽ lại hình của nó."""
    q = fitz.Rect(r) * ~pg.transformation_matrix
    q.normalize()
    pg.parent.xref_set_key(xref, "Rect", f"[{q.x0:.3f} {q.y0:.3f} {q.x1:.3f} {q.y1:.3f}]")


def put_stamp(doc, i, center, src, w=None, note="Con dấu"):
    """Đặt dấu (fitz 1 trang) lên trang i, tâm tại center. Trả về (xref, rect)."""
    src = turned(src, doc[i].rotation)
    x = form_xobject(doc, src)
    pg = doc[i]
    r = src[0].rect
    k = (w / max(r.width, 1)) if w else 1
    W, H = r.width * k, r.height * k
    box = fitz.Rect(center[0] - W / 2, center[1] - H / 2, center[0] + W / 2, center[1] + H / 2)
    a = pg.add_stamp_annot(fitz.Rect(box.x0, box.y0, max(box.x1, box.x0 + 5), max(box.y1, box.y0 + 5)))
    a.set_info(title="PDF-HT", subject=note)
    doc.xref_set_key(a.xref, "Contents", "null")
    doc.xref_set_key(a.xref, "Name", "/PDFHT")
    doc.xref_set_key(a.xref, "AP", f"<</N {x} 0 R>>")
    doc.xref_set_key(a.xref, "PDFHT", "/Stamp")
    set_rect(pg, a.xref, box)
    return a.xref, box


def new_src(w, h):
    d = fitz.open()
    return d, d.new_page(width=w, height=h)


def stamp_src(text, sub="", color=(.78, .05, .15), size=22):
    """Con dấu chữ: khung bo tròn hai lớp."""
    f = fonts.family_file("Arial", True)
    f2 = fonts.family_file("Arial", False)
    tw = font_obj(f).text_length(text, size)
    sw = font_obj(f2).text_length(sub, size * .48) if sub else 0
    w, h = max(tw, sw) + size * 1.5, size * (2.35 if sub else 1.75)
    d, p = new_src(w, h)
    p.draw_rect(fitz.Rect(1.6, 1.6, w - 1.6, h - 1.6), color=color, width=2.4, radius=.2)
    p.draw_rect(fitz.Rect(4.8, 4.8, w - 4.8, h - 4.8), color=color, width=.8, radius=.16)
    y = size * 1.24
    ins = [((w - tw) / 2, y, text, f, size, color)]
    if sub:
        ins.append(((w - sw) / 2, y + size * .72, sub, f2, size * .48, color))
    put_texts(p, ins)
    return d


def mark_src(kind, color=(0, 0, 0), size=14):
    """Dấu điền mẫu: ✓ ✗ ▢ — ●"""
    s = size
    d, p = new_src(s, s)
    k = dict(color=color, width=max(1.1, s * .11), lineCap=1, lineJoin=1)
    if kind == "check":
        p.draw_polyline([(s * .12, s * .55), (s * .4, s * .84), (s * .9, s * .16)], **k)
    elif kind == "cross":
        p.draw_line((s * .16, s * .16), (s * .84, s * .84), **k)
        p.draw_line((s * .84, s * .16), (s * .16, s * .84), **k)
    elif kind == "box":
        p.draw_rect(fitz.Rect(s * .1, s * .1, s * .9, s * .9), radius=.16, color=color, width=k["width"])
    elif kind == "dash":
        p.draw_line((s * .06, s * .5), (s * .94, s * .5), **k)
    else:
        p.draw_circle((s / 2, s / 2), s * .28, color=color, fill=color)
    return d


def text_src(text, size=12, color=(0, 0, 0), fam="Times New Roman"):
    f = fonts.family_file(fam)
    d, p = new_src(font_obj(f).text_length(text, size) + 2, size * 1.35)
    put_texts(p, [(1, size * 1.02, text, f, size, color)])
    return d


def ink_src(strokes, width=2.2, color=(.05, .2, .6)):
    """Chữ kí vẽ tay: strokes = [[(x, y), …]]"""
    xs, ys = [x for s in strokes for x, _ in s], [y for s in strokes for _, y in s]
    m = width + 1
    d, p = new_src(max(xs) - min(xs) + 2 * m, max(ys) - min(ys) + 2 * m)
    ox, oy = min(xs) - m, min(ys) - m
    for s in strokes:
        q = [fitz.Point(x - ox, y - oy) for x, y in s]
        if len(q) < 2:
            q = q + [q[0] + (.5, .5)]
        p.draw_polyline(q, color=color, width=width, lineCap=1, lineJoin=1, closePath=False)
    return d


def image_src(path, clear=False, maxw=220):
    """Ảnh → fitz 1 trang; clear=True: bỏ nền trắng (ảnh chụp chữ kí, dấu đỏ)."""
    pm = fitz.Pixmap(path)
    if pm.colorspace is None or pm.colorspace.n != 3:
        pm = fitz.Pixmap(fitz.csRGB, pm)
    if clear:
        import cv2
        import numpy as np
        a = np.frombuffer(pm.samples, np.uint8).reshape(pm.height, pm.stride)[:, :pm.width * pm.n].reshape(pm.height, pm.width, pm.n)[:, :, :3].astype(np.float32)
        if max(a.shape[:2]) > 1600:
            k = 1600 / max(a.shape[:2])
            a = cv2.resize(a, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
        bg = cv2.medianBlur(cv2.dilate(a.astype(np.uint8), np.ones((9, 9), np.uint8)), 31).astype(np.float32)   # nền giấy, kể cả bóng đổ
        dark = np.clip((bg - a).max(2) / np.maximum(bg.max(2), 1), 0, 1)
        al = np.clip((dark - .12) / .25, 0, 1)
        ys, xs = np.where(al > .25)
        if len(xs):
            y0, y1, x0, x1 = max(0, ys.min() - 4), ys.max() + 5, max(0, xs.min() - 4), xs.max() + 5
            a, al = a[y0:y1, x0:x1], al[y0:y1, x0:x1]
        out = np.dstack([a[:, :, ::-1], al * 255]).astype(np.uint8)       # BGRA
        data = cv2.imencode(".png", out)[1].tobytes()
    else:
        data = pm.tobytes("png")
    q = fitz.Pixmap(data)
    k = min(1, maxw / q.width)
    d, p = new_src(q.width * k, q.height * k)
    p.insert_image(p.rect, stream=data)
    return d


# ---------------------------------------------------------------- lớp phủ gỡ được (hình mờ, nền, đầu/chân trang)
def lay(doc, i, src, kind, under=False):
    """Phủ src (khổ bằng trang đang nhìn) lên trang i, đánh dấu để sau này gỡ được."""
    pg = doc[i]
    try:
        pg.wrap_contents()
    except Exception:
        pass
    x = pg.show_pdf_page(pg.rect * pg.derotation_matrix, src, 0, rotate=pg.rotation, overlay=not under)
    doc.xref_set_key(x, "PDFHT", f"/{kind}")
    for xr, name, inv, *_ in pg.get_xobjects():
        if xr == x and inv:
            doc.xref_set_key(inv, "PDFHT", f"/{kind}")


def peel(doc, i, kinds):
    """Gỡ lớp phủ loại kinds khỏi trang i. Trả về số lớp đã gỡ."""
    pg = doc[i]
    names = [name for xr, name, inv, *_ in pg.get_xobjects() if not inv and doc.xref_get_key(xr, "PDFHT")[1].lstrip("/") in kinds]
    n = 0
    for c in pg.get_contents():
        b = b0 = doc.xref_stream(c)
        for nm in names:
            b, k = re.subn(rb"/" + re.escape(nm.encode()) + rb"\s+Do\b", b"", b)
            n += k
        if b != b0:
            doc.update_stream(c, b)
    return n


def layers(doc):
    """Các loại lớp phủ đang có trong tài liệu."""
    out = set()
    for i in range(len(doc)):
        for xr, *_ in doc[i].get_xobjects():
            k = doc.xref_get_key(xr, "PDFHT")[1]
            if k != "null":
                out.add(k.lstrip("/"))
    return out


def _by_size(doc, pages, kind, under, make, msg):
    """Trang cùng khổ dùng chung một lớp → tệp nhẹ."""
    cache = {}
    for k, i in enumerate(pages):
        yield k, len(pages), f"{msg} trang {i + 1}"
        r = doc[i].rect
        key = (round(r.width), round(r.height))
        if key not in cache:
            cache[key] = make(r.width, r.height)
        lay(doc, i, cache[key], kind, under)


def watermark(doc, pages, o):
    """o: text | image, size, color, opacity, angle, tile, under, fam"""
    def make(W, H):
        d, p = new_src(W, H)
        if o.get("image"):
            pm = fitz.Pixmap(o["image"])
            w = W * o["size"] / 100
            h = w * pm.height / pm.width
            import cv2
            import numpy as np
            im = cv2.imdecode(np.frombuffer(pm.tobytes("png"), np.uint8), cv2.IMREAD_UNCHANGED)
            if im.ndim == 2:
                im = cv2.cvtColor(im, cv2.COLOR_GRAY2BGRA)
            if im.shape[2] == 3:
                im = cv2.cvtColor(im, cv2.COLOR_BGR2BGRA)
            if max(im.shape[:2]) > 1400:
                k = 1400 / max(im.shape[:2])
                im = cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
            a = math.radians(o["angle"])
            hh, ww = im.shape[:2]
            nw, nh = int(abs(ww * math.cos(a)) + abs(hh * math.sin(a))), int(abs(ww * math.sin(a)) + abs(hh * math.cos(a)))
            M = cv2.getRotationMatrix2D((ww / 2, hh / 2), o["angle"], 1)
            M[0, 2] += (nw - ww) / 2
            M[1, 2] += (nh - hh) / 2
            im = cv2.warpAffine(im, M, (nw, nh), flags=cv2.INTER_LINEAR, borderValue=(255, 255, 255, 0))
            im[:, :, 3] = (im[:, :, 3] * o["opacity"]).astype(np.uint8)
            data = cv2.imencode(".png", im)[1].tobytes()
            w, h = w * nw / ww, h * nh / hh
            xr = 0
            for cx, cy in spots(W, H, w, h):
                xr = p.insert_image(fitz.Rect(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2), **(dict(xref=xr) if xr else dict(stream=data)))
        else:
            path = fonts.family_file(o.get("fam", "Arial"), True)
            lines = o["text"].split("\n")
            sz, fo = o["size"], font_obj(path)
            tw = max(fo.text_length(t, sz) for t in lines)
            th = sz * 1.15 * len(lines)
            a = math.radians(o["angle"])
            bw, bh = abs(tw * math.cos(a)) + abs(th * math.sin(a)), abs(tw * math.sin(a)) + abs(th * math.cos(a))
            from .textmodel import subset_file
            tag, file = subset_file(path, set(o["text"].replace("\n", "")))
            for cx, cy in spots(W, H, bw, bh):
                for j, t in enumerate(lines):
                    x = cx - fo.text_length(t, sz) / 2
                    y = cy - th / 2 + sz * (.92 + 1.15 * j)
                    p.insert_text((x, y), t, fontsize=sz, fontname=tag, fontfile=file, color=o["color"], fill_opacity=o["opacity"], stroke_opacity=o["opacity"],
                                  morph=(fitz.Point(cx, cy), fitz.Matrix(math.cos(a), math.sin(a), -math.sin(a), math.cos(a), 0, 0) if o["angle"] else fitz.Matrix(1, 1)))
        return d

    def spots(W, H, w, h):
        if not o["tile"]:
            return [(W / 2, H / 2)]
        gx, gy = w + 40, h + 50
        nx, ny = int(W / gx) + 2, int(H / gy) + 2
        return [(W / 2 + (c - nx / 2 + .5 * (r % 2)) * gx, H / 2 + (r - ny / 2) * gy) for r in range(ny + 1) for c in range(nx + 1)]
    yield from _by_size(doc, pages, "Watermark", o["under"], make, "Đang đặt hình mờ")


def background(doc, pages, color=None, image=None):
    def make(W, H):
        d, p = new_src(W, H)
        if color:
            p.draw_rect(p.rect, color=None, fill=color)
        if image:
            pm = fitz.Pixmap(image)
            k = max(W / pm.width, H / pm.height)       # phủ kín, giữ tỉ lệ
            w, h = pm.width * k, pm.height * k
            p.insert_image(fitz.Rect((W - w) / 2, (H - h) / 2, (W + w) / 2, (H + h) / 2), filename=image)
        return d
    yield from _by_size(doc, pages, "Background", True, make, "Đang đặt nền")


def fill_vars(t, n, N, name=""):
    d = datetime.date.today()
    for a, b in (("{n}", str(n)), ("{N}", str(N)), ("{ngày}", f"{d:%d/%m/%Y}"), ("{năm}", str(d.year)), ("{tệp}", name)):
        t = t.replace(a, b)
    return t


def head_foot(doc, pages, o):
    """o: cells {'tl','tc','tr','bl','bc','br'}, size, color, fam, start, line, margin, name, kind"""
    path = fonts.family_file(o.get("fam", "Times New Roman"), o.get("bold", False), o.get("italic", False))
    fo, sz, m = font_obj(path), o["size"], o.get("margin", 28)
    N = o.get("start", 1) + len(pages) - 1
    for k, i in enumerate(pages):
        yield k, len(pages), f"Đang đặt đầu/chân trang cho trang {i + 1}"
        W, H = doc[i].rect.width, doc[i].rect.height
        d, p = new_src(W, H)
        ins = []
        for pos, t in o["cells"].items():
            t = fill_vars(t, o.get("start", 1) + k, N, o.get("name", "")).strip()
            if not t:
                continue
            w = fo.text_length(t, sz)
            x = {"l": m + 10, "c": (W - w) / 2, "r": W - m - 10 - w}[pos[1]]
            y = m + sz * .4 if pos[0] == "t" else H - m + sz * .2
            ins.append((x, y, t, path, sz, o["color"]))
        if ins:
            put_texts(p, ins)
        if o.get("line"):
            for on, y in ((any(o["cells"].get(c) for c in ("tl", "tc", "tr")), m + sz * .4 + 5), (any(o["cells"].get(c) for c in ("bl", "bc", "br")), H - m - sz * .95)):
                if on:
                    p.draw_line((m + 10, y), (W - m - 10, y), color=o["color"], width=.7)
        lay(doc, i, d, o.get("kind", "HeadFoot"))


# ---------------------------------------------------------------- khổ giấy
SIZES = {"A4": (595.28, 841.89), "A5": (419.53, 595.28), "A3": (841.89, 1190.55), "B5": (498.9, 708.66), "Letter": (612, 792), "Slide 16:9": (960, 540)}


def resize_pages(doc, pages, w, h, auto=True, fit=True):
    """Đổi khổ trang; fit=True: co giãn nội dung cho vừa; auto=True: tự chọn dọc/ngang theo từng trang."""
    todo = set(pages)
    for k, i in enumerate(pages):
        yield k, len(pages), f"Đang đổi khổ trang {i + 1}"
        pg = doc[i]
        V = pg.rect                                  # như đang nhìn thấy
        tw, th = (max(w, h), min(w, h)) if auto and V.width > V.height else (min(w, h), max(w, h)) if auto else (w, h)
        if pg.rotation % 180:
            tw, th = th, tw                          # hệ chưa xoay
        cb = pg.cropbox
        # khung cắt trong hệ PDF (gốc dưới trái)
        mb = pg.mediabox
        y0 = mb.y0 + (mb.y1 - cb.y1)
        s = min(tw / cb.width, th / cb.height) if fit else 1
        dx, dy = (tw - cb.width * s) / 2 - cb.x0 * s, (th - cb.height * s) / 2 - y0 * s
        try:
            pg.wrap_contents()
        except Exception:
            pass
        old = pg.get_contents()
        if old:
            a, b = doc.get_new_xref(), doc.get_new_xref()
            for x, t in ((a, f"q {s:.6f} 0 0 {s:.6f} {dx:.4f} {dy:.4f} cm\n"), (b, "\nQ\n")):
                doc.update_object(x, "<<>>")
                doc.update_stream(x, t.encode(), new=True)
            doc.xref_set_key(pg.xref, "Contents", "[" + " ".join(f"{x} 0 R" for x in [a] + old + [b]) + "]")
        M = fitz.Matrix(s, 0, 0, s, dx, dy)
        for xr in annot_xrefs(doc, pg.xref):
            _scale_annot(doc, xr, M)
        for key in ("CropBox", "TrimBox", "BleedBox", "ArtBox"):
            doc.xref_set_key(pg.xref, key, "null")
        doc.xref_set_key(pg.xref, "MediaBox", f"[0 0 {tw:.3f} {th:.3f}]")
    del todo


def annot_xrefs(doc, page_xref):
    t, v = doc.xref_get_key(page_xref, "Annots")
    if t == "xref":
        v = doc.xref_object(int(v.split()[0]), compressed=True)
    return [int(x) for x in re.findall(r"(\d+) 0 R", v)] if t in ("array", "xref") else []


_PTS = {"Rect": 1, "QuadPoints": 1, "Vertices": 1, "L": 1, "CL": 1}


def _scale_annot(doc, xr, M):
    """Biến đổi toạ độ của chú thích, liên kết, ô biểu mẫu theo ma trận (hệ PDF)."""
    def nums(v):
        out = [float(x) for x in re.findall(r"[-+]?\d*\.?\d+", v)]
        q = []
        for j in range(0, len(out) - 1, 2):
            p = fitz.Point(out[j], out[j + 1]) * M
            q += [p.x, p.y]
        return q
    f = lambda q: "[" + " ".join(f"{x:.3f}" for x in q) + "]"
    for key in _PTS:
        t, v = doc.xref_get_key(xr, key)
        if t == "array":
            doc.xref_set_key(xr, key, f(nums(v)))
    t, v = doc.xref_get_key(xr, "InkList")
    if t == "array":
        doc.xref_set_key(xr, "InkList", "[" + "".join(f(nums(g)) for g in re.findall(r"\[([^\[\]]*)\]", v)) + "]")


# ---------------------------------------------------------------- biểu mẫu
FIELD = {"text": ("Ô chữ", fitz.PDF_WIDGET_TYPE_TEXT), "check": ("Ô đánh dấu", fitz.PDF_WIDGET_TYPE_CHECKBOX), "radio": ("Nút chọn", fitz.PDF_WIDGET_TYPE_RADIOBUTTON),
         "combo": ("Danh sách thả", fitz.PDF_WIDGET_TYPE_COMBOBOX), "list": ("Danh sách", fitz.PDF_WIDGET_TYPE_LISTBOX)}


def pdfstr(s):
    """Chuỗi PDF có dấu (UTF-16)."""
    return "<FEFF" + s.encode("utf-16-be").hex().upper() + ">"


def field_names(doc):
    return {w.field_name for i in range(len(doc)) for w in doc[i].widgets()}


def add_field(doc, i, r, kind, name, choices=(), size=12, multi=False, required=False):
    pg = doc[i]
    if kind == "radio":
        return _add_radio(doc, i, r, name)
    w = fitz.Widget()
    w.field_type = FIELD[kind][1]
    w.field_name = name
    w.rect = fitz.Rect(r)
    w.border_color, w.border_width = BUR, .8
    w.fill_color = (1, .985, .965)
    flags = fitz.PDF_FIELD_IS_REQUIRED if required else 0
    if kind != "check":
        w.text_fontsize = size
    if kind == "text" and multi:
        flags |= fitz.PDF_TX_FIELD_IS_MULTILINE
    if kind in ("combo", "list"):
        w.choice_values = list(choices)
        w.field_value = choices[0]
    if flags:
        w.field_flags = flags
    pg.add_widget(w)


def _radio_ap(doc, s, on):
    d, p = new_src(s, s)
    p.draw_circle((s / 2, s / 2), s * .44, color=BUR, fill=(1, 1, 1), width=max(.8, s * .06))
    if on:
        p.draw_circle((s / 2, s / 2), s * .24, color=BUR, fill=BUR)
    return form_xobject(doc, d)


def _add_radio(doc, i, r, name):
    """Nút chọn: các nút cùng tên thuộc một nhóm, chỉ chọn được một."""
    s = max(8, min(r.width, r.height))
    on, off = _radio_ap(doc, s, True), _radio_ap(doc, s, False)
    # cần một ô thật để PyMuPDF dựng sẵn AcroForm
    pg = doc[i]
    w = fitz.Widget()
    w.field_type, w.field_name, w.rect = fitz.PDF_WIDGET_TYPE_CHECKBOX, "pdfht_tam", fitz.Rect(r.x0, r.y0, r.x0 + s, r.y0 + s)
    pg.add_widget(w)
    x = w.xref
    cat = doc.pdf_catalog()
    ft, fv = doc.xref_get_key(cat, "AcroForm/Fields")
    fields = [int(q) for q in re.findall(r"(\d+) 0 R", doc.xref_object(int(fv.split()[0]), compressed=True) if ft == "xref" else fv)]
    par = next((q for q in fields if q != x and doc.xref_get_key(q, "FT")[1] == "/Btn" and _str(doc, q, "T") == name and doc.xref_get_key(q, "Kids")[0] == "array"), None)
    kids = []
    if par:
        kids = [int(q) for q in re.findall(r"(\d+) 0 R", doc.xref_get_key(par, "Kids")[1])]
    else:
        par = doc.get_new_xref()
        doc.update_object(par, f"<</FT/Btn/Ff 49152/T{pdfstr(name)}/V/Off/Kids[]>>")
        fields.append(par)
    st = f"C{len(kids) + 1}"
    while any(st in _states(doc, q) for q in kids):
        st += "x"
    q = fitz.Rect(doc.xref_get_key(x, "Rect")[1].strip("[]").split() and [float(t) for t in doc.xref_get_key(x, "Rect")[1].strip("[]").split()])
    doc.update_object(x, f"<</Type/Annot/Subtype/Widget/F 4/P {pg.xref} 0 R/Parent {par} 0 R/Rect[{q.x0} {q.y0} {q.x1} {q.y1}]/AS/Off/MK<</CA(l)>>"
                         f"/AP<</N<</{st} {on} 0 R/Off {off} 0 R>>>>>>")
    kids.append(x)
    doc.xref_set_key(par, "Kids", "[" + " ".join(f"{k} 0 R" for k in kids) + "]")
    doc.xref_set_key(cat, "AcroForm/Fields", "[" + " ".join(f"{k} 0 R" for k in fields if k != x) + "]")


def _str(doc, x, key):
    t, v = doc.xref_get_key(x, key)
    return v if t == "string" else ""


def _states(doc, x):
    """Tên các trạng thái 'bật' của nút."""
    t, v = doc.xref_get_key(x, "AP/N")
    if t == "xref":
        v = doc.xref_object(int(v.split()[0]), compressed=True)
    return [n for n in re.findall(r"/([^\s/<>\[\]()]+)\s+\d+ 0 R", v) if n != "Off"]


def set_button(doc, x, on):
    """Bật/tắt ô đánh dấu hoặc nút chọn."""
    st = (_states(doc, x) or ["Yes"])[0]
    t, v = doc.xref_get_key(x, "Parent")
    par = int(v.split()[0]) if t == "xref" else None
    kids = [x]
    if par and doc.xref_get_key(par, "FT")[1] == "/Btn":
        kids = [int(q) for q in re.findall(r"(\d+) 0 R", doc.xref_get_key(par, "Kids")[1])] or [x]
    top = par if par and len(kids) >= 1 and kids != [x] or (par and doc.xref_get_key(x, "FT")[0] == "null") else x
    for k in kids:
        doc.xref_set_key(k, "AS", f"/{st}" if on and (k == x or st in _states(doc, k)) else "/Off")
    doc.xref_set_key(top, "V", f"/{st}" if on else "/Off")


def button_on(doc, x):
    t, v = doc.xref_get_key(x, "AS")
    return t == "name" and v not in ("/Off", "/None")


def text_ap(doc, i, x, rect, text, size, multi):
    """Vẽ lại nội dung ô chữ bằng font Việt để hiển thị đồng đều."""
    rot = doc[i].rotation
    W, H = max(4, rect.width), max(4, rect.height)
    if rot % 180:
        W, H = H, W
    f = fonts.family_file("Arial")
    fo = font_obj(f)
    lines = text.split("\n") if multi else [text.replace("\n", " ")]
    if not size:
        size = min(12, max(5, H * .62)) if not multi else 11
    out = []
    for ln in lines:
        cur = ""
        for wd in ln.split(" "):
            t = (cur + " " + wd) if cur else wd
            if multi and cur and fo.text_length(t, size) > W - 8:
                out.append(cur)
                cur = wd
            else:
                cur = t
        out.append(cur)
    d, p = new_src(W, H)
    mk, b = {}, 0
    for key in ("BG", "BC"):
        t, v = doc.xref_get_key(x, "MK/" + key)
        c = [float(q) for q in re.findall(r"[\d.]+", v)] if t == "array" else []
        mk[key] = tuple(c * 3 if len(c) == 1 else c) if len(c) in (1, 3) else None
    t, v = doc.xref_get_key(x, "BS/W")
    b = float(v) if t in ("int", "float", "real") else 1 if mk["BC"] else 0
    if mk["BG"] or (mk["BC"] and b):
        p.draw_rect(p.rect + (b / 2, b / 2, -b / 2, -b / 2), color=mk["BC"] if b else None, fill=mk["BG"], width=b or 0)
    if text:
        y = size * 1.15 + 1 if multi else H / 2 + size * .36
        put_texts(p, [(4, y + k * size * 1.25, t, f, size, (0, 0, 0)) for k, t in enumerate(out) if t.strip() and y + k * size * 1.25 < H + 1])
    src = turned(d, rot)
    ap = form_xobject(doc, src)
    doc.xref_set_key(x, "AP", f"<</N {ap} 0 R>>")


def fill_text(doc, i, xref, value):
    """Điền ô chữ / danh sách thả."""
    pg = doc[i]
    w = next((q for q in pg.widgets() if q.xref == xref), None)
    if w is None:
        return
    multi = bool(w.field_flags & fitz.PDF_TX_FIELD_IS_MULTILINE) if w.field_type == fitz.PDF_WIDGET_TYPE_TEXT else False
    size, rect = w.text_fontsize, fitz.Rect(w.rect)
    w.field_value = value
    w.update()
    if w.field_type in (fitz.PDF_WIDGET_TYPE_TEXT, fitz.PDF_WIDGET_TYPE_COMBOBOX):
        text_ap(doc, i, xref, rect, value, size, multi)


def clear_fields(doc):
    n = 0
    for i in range(len(doc)):
        for x, t in [(w.xref, w.field_type) for w in doc[i].widgets()]:
            if t in (fitz.PDF_WIDGET_TYPE_CHECKBOX, fitz.PDF_WIDGET_TYPE_RADIOBUTTON):
                set_button(doc, x, False)
            elif t in (fitz.PDF_WIDGET_TYPE_TEXT, fitz.PDF_WIDGET_TYPE_COMBOBOX):
                fill_text(doc, i, x, "")
            else:
                continue
            n += 1
    return n
