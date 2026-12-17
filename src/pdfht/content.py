"""Bộ máy sửa nội dung PDF: đọc content stream, biết từng ký tự / hình / ảnh nằm ở lệnh nào,
rồi xoá, di chuyển, co giãn đúng đối tượng đó mà không đụng tới phần còn lại.

Toạ độ dùng trong module này ("U") là toạ độ trang CHƯA xoay của PyMuPDF (gốc trên-trái).
"""
from __future__ import annotations
import re
from dataclasses import dataclass, field
import pymupdf as fitz

I = fitz.Matrix(1, 0, 0, 1, 0, 0)
WS = b" \t\r\n\x0c\x00"
DELIM = b"()<>[]{}/%"


# ------------------------------------------------------------------ bộ đọc cú pháp
class Name(str):
    pass


class Ref(int):
    pass


class Op(str):
    pass


class Lexer:
    def __init__(self, data: bytes):
        self.d, self.p, self.n = data, 0, len(data)

    def skip(self):
        d, n = self.d, self.n
        while self.p < n:
            c = d[self.p]
            if c in WS:
                self.p += 1
            elif c == 0x25:
                while self.p < n and d[self.p] not in b"\r\n":
                    self.p += 1
            else:
                return

    def token(self):
        """Trả về giá trị Python; Op cho toán tử; None khi hết."""
        self.skip()
        d, n = self.d, self.n
        if self.p >= n:
            return None
        c = d[self.p]
        if c == 0x28:
            return self._lit()
        if c == 0x2F:
            s = self.p + 1
            e = s
            while e < n and d[e] not in WS and d[e] not in DELIM:
                e += 1
            self.p = e
            return Name(d[s:e].decode("latin1"))
        if c == 0x3C:
            if d[self.p:self.p + 2] == b"<<":
                self.p += 2
                out = {}
                while True:
                    self.skip()
                    if self.p >= n:
                        return out
                    if d[self.p:self.p + 2] == b">>":
                        self.p += 2
                        return out
                    k = self.token()
                    if k is None:
                        return out
                    v = self._value()
                    out[str(k)] = v
            e = d.find(b">", self.p)
            if e < 0:
                e = n
            h = re.sub(rb"[^0-9A-Fa-f]", b"", d[self.p + 1:e])
            if len(h) % 2:
                h += b"0"
            self.p = e + 1
            return bytes.fromhex(h.decode())
        if c == 0x5B:
            self.p += 1
            out = []
            while True:
                self.skip()
                if self.p >= n:
                    return out
                if d[self.p] == 0x5D:
                    self.p += 1
                    return out
                out.append(self._value())
        if c in b")>]{}":
            self.p += 1
            return Op(chr(c))
        s = self.p
        e = s
        while e < n and d[e] not in WS and d[e] not in DELIM:
            e += 1
        self.p = e
        w = d[s:e]
        if w[:1] in b"0123456789+-.":
            try:
                return float(w) if b"." in w else int(w)
            except ValueError:
                m = re.match(rb"[+-]*\d*\.?\d*", w)
                try:
                    return float(re.sub(rb"^[+-]*-", b"-", m.group(0)))
                except ValueError:
                    return 0
        if w == b"true":
            return True
        if w == b"false":
            return False
        return Op(w.decode("latin1"))

    def _value(self):
        """Giá trị trong mảng/từ điển — nhận cả tham chiếu '12 0 R'."""
        v = self.token()
        if isinstance(v, int) and not isinstance(v, bool):
            m = re.compile(rb"\s+\d+\s+R(?![A-Za-z])").match(self.d, self.p)
            if m:
                self.p = m.end()
                return Ref(v)
        return v

    def _lit(self):
        d, n = self.d, self.n
        p = self.p + 1
        out = bytearray()
        depth = 1
        while p < n:
            c = d[p]
            if c == 0x5C:
                p += 1
                if p >= n:
                    break
                c = d[p]
                if c in b"nrtbf":
                    out.append({0x6E: 10, 0x72: 13, 0x74: 9, 0x62: 8, 0x66: 12}[c])
                elif 0x30 <= c <= 0x37:
                    v = 0
                    k = 0
                    while k < 3 and p < n and 0x30 <= d[p] <= 0x37:
                        v = v * 8 + d[p] - 0x30
                        p += 1
                        k += 1
                    out.append(v & 255)
                    continue
                elif c == 13:
                    if p + 1 < n and d[p + 1] == 10:
                        p += 1
                elif c == 10:
                    pass
                else:
                    out.append(c)
            elif c == 0x28:
                depth += 1
                out.append(c)
            elif c == 0x29:
                depth -= 1
                if depth == 0:
                    p += 1
                    break
                out.append(c)
            else:
                out.append(c)
            p += 1
        self.p = p
        return bytes(out)


