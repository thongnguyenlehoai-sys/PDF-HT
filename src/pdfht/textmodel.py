"""Hiểu chữ trên trang theo dòng / đoạn, và sửa chữ mà giữ nguyên công thức."""
from __future__ import annotations
import re
import unicodedata
from dataclasses import dataclass, field, replace
from statistics import median
import pymupdf as fitz
from .content import PageModel, Edit, fnum, fmat
from . import fonts

FLAGS = fitz.TEXT_PRESERVE_WHITESPACE | fitz.TEXT_PRESERVE_LIGATURES | fitz.TEXT_MEDIABOX_CLIP
MATHFONT = re.compile(r"math|cmmi|cmsy|cmex|msam|msbm|lmsy|lmex|symbol|stix|mtmi|mtsy|euclid|rsfs|eufm|wasy|stmary|esint|txsy|pxsy|mt extra", re.I)
GLUE = set("+-=<>≤≥()[]{}/·×±|√∈⇒→∞−∗*′'0123456789,.:")


BULLET = re.compile(r"\s*(Câu|Bài|Ví dụ|Định|[A-Da-h][.)]|[IVX]+\.|•|[-–+*▪◦●○■□✓➢]\s|\d{1,2}[.)])")
HANG = re.compile(r"cmex|lmex|mathextension|txex|pxex", re.I)


def vext(c):
    """(trên, dưới) của 1 ký tự; dấu căn / ngoặc lớn của TeX treo dưới gốc chữ."""
    y, s = c["origin"][1], c["size"]
    if HANG.search(c["font"]) or (c["c"] == "√" and re.search(r"cmsy|mathsymbols|lmsy", c["font"], re.I)):
        return y - .05 * s, y + (1.1 if c["c"] != "√" or not HANG.search(c["font"]) else 1.2) * s
    return y - .75 * s, y + .22 * s


def is_sp(c):
    return c in " \t\n\r\xa0\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u202f\u3000"


@dataclass
class Style:
    family: str | None = None     # None = font gốc
    size: float = 12.0
    bold: bool = False
    italic: bool = False
    underline: bool = False
    color: tuple | None = None    # None = màu gốc


@dataclass(eq=False)
class Tok:
    ch: str
    x0: float
    x1: float
    y: float
    size: float
    font: str
    flags: int
    color: int
    glyphs: list
    rect: fitz.Rect
    space: bool = False
    math: bool = False
    subs: list = field(default_factory=list)   # ký tự con (khi là cụm công thức)
    objs: list = field(default_factory=list)
    unlinked: int = 0

    @property
    def bold(self):
        return bool(self.flags & 16) or bool(re.search(r"bold|bx\d|black", self.font, re.I))

    @property
    def italic(self):
        return bool(self.flags & 2)

    @property
    def rgb(self):
        return ((self.color >> 16 & 255) / 255, (self.color >> 8 & 255) / 255, (self.color & 255) / 255)

    def style(self):
        return Style(None, self.size, self.bold, self.italic)


@dataclass(eq=False)
class Row:
    toks: list
    y: float
    size: float
    rect: fitz.Rect

    @property
    def x0(self):
        return self.toks[0].x0

    @property
    def x1(self):
        return self.toks[-1].x1

    @property
    def text(self):
        return "".join(t.ch for t in self.toks)


@dataclass(eq=False)
class Para:
    rows: list
    rect: fitz.Rect
    editable: bool = True

    @property
    def text(self):
        return "\n".join(r.text for r in self.rows)

    @property
    def toks(self):
        return [t for r in self.rows for t in r.toks]


@dataclass
class Item:
    """Một phần tử của dòng mới sau khi sửa: tok cũ (giữ nguyên) hoặc ký tự mới."""
    tok: Tok | None
    ch: str = ""
    style: Style | None = None
    src: Tok | None = None       # token gốc lân cận để lấy font/màu


