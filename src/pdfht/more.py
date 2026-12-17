"""Hàm bổ sung theo Foxit: dò ô biểu mẫu, dấu trang và liên kết tự động, gộp phiếu, giấy mẫu, che theo từ khoá…"""
import math
import os
import re
import sys
import statistics
import tempfile
import pymupdf as fitz
from . import fonts, overlay
from .textmodel import font_obj, put_texts

FLAGS = fitz.TEXT_PRESERVE_WHITESPACE | fitz.TEXT_MEDIABOX_CLIP
UNI = ("/System/Library/Fonts/Supplemental/Arial Unicode.ttf" if sys.platform == "darwin"
       else os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", "seguisym.ttf"))


def lines_of(pg):
    """[(chữ, [khung từng kí tự], cỡ chữ)] từng dòng trên trang (có thêm dấu cách)."""
    from .ops import add_spaces
    out = []
    for b in add_spaces(pg.get_text("rawdict", flags=FLAGS))["blocks"]:
        for L in b.get("lines", ()):
            cs = [(ch, fitz.Rect(c["bbox"])) for s in L["spans"] for c in s["chars"] for ch in c["c"]]
            if cs:
                out.append(("".join(c for c, _ in cs), [r for _, r in cs], max(s["size"] for s in L["spans"])))
    return out


# ---------------------------------------------------------------- dấu, kí hiệu
def badge_src(t, color=(.78, .05, .15), s=20):
    """Số hoặc chữ trong vòng tròn."""
    f = fonts.family_file("Arial", True)
    d, p = overlay.new_src(s, s)
    p.draw_circle((s / 2, s / 2), s * .45, color=None, fill=color)
    k = s * (.58 if len(t) < 2 else .46)
    put_texts(p, [((s - font_obj(f).text_length(t, k)) / 2, s / 2 + k * .36, t, f, k, (1, 1, 1))])
    return d


def symbol_src(t, color=(0, 0, 0), size=20):
    f = UNI if os.path.exists(UNI) else fonts.family_file("Arial")
    d, p = overlay.new_src(font_obj(f).text_length(t, size) + 4, size * 1.4)
    put_texts(p, [(2, size * 1.08, t, f, size, color)])
    return d


SYMBOLS = {"Toán": "√ π ± × ÷ ≠ ≈ ≤ ≥ ∞ ∈ ∉ ⊂ ∪ ∩ ∅ ∀ ∃ Δ °", "Hình học": "∠ ⊥ ∥ △ □ ○ ≅ ∽ ⌒", "Chấm bài": "✓ ✗ ★ ☆ ♥ → ← ↑ ↓ ⇒ ⇔", "Hi Lạp": "α β γ δ ε θ λ μ ρ σ φ ω Ω Σ"}


# ---------------------------------------------------------------- chú thích
KIND = {0: "Ghi chú", 2: "Ô chữ", 3: "Đoạn thẳng", 4: "Hình chữ nhật", 5: "Hình tròn", 6: "Đa giác", 7: "Đường gấp khúc", 8: "Tô sáng", 9: "Gạch chân", 10: "Gạch sóng",
        11: "Gạch ngang", 12: "Vùng sẽ che", 13: "Con dấu", 14: "Dấu chèn", 15: "Nét bút", 17: "Tệp đính kèm"}


def comments(doc):
    """[(trang, xref, loại, nội dung, khung)]"""
    out = []
    for i in range(len(doc)):
        pg = doc[i]
        for a in pg.annots() or ():
            t = a.type[0]
            if t not in KIND:
                continue
            s = (a.info.get("content") or "").strip()
            if not s and t in (8, 9, 10, 11):
                q = fitz.Rect(a.rect)
                s = " ".join(w[4] for w in pg.get_text("words") if q.contains(fitz.Point((w[0] + w[2]) / 2, (w[1] + w[3]) / 2)))
            if not s and t == 13:
                s = a.info.get("subject") or ""
            out.append((i, a.xref, KIND[t], s, fitz.Rect(a.rect)))
    return out


# ---------------------------------------------------------------- biểu mẫu
def detect_fields(doc, pages):
    """Biến chỗ chấm “……” hoặc “____” thành ô gõ chữ, ô vuông ☐ thành ô đánh dấu. Trả về số ô."""
    n = 0
    names = overlay.field_names(doc)
    for k, i in enumerate(pages):
        yield k, len(pages), f"Đang dò chỗ trống ở trang {i + 1}"
        pg = doc[i]
        have = [fitz.Rect(w.rect) for w in pg.widgets()]
        todo = []
        for t, rs, size in lines_of(pg):
            for m in re.finditer(r"[._…‥·\-]{2,}|[☐□▢❏❑]", t):
                g = m.group()
                a, b = rs[m.start()], rs[m.end() - 1]
                if g[0] in "☐□▢❏❑":
                    todo.append(("check", fitz.Rect(a.x0, (a.y0 + a.y1) / 2 - size * .45, a.x0 + size * .9, (a.y0 + a.y1) / 2 + size * .45), size))
                elif b.x1 - a.x0 > max(28, 2.6 * size) and "-" not in g:
                    base = a.y1 - .22 * (a.y1 - a.y0)
                    todo.append(("text", fitz.Rect(a.x0, base - size * 1.02, b.x1, base + size * .3), size))
        for kind, r, size in todo:
            if any((r & h).is_valid and not (r & h).is_empty for h in have):
                continue
            j = 1
            base = f"T{i + 1} " + ("ô chữ" if kind == "text" else "đánh dấu")
            while f"{base} {j}" in names:
                j += 1
            names.add(f"{base} {j}")
            overlay.add_field(doc, i, r, kind, f"{base} {j}", size=round(min(size, 13), 1))
            have.append(r)
            n += 1
    return n


def read_fields(doc):
    out = {}
    for i in range(len(doc)):
        for w in doc[i].widgets():
            t = w.field_type
            if t in (fitz.PDF_WIDGET_TYPE_CHECKBOX, fitz.PDF_WIDGET_TYPE_RADIOBUTTON):
                on = overlay.button_on(doc, w.xref)
                if t == fitz.PDF_WIDGET_TYPE_CHECKBOX:
                    out[w.field_name] = "x" if on else ""
                else:
                    st = (overlay._states(doc, w.xref) or [""])[0]
                    out.setdefault(w.field_name, "")
                    if on:
                        out[w.field_name] = st.lstrip("C") if re.fullmatch(r"C\d+x*", st) else st
            elif t != fitz.PDF_WIDGET_TYPE_SIGNATURE:
                out[w.field_name] = str(w.field_value or "")
    return out


def forms_to_excel(files, out):
    """Mỗi phiếu một dòng."""
    from . import ops, extra
    import openpyxl
    from openpyxl.styles import Font, PatternFill
    rows, cols = [], []
    for k, f in enumerate(files):
        yield k, len(files), f"Đang đọc phiếu “{os.path.basename(f)}”"
        d = yield from ops.load(f, k, len(files))
        q = read_fields(d)
        rows.append((os.path.basename(f), q))
        cols += [c for c in q if c not in cols]
    if not cols:
        raise RuntimeError("Các tệp này không có ô biểu mẫu nào.")
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Tổng hợp"
    for c, t in enumerate(["Tệp"] + cols, 1):
        e = ws.cell(1, c, t)
        e.font, e.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="7B1230")
        ws.column_dimensions[e.column_letter].width = max(12, min(40, len(t) + 4))
    for r, (nm, q) in enumerate(rows, 2):
        for c, t in enumerate([nm] + [q.get(x, "") for x in cols], 1):
            e = ws.cell(r, c, extra._num(t) if t else None)
            if isinstance(e.value, str) and e.value.startswith("="):
                e.data_type = "s"
    ws.freeze_panes = "B2"
    wb.save(out)
    return out


