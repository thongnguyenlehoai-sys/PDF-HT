"""PDF → Word giữ công thức: đoạn văn thật, công thức & hình thành ảnh nét nằm đúng chỗ, bảng kẻ thành bảng Word."""
import io
import re
import pymupdf as fitz
from docx import Document as Docx
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor
from .textmodel import TextPage, MATHFONT

FAM = [(r"arialnarrow", "Arial Narrow"), (r"arial|helvetica|lmsans|cmss|sfss", "Arial"), (r"calibri", "Calibri"), (r"cambria", "Cambria"), (r"tahoma", "Tahoma"),
       (r"verdana", "Verdana"), (r"georgia", "Georgia"), (r"palatino", "Palatino Linotype"), (r"courier|mono|cmtt|lmtt|sftt", "Courier New"),
       (r"vntime|\.vn", "Times New Roman"), (r"times|lmroman|^cm|vnr|sfrm|nimbusrom|termes", "Times New Roman")]


def family(tok):
    n = tok.font.split("+")[-1].lower().replace(" ", "")
    for p, f in FAM:
        if re.search(p, n):
            return f
    return "Times New Roman" if tok.flags & 4 else "Arial"


class Pic:
    def __init__(self, rect, math=False):
        self.rect, self.math = fitz.Rect(rect), math


def simple_math(t):
    """Công thức chỉ gồm chữ/số/dấu trên một hàng (ABC, x = 2) → ghi thành chữ để sửa được."""
    return not t.objs and all(re.fullmatch(r"[A-Za-z0-9=+<>(),.;:\-−°∈≤≥]", u.ch) and abs(u.y - t.y) < .08 * t.size and u.size > .9 * t.size for u in (t.subs or [t]))


class Tab:
    def __init__(self, rect, cells, xs, ys):
        self.rect, self.cells, self.xs, self.ys = fitz.Rect(rect), cells, xs, ys


class Txt:
    """Một đoạn: rows = list[list[Tok]]."""
    def __init__(self, rows, math=False):
        self.rows, self.math = rows, math
        self.rect = fitz.Rect(rows[0][0].rect)
        for r in rows:
            for t in r:
                self.rect |= t.rect
        self.y0, self.y1 = self.rect.y0, self.rect.y1

    @property
    def size(self):
        return max((t.size for r in self.rows for t in r if not t.space), default=12)

    @property
    def x0(self):
        return min(r[0].x0 for r in self.rows)

    @property
    def x1(self):
        return max(r[-1].x1 for r in self.rows)


def _axis(lines):
    out = []
    for v in sorted(lines):
        if not out or v - out[-1] > 2.5:
            out.append(v)
    return out


def _idx(axis, v):
    return min(range(len(axis)), key=lambda k: abs(axis[k] - v))


def _tables(pg, paras, draws):
    try:
        found = pg.find_tables().tables
    except Exception:
        return []
    out = []
    for t in found:
        b = fitz.Rect(t.bbox)
        cells = [fitz.Rect(c) for c in t.cells if c]
        if len(cells) < 2 or b.width < 60 or b.height < 14 or b.get_area() > .97 * pg.rect.get_area():
            continue
        # có nét chéo / cong bên trong (bảng biến thiên, đồ thị) → để nguyên thành hình
        if any(it[0] == "c" or (it[0] == "l" and min(abs(it[1].x - it[2].x), abs(it[1].y - it[2].y)) > 3)
               for d in draws if fitz.Rect(d["rect"]).intersects(b) for it in d["items"]):
            continue
        toks = [x for p in paras for x in p.toks if not x.space and b.contains(fitz.Point((x.x0 + x.x1) / 2, x.y - .25 * x.size))]
        full = sum(1 for c in cells if any(c.contains(fitz.Point((x.x0 + x.x1) / 2, x.y - .25 * x.size)) for x in toks))
        if not toks or (len(cells) > 12 and full < .3 * len(cells)):
            continue
        xs, ys = _axis([c.x0 for c in cells] + [c.x1 for c in cells]), _axis([c.y0 for c in cells] + [c.y1 for c in cells])
        if any(b.intersects(q.rect) for q in out):
            continue
        out.append(Tab(b, cells, xs, ys))
    return out