class TextPage:
    def __init__(self, doc, page, cache=None, light=False):
        """light=True: chỉ đọc chữ (tìm kiếm, bôi đen) — nhanh, không sửa được."""
        self.doc, self.page = doc, page
        self.model = None if light else PageModel(doc, page, cache)
        self.paras: list[Para] = []
        self._build()

    # ----------------------------------------------------------- dựng dòng/đoạn
    def _build(self):
        raw = self.page.get_text("rawdict", flags=FLAGS)
        all_ch, lines = [], []
        for bi, b in enumerate(raw["blocks"]):
            for ln in b.get("lines", ()):
                cs = []
                for s in ln["spans"]:
                    if self.model and s.get("alpha", 255) == 0:
                        continue                      # chữ ẩn (lớp OCR): tìm được nhưng không sửa
                    for c in s["chars"]:
                        c["c"] = unicodedata.normalize("NFC", c["c"])
                        c.update(size=s["size"], font=s["font"], flags=s["flags"], color=s.get("color", 0) & 0xFFFFFF)
                        cs.append(c)
                        all_ch.append(c)
                hang = [c for c in cs if not is_sp(c["c"]) and vext(c)[1] > c["origin"][1] + .5 * c["size"]]
                if hang and len(hang) < len(cs):
                    cs = [c for c in cs if not any(c is h for h in hang)]
                    for h in hang:
                        lines.append([bi, ln["dir"], [h]])
                if any(not is_sp(c["c"]) for c in cs):
                    lines.append([bi, ln["dir"], cs])
        self.total = sum(1 for c in all_ch if not is_sp(c["c"]))
        if self.model:
            self.model.link(all_ch)
        else:
            for c in all_ch:
                c["g"] = None
        self.linked = sum(1 for c in all_ch if not is_sp(c["c"]) and c["g"])
        rows = []
        for bi, d, cs in lines:
            vis = [c for c in cs if not is_sp(c["c"])]
            x0, x1 = min(c["bbox"][0] for c in vis), max(c["bbox"][2] for c in vis)
            ys = [c["origin"][1] for c in vis]
            mx = max(c["size"] for c in vis)
            top = min(vext(c)[0] for c in vis)
            bot = max(vext(c)[1] for c in vis)
            horiz = abs(d[0] - 1) < .01
            rows.append(dict(bi=bi, h=horiz, cs=list(cs), x0=x0, x1=x1, mx=mx, top=top, bot=bot))
        again = True
        while again:
            again = False
            k = 0
            while k < len(rows):
                r = rows[k]
                j = k + 1
                while j < len(rows):
                    q = rows[j]
                    if r["h"] and q["h"]:
                        ov = min(q["bot"], r["bot"]) - max(q["top"], r["top"])
                        gap = max(q["x0"], r["x0"]) - min(q["x1"], r["x1"])
                        if ov >= .5 * min(q["bot"] - q["top"], r["bot"] - r["top"]) and gap < 1.0 * max(q["mx"], r["mx"]):
                            r["cs"] += q["cs"]
                            r.update(x0=min(q["x0"], r["x0"]), x1=max(q["x1"], r["x1"]), mx=max(q["mx"], r["mx"]))
                            if q["mx"] > .8 * r["mx"] or len(q["cs"]) > len(r["cs"]):
                                r.update(top=min(q["top"], r["top"]), bot=max(q["bot"], r["bot"]))
                            r["bi"] = max(r["bi"], q["bi"]) if len(q["cs"]) > len(r["cs"]) else r["bi"]
                            rows.pop(j)
                            again = True
                            continue
                    j += 1
                k += 1
        blocks = {}
        for r in rows:
            if r["h"]:
                row = self._row(r["cs"])
                if row:
                    blocks.setdefault(r["bi"], []).append(row)
            else:
                toks = [self._tok(c) for c in r["cs"] if not is_sp(c["c"])]
                rc = fitz.Rect(toks[0].rect)
                for t in toks:
                    rc |= t.rect
                self.paras.append(Para([Row(toks, toks[0].y, toks[0].size, rc)], rc, False))
        allr = [(bi, r) for bi, rs in blocks.items() for r in rs]
        allr.sort(key=lambda t: (round(t[1].y), t[1].x0))
        cr = max((r.x1 for _, r in allr), default=0)
        pw = self.page.cropbox.width
        ps = []
        for bi, r in allr:
            same = [q for _, q in allr if q is not r and abs(q.y - r.y) < .5 * r.size]
            hit = None
            if not same and not BULLET.match(r.text):
                for p in reversed(ps):
                    q = p.rows[-1]
                    dy = r.y - q.y
                    ox = min(r.x1, q.x1) - max(r.x0, q.x0)
                    if not (.6 * r.size < dy < 2.0 * max(r.size, q.size) and ox > .3 * min(r.x1 - r.x0, q.x1 - q.x0)
                            and abs(r.size - q.size) < .2 * q.size) or p.solo:
                        continue
                    if len(p.rows) > 1 and dy > 1.35 * (p.rows[-1].y - p.rows[-2].y):
                        continue
                    cont = dy < 1.7 * r.size and q.x1 > cr - .03 * pw and r.x0 <= (q.x0 if len(p.rows) > 1 else p.rows[0].x0 + 4 * r.size) + 2
                    if p.bi == bi or cont:
                        hit = p
                        break
            if hit:
                hit.rows.append(r)
                hit.rect |= r.rect
                hit.bi = bi
            else:
                p = Para([r], fitz.Rect(r.rect))
                p.solo, p.bi = bool(same), bi
                ps.append(p)
        self.paras += ps
        self._group_math()
        self.attached = set()
        if self.model:
            self._attach_lines()

    def _group_math(self):
        """Công thức đứng riêng (display) gom thành một khối để di chuyển nguyên vẹn."""
        ms = [p for p in self.paras if p.editable and all(t.math or t.space or not t.ch.isalpha() for t in p.toks)
              and any(t.math for t in p.toks)]
        rest = [p for p in self.paras if p not in ms]
        out = []
        for p in ms:
            p.editable = False
            p.math = True
            while True:
                z = p.rect + (-9, -5, 9, 5)
                hit = next((q for q in out if q.rect.intersects(z)), None)
                if not hit:
                    break
                out.remove(hit)
                p.rows = hit.rows + p.rows
                p.rect |= hit.rect
            out.append(p)
        self.paras = rest + out

    def _tok(self, c):
        x0, y = c["origin"]
        g = c["g"]
        x1 = g.end[0] if g is not None else c["bbox"][2]
        r = fitz.Rect(c["bbox"])
        top, bot = vext(c)
        r = fitz.Rect(r.x0, top, max(r.x1, r.x0 + .5), bot)
        return Tok(c["c"], x0, x1, y, c["size"], c["font"], c["flags"], c["color"], [g] if g else [], r,
                   unlinked=0 if g else 1)

    def _row(self, cs):
        toks = []
        for c in cs:
            if is_sp(c["c"]):
                if c["g"] is not None:
                    t = self._tok(c)
                    t.ch, t.space, t.unlinked = " ", True, 0
                    toks.append(t)
                continue
            if len(c["c"]) == 1 and unicodedata.combining(c["c"]) and toks:
                p = toks[-1]
                p.ch = unicodedata.normalize("NFC", p.ch + c["c"])
                if c["g"]:
                    p.glyphs.append(c["g"])
                continue
            toks.append(self._tok(c))
        vis = [t for t in toks if not t.space]
        if not vis:
            return None
        w = {}
        for t in vis:
            if MATHFONT.search(t.font):
                continue
            k = (round(t.y, 1), round(t.size, 1))
            w[k] = w.get(k, 0) + t.size
        if not w:
            for t in vis:
                k = (round(t.y, 1), round(t.size, 1))
                w[k] = w.get(k, 0) + t.size ** 2
        (y, size), _ = max(w.items(), key=lambda kv: kv[1])
        toks.sort(key=lambda t: t.x0)
        # cụm công thức
        m = [False if t.space else bool(MATHFONT.search(t.font)) or abs(t.y - y) > .1 * size or t.size < .82 * size for t in toks]
        for rng in (range(len(toks)), range(len(toks) - 1, -1, -1)):
            prev, px = False, None
            for k in rng:
                t = toks[k]
                if t.space:
                    continue
                if not m[k] and prev and t.ch in GLUE and px is not None:
                    gap = t.x0 - px if rng.step > 0 else px - t.x1
                    if t.ch in ",.:":
                        pass
                    elif gap < .42 * size:
                        m[k] = True
                prev = m[k]
                px = t.x1 if rng.step > 0 else t.x0
        out = []
        for t, im in zip(toks, m):
            if t.space:
                if out and not out[-1].space:
                    out.append(t)
                continue
            last = out[-1] if out else None
            lastv = next((q for q in reversed(out) if not q.space), None)
            if im and lastv is not None and lastv.math and t.x0 - lastv.x1 < .45 * size:
                if last.space:              # khoảng trắng nằm trong công thức
                    sp = out.pop()
                    lastv.glyphs += sp.glyphs
                lastv.subs.append(t)
                lastv.ch += t.ch
                lastv.x1 = max(lastv.x1, t.x1)
                lastv.glyphs += t.glyphs
                lastv.unlinked += t.unlinked
                lastv.rect |= t.rect
                continue
            if last is not None and not last.space and t.x0 - last.x1 > .16 * size:
                out.append(Tok(" ", last.x1, t.x0, y, size, last.font, last.flags, last.color, [],
                               fitz.Rect(last.x1, t.rect.y0, t.x0, t.rect.y1), space=True))
            if im:
                q = replace(t, math=True, subs=[t], glyphs=list(t.glyphs), rect=fitz.Rect(t.rect), objs=[])
                q.y = y
                out.append(q)
            else:
                out.append(t)
        while out and out[-1].space:
            out.pop()
        for a, b in zip(out, out[1:]):
            if a.space:
                a.x1 = max(a.x0, b.x0)
        rc = fitz.Rect(out[0].rect)
        for t in out:
            if not t.space:
                rc |= t.rect
        return Row(out, y, size, rc)

    def _attach_lines(self):
        """Gạch phân số, gạch căn… đi theo công thức."""
        self.attached = set()
        paths = [o for o in self.model.objs if o.kind == "path" and (o.bbox.height < 3 or o.bbox.width < 60)]
        for p in self.paras:
            for r in p.rows:
                for t in r.toks:
                    if not t.math:
                        continue
                    z = fitz.Rect(t.rect.x0 - 1.5, t.rect.y0 - .5 * r.size, t.rect.x1 + 1.5, t.rect.y1 + .4 * r.size)
                    for o in paths:
                        b = o.bbox
                        if getattr(p, "math", False):
                            z = p.rect + (-3, -8, 3, 8)
                        if b.x0 >= z.x0 and b.x1 <= z.x1 and b.y0 >= z.y0 and b.y1 <= z.y1 and id(o) not in self.attached:
                            t.objs.append(o)
                            self.attached.add(id(o))
                            t.rect |= fitz.Rect(b.x0, b.y0 - .3, b.x1, b.y1 + .3)
                for t in r.toks:
                    r.rect |= t.rect
                p.rect |= r.rect

    # ----------------------------------------------------------- tìm kiếm
    def rows(self):
        for p in self.paras:
            for r in p.rows:
                yield p, r

    @staticmethod
    def flat(row):
        s, idx = [], []
        for k, t in enumerate(row.toks):
            x = unicodedata.normalize("NFKC", t.ch)
            s.append(x)
            idx += [k] * len(x)
        return "".join(s), idx

    def find(self, q, case=False, word=False):
        q = unicodedata.normalize("NFC", q)
        if not q:
            return []
        pat = r"\s+".join(re.escape(w) for w in q.split(" ")) if q.strip() else re.escape(q)
        if word:
            pat = r"(?<!\w)" + pat + r"(?!\w)"
        rx = re.compile(pat, 0 if case else re.I)
        res = []
        for p, r in self.rows():
            s, idx = self.flat(r)
            for m in rx.finditer(s):
                if m.end() == m.start():
                    continue
                a, b = idx[m.start()], idx[m.end() - 1]
                rc = None
                for t in r.toks[a:b + 1]:
                    if t.math and len(t.subs) > 1:
                        k0 = idx.index(idx[m.start()]) if a == b else 0
                        sub = t.subs[m.start() - k0:m.end() - k0] if a == b else t.subs
                        for u in sub or t.subs:
                            rc = fitz.Rect(u.rect) if rc is None else rc | u.rect
                    else:
                        rc = fitz.Rect(t.rect) if rc is None else rc | t.rect
                i0, i1 = max(0, m.start() - 24), min(len(s), m.end() + 30)
                res.append(dict(para=p, row=r, a=a, b=b, rect=rc, case=case, ctx=(s[i0:m.start()], s[m.start():m.end()], s[m.end():i1]),
                                ok=p.editable and not any(t.math for t in r.toks[a:b + 1])))
        res.sort(key=lambda h: (round(h["rect"].y0), h["rect"].x0))
        return res

    def replace_hits(self, hits, new):
        """Thay các kết quả tìm (trên cùng trang). Trả về (số đã thay, danh sách chữ chèn bằng tệp font)."""
        byp = {}
        for h in hits:
            if h["ok"]:
                byp.setdefault(id(h["para"]), []).append(h)
        n = 0
        for hs in byp.values():
            p = hs[0]["para"]
            rows = []
            for r in p.rows:
                its = []
                mine = sorted([h for h in hs if h["row"] is r], key=lambda h: h["a"])
                k = 0
                for h in mine:
                    if h["a"] < k:
                        continue
                    its += [Item(t) for t in r.toks[k:h["a"]]]
                    src = r.toks[h["a"]]
                    nw, hit = unicodedata.normalize("NFC", new), h["ctx"][1]
                    if not h.get("case") and len(hit) > 1 and nw:
                        if hit.isupper() and hit.lower() != hit:
                            nw = nw.upper()
                        elif hit[0].isupper() and hit[1:].islower():
                            nw = nw[0].upper() + nw[1:]
                    its += [Item(None, c, src.style(), src) for c in nw]
                    k = h["b"] + 1
                    n += 1
                its += [Item(t) for t in r.toks[k:]]
                rows.append(its)
            self.change(p, rows)
        return n

    # ----------------------------------------------------------- sửa
    def prepare(self):
        self.inserts = []      # (x, y, text, fontfile, size, rgb)
        self.warn = 0
        self.overflow = False

    def _backend(self, text, st: Style, src: Tok | None):
        """Chọn font cho đoạn chữ mới -> (kiểu, font, hàm đo)."""
        g = src.glyphs[0] if src is not None and src.glyphs else None
        plain = st.family is None and src is not None and st.bold == src.bold and st.italic == src.italic
        if g is not None and plain and not src.subs:
            f = g.font
            if not f.vertical and all(c in f.seen for c in text):
                return "orig", (f, g.cont), lambda s: sum(f.width(f.seen[c]) for c in s) * st.size
        if g is not None and st.family is None and not plain:
            # cùng họ chữ, kiểu đậm/nghiêng đã có trong trang
            stem = re.split(r"[-,]", src.font)[0].lower()
            for p in self.paras:
                for t in p.toks:
                    if t.glyphs and not t.math and t.bold == st.bold and t.italic == st.italic and \
                            re.split(r"[-,]", t.font)[0].lower() == stem and t.glyphs[0].cont is g.cont:
                        f = t.glyphs[0].font
                        if all(c in f.seen for c in text):
                            return "orig", (f, g.cont), lambda s: sum(f.width(f.seen[c]) for c in s) * st.size
                        break
        if st.family:
            path = fonts.family_file(st.family, st.bold, st.italic)
        else:
            nm = src.font if src is not None else "Times"
            path = fonts.match(nm, st.bold, st.italic, serif=src is None or bool(src.flags & 4), override=not plain)
        ff = font_obj(path)
        if not all(ff.has_glyph(ord(c)) for c in text if not c.isspace()):
            path = fonts.family_file("Times New Roman", st.bold, st.italic)
            ff = font_obj(path)
            if not all(ff.has_glyph(ord(c)) for c in text if not c.isspace()):
                path = fonts.SUPP + "Arial Unicode.ttf"
                ff = font_obj(path)
        return "file", path, lambda s: ff.text_length(s, st.size)

    def _pieces(self, items):
        """Gộp Item thành các mảnh: ('t',tok) | ('s',width,tok|None) | ('n',text,style,src,backend,width)."""
        out = []
        sp = [t.x1 - t.x0 for p in [self._cur] for t in p.toks if t.space and t.x1 - t.x0 < 2 * t.size]
        base_sp = median(sp) if sp else None
        k = 0
        while k < len(items):
            it = items[k]
            if it.tok is not None:
                out.append(["s", it.tok.x1 - it.tok.x0, it.tok] if it.tok.space else ["t", it.tok])
                k += 1
            elif it.ch == " " or it.ch == "\xa0" or it.ch == "\t":
                w = base_sp or .27 * it.style.size
                if it.style.family:
                    w = font_obj(fonts.family_file(it.style.family)).text_length(" ", it.style.size)
                out.append(["s", w * (4 if it.ch == "\t" else 1), None])
                k += 1
            else:
                j = k
                txt = ""
                while j < len(items) and items[j].tok is None and items[j].style == it.style and not items[j].ch.isspace() \
                        and items[j].src is it.src:
                    txt += items[j].ch
                    j += 1
                bk = self._backend(txt, it.style, it.src)
                out.append(["n", txt, it.style, it.src, bk, bk[2](txt)])
                k = j
        return out

    @staticmethod
    def _place(pieces, x, scale=1.0):
        """Đặt từ trái sang; trả về [(piece, x)], x cuối."""
        res = []
        prev = None
        for p in pieces:
            if p[0] == "t":
                t = p[1]
                if prev is not None and prev[0] == "t" and getattr(t, "prev", None) is prev[1]:
                    x += t.x0 - prev[1].x1
                res.append((p, x))
                x += t.x1 - t.x0
            elif p[0] == "s":
                res.append((p, x))
                x += p[1] * scale
            else:
                res.append((p, x))
                x += p[5]
            prev = p
        return res, x

    def change(self, para: Para, new_rows):
        """new_rows: list[list[Item]] — nội dung mới của đoạn theo dòng."""
        self._cur = para
        old = para.rows
        for r in old:
            pv = None
            for t in r.toks:
                t.prev, pv = pv, t
        pw = self.page.cropbox.width
        content_right = max((p.rect.x1 for p in self.paras if p.editable), default=pw - 50)
        content_right = max(content_right, para.rect.x1)
        lm = min((p.rect.x0 for p in self.paras if p.editable), default=50)
        content_right = max(content_right, pw - max(lm, 36))
        right = max(r.x1 for r in old)
        justified = len(old) >= 2 and all(abs(r.x1 - right) < 2.5 for r in old[:-1])
        single = len(old) == 1
        full = right - .06 * pw
        if not justified:
            right = content_right
            for q in self.paras:
                if q is not para and q.rect.x0 > max(r.x1 for r in old) - 1 and q.rect.y0 < para.rect.y1 - 2 \
                        and q.rect.y1 > para.rect.y0 + 2:
                    right = min(right, q.rect.x0 - 4)
        hasnb = single and right < content_right - 1
        r0 = old[0]
        cx = [(r.x0 + r.x1) / 2 for r in old]
        centered = (len(old) >= 2 and max(cx) - min(cx) < 3 and max(r.x0 for r in old) - min(r.x0 for r in old) > 4) or \
                   (single and abs(cx[0] - pw / 2) < 5 and r0.x0 > .18 * pw)
        lead = median([b.y - a.y for a, b in zip(old, old[1:])]) if len(old) > 1 else r0.size * 1.25
        rows = [self._pieces(r) for r in new_rows]
        nold = len(old)

        def base(i):
            return old[i].y if i < nold else old[-1].y + lead * (i - nold + 1)

        def left(i):
            return old[i].x0 if i < nold else (old[-1].x0 if nold > 1 else old[0].x0)

        def trim(p):
            while p and p[0][0] == "s":
                p.pop(0)
            while p and p[-1][0] == "s":
                p.pop()
            return p

        placed = []
        i = 0
        while i < len(rows):
            pc = rows[i]
            same = i < nold and len(new_rows) == nold and all(p[0] in "ts" for p in pc) and \
                [p[1] if p[0] == "t" else p[2] for p in pc] == old[i].toks
            if same:
                placed.append(([(p, (p[1] if p[0] == "t" else p[2]).x0) for p in pc], base(i)))
                i += 1
                continue
            lead_sp = bool(pc) and pc[0][0] == "s" and i < nold
            if not lead_sp:
                trim(pc)
            x = left(i)
            pl, xe = self._place(pc, x)
            ns = sum(1 for p in pc if p[0] == "s")
            sw = sum(p[1] for p in pc if p[0] == "s")
            if centered:
                c = cx[min(i, nold - 1)]
                pl, xe = self._place(pc, c - (xe - x) / 2)
            else:
                flush_row = justified and i < nold - 1 and i < nold
                tgt = old[i].x1 if flush_row else None
                done = False
                if flush_row and ns:
                    k = 1 + (tgt - xe) / sw
                    if .62 <= k <= 1.9:
                        pl, xe = self._place(pc, x, k)
                        done = True
                if not done and xe > right + 1.5 and not hasnb and ns:
                    k = 1 + (right - xe) / sw
                    if k >= .62:
                        pl, xe = self._place(pc, x, k)
                    else:                                   # tràn: đẩy từ cuối xuống dòng dưới
                        cut = None
                        for q in range(len(pl) - 1, -1, -1):
                            if pl[q][0][0] == "s" and pl[q][1] <= right + .5 + pl[q][0][1]:
                                cut = q
                                break
                        if cut:
                            over = trim(pc[cut:])
                            pc = trim(pc[:cut])
                            if i + 1 < len(rows) and rows[i + 1] and i + 1 < nold and old[i].x1 > full:
                                rows[i + 1] = over + [["s", sw / ns, None]] + trim(rows[i + 1])
                            else:
                                rows.insert(i + 1, over)
                            pl, xe = self._place(pc, x)
                            n2 = sum(1 for p in pc if p[0] == "s")
                            s2 = sum(p[1] for p in pc if p[0] == "s")
                            if justified and n2 and .6 < 1 + (right - xe) / s2 < 1.9:
                                pl, xe = self._place(pc, x, 1 + (right - xe) / s2)
            placed.append((pl, base(i)))
            i += 1

        # ---- ghi
        used = set()
        M = self.model
        if len(placed) > nold:
            self._push_below(para, placed[-1][1] - old[-1].y)
        cont0 = next((g.cont for t in para.toks for g in t.glyphs), M.root)
        for pl, y in placed:
            for p, x in pl:
                if p[0] == "n":
                    _, txt, st, src, bk, w = p
                    rgb = st.color
                    yy = y
                    if src is not None and not src.subs and abs(src.y - self._rowy(para, src)) > .1:
                        yy = y + src.y - self._rowy(para, src)
                    if bk[0] == "orig":
                        f, cont = bk[1]
                        fill = src.glyphs[0].fill if rgb is None else b" ".join(fnum(v).encode() for v in rgb) + b" rg"
                        M.append(cont, M.text_bytes(cont, f, st.size, [f.seen[c] for c in txt], (x, yy), fill))
                    else:
                        self.inserts.append((x, yy, txt, bk[1], st.size, rgb if rgb is not None else (src.rgb if src else (0, 0, 0))))
                    if st.underline:
                        a = fitz.Point(x, yy + .12 * st.size) * M.itm
                        b = fitz.Point(x + w, yy + .12 * st.size) * M.itm
                        c = rgb or (src.rgb if src else (0, 0, 0))
                        M.append(M.root, (f"q {c[0]:.3f} {c[1]:.3f} {c[2]:.3f} RG {.05 * st.size:.3f} w {a.x:.3f} {a.y:.3f} m "
                                          f"{b.x:.3f} {b.y:.3f} l S Q").encode())
                    continue
                t = p[1] if p[0] == "t" else p[2]
                if t is None:
                    continue
                used.add(id(t))
                dx, dy = x - t.x0, y - self._rowy(para, t)
                if abs(dx) < .01 and abs(dy) < .01:
                    continue
                T = fitz.Matrix(1, 0, 0, 1, dx, dy)
                for g in t.glyphs:
                    M.edit_glyph(g, Edit(T=T))
                for o in t.objs:
                    M.edit_obj(o, Edit(T=T))
                self.warn += t.unlinked
        for t in para.toks:
            if id(t) not in used:
                for g in t.glyphs:
                    M.edit_glyph(g, Edit(delete=True))
                for o in t.objs:
                    M.edit_obj(o, Edit(delete=True))
                self.warn += t.unlinked

    def _push_below(self, para, dy):
        """Đoạn dài thêm dòng: đẩy phần bên dưới xuống nếu còn chỗ."""
        yb = para.rect.y1 - 2
        H = self.page.cropbox.height
        below = [p for p in self.paras if p is not para and p.rect.y0 >= yb and p.rect.y0 < .94 * H]
        ob = [o for o in self.model.objs if o.bbox.y0 >= yb and o.bbox.y0 < .94 * H and id(o) not in self.attached]
        rects = [p.rect for p in below] + [o.bbox for o in ob]
        if not rects or min(r.y0 for r in rects) > para.rect.y1 + dy:
            return
        # khoảng trống đủ lớn bên dưới thì dừng đẩy tại đó
        order = sorted(rects, key=lambda r: r.y0)
        stop, bot = H, para.rect.y1
        for r in order:
            if r.y0 > bot + dy + 6:
                stop = r.y0 - 1
                break
            bot = max(bot, r.y1)
        if bot + dy > .97 * H:
            self.overflow = True
            return
        T = fitz.Matrix(1, 0, 0, 1, 0, dy)
        for p in below:
            if p.rect.y0 < stop:
                self.transform_para(p, T)
        for o in ob:
            if o.bbox.y0 < stop:
                self.model.edit_obj(o, Edit(T=T))

    def _rowy(self, para, tok):
        for r in para.rows:
            if any(t is tok or tok in t.subs for t in r.toks):
                return r.y
        return tok.y

    @staticmethod
    def explode(para, tok):
        """Tách cụm công thức thành từng ký tự để sửa (nháy đúp đúng vào công thức)."""
        for r in para.rows:
            for k, t in enumerate(r.toks):
                if t is tok and t.subs:
                    t.subs[0].objs = list(t.objs)
                    r.toks[k:k + 1] = t.subs
                    return True
        return False

    def transform_para(self, para, T=None, delete=False, color=None):
        for t in para.toks:
            for g in t.glyphs:
                self.model.edit_glyph(g, Edit(delete, T, color))
            for o in t.objs:
                self.model.edit_obj(o, Edit(delete, T))
            self.warn += t.unlinked

    def restyle(self, para, family=None, size=None, bold=None, italic=None, underline=None, color=None):
        """Đổi kiểu cả đoạn (nút Áp dụng)."""
        retype = family is not None or bold is not None or italic is not None or underline
        if size:
            s0 = median(t.size for t in para.toks if not t.space)
            k = size / s0
            if abs(k - 1) > .005 and not retype:
                x, y = para.rect.x0, para.rows[0].y
                T = fitz.Matrix(1, 0, 0, 1, -x, -y) * fitz.Matrix(k, k) * fitz.Matrix(1, 0, 0, 1, x, y)
                self.transform_para(para, T, color=color)
                return
        if not retype:
            if color is not None:
                self.transform_para(para, color=color)
            return
        rows = []
        for r in para.rows:
            its = []
            for t in r.toks:
                if t.space and not t.math and family:
                    its.append(Item(None, " ", Style(family, size or t.size), t))
                elif t.math or t.space:
                    its.append(Item(t))
                    if t.math and color:
                        for g in t.glyphs:
                            self.model.edit_glyph(g, Edit(color=color))
                else:
                    st = Style(family, size or t.size, t.bold if bold is None else bold, t.italic if italic is None else italic,
                               bool(underline), color)
                    for c in unicodedata.normalize("NFKC", t.ch):
                        its.append(Item(None, c, st, t))
            # gộp token nguồn giống kiểu để không vụn chữ
            prev = None
            for it in its:
                if it.tok is None:
                    if prev is not None and (prev.font, prev.color, prev.y) == (it.src.font, it.src.color, it.src.y):
                        it.src = prev
                    else:
                        prev = it.src
            rows.append(its)
        self.change(para, rows)

    def finish(self):
        """Ghi vào tài liệu."""
        self.model.commit()
        if self.inserts:
            pg = self.page
            try:
                pg.wrap_contents()
            except Exception:
                pass
            put_texts(pg, self.inserts)
        return self.warn