@dataclass
class Ins:
    op: str
    args: list
    raw: bytes


def parse_content(data: bytes) -> list[Ins]:
    lx = Lexer(data)
    out, args = [], []
    start = None
    while True:
        lx.skip()
        if start is None:
            start = lx.p
        t = lx.token()
        if t is None:
            break
        if not isinstance(t, Op):
            args.append(t)
            continue
        if t == "BI":
            while True:
                k = lx.token()
                if k is None or (isinstance(k, Op) and k == "ID"):
                    break
                args.append(k)
            p = lx.p + 1
            m = re.compile(rb"[\s]EI(?=[\s]|$)").search(data, p)
            # bỏ qua EI giả nằm trong dữ liệu nhị phân
            while m and not _looks_like_content(data[m.end():m.end() + 24]):
                m = re.compile(rb"[\s]EI(?=[\s]|$)").search(data, m.end())
            lx.p = m.end() if m else len(data)
        out.append(Ins(str(t), args, data[start:lx.p]))
        args, start = [], None
    return out


def _looks_like_content(b: bytes) -> bool:
    return all(c in b"\t\r\n" or 32 <= c < 127 for c in b)


# ------------------------------------------------------------------ truy cập đối tượng PDF
def getv(doc, xref, path):
    try:
        t, v = doc.xref_get_key(xref, path)
    except Exception:
        return None
    if t == "null":
        return None
    if t == "xref":
        return Ref(int(v.split()[0]))
    if t == "name":
        return Name(v.lstrip("/"))
    if t == "int":
        return int(v)
    if t in ("float", "real"):
        return float(v)
    if t in ("array", "dict"):
        return Lexer(v.encode("latin1", "replace")).token()
    return v


def deref(doc, v):
    """Ref tới mảng/số -> giá trị; Ref tới dict giữ nguyên."""
    n = 0
    while isinstance(v, Ref) and n < 5:
        s = doc.xref_object(int(v)).encode("latin1", "replace")
        r = Lexer(s).token()
        if isinstance(r, dict):
            return v
        v = r
        n += 1
    return v


def dict_of(doc, v):
    if isinstance(v, Ref):
        r = Lexer(doc.xref_object(int(v)).encode("latin1", "replace")).token()
        return r if isinstance(r, dict) else {}
    return v if isinstance(v, dict) else {}