# ---------------------------------------------------------------- dấu trang, liên kết
HEAD = re.compile(r"^(CHƯƠNG|PHẦN|CHỦ ĐỀ|CHUYÊN ĐỀ|ĐỀ SỐ|ĐỀ KIỂM TRA|ĐÁP ÁN|MỤC LỤC|PHỤ LỤC)\b", re.I)
SUB = re.compile(r"^(BÀI|TIẾT|DẠNG|§)\s*\d+|^[IVX]{1,5}[.)]\s+\S|^[A-H]\.\s+[A-ZĐÀ-Ỹ]{2}", re.I)
Q = re.compile(r"^CÂU\s*\d+", re.I)


def auto_marks(doc, names=True, big=True, questions=False):
    got = []
    doc = fitz.open(stream=doc.tobytes(), filetype="pdf")         # bản nháp: bỏ hình mờ, đầu trang, con dấu để khỏi lẫn vào mục lục
    kinds = overlay.layers(doc)
    for i in range(len(doc)):
        overlay.peel(doc, i, kinds)
        pg = doc[i]
        for a in list(pg.annots()):
            pg.delete_annot(a)
    for i in range(len(doc)):
        yield i, len(doc), f"Đang dò đề mục trang {i + 1}"
        for t, rs, size in lines_of(doc[i]):
            t = " ".join(t.split())
            if len(t) >= 3 and abs(rs[0].y0 - rs[-1].y0) < size:
                got.append((i, t, round(size * 2) / 2, rs[0].y0))
    if not got:
        return []
    import collections
    w = collections.Counter()
    for _, t, s, _ in got:
        w[s] += len(t)
    body = w.most_common(1)[0][0]
    cut = max(body * 1.16, body + 1.5)
    out = []
    for i, t, s, y in got:
        if len(t) > 110:
            continue
        if names and HEAD.match(t):
            lv = 1
        elif names and SUB.match(t) and (s >= body * 1.04 or t.upper().startswith(("BÀI", "TIẾT", "DẠNG", "§"))):
            lv = 2
        elif big and s >= cut and re.search(r"[A-Za-zÀ-ỹ]{2}", t):
            lv = 1 if s >= body * 1.45 else 2
        elif questions and Q.match(t):
            lv, t = 3, Q.match(t).group()
        else:
            continue
        if out and out[-1][2] == i + 1 and out[-1][0] == lv and lv < 3 and out[-1][3] > y - 2.2 * s:      # đề mục hai dòng
            out[-1][1] = (out[-1][1] + " " + t)[:120]
            out[-1][3] = y
            continue
        out.append([lv, t, i + 1, y])
    cur = 0
    for q in out:
        q[0] = min(q[0], cur + 1)
        cur = q[0]
    return [q[:3] for q in out]