def _pictures(pg, paras, tabs, attached):
    R = pg.rect
    rs = []
    for im in pg.get_image_info():
        r = fitz.Rect(im["bbox"]) & R
        if r.width > 3 and r.height > 3 and (r.get_area() < .85 * R.get_area() or not paras):
            rs.append(r)
    for d in pg.get_drawings():
        r = fitz.Rect(d["rect"])
        if d.get("fill") == (1, 1, 1) and not d.get("color"):
            continue
        if r.width > .9 * R.width or r.height > .85 * R.height:
            continue
        if any(t.rect.contains(r) or (t.rect + (-3, -3, 3, 3)).contains(r) for t in tabs):
            continue
        if any((b + (-1, -1, 1, 1)).contains(r) for b in attached):
            continue
        if r.height < 2 and any(abs(r.y0 - y) < .35 * s and r.x0 >= x0 - 2 and r.x1 <= x1 + 2 for x0, x1, y, s in _lines_of(paras)):
            continue                              # gạch chân chữ
        rs.append(r + (-.6, -.6, .6, .6))
    again = True
    while again:
        again = False
        for a in range(len(rs)):
            for b in range(len(rs) - 1, a, -1):
                if (rs[a] + (-6, -6, 6, 6)).intersects(rs[b]):
                    rs[a] |= rs.pop(b)
                    again = True
    out = []
    for r in rs:
        if max(r.width, r.height) < 10:
            continue
        # chữ nằm trong hình (nhãn A, B, C, số đo…) đi theo hình; khung bao quanh đoạn văn dài thì bỏ khung
        n = sum(1 for p in paras for t in p.toks if not t.space and r.contains(fitz.Point((t.x0 + t.x1) / 2, t.y - .25 * t.size)))
        im = any((fitz.Rect(i["bbox"]) & r).get_area() > .5 * r.get_area() for i in pg.get_image_info())
        if n > 90 and not im:
            continue
        # vơ thêm nhãn sát mép hình
        for p in paras:
            if len(p.rows) == 1 and len([t for t in p.toks if not t.space]) <= 4 and r.width > 30 and r.height > 30 and (r + (-9, -11, 9, 11)).intersects(p.rect):
                c = p.rect
                if (c.x0 + c.x1) / 2 > r.x0 - 14 and (c.x0 + c.x1) / 2 < r.x1 + 14:
                    r = r | c
        out.append(Pic(r & R))
    return out


def _lines_of(paras):
    for p in paras:
        for r in p.rows:
            yield r.x0, r.x1, r.y + .12 * r.size, r.size


def _inside(t, rs):
    c = fitz.Point((t.x0 + t.x1) / 2, t.y - .25 * t.size)
    return any(r.contains(c) for r in rs)