class Font:
    def __init__(self, doc, ref, name):
        self.res = name
        self.xref = int(ref) if isinstance(ref, Ref) else 0
        d = dict_of(doc, ref)
        self.base = str(d.get("BaseFont", "")).split("+")[-1]
        sub = d.get("Subtype")
        self.composite = sub == "Type0"
        self.scale = 0.001
        self.vertical = False
        self.default = 0.0
        self.w = {}
        self.seen = {}
        self.std = None
        if self.composite:
            enc = d.get("Encoding")
            self.vertical = isinstance(enc, str) and enc.endswith("V")
            df = deref(doc, d.get("DescendantFonts"))
            desc = dict_of(doc, df[0]) if df else {}
            self.default = deref(doc, desc.get("DW", 1000)) or 1000
            arr = deref(doc, desc.get("W")) or []
            i = 0
            while i < len(arr):
                a = arr[i]
                b = deref(doc, arr[i + 1]) if i + 1 < len(arr) else None
                if isinstance(b, list):
                    for k, x in enumerate(b):
                        self.w[a + k] = deref(doc, x)
                    i += 2
                elif b is not None and i + 2 < len(arr):
                    x = deref(doc, arr[i + 2])
                    for k in range(a, min(b, a + 70000) + 1):
                        self.w[k] = x
                    i += 3
                else:
                    break
        else:
            ws = deref(doc, d.get("Widths"))
            fc = deref(doc, d.get("FirstChar", 0)) or 0
            fd = dict_of(doc, d.get("FontDescriptor"))
            self.default = deref(doc, fd.get("MissingWidth", 0)) or 0
            if isinstance(ws, list):
                for k, x in enumerate(ws):
                    x = deref(doc, x)
                    if isinstance(x, (int, float)):
                        self.w[fc + k] = x
            else:
                try:
                    self.std = fitz.Font(_std14(self.base))
                except Exception:
                    self.std = fitz.Font("helv")
            if sub == "Type3":
                fm = deref(doc, d.get("FontMatrix"))
                if isinstance(fm, list) and fm:
                    self.scale = abs(fm[0])

    def codes(self, s: bytes):
        if self.composite:
            return [(int.from_bytes(s[i:i + 2], "big"), s[i:i + 2]) for i in range(0, len(s) - 1, 2)]
        return [(c, s[i:i + 1]) for i, c in enumerate(s)]

    def width(self, code):
        if code in self.w:
            return self.w[code] * self.scale
        if self.std is not None:
            try:
                return self.std.glyph_advance(ord(bytes([code]).decode("cp1252")))
            except Exception:
                return 0.5
        return self.default * self.scale


def _std14(b):
    b = b.lower()
    bold, it = "bold" in b, ("ital" in b or "obli" in b)
    if "cour" in b:
        return ["cour", "cobo", "coit", "cobi"][bold + 2 * it]
    if "time" in b:
        return ["tiro", "tibo", "tiit", "tibi"][bold + 2 * it]
    if "symb" in b:
        return "symb"
    if "zapf" in b:
        return "zadb"
    return ["helv", "hebo", "heit", "hebi"][bold + 2 * it]


# ------------------------------------------------------------------ mô hình trang
@dataclass(eq=False)
class Glyph:
    cont: "Container"
    ins: int
    code: int
    raw: bytes
    kern: list            # các số kern đứng TRƯỚC ký tự này trong TJ
    font: Font
    size: float
    tm: fitz.Matrix       # text matrix tại ký tự (chưa nhân CTM)
    ctm: fitz.Matrix
    rise: float
    origin: tuple         # U
    end: tuple            # U
    fill: bytes
    ch: str = ""


@dataclass(eq=False)
class Obj:
    kind: str             # 'path' | 'image' | 'form'
    cont: "Container"
    i0: int
    i1: int
    ctm: fitz.Matrix
    bbox: fitz.Rect       # U
    clip: fitz.Rect | None
    state: bytes
    filled: bool = False
    stroked: bool = False


@dataclass(eq=False)
class Container:
    xref: int             # 0 = trang, khác 0 = form XObject
    base: fitz.Matrix     # không gian container -> không gian PDF của trang
    parent: "Container | None" = None
    do_index: int = -1
    ins: list = field(default_factory=list)
    touched: dict = field(default_factory=dict)
    obj_ops: dict = field(default_factory=dict)
    tail: list = field(default_factory=list)
    renames: dict = field(default_factory=dict)
    depth: int = 0

    @property
    def dirty(self):
        return bool(self.touched or self.obj_ops or self.tail or self.renames)