URL = re.compile(r"(https?://|www\.)[^\s<>()“”\"']+|[\w.+-]+@[\w-]+(\.[\w-]+)+", re.I)


def auto_links(doc):
    n = 0
    for i in range(len(doc)):
        yield i, len(doc), f"Đang dò địa chỉ web trang {i + 1}"
        pg = doc[i]
        have = [l["from"] for l in pg.get_links()]
        for t, rs, _ in lines_of(pg):
            for m in URL.finditer(t):
                u = m.group().rstrip(".,;:!?)")
                r = fitz.Rect(rs[m.start()])
                for q in rs[m.start():m.start() + len(u)]:
                    r |= q
                if any(not (r & h).is_empty for h in have):
                    continue
                uri = u if u.lower().startswith("http") else ("mailto:" + u if "@" in u else "https://" + u)
                pg.insert_link({"kind": fitz.LINK_URI, "from": r, "uri": uri})
                n += 1
    return n


PRIVATE = {"Số điện thoại": r"(?<!\d)(?:\+84|0)(?:[ .\-]?\d){9}(?!\d)", "Email": r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", "Số căn cước (12 số)": r"(?<!\d)\d{12}(?!\d)"}


def find_rects(doc, pattern):
    """{trang: [khung]} các chỗ khớp biểu thức."""
    rx = re.compile(pattern, re.I)
    out = {}
    for i in range(len(doc)):
        for t, rs, _ in lines_of(doc[i]):
            for m in rx.finditer(t):
                r = fitz.Rect(rs[m.start()])
                for q in rs[m.start():m.end()]:
                    r |= q
                out.setdefault(i, []).append(r)
    return out


# ---------------------------------------------------------------- giấy mẫu
def paper(kind, w, h, n=1, q=40):
    d = fitz.open()
    C, C2 = (.72, .80, .90), (.86, .91, .96)
    for _ in range(1 if kind == "quiz" else n):
        p = d.new_page(width=w, height=h)
        if kind == "line":
            y = 72
            while y < h - 40:
                p.draw_line((36, y), (w - 36, y), color=C, width=.6)
                y += 24
            p.draw_line((76, 30), (76, h - 30), color=(.92, .6, .66), width=.8)
        elif kind == "grid":
            s = 28.35 / 2                                   # ô 5 mm, vạch đậm mỗi 4 ô
            for k in range(int((w - 20) / s) + 1):
                x = (w - int((w - 20) / s) * s) / 2 + k * s
                p.draw_line((x, 10), (x, h - 10), color=C if k % 4 == 0 else C2, width=.7 if k % 4 == 0 else .4)
            for k in range(int((h - 20) / s) + 1):
                y = 10 + k * s
                p.draw_line((10, y), (w - 10, y), color=C if k % 4 == 0 else C2, width=.7 if k % 4 == 0 else .4)
        elif kind == "dot":
            s = 14.17
            sh = p.new_shape()
            y = 24
            while y < h - 20:
                x = 24
                while x < w - 20:
                    sh.draw_circle((x, y), .7)
                    x += s
                y += s
            sh.finish(color=None, fill=(.62, .68, .76))
            sh.commit()
        elif kind == "quiz":
            quiz(p, w, h, q)
    return d


def quiz(p, w, h, q):
    """Phiếu trả lời trắc nghiệm A B C D."""
    f, b = fonts.family_file("Times New Roman"), fonts.family_file("Times New Roman", True)
    k = min(w / 595, h / 842)
    tl = lambda t, s, ff=f: font_obj(ff).text_length(t, s)
    ins = []
    t = "PHIẾU TRẢ LỜI TRẮC NGHIỆM"
    ins.append(((w - tl(t, 18 * k, b)) / 2, 56 * k, t, b, 18 * k, overlay.BUR))
    y = 92 * k
    for a, dots in (("Họ và tên: ", 46), ("Lớp: ", 46)):
        pass
    dot = lambda x0, x1, yy: p.draw_line((x0, yy + 2), (x1, yy + 2), color=(.4, .4, .4), width=.7, dashes="[1 2] 0")
    s = 12 * k
    for x, t, x1 in ((40 * k, "Họ và tên:", w * .62), (w * .64, "Lớp:", w - 40 * k)):
        ins.append((x, y, t, f, s, (0, 0, 0)))
        dot(x + tl(t, s) + 4, x1, y)
    y += 26 * k
    for x, t, x1 in ((40 * k, "Môn:", w * .40), (w * .42, "Mã đề:", w * .62), (w * .64, "Điểm:", w - 40 * k)):
        ins.append((x, y, t, f, s, (0, 0, 0)))
        dot(x + tl(t, s) + 4, x1, y)
    y += 22 * k
    cols = 1 if q <= 20 else 2 if q <= 50 else 3 if q <= 75 else 4
    rows = math.ceil(q / cols)
    top, bot = y + 12 * k, h - 40 * k
    rh = min(24 * k, (bot - top) / rows)
    cw = (w - 64 * k) / cols
    r = min(rh * .38, cw / 14)
    sh = p.new_shape()
    for j in range(q):
        c, l = divmod(j, rows)
        x, yy = 32 * k + c * cw, top + (l + .5) * rh
        t = str(j + 1)
        ins.append((x + cw * .14 - tl(t, r * 1.6, b), yy + r * .55, t, b, r * 1.6, (0, 0, 0)))
        for a, ch in enumerate("ABCD"):
            cx = x + cw * (.28 + .19 * a)
            sh.draw_circle((cx, yy), r)
            ins.append((cx - tl(ch, r * 1.2) / 2, yy + r * .42, ch, f, r * 1.2, (.35, .35, .35)))
    sh.finish(color=overlay.BUR, width=.9)
    for c in range(cols):
        sh.draw_rect(fitz.Rect(32 * k + c * cw + 2, top - 4 * k, 32 * k + (c + 1) * cw - 2, top + rows * rh + 4 * k))
    sh.finish(color=(.6, .5, .53), width=.6)
    sh.commit()
    put_texts(p, ins)


def count_words(doc):
    n = c = c2 = 0
    for i in range(len(doc)):
        yield i, len(doc), f"Đang đếm trang {i + 1}"
        for t, _, _ in lines_of(doc[i]):
            w = re.findall(r"[^\W_]+(?:[-’'][^\W_]+)*", t)
            n += len(w)
            c += len(t.strip())
            c2 += len(re.sub(r"\s", "", t))
    return n, c, c2