_fo = {}


def font_obj(path):
    if path not in _fo:
        _fo[path] = fitz.Font(fontfile=path)
    return _fo[path]


def subset_file(path, chars):
    """Cắt gọn font chỉ còn các ký tự cần dùng → tệp PDF nhỏ."""
    import hashlib
    import os
    import tempfile
    key = hashlib.md5((path + "".join(sorted(chars))).encode()).hexdigest()[:10]
    out = os.path.join(tempfile.gettempdir(), f"pdfht_{key}{os.path.splitext(path)[1]}")
    if not os.path.exists(out):
        try:
            import logging
            from fontTools import subset
            logging.getLogger("fontTools").setLevel(logging.ERROR)
            opt = subset.Options(layout_features=[], notdef_outline=True, glyph_names=False, hinting=False,
                                 legacy_cmap=True, recalc_bounds=False, name_IDs=["*"], drop_tables=["DSIG", "GSUB", "GPOS", "GDEF", "kern"])
            f = subset.load_font(path, opt)
            sb = subset.Subsetter(opt)
            sb.populate(text="".join(chars) + " ")
            sb.subset(f)
            subset.save_font(f, out, opt)
        except Exception:
            return "HT" + key, path
    return "HT" + key, out


def put_texts(page, inserts, xoay=0):
    """inserts: [(x, y, chữ, tệp font, cỡ, rgb)]; xoay = cờ xoay của trang nếu muốn chữ nhìn thẳng"""
    by = {}
    for x, y, txt, path, *_ in inserts:
        by.setdefault(path, set()).update(txt)
    fs = {p: subset_file(p, c) for p, c in by.items()}
    for x, y, txt, path, size, rgb in inserts:
        tag, file = fs[path]
        page.insert_text(fitz.Point(x, y), txt, fontsize=size, fontname=tag, fontfile=file, color=rgb, rotate=xoay)