class Builder:
    def __init__(self, doc):
        self.d = doc
        self.w = Docx()
        st = self.w.styles["Normal"]
        st.font.name, st.font.size = "Times New Roman", Pt(12)
        st.element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
        st.paragraph_format.space_after = st.paragraph_format.space_before = Pt(0)
        st.paragraph_format.line_spacing = 1.0
        self.size = None

    # ---- ảnh chụp 1 vùng trang
    def shot(self, r):
        r = fitz.Rect(r) & self.pg.rect
        return io.BytesIO(self.pg.get_pixmap(clip=r, dpi=min(360, int(2400 * 72 / max(r.width, r.height, 1)) if max(r.width, r.height) > 480 else 360)).tobytes("png")), r

    def add_pic(self, par, r, base=None):
        png, r = self.shot(r)
        if r.width < 1 or r.height < 1:
            return
        run = par.add_run()
        run.add_picture(png, width=Pt(min(r.width, self.tw)))
        if base is not None and r.y1 - base > .8:
            pos = OxmlElement("w:position")
            pos.set(qn("w:val"), str(-round((r.y1 - base) * 2)))
            run._r.get_or_add_rPr().append(pos)

    def toks(self, par, toks, size0):
        buf, key = "", None

        def flush():
            nonlocal buf
            if not buf:
                return
            f, sz, b, i, col = key
            run = par.add_run(buf)
            run.font.name, run.font.size, run.bold, run.italic = f, Pt(sz), b or None, i or None
            run._r.get_or_add_rPr().rFonts.set(qn("w:cs"), f)
            run._r.rPr.rFonts.set(qn("w:eastAsia"), f)
            if col:
                run.font.color.rgb = RGBColor(col >> 16 & 255, col >> 8 & 255, col & 255)
            buf = ""
        for t in toks:
            if t.math and not t.space and simple_math(t):
                for u in t.subs or [t]:
                    k = ("Times New Roman", round(t.size * 2) / 2, t.bold, u.ch.isalpha(), t.color)
                    if k != key:
                        flush()
                        key = k
                    buf += f" {u.ch} " if u.ch in "=+<>−-∈≤≥" and u is not (t.subs or [t])[0] else u.ch
                continue
            if t.math and not t.space and (len(t.subs) > 1 or t.objs or not t.ch.isalnum() or len(t.ch) > 1):
                flush()
                self.add_pic(par, t.rect + (-.4, -.4, .4, .4), t.y)
                continue
            k = (family(t), round(t.size * 2) / 2, t.bold, t.italic or (t.math and t.ch.isalpha()), t.color) if not t.space or key is None else key
            if t.math and MATHFONT.search(t.font):
                k = ("Times New Roman",) + k[1:]
            if k != key:
                flush()
                key = k
            buf += t.ch
        flush()

    # ---- đoạn văn
    def para(self, where, e, x0, x1, gap=0, first=False):
        p = where.add_paragraph()
        pf = p.paragraph_format
        pf.space_before = Pt(max(0, min(gap, 30)))
        if first:
            pf.page_break_before = True
            pf.space_before = Pt(0)
        s = e.size
        n = len(e.rows)
        L, R = e.x0 - x0, x1 - e.x1
        mid = abs(L - R) < max(6, .02 * (x1 - x0)) and L > 1.5 * s
        rows = e.rows
        if mid and all(abs((r[0].x0 - x0) - (x1 - r[-1].x1)) < 10 for r in rows):
            pf.alignment = WD_ALIGN_PARAGRAPH.CENTER
            for k, r in enumerate(rows):
                if k:
                    p.add_run().add_break()
                self.toks(p, r, s)
            return p
        if L > .45 * (x1 - x0) and R < 8 and n == 1:
            pf.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            self.toks(p, rows[0], s)
            return p
        left = min(r[0].x0 for r in rows[1:]) - x0 if n > 1 else 0
        firstx = rows[0][0].x0 - x0
        if n > 1:
            left = max(0, left if left > 2 else 0)
            pf.left_indent = Pt(left)
            pf.first_line_indent = Pt(firstx - left) if abs(firstx - left) > 2 else None
            if rows[0][-1].x1 > x1 - 12 or sum(abs(r[-1].x1 - e.x1) < 3 for r in rows[:-1]) >= max(1, n - 2):
                pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        elif firstx > 2:
            pf.left_indent = Pt(firstx) if firstx > 60 else None
            if firstx <= 60:
                pf.first_line_indent = Pt(firstx)
        for k, r in enumerate(rows):
            if k:
                # dòng cuối ngắn hẳn = ngắt dòng thật; còn lại nối liền thành một đoạn
                prev = rows[k - 1]
                if n > 2 and prev[-1].x1 < e.x1 - .35 * (e.x1 - e.x0):
                    p.add_run().add_break()
                elif prev[-1].ch.endswith("-") and len(prev) > 1 and prev[-2].ch.isalpha() and r[0].ch.islower():
                    p.add_run("")
                else:
                    p.add_run(" ")
            self.toks(p, r, s)
        return p

    def tabbed(self, where, es, x0, gap, first):
        """Nhiều mẩu trên cùng một dòng (A. … B. … C. … D. …) → một đoạn có tab."""
        p = where.add_paragraph()
        pf = p.paragraph_format
        pf.space_before = Pt(0 if first else max(0, min(gap, 30)))
        pf.page_break_before = first or None
        for k, e in enumerate(sorted(es, key=lambda e: e.x0)):
            if k or e.x0 - x0 > 3:
                if k:
                    pf.tab_stops.add_tab_stop(Pt(e.x0 - x0))
                    p.add_run("\t")
                else:
                    pf.left_indent = Pt(e.x0 - x0) if e.x0 - x0 > 60 else None
                    pf.first_line_indent = Pt(e.x0 - x0) if e.x0 - x0 <= 60 else None
            self.toks(p, e.rows[0], e.size)

    def pic(self, where, e, x0, x1, gap, first):
        p = where.add_paragraph()
        p.paragraph_format.space_before = Pt(0 if first else max(0, min(gap, 24)))
        p.paragraph_format.page_break_before = first or None
        c = (e.rect.x0 + e.rect.x1) / 2
        m = (x0 + x1) / 2
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if abs(c - m) < .12 * (x1 - x0) else WD_ALIGN_PARAGRAPH.RIGHT if c > m + .2 * (x1 - x0) else WD_ALIGN_PARAGRAPH.LEFT
        self.add_pic(p, e.rect)

    def table(self, where, e, first):
        if first:
            q = where.add_paragraph()
            q.paragraph_format.page_break_before = True
            q.paragraph_format.line_spacing = Pt(1)
        nx, ny = len(e.xs) - 1, len(e.ys) - 1
        t = where.add_table(ny, nx)
        t.style = "Table Grid"
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        t.autofit = False
        for k in range(nx):
            for c in t.columns[k].cells:
                c.width = Pt(e.xs[k + 1] - e.xs[k])
        done = set()
        for c in e.cells:
            a, b, i, j = _idx(e.xs, c.x0), _idx(e.xs, c.x1), _idx(e.ys, c.y0), _idx(e.ys, c.y1)
            if b <= a or j <= i or any((y, x) in done for y in range(i, j) for x in range(a, b)):
                continue
            done |= {(y, x) for y in range(i, j) for x in range(a, b)}
            cell = t.cell(i, a)
            if b - a > 1 or j - i > 1:
                cell = cell.merge(t.cell(j - 1, b - 1))
            items = self.cell_items(c)
            base = cell.paragraphs[0]
            for it in items:
                if isinstance(it, Pic):
                    self.pic(cell, it, c.x0, c.x1, 0, False)
                else:
                    self.para(cell, it, c.x0 + 4, c.x1 - 4)
            if items:
                base._p.getparent().remove(base._p)

    def cell_items(self, c):
        out = []
        for p in self.tp.paras:
            rows = []
            for r in p.rows:
                q = [t for t in r.toks if _inside(t, [c]) and not _inside(t, [x.rect for x in self.pics])]
                while q and q[0].space:
                    q.pop(0)
                while q and q[-1].space:
                    q.pop()
                if q:
                    rows.append(q)
            if rows:
                if p.editable:
                    out.append(Txt(rows))
                else:
                    r = fitz.Rect()
                    for q in rows:
                        for t in q:
                            r |= t.rect
                    out.append(Pic(r + (-1, -1, 1, 1)))
        out += [x for x in self.pics if c.contains(fitz.Point((x.rect.x0 + x.rect.x1) / 2, (x.rect.y0 + x.rect.y1) / 2))]
        return sorted(out, key=lambda e: e.rect.y0)

    # ---- dàn trang
    def elements(self):
        pg = self.pg
        tp = self.tp = TextPage(self.d, pg, {})
        attached = [t.rect for p in tp.paras for t in p.toks if t.math] + [p.rect for p in tp.paras if not p.editable]
        self.pics = []
        draws = pg.get_drawings()
        tabs = _tables(pg, tp.paras, draws)
        self.pics = _pictures(pg, tp.paras, tabs, attached)
        zone = [t.rect for t in tabs] + [p.rect for p in self.pics]
        els = list(tabs) + [p for p in self.pics if not any(t.rect.contains(fitz.Point((p.rect.x0 + p.rect.x1) / 2, (p.rect.y0 + p.rect.y1) / 2)) for t in tabs)]
        for p in tp.paras:
            if p.editable:
                rows = [[t for t in r.toks if t.space or not _inside(t, zone)] for r in p.rows]
                rows = [r for r in rows if any(not t.space for t in r)]
                for r in rows:
                    while r[0].space:
                        r.pop(0)
                    while r[-1].space:
                        r.pop()
                if rows:
                    els.append(Txt(rows))
            elif not _inside(p.toks[0], zone):
                els.append(Pic(p.rect + (-1, -1, 1, 1), True))
        return els

    def flow(self, where, els, x0, x1, first=False, top=None):
        """Đặt các phần tử theo dải ngang, từ trên xuống."""
        els = sorted(els, key=lambda e: e.rect.y0)
        bands = []
        for e in els:
            if bands:
                b = bands[-1]
                ov = min(b[1], e.rect.y1) - max(b[0], e.rect.y0)
                side = all(min(q.rect.x1, e.rect.x1) - max(q.rect.x0, e.rect.x0) < 4 for q in b[2])
                if ov > .45 * min(e.rect.height, b[1] - b[0]) and (side or len(b[2]) > 1) and ov > 3:
                    b[2].append(e)
                    b[0], b[1] = min(b[0], e.rect.y0), max(b[1], e.rect.y1)
                    continue
            bands.append([e.rect.y0, e.rect.y1, [e]])
        py = top
        for y0, y1, es in bands:
            gap = max(0, y0 - py - 2) if py is not None else 0
            py = y1
            if len(es) > 1 and all(isinstance(e, Pic) and e.math for e in es):
                u = fitz.Rect(es[0].rect)
                for e in es:
                    u |= e.rect
                es = [Pic(u, True)]
            if len(es) == 1:
                e = es[0]
                if isinstance(e, Txt):
                    self.para(where, e, x0, x1, gap, first)
                elif isinstance(e, Pic):
                    self.pic(where, e, x0, x1, gap, first)
                else:
                    self.table(where, e, first)
            elif all(isinstance(e, Txt) and len(e.rows) == 1 for e in es) and max(e.rows[0][0].y for e in es) - min(e.rows[0][0].y for e in es) < 4:
                self.tabbed(where, es, x0, gap, first)
            else:
                cols = []
                for e in sorted(es, key=lambda e: e.rect.x0):
                    c = next((c for c in cols if min(c[1], e.rect.x1) - max(c[0], e.rect.x0) > 4), None)
                    if c:
                        c[0], c[1] = min(c[0], e.rect.x0), max(c[1], e.rect.x1)
                        c[2].append(e)
                    else:
                        cols.append([e.rect.x0, e.rect.x1, [e]])
                if len(cols) < 2:
                    for e in sorted(es, key=lambda e: e.rect.y0):
                        self.flow(where, [e], x0, x1, first)
                        first = False
                else:
                    self.columns(where, cols, x0, x1, first)
            first = False

    def columns(self, where, cols, x0, x1, first):
        if first:
            q = where.add_paragraph()
            q.paragraph_format.page_break_before = True
            q.paragraph_format.line_spacing = Pt(1)
        t = where.add_table(1, len(cols))
        t.autofit = False
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        cuts = [x0] + [(a[1] + b[0]) / 2 for a, b in zip(cols, cols[1:])] + [x1]
        for k, c in enumerate(cols):
            cell = t.cell(0, k)
            cell.width = Pt(max(20, cuts[k + 1] - cuts[k]))
            base = cell.paragraphs[0]
            mar = OxmlElement("w:tcMar")
            for side in ("left", "right"):
                m = OxmlElement(f"w:{side}")
                m.set(qn("w:w"), "40")
                m.set(qn("w:type"), "dxa")
                mar.append(m)
            cell._tc.get_or_add_tcPr().append(mar)
            self.flow(cell, c[2], min(c[0], cuts[k] + 2), max(c[1], cuts[k + 1] - 2))
            base._p.getparent().remove(base._p) if len(cell.paragraphs) > 1 else None
            if cell._tc[-1].tag != qn("w:p"):
                cell.add_paragraph()

    def page(self, i):
        pg = self.d[i]
        if pg.rotation:
            pg.remove_rotation()
            pg = self.d[i]
        self.pg = pg
        W, H = pg.rect.width, pg.rect.height
        els = self.elements()
        first = i > 0
        # bỏ số trang đứng riêng ở mép trên/dưới (Word tự đánh số)
        els = [e for e in els if not (isinstance(e, Txt) and len(e.rows) == 1 and re.fullmatch(r"[-–\s]*(Trang\s*)?\d+(\s*/\s*\d+)?[-–\s]*", "".join(t.ch for t in e.rows[0]))
                                      and (e.rect.y1 < .07 * H or e.rect.y0 > .9 * H))]
        x0 = min((e.rect.x0 for e in els), default=56)
        x1 = max((e.rect.x1 for e in els), default=W - 56)
        y0 = min((e.rect.y0 for e in els), default=56)
        y1 = max((e.rect.y1 for e in els), default=H - 56)
        x0, x1 = max(8, min(x0, W * .3)), min(W - 8, max(x1, W * .7))
        if len(els) == 1 and isinstance(els[0], Pic) and els[0].rect.get_area() > .6 * W * H:
            x0, x1, y0, y1 = 14, W - 14, 14, H - 14     # trang scan
        self.tw = x1 - x0
        key = (round(W), round(H))
        if self.size != key:
            from docx.enum.section import WD_SECTION
            sec = self.w.sections[0] if self.size is None else self.w.add_section(WD_SECTION.NEW_PAGE)
            sec.page_width, sec.page_height = Pt(W), Pt(H)
            sec.orientation = WD_ORIENT.LANDSCAPE if W > H else WD_ORIENT.PORTRAIT
            first = False
            self.size = key
            sec.left_margin, sec.right_margin = Pt(max(8, x0)), Pt(max(8, W - x1))
            sec.top_margin, sec.bottom_margin = Pt(max(14, min(y0, 72))), Pt(max(14, min(H - y1, 50)))
            sec.header_distance = sec.footer_distance = Pt(12)
            self.mx = (x0, x1)
        x0, x1 = self.mx
        self.tw = x1 - x0
        if not els:
            p = self.w.add_paragraph()
            p.paragraph_format.page_break_before = first or None
            return
        self.flow(self.w, els, x0, x1, first)


def convert(src, out, pages=None, report=print):
    """Chạy trong tiến trình con; report(k, n) sau mỗi trang."""
    d = fitz.open(src)
    b = Builder(d)
    pages = pages or list(range(len(d)))
    for k, i in enumerate(pages):
        report(k + 1, len(pages), i + 1)
        try:
            b.page(i)
        except Exception:
            import traceback
            traceback.print_exc()
            # trang quá lạ: giữ nguyên dạng ảnh, không để mất nội dung
            b.pg = d[i]
            r = b.pg.rect
            if b.size is None:
                s = b.w.sections[0]
                s.page_width, s.page_height = Pt(r.width), Pt(r.height)
                s.left_margin = s.right_margin = s.top_margin = s.bottom_margin = Pt(14)
                b.size, b.mx = (round(r.width), round(r.height)), (14, r.width - 14)
            b.tw = b.mx[1] - b.mx[0]
            p = b.w.add_paragraph()
            p.paragraph_format.page_break_before = k > 0
            b.add_pic(p, r)
    b.w.save(out)