@dataclass
class Edit:
    delete: bool = False
    T: fitz.Matrix | None = None      # biến đổi trong U
    color: tuple | None = None


STATE_OPS = {
    "g": "fill", "rg": "fill", "k": "fill", "sc": "fill2", "scn": "fill2", "cs": "fill",
    "G": "stroke", "RG": "stroke", "K": "stroke", "SC": "stroke2", "SCN": "stroke2", "CS": "stroke",
    "w": "w", "J": "J", "j": "j", "M": "M", "d": "d", "ri": "ri", "i": "i",
}
CONSTRUCT = {"m", "l", "c", "v", "y", "h", "re"}
PAINT = {"S", "s", "f", "F", "f*", "B", "B*", "b", "b*", "n"}


def mat(a):
    return fitz.Matrix(*[float(x) for x in a[:6]])


def fnum(x):
    s = f"{x:.5f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def fmat(m):
    return " ".join(fnum(v) for v in (m.a, m.b, m.c, m.d, m.e, m.f)).encode()


class PageModel:
    """Phân tích 1 trang. Gọi edit(...) rồi commit()."""

    def __init__(self, doc, page, font_cache=None):
        self.doc, self.page = doc, page
        self.tm = page.transformation_matrix
        self.itm = ~self.tm
        self.fonts = font_cache if font_cache is not None else {}
        self.glyphs: list[Glyph] = []
        self.objs: list[Obj] = []
        self.containers: list[Container] = []
        self.area = abs(page.cropbox.width * page.cropbox.height) or 1
        root = Container(0, I)
        self.root = root
        self._run(root, page.read_contents() or b"", page.xref, "Resources", 0)

    # --- tài nguyên
    def _res(self, xref, path, cat, name):
        """Tìm /cat/name; trang thì leo lên Parent nếu Resources kế thừa."""
        x = xref
        for _ in range(12):
            r = getv(self.doc, x, path)
            if r is not None:
                d = dict_of(self.doc, r)
                sub = dict_of(self.doc, d.get(cat))
                return sub.get(name)
            p = getv(self.doc, x, "Parent")
            if not isinstance(p, Ref):
                return None
            x = int(p)
        return None

    def _font(self, xref, path, name):
        key = (xref, name)
        f = self._fkey.get(key)
        if f is None:
            ref = self._res(xref, path, "Font", name)
            gk = ("f", int(ref), name) if isinstance(ref, Ref) else ("p", xref, name)
            f = self.fonts.get(gk)
            if f is None:
                f = Font(self.doc, ref, name)
                self.fonts[gk] = f
            self._fkey[key] = f
        return f

    _fkey: dict

    def _run(self, cont, data, xref, rpath, level):
        if level == 0:
            self._fkey = {}
        self.containers.append(cont)
        cont.ins = parse_content(data)
        cont_index = {}
        ctm = I
        clip = None
        st = {}
        font, fsize = None, 1.0
        Tc = Tw = TL = Ts = 0.0
        Tz = 1.0
        stack = []
        tm = tlm = I
        path_start, pbox, has_clip = None, None, False
        cur = (0, 0)

        def toU(p, c):
            q = fitz.Point(p) * c * cont.base * self.tm
            return (q.x, q.y)

        def rectU(r, c):
            return fitz.Rect(fitz.Quad(fitz.Point(r.x0, r.y0), fitz.Point(r.x1, r.y0), fitz.Point(r.x0, r.y1),
                                       fitz.Point(r.x1, r.y1)).transform(c * cont.base * self.tm).rect)

        pm = {"ctm": None, "t": None}

        def addp(x, y):
            nonlocal pbox
            if pm["ctm"] is not ctm:
                pm["ctm"] = ctm
                pm["t"] = tuple(ctm * cont.base * self.tm)
            A, B, C, D, E, F = pm["t"]
            u = (A * x + C * y + E, B * x + D * y + F)
            pbox = [u[0], u[1], u[0], u[1]] if pbox is None else [min(pbox[0], u[0]), min(pbox[1], u[1]),
                                                                max(pbox[2], u[0]), max(pbox[3], u[1])]

        def state_bytes():
            order = ["gs", "fill", "fill2", "stroke", "stroke2", "w", "J", "j", "M", "d", "ri", "i"]
            return b" ".join(st[k] for k in order if k in st)

        for idx, ins in enumerate(cont.ins):
            op, a = ins.op, ins.args
            try:
                if op == "q":
                    stack.append((ctm, clip, dict(st), font, fsize, Tc, Tw, TL, Ts, Tz))
                elif op == "Q":
                    if stack:
                        ctm, clip, st, font, fsize, Tc, Tw, TL, Ts, Tz = stack.pop()
                elif op == "cm":
                    ctm = mat(a) * ctm
                elif op in STATE_OPS:
                    k = STATE_OPS[op]
                    st[k] = ins.raw
                    if k in ("fill", "stroke"):
                        st.pop(k + "2", None)
                elif op == "gs":
                    st["gs"] = (st.get("gs", b"") + b" " + ins.raw)[-400:]
                elif op == "BT":
                    tm = tlm = I
                elif op == "Tf":
                    font, fsize = self._font(xref, rpath, str(a[0])), float(a[1])
                elif op == "Tc":
                    Tc = float(a[0])
                elif op == "Tw":
                    Tw = float(a[0])
                elif op == "Tz":
                    Tz = float(a[0]) / 100
                elif op == "TL":
                    TL = float(a[0])
                elif op == "Ts":
                    Ts = float(a[0])
                elif op in ("Td", "TD"):
                    if op == "TD":
                        TL = -float(a[1])
                    tlm = fitz.Matrix(1, 0, 0, 1, float(a[0]), float(a[1])) * tlm
                    tm = tlm
                elif op == "Tm":
                    tm = tlm = mat(a)
                elif op == "T*":
                    tlm = fitz.Matrix(1, 0, 0, 1, 0, -TL) * tlm
                    tm = tlm
                elif op in ("Tj", "TJ", "'", '"'):
                    if op in ("'", '"'):
                        if op == '"':
                            Tw, Tc = float(a[0]), float(a[1])
                        tlm = fitz.Matrix(1, 0, 0, 1, 0, -TL) * tlm
                        tm = tlm
                    if font is None:
                        continue
                    arr = a[-1] if op == "TJ" else [a[-1]]
                    kerns = []
                    fillb = st.get("fill", b"0 g") + (b" " + st["fill2"] if "fill2" in st else b"")
                    for e in arr:
                        if isinstance(e, (int, float)):
                            kerns.append(e)
                            tm = fitz.Matrix(1, 0, 0, 1, -e / 1000 * fsize * Tz, 0) * tm
                            continue
                        if not isinstance(e, bytes):
                            continue
                        for code, raw in font.codes(e):
                            w = font.width(code) * fsize + Tc
                            if code == 32 and len(raw) == 1:
                                w += Tw
                            w *= Tz
                            g = Glyph(cont, idx, code, raw, kerns, font, fsize, tm, ctm, Ts,
                                      toU((0, Ts), tm * ctm), toU((w, Ts), tm * ctm), fillb)
                            self.glyphs.append(g)
                            cont_index.setdefault(idx, []).append(g)
                            kerns = []
                            tm = fitz.Matrix(1, 0, 0, 1, w, 0) * tm
                elif op in CONSTRUCT:
                    if path_start is None:
                        path_start, pbox, has_clip = idx, None, False
                    if op in ("m", "l"):
                        addp(a[0], a[1])
                    elif op == "re":
                        addp(a[0], a[1])
                        addp(a[0] + a[2], a[1] + a[3])
                        addp(a[0] + a[2], a[1])
                        addp(a[0], a[1] + a[3])
                    else:
                        for k in range(0, len(a) - 1, 2):
                            addp(a[k], a[k + 1])
                elif op in ("W", "W*"):
                    has_clip = True
                elif op in PAINT:
                    if path_start is not None and pbox is not None:
                        r = fitz.Rect(*pbox)
                        if op != "n" and not has_clip:
                            o = Obj("path", cont, path_start, idx, ctm, r, clip, state_bytes())
                            o.filled = op not in ("S", "s", "n")
                            o.stroked = op in ("S", "s", "B", "B*", "b", "b*")
                            self.objs.append(o)
                        if has_clip:
                            clip = fitz.Rect(r) if clip is None else fitz.Rect(max(clip.x0, r.x0), max(clip.y0, r.y0),
                                                                              min(clip.x1, r.x1), min(clip.y1, r.y1))
                    path_start, pbox, has_clip = None, None, False
                elif op == "BI":
                    self.objs.append(Obj("image", cont, idx, idx, ctm, rectU(fitz.Rect(0, 0, 1, 1), ctm), clip, state_bytes()))
                elif op == "Do":
                    ref = self._res(xref, rpath, "XObject", str(a[0]))
                    if not isinstance(ref, Ref):
                        continue
                    sub = getv(self.doc, int(ref), "Subtype")
                    if sub == "Image":
                        self.objs.append(Obj("image", cont, idx, idx, ctm, rectU(fitz.Rect(0, 0, 1, 1), ctm), clip, state_bytes()))
                    elif sub == "Form":
                        bb = deref(self.doc, getv(self.doc, int(ref), "BBox")) or [0, 0, 1, 1]
                        fm = deref(self.doc, getv(self.doc, int(ref), "Matrix"))
                        m = (mat(fm) if isinstance(fm, list) else I) * ctm
                        r = fitz.Rect(min(bb[0], bb[2]), min(bb[1], bb[3]), max(bb[0], bb[2]), max(bb[1], bb[3]))
                        box = rectU(r, m)
                        if abs(box.width * box.height) > 0.55 * self.area and level < 4:
                            c2 = Container(int(ref), m * cont.base, cont, idx)
                            own = getv(self.doc, int(ref), "Resources") is not None
                            saved = self._fkey
                            self._run(c2, self.doc.xref_stream(int(ref)) or b"", int(ref) if own else xref,
                                      "Resources" if own else rpath, level + 1)
                            self._fkey = saved
                        else:
                            vis = fitz.Rect(box)
                            if clip is not None:
                                vis.intersect(clip)
                                if vis.is_empty:
                                    vis = box
                            self.objs.append(Obj("form", cont, idx, idx, ctm, vis, clip, state_bytes()))
            except (IndexError, TypeError, ValueError):
                continue
        cont.depth = len(stack)
        cont.res = (xref, rpath)
        cont.by_ins = cont_index

    # --- liên kết ký tự với unicode
    def link(self, chars):
        """chars: list dict có 'origin','c'. Gắn ch['g'] = Glyph."""
        grid = {}
        for g in self.glyphs:
            grid.setdefault((int(g.origin[0] // 2), int(g.origin[1] // 2)), []).append(g)
        used = set()
        n = 0
        for ch in chars:
            x, y = ch["origin"]
            gx, gy = int(x // 2), int(y // 2)
            best, bd = None, 0.9
            for ix in (gx - 1, gx, gx + 1):
                for iy in (gy - 1, gy, gy + 1):
                    for g in grid.get((ix, iy), ()):
                        if id(g) in used:
                            continue
                        dd = abs(g.origin[0] - x) + abs(g.origin[1] - y)
                        if dd < bd:
                            best, bd = g, dd
            ch["g"] = best
            if best is not None:
                used.add(id(best))
                best.ch = ch["c"]
                if not best.font.vertical:
                    best.font.seen.setdefault(ch["c"], best.code)
                n += 1
        return n

    # --- đăng ký sửa
    def edit_glyph(self, g: Glyph, e: Edit):
        old = g.cont.touched.get(id(g))
        if old:
            e = Edit(old.delete or e.delete, (old.T * e.T) if old.T and e.T else (old.T or e.T), e.color or old.color)
        g.cont.touched[id(g)] = e

    def edit_obj(self, o: Obj, e: Edit):
        o.cont.obj_ops[o.i0] = (o, e)

    def append(self, cont: Container, data: bytes):
        cont.tail.append(data)

    def text_bytes(self, cont, font: Font, size, codes, origin_U, fill=b"0 g", extra=b"", hscale=None, dirm=None):
        """Lệnh in chữ bằng font gốc, gốc chữ tại origin_U."""
        m = fitz.Matrix(size, 0, 0, -size, origin_U[0], origin_U[1])
        if dirm is not None:
            m = fitz.Matrix(size, 0, 0, -size, 0, 0) * dirm * fitz.Matrix(1, 0, 0, 1, origin_U[0], origin_U[1])
        m = m * self.itm * ~cont.base
        hx = "".join((c.to_bytes(2, "big") if font.composite else bytes([c])).hex() for c in codes)
        return b"q " + fill + b" BT 0 Tc 0 Tw 100 Tz 0 Ts 0 Tr /" + font.res.encode("latin1") + b" 1 Tf " + fmat(m) + \
            b" Tm <" + hx.encode() + b"> Tj ET" + extra + b" Q"

    # --- ghi lại
    def _Tp(self, cont, T):
        s = cont.base * self.tm
        return s * T * ~s

    def _emit(self, cont: Container) -> bytes:
        out = []
        n = len(cont.ins)
        lifted = []
        i = 0
        TLcur = 0.0
        while i < n:
            ins = cont.ins[i]
            if i in cont.obj_ops:
                o, e = cont.obj_ops[i]
                if not e.delete:
                    body = b"\n".join(cont.ins[k].raw for k in range(o.i0, o.i1 + 1))
                    if e.color and o.kind == "path":
                        c = b" ".join(fnum(x).encode() for x in e.color)
                        body = c + b" RG " + c + b" rg\n" + body
                    Tp = self._Tp(cont, e.T or I)
                    nb = fitz.Rect(o.bbox) * (e.T or I)
                    ob = o.bbox
                    inside = o.clip is None or not (ob.x0 >= o.clip.x0 - .5 and ob.y0 >= o.clip.y0 - .5 and
                                                    ob.x1 <= o.clip.x1 + .5 and ob.y1 <= o.clip.y1 + .5) or (nb.x0 >= o.clip.x0 - .5 and nb.y0 >= o.clip.y0 - .5 and
                                                nb.x1 <= o.clip.x1 + .5 and nb.y1 <= o.clip.y1 + .5)
                    if inside:
                        out.append(b"q " + fmat(o.ctm * Tp * ~o.ctm) + b" cm\n" + body + b"\nQ")
                    else:
                        # ra ngoài vùng cắt: vẽ lại ở cuối trang với đủ trạng thái
                        lifted.append(b"q " + o.state + b"\n" + fmat(o.ctm * Tp) + b" cm\n" + body + b"\nQ")
                i = o.i1 + 1
                continue
            if ins.op == "BT":
                j = i
                while j < n and cont.ins[j].op != "ET":
                    j += 1
                touched = any(id(g) in cont.touched for k in range(i, min(j + 1, n)) for g in cont.by_ins.get(k, ()))
                if touched:
                    out.extend(self._emit_text(cont, i, min(j, n - 1)))
                    i = j + 1
                    continue
                out.extend(cont.ins[k].raw for k in range(i, min(j + 1, n)))
                i = j + 1
                continue
            if i in cont.renames:
                out.append(b"/" + cont.renames[i].encode() + b" Do")
            else:
                out.append(ins.raw)
            i += 1
        data = b"\n".join(out)
        if lifted or cont.tail:
            data = b"q\n" + data + b"\nQ" * (cont.depth + 1)
            data += b"\n" + b"\n".join(lifted + cont.tail)
        return data + b"\n"

    def _emit_text(self, cont, i, j):
        out = []
        for k in range(i, j + 1):
            ins = cont.ins[k]
            op = ins.op
            if op in ("Td", "Tm", "T*"):
                continue
            if op == "TD":
                out.append(fnum(-float(ins.args[1])).encode() + b" TL")
                continue
            if op == '"':
                out.append(fnum(float(ins.args[0])).encode() + b" Tw " + fnum(float(ins.args[1])).encode() + b" Tc")
            if op not in ("Tj", "TJ", "'", '"'):
                out.append(ins.raw)
                continue
            gs = cont.by_ins.get(k, [])
            seg = []
            last = "none"

            def flush():
                if not seg:
                    return
                g0, e0 = seg[0]
                m = g0.tm
                if e0 is not None and e0.T is not None:
                    m = g0.tm * g0.ctm * self._Tp(cont, e0.T) * ~g0.ctm
                parts = []
                for t, (g, _) in enumerate(seg):
                    if t and g.kern:
                        parts.append(b" ".join(fnum(x).encode() for x in g.kern))
                    parts.append(b"<" + g.raw.hex().encode() + b">")
                s = fmat(m) + b" Tm "
                if e0 is not None and e0.color:
                    s += b" ".join(fnum(x).encode() for x in e0.color) + b" rg "
                s += b"[" + b"".join(parts) + b"] TJ"
                if e0 is not None and e0.color:
                    s += b" " + g0.fill
                out.append(s)
                seg.clear()

            for g in gs:
                e = cont.touched.get(id(g))
                if e is not None and e.delete:
                    flush()
                    last = "none"
                    continue
                key = None if e is None else (tuple(round(v, 5) for v in (e.T or I)), e.color)
                if key != last:
                    flush()
                    last = key
                seg.append((g, e))
            flush()
        return out

    def _set_resource(self, cont, cat, name, value):
        x, path = cont.res
        doc = self.doc
        while True:
            r = getv(doc, x, path)
            if r is None:
                p = getv(doc, x, "Parent")
                if cont.xref == 0 and isinstance(p, Ref):
                    y = int(p)
                    for _ in range(10):
                        rr = doc.xref_get_key(y, "Resources")
                        if rr[0] != "null":
                            doc.xref_set_key(x, path, rr[1])
                            break
                        pp = getv(doc, y, "Parent")
                        if not isinstance(pp, Ref):
                            doc.xref_set_key(x, path, "<<>>")
                            break
                        y = int(pp)
                    continue
                doc.xref_set_key(x, path, "<<>>")
                continue
            break
        if isinstance(r, Ref):
            x, path = int(r), ""
        p2 = (path + "/" if path else "") + cat
        r = getv(doc, x, p2)
        if isinstance(r, Ref):
            doc.xref_set_key(int(r), name, value)
        else:
            if r is None:
                doc.xref_set_key(x, p2, "<<>>")
            doc.xref_set_key(x, p2 + "/" + name, value)

    def commit(self):
        """Ghi mọi sửa đổi vào tài liệu. Sau đó model này hết hiệu lực."""
        doc = self.doc
        done = False
        for c in reversed(self.containers):        # con trước, cha sau
            if not c.dirty:
                continue
            done = True
            data = self._emit(c)
            if c.xref == 0:
                x = doc.get_new_xref()
                doc.update_object(x, "<<>>")
                doc.update_stream(x, data, new=True)
                self.page.set_contents(x)
            else:
                x = doc.get_new_xref()
                doc.update_object(x, doc.xref_object(c.xref))
                doc.update_stream(x, data, new=True)
                nm = f"HTX{x}"
                self._set_resource(c.parent, "XObject", nm, f"{x} 0 R")
                c.parent.renames[c.do_index] = nm
        return done
