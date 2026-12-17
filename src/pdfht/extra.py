"""Việc nặng bổ sung: OCR, so sánh, chuyển sang Excel/PowerPoint/HTML…, che nội dung, chữ kí số, chạy hàng loạt."""
import csv
import datetime
import difflib
import html
import io
import json
import os
import re
import statistics
import tempfile
import pymupdf as fitz
import logging
from . import nen
from . import fonts, ops, overlay
from .textmodel import TextPage, font_obj, subset_file


for _n in ("pyhanko", "pyhanko_certvalidator"):
    logging.getLogger(_n).setLevel(logging.CRITICAL + 1)


def _open(data):
    return fitz.open(stream=data, filetype="pdf")


# ---------------------------------------------------------------- OCR (bộ Vision có sẵn trong macOS, chạy ngay trên máy)
def ocr_image(png):
    """PNG → [(chữ, x0, y0, x1, y1)] toạ độ 0..1, gốc trên trái."""
    if nen.WIN:
        return nen.ocr_windows(png)
    import Vision
    from Foundation import NSData
    out = []
    req = Vision.VNRecognizeTextRequest.alloc().init()
    req.setRecognitionLevel_(0)
    req.setRecognitionLanguages_(["vi-VT", "en-US"])
    req.setUsesLanguageCorrection_(True)
    h = Vision.VNImageRequestHandler.alloc().initWithData_options_(NSData.dataWithBytes_length_(png, len(png)), None)
    ok, err = h.performRequests_error_([req], None)
    if not ok:
        raise RuntimeError(f"Bộ nhận dạng chữ của macOS báo lỗi: {err}")
    for o in req.results() or []:
        t = o.topCandidates_(1)
        if t:
            b = o.boundingBox()
            x, y, w, hh = b.origin.x, b.origin.y, b.size.width, b.size.height
            out.append((str(t[0].string()), x, 1 - y - hh, x + w, 1 - y))
    out.sort(key=lambda q: (round(q[2], 2), q[1]))
    return out


def ocr_region(doc, i, r):
    """Chữ trong vùng r (toạ độ U) của trang i: có chữ thật thì lấy, không thì nhận dạng."""
    pg = doc[i]
    t = region_text(pg, r)
    if t.strip():
        return t, False
    v = fitz.Rect(r) * pg.rotation_matrix
    v.normalize()
    k = min(4.5, 3000 / max(v.width, v.height, 1))
    pm = pg.get_pixmap(matrix=fitz.Matrix(k, k), clip=v)
    return "\n".join(q[0] for q in ocr_image(pm.tobytes("png"))), True


def region_text(pg, r):
    raw = ops.add_spaces(pg.get_text("rawdict", flags=fitz.TEXT_PRESERVE_WHITESPACE | fitz.TEXT_MEDIABOX_CLIP))
    out = []
    for b in raw["blocks"]:
        for L in b.get("lines", ()):
            s = "".join(c["c"] for q in L["spans"] for c in q["chars"]
                        if r.x0 <= (c["bbox"][0] + c["bbox"][2]) / 2 <= r.x1 and r.y0 <= (c["bbox"][1] + c["bbox"][3]) / 2 <= r.y1)
            if s.strip():
                out.append(s.strip())
    return "\n".join(out)


def ocr_pages(doc, pages, force=False):
    """Thêm lớp chữ ẩn lên trang scan để tìm, bôi đen, chép, chuyển Word được. Trả về (số trang, số dòng)."""
    res, done = {}, 0
    for k, i in enumerate(pages):
        yield k, len(pages) + 1, f"Đang nhận dạng chữ trang {i + 1}"
        pg = doc[i]
        if not force and len(pg.get_text().strip()) > 40:
            yield k + 1, len(pages) + 1, f"Trang {i + 1} đã có chữ, bỏ qua"
            continue
        r = pg.rect
        pm = pg.get_pixmap(matrix=fitz.Matrix(1, 1) * min(3.2, 4200 / max(r.width, r.height)), annots=False)
        got = ocr_image(pm.tobytes("png"))
        if got:
            res[i] = got
    if not res:
        return 0, 0
    yield len(pages), len(pages) + 1, "Đang ghi lớp chữ vào tệp"
    path = fonts.family_file("Arial")
    fo = font_obj(path)
    tag, file = subset_file(path, set("".join(q[0] for g in res.values() for q in g)))
    n = 0
    for i, got in res.items():
        overlay.peel(doc, i, {"OCR"})
        W, H = doc[i].rect.width, doc[i].rect.height
        d, p = overlay.new_src(W, H)
        for t, x0, y0, x1, y1 in got:
            x0, x1, y0, y1 = x0 * W, x1 * W, y0 * H, y1 * H
            sz = max(4, (y1 - y0) * .82)
            tw = fo.text_length(t, sz) or 1
            o = fitz.Point(x0, y1 - .2 * (y1 - y0))
            p.insert_text(o, t, fontsize=sz, fontname=tag, fontfile=file, render_mode=3, morph=(o, fitz.Matrix(max(.2, (x1 - x0) / tw), 1)))
            n += 1
        overlay.lay(doc, i, d, "OCR")
    return len(res), n


# ---------------------------------------------------------------- so sánh hai tệp
def _words(pg):
    return [(fitz.Rect(w[:4]) * pg.rotation_matrix, w[4]) for w in pg.get_text("words", sort=False)]


def _align(a, b):
    """Ghép cặp trang của hai tệp (có thể thừa/thiếu trang)."""
    A, B = [set(w for _, w in x) for x in a], [set(w for _, w in x) for x in b]
    n, m = len(A), len(B)
    if n == m or n * m > 90000:
        return [(i if i < n else None, i if i < m else None) for i in range(max(n, m))]
    sim = lambda x, y: (len(x & y) / len(x | y)) if x | y else .5
    S = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            S[i][j] = max(S[i + 1][j], S[i][j + 1], S[i + 1][j + 1] + sim(A[i], B[j]))
    out, i, j = [], 0, 0
    while i < n or j < m:
        if i < n and j < m and S[i][j] == S[i + 1][j + 1] + sim(A[i], B[j]):
            out.append((i, j))
            i, j = i + 1, j + 1
        elif j >= m or (i < n and S[i][j] == S[i + 1][j]):
            out.append((i, None))
            i += 1
        else:
            out.append((None, j))
            j += 1
    return out


def _pixdiff(pa, pb):
    """Vùng khác nhau về hình (toạ độ như đang nhìn)."""
    import cv2
    import numpy as np
    if abs(pa.rect.width - pb.rect.width) > 2 or abs(pa.rect.height - pb.rect.height) > 2:
        return []
    k = 100 / 72
    g = []
    for p in (pa, pb):
        pm = p.get_pixmap(matrix=fitz.Matrix(k, k), colorspace=fitz.csGRAY)
        g.append(np.frombuffer(pm.samples, np.uint8).reshape(pm.height, pm.stride)[:, :pm.width])
    h, w = min(x.shape[0] for x in g), min(x.shape[1] for x in g)
    d = cv2.absdiff(cv2.GaussianBlur(g[0][:h, :w], (3, 3), 0), cv2.GaussianBlur(g[1][:h, :w], (3, 3), 0))
    m = cv2.dilate((d > 60).astype(np.uint8), np.ones((9, 13), np.uint8))
    n, _, st, _ = cv2.connectedComponentsWithStats(m)
    return [fitz.Rect(x / k, y / k, (x + ww) / k, (y + hh) / k) for x, y, ww, hh, ar in st[1:] if ar > 60][:200]


def compare(da, db, na, nb):
    """Tạo PDF đặt hai tệp cạnh nhau, tô đỏ phần bị bỏ, tô xanh phần thêm. Trả về (bytes, số chỗ khác, số trang khác)."""
    A, B = _open(da), _open(db)
    wa, wb = [], []
    for nm, D, W in ((na, A, wa), (nb, B, wb)):
        for i in range(len(D)):
            yield 0, 0, f"Đang đọc “{nm}” trang {i + 1}"
            W.append(_words(D[i]))
    pairs = _align(wa, wb)
    out = fitz.open()
    path, pathb = fonts.family_file("Arial"), fonts.family_file("Arial", True)
    RED, GREEN, TOP = (.85, .1, .15), (.05, .55, .25), 30
    cuts = diffpages = 0
    for k, (i, j) in enumerate(pairs):
        yield k, len(pairs), f"Đang so trang {k + 1}/{len(pairs)}"
        ra = A[i].rect if i is not None else B[j].rect
        rb = B[j].rect if j is not None else ra
        W, H = ra.width + rb.width + 12, max(ra.height, rb.height) + TOP
        p = out.new_page(width=W, height=H)
        ba, bb = fitz.Rect(0, TOP, ra.width, TOP + ra.height), fitz.Rect(ra.width + 12, TOP, W, TOP + rb.height)
        if i is not None:
            p.show_pdf_page(ba, A, i)
        if j is not None:
            p.show_pdf_page(bb, B, j)
        red, green = [], []
        if i is not None and j is not None:
            sa, sb = [w for _, w in wa[i]], [w for _, w in wb[j]]
            if sa != sb:
                for op, a0, a1, b0, b1 in difflib.SequenceMatcher(None, sa, sb, autojunk=False).get_opcodes():
                    if op != "equal":
                        red += [r for r, _ in wa[i][a0:a1]]
                        green += [r for r, _ in wb[j][b0:b1]]
                        cuts += 1
            px = _pixdiff(A[i], B[j]) if sa == sb else []
            cuts += len(px)
            red += px
            green += px
        else:
            (red if i is not None else green).append(fitz.Rect(0, 0, ra.width, ra.height))
            cuts += 1
        for rs, o, c in ((red, ba, RED), (green, bb, GREEN)):
            for r in rs:
                p.draw_rect(fitz.Rect(r.x0 + o.x0 - 1, r.y0 + o.y0 - .5, r.x1 + o.x0 + 1, r.y1 + o.y0 + .5), color=None, fill=c, fill_opacity=.26)
        p.draw_rect(fitz.Rect(0, 0, W, TOP), color=None, fill=overlay.BUR)
        p.draw_rect(fitz.Rect(ra.width, TOP, ra.width + 12, H), color=None, fill=overlay.BUR)
        st = "Giống nhau" if not red and not green else "Có khác biệt"
        diffpages += bool(red or green)
        from .textmodel import put_texts
        def cut(t, w):
            while len(t) > 8 and font_obj(path).text_length(t, 10) > w:
                t = t[:-2]
            return t
        put_texts(p, [(12, 19, cut(f"CŨ: {na} — trang {i + 1}" if i is not None else "CŨ: (không có trang này)", ra.width - 110), path, 10, (1, 1, 1)),
                      (ra.width + 22, 19, cut(f"MỚI: {nb} — trang {j + 1}" if j is not None else "MỚI: (không có trang này)", rb.width - 110), path, 10, (1, 1, 1)),
                      (W - 92, 19, st, pathb, 10, (.98, .85, .5))])
    return out.tobytes(garbage=3, deflate=True), cuts, diffpages


# ---------------------------------------------------------------- bảng → Excel, CSV
def page_chars(pg):
    raw = ops.add_spaces(pg.get_text("rawdict", flags=fitz.TEXT_PRESERVE_WHITESPACE | fitz.TEXT_MEDIABOX_CLIP))
    return [[(c["c"], (c["bbox"][0] + c["bbox"][2]) / 2, (c["bbox"][1] + c["bbox"][3]) / 2) for s in L["spans"] for c in s["chars"]]
            for b in raw["blocks"] for L in b.get("lines", ())]


def tables_of(pg):
    """[[['ô', …], …], …] các bảng có đường kẻ trên trang."""
    try:
        found = pg.find_tables().tables
    except Exception:
        return []
    lines = page_chars(pg)
    out = []
    for t in found:
        rows = []
        for r in t.rows:
            row = []
            for c in r.cells:
                if not c:
                    row.append("")
                    continue
                got = ["".join(ch for ch, x, y in L if c[0] <= x <= c[2] and c[1] <= y <= c[3]).strip() for L in lines]
                row.append("\n".join(g for g in got if g))
            rows.append(row)
        if rows and len(rows) * len(rows[0]) >= 2 and any(x for q in rows for x in q):
            out.append(rows)
    return out


def _num(s):
    """Chuỗi số → số (8,5 → 8.5); giữ nguyên mã có số 0 đứng đầu và số quá dài."""
    t = s.strip()
    if re.fullmatch(r"-?(0|[1-9]\d{0,2})([.,]\d+)?|-?[1-9]\d{0,13}([.,]\d{1,2})?", t) and not re.fullmatch(r"-?\d{1,3}\.\d{3}", t):
        v = float(t.replace(",", "."))
        return int(v) if v == int(v) and "," not in t and "." not in t else v
    return s


def to_excel(data, out, as_csv=False):
    d = _open(data)
    got, plain = [], []
    for i in range(len(d)):
        yield i, len(d), f"Đang dò bảng trang {i + 1}"
        for k, t in enumerate(tables_of(d[i])):
            got.append((f"Trang {i + 1}" + (f" ({k + 1})" if k else ""), t))
        plain.append((f"Trang {i + 1}", [[x] for x in ops.page_text(d[i]).split("\n") if x.strip()]))
    note = f"Đã tìm thấy {len(got)} bảng." if got else "Không thấy bảng có đường kẻ; đã xuất từng dòng chữ."
    yield len(d), len(d), note
    sheets = got or plain
    if as_csv:
        with open(out, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            for k, (_, rows) in enumerate(sheets):
                if k:
                    w.writerow([])
                w.writerows(rows)
        return out
    import openpyxl
    from openpyxl.styles import Font, Alignment, Border, Side, PatternFill
    from openpyxl.utils import get_column_letter
    from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    thin = Border(*[Side(style="thin", color="C9A3AD")] * 4)
    for name, rows in sheets:
        ws = wb.create_sheet(name[:31])
        for r, row in enumerate(rows, 1):
            for c, v in enumerate(row, 1):
                v = ILLEGAL_CHARACTERS_RE.sub("", v)
                cell = ws.cell(r, c, _num(v) if v else None)
                if isinstance(cell.value, str) and cell.value.startswith("="):
                    cell.data_type = "s"          # không để chữ trong PDF thành công thức Excel
                cell.alignment = Alignment(wrap_text=True, vertical="center")
                if got:
                    cell.border = thin
                    if r == 1:
                        cell.font, cell.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="7B1230")
        for c in range(1, max((len(q) for q in rows), default=1) + 1):
            ws.column_dimensions[get_column_letter(c)].width = min(60, max([8] + [max(len(x) for x in q[c - 1].split("\n")) + 3 for q in rows if len(q) >= c and q[c - 1]]))
    if not wb.sheetnames:
        wb.create_sheet("Trang 1")
    wb.save(out)
    return out


# ---------------------------------------------------------------- PowerPoint
def to_pptx(data, out, editable=True):
    """Mỗi trang một slide. editable: chữ thường thành hộp chữ sửa được; công thức, hình giữ nguyên dạng ảnh nền."""
    from pptx import Presentation
    from pptx.util import Pt, Emu
    from pptx.dml.color import RGBColor
    from .wordout import family
    d = _open(data)
    pr = Presentation()
    W0, H0 = d[0].rect.width, d[0].rect.height
    pr.slide_width, pr.slide_height = Pt(W0), Pt(H0)
    blank = pr.slide_layouts[6]
    for i in range(len(d)):
        yield i, len(d), f"Đang dựng slide {i + 1}"
        s = pr.slides.add_slide(blank)
        r = d[i].rect
        k = min(W0 / r.width, H0 / r.height)
        ox, oy = (W0 - r.width * k) / 2, (H0 - r.height * k) / 2
        boxes, pg = [], d[i]
        if editable and not d[i].rotation:
            try:
                one = fitz.open()
                one.insert_pdf(d, from_page=i, to_page=i)
                tp = TextPage(one, one[0])
                tp.prepare()
                for q in tp.paras:
                    if q.editable and not any(t.math for t in q.toks) and q.text.strip():
                        boxes.append(([[(t.ch, t.size, t.bold, t.italic, t.rgb, family(t)) for t in row.toks] for row in q.rows], fitz.Rect(q.rect),
                                      [row.y for row in q.rows]))
                        tp.transform_para(q, delete=True)
                tp.finish()
                pg = fitz.open("pdf", one.tobytes())[0] if False else one[0]
            except Exception:
                boxes, pg = [], d[i]
        pm = pg.get_pixmap(dpi=180)
        s.shapes.add_picture(io.BytesIO(pm.tobytes("png")), Pt(ox), Pt(oy), Pt(r.width * k), Pt(r.height * k))
        for rows, q, ys in boxes:
            tb = s.shapes.add_textbox(Pt(ox + q.x0 * k), Pt(oy + q.y0 * k), Pt(q.width * k + 8), Pt(q.height * k))
            tf = tb.text_frame
            tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = Emu(0)
            tf.word_wrap = False
            for a, toks in enumerate(rows):
                p = tf.paragraphs[0] if a == 0 else tf.add_paragraph()
                if len(ys) > 1:
                    p.line_spacing = Pt(max(4, round((ys[-1] - ys[0]) / (len(ys) - 1) * k, 1)))
                b = 0
                while b < len(toks):
                    st, t = toks[b][1:], ""
                    while b < len(toks) and (toks[b][1:] == st or not toks[b][0].strip()):
                        t += toks[b][0]
                        b += 1
                    run = p.add_run()
                    run.text = re.sub(r"[\x00-\x08\x0b-\x1f]", "", t)
                    f = run.font
                    f.size, f.bold, f.italic, f.name = Pt(max(1, round(st[0] * k, 1))), st[1], st[2], st[4]
                    f.color.rgb = RGBColor(*(int(x * 255) for x in st[3]))
    yield len(d), len(d), "Đang lưu tệp PowerPoint"
    pr.save(out)
    return out


# ---------------------------------------------------------------- HTML, Markdown, JSON, RTF
def to_html(data, out, title):
    d = _open(data)
    with open(out, "w", encoding="utf-8") as f:
        f.write(f"<!DOCTYPE html><html lang='vi'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width'><title>{html.escape(title)}</title><style>"
                "body{margin:0;background:#EBDCE0}img{display:block;margin:16px auto;width:min(960px,96vw);background:#fff;box-shadow:0 2px 12px #5A0B2233}</style></head><body>")
        import base64
        for i in range(len(d)):
            yield i, len(d), f"Đang xuất trang {i + 1}"
            svg = d[i].get_svg_image(text_as_path=True)
            f.write(f"<img alt='Trang {i + 1}' src='data:image/svg+xml;base64,{base64.b64encode(svg.encode()).decode()}'>\n")
        f.write("</body></html>")
    return out


def _paras(d, i):
    for q in TextPage(d, d[i], light=True).paras:
        t = [x for x in q.toks if not x.space]
        if t:
            rows = [" ".join(r.text.split()) for r in q.rows]
            yield dict(text=" ".join(rows), rows=rows, size=round(statistics.median(x.size for x in t), 1), bold=sum(x.bold for x in t) > len(t) / 2,
                       italic=sum(x.italic for x in t) > len(t) / 2, bbox=[round(v, 1) for v in q.rect])


def to_markdown(data, out):
    d = _open(data)
    pages = []
    for i in range(len(d)):
        yield i, len(d), f"Đang đọc trang {i + 1}"
        pages.append((list(_paras(d, i)), tables_of(d[i])))
    sizes = [q["size"] for p, _ in pages for q in p for _ in q["text"][:200]]
    body = statistics.median(sizes) if sizes else 12
    with open(out, "w", encoding="utf-8") as f:
        for i, (ps, ts) in enumerate(pages):
            for q in ps:
                t = q["text"]
                if q["size"] > 1.18 * body and len(t) < 160:
                    t = ("# " if q["size"] > 1.6 * body else "## ") + t
                elif q["bold"] and len(t) < 160:
                    t = f"**{t}**"
                f.write(re.sub(r"^[•●▪]\s*", "- ", t) + "\n\n")
            for t in ts:
                f.write("| " + " | ".join(x.replace("\n", " ").replace("|", "\\|") for x in t[0]) + " |\n|" + "---|" * len(t[0]) + "\n")
                for r in t[1:]:
                    f.write("| " + " | ".join(x.replace("\n", " ").replace("|", "\\|") for x in r) + " |\n")
                f.write("\n")
            f.write("---\n\n" if i + 1 < len(pages) else "")
    return out


def to_json(data, out, title):
    d = _open(data)
    pages = []
    for i in range(len(d)):
        yield i, len(d), f"Đang đọc trang {i + 1}"
        ps = list(_paras(d, i))
        for q in ps:
            q.pop("rows")
        pages.append(dict(page=i + 1, width=round(d[i].rect.width, 1), height=round(d[i].rect.height, 1), paragraphs=ps, tables=tables_of(d[i])))
    with open(out, "w", encoding="utf-8") as f:
        json.dump(dict(title=title, pages=pages), f, ensure_ascii=False, indent=1)
    return out


def to_rtf(data, out):
    tmp = os.path.join(tempfile.mkdtemp(prefix="pdfht_"), "tam.docx")
    yield from ops.pdf_to_word(data, tmp)
    if nen.has_office("Word"):
        for _ in ops.office_to_pdf(tmp, out, rtf=True):
            yield 0, 0, "Đang nhờ Word lưu thành RTF…"
    elif nen.WIN:
        raise RuntimeError("Cần có Microsoft Word trong máy để lưu thành RTF.")
    else:
        import subprocess
        yield 0, 0, "Đang lưu thành RTF (không kèm hình)…"
        subprocess.run(["textutil", "-convert", "rtf", tmp, "-output", out], check=True)
    return out


def images_of(data, folder, base, least=32):
    """Lưu các ảnh nằm trong PDF."""
    d = _open(data)
    seen, outs = set(), []
    for i in range(len(d)):
        yield i, len(d), f"Đang lấy ảnh trang {i + 1}"
        for im in d[i].get_images(full=True):
            x, sm = im[0], im[1]
            if x in seen or min(im[2], im[3]) < least:
                continue
            seen.add(x)
            name = os.path.join(folder, f"{base} - ảnh {len(outs) + 1:02d} (trang {i + 1})")
            try:
                e = d.extract_image(x)
                if not sm and e["ext"] in ("jpeg", "jpg", "png") and e.get("colorspace", 3) < 4:
                    p = ops.uniq(name + "." + e["ext"].replace("jpeg", "jpg"))
                    with open(p, "wb") as f:
                        f.write(e["image"])
                else:
                    pm = fitz.Pixmap(d, x)
                    if pm.colorspace and pm.colorspace.n > 3:
                        pm = fitz.Pixmap(fitz.csRGB, pm)
                    if sm:
                        pm = fitz.Pixmap(fitz.Pixmap(pm, 0) if pm.alpha else pm, fitz.Pixmap(d, sm))
                    p = ops.uniq(name + ".png")
                    pm.save(p)
                outs.append(p)
            except Exception as ex:
                yield i, len(d), f"Bỏ qua một ảnh lỗi ở trang {i + 1}: {ex}"
    if not outs:
        raise RuntimeError("Tệp này không có ảnh nhúng (hình vẽ dạng nét không tính là ảnh).")
    return outs


# ---------------------------------------------------------------- che nội dung
def redact_marks(doc):
    return [(i, a.xref) for i in range(len(doc)) for pg in [doc[i]] for a in pg.annots(types=[fitz.PDF_ANNOT_REDACT])]


def add_redact(doc, i, rects, color=(0, 0, 0)):
    pg = doc[i]
    for r in rects:
        a = pg.add_redact_annot(fitz.Rect(r), fill=color, cross_out=False)
        a.set_info(title="PDF-HT")


def apply_redact(doc):
    """Xoá hẳn nội dung dưới các vùng đã đánh dấu. Trả về danh sách trang."""
    pages = sorted({i for i, _ in redact_marks(doc)})
    for k, i in enumerate(pages):
        yield k, len(pages), f"Đang xoá nội dung bị che ở trang {i + 1}"
        pg = doc[i]
        rs = [fitz.Rect(a.rect) for a in pg.annots(types=[fitz.PDF_ANNOT_REDACT])]
        # chú thích, ô biểu mẫu nằm dưới vùng che cũng phải bỏ
        for a in [a.xref for a in pg.annots() if a.type[0] != fitz.PDF_ANNOT_REDACT and any(r.intersects(a.rect) for r in rs)]:
            pg.delete_annot(pg.load_annot(a))
        for w in [w for w in pg.widgets() if any(r.intersects(w.rect) for r in rs)]:
            pg.delete_widget(w)
        pg.apply_redactions(images=fitz.PDF_REDACT_IMAGE_PIXELS, graphics=fitz.PDF_REDACT_LINE_ART_REMOVE_IF_COVERED, text=fitz.PDF_REDACT_TEXT_REMOVE)
    return pages


# ---------------------------------------------------------------- chữ kí số
ID_FILE = os.path.join(fonts.SUPPORT, "chu-ki-so.p12")


def make_identity(name, org, password, path=None):
    """Tạo chứng thư tự kí (RSA 2048, 5 năm), lưu dạng .p12 có mật khẩu."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.hazmat.primitives.serialization import pkcs12
    from cryptography.x509.oid import NameOID
    path = path or ID_FILE
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    at = [x509.NameAttribute(NameOID.COMMON_NAME, name)] + ([x509.NameAttribute(NameOID.ORGANIZATION_NAME, org)] if org else [])
    nm = x509.Name(at)
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(nm).issuer_name(nm).public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(now - datetime.timedelta(days=1)).not_valid_after(now + datetime.timedelta(days=1826))
            .add_extension(x509.KeyUsage(True, True, False, False, False, False, False, False, False), critical=True)
            .sign(key, hashes.SHA256()))
    b = pkcs12.serialize_key_and_certificates(name.encode(), key, cert, None, serialization.BestAvailableEncryption(password.encode()))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(b)
    return path


def load_identity(path, password):
    """Trả về (signer, tên người kí). Sai mật khẩu → ValueError."""
    from pyhanko.sign import signers
    s = signers.SimpleSigner.load_pkcs12(path, passphrase=password.encode())
    if s is None:
        raise ValueError("Sai mật khẩu hoặc tệp chữ kí số bị hỏng.")
    return s, s.signing_cert.subject.native.get("common_name", "")


def sign(data, out, p12, password, page=0, rect=None, reason=""):
    """rect (toạ độ U) = khung hiện chữ kí; None = kí ẩn."""
    from pyhanko.pdf_utils.incremental_writer import IncrementalPdfFileWriter
    from pyhanko.sign import signers, fields
    from pyhanko import stamp
    yield 0, 3, "Đang mở chứng thư"
    signer, name = load_identity(p12, password)
    yield 1, 3, "Đang chuẩn bị tệp"
    d = _open(data)
    buf = io.BytesIO(d.tobytes(garbage=3, deflate=True))
    k = len(list(d[page].widgets())) + 1
    field = f"ChuKiSo{page + 1}_{k}_{datetime.datetime.now():%H%M%S}"
    style, box = None, None
    tmp = tempfile.mkdtemp(prefix="pdfht_")
    if rect is not None:
        pg = d[page]
        q = fitz.Rect(rect) * ~pg.transformation_matrix
        q.normalize()
        box = tuple(round(v, 2) for v in (q.x0, q.y0, q.x1, q.y1))
        src = sign_look(name, reason, rect.width, rect.height)
        f = os.path.join(tmp, "dau.pdf")
        overlay.turned(src, pg.rotation).save(f)
        style = stamp.StaticStampStyle.from_pdf_file(f, border_width=0, background_opacity=1.0)
    w = IncrementalPdfFileWriter(buf, strict=False)
    fields.append_signature_field(w, fields.SigFieldSpec(field, on_page=page, box=box))
    yield 2, 3, f"Đang kí với tên “{name}”"
    meta = signers.PdfSignatureMetadata(field_name=field, name=name, reason=reason or None)
    t = out + ".pdfht.tmp"
    try:
        with open(t, "wb") as f:
            signers.PdfSigner(meta, signer=signer, stamp_style=style).sign_pdf(w, output=f)
        os.replace(t, out)
    finally:
        if os.path.exists(t):
            os.remove(t)
    return out


def sign_look(name, reason, W, H):
    d, p = overlay.new_src(W, H)
    p.draw_rect(p.rect + (1, 1, -1, -1), color=overlay.BUR, width=1.2, radius=min(.12, 6 / max(1, min(W, H))))
    a, b = fonts.family_file("Arial", True), fonts.family_file("Arial")
    rows = [("Đã kí số bởi", b, .7), (name, a, 1.1), (f"Ngày {datetime.datetime.now():%d/%m/%Y %H:%M}", b, .7)] + ([(reason, b, .7)] if reason else [])
    tot = sum(q[2] * 1.3 for q in rows)
    sz = min((H - 8) / tot, min((W - 16) / max(1e-6, font_obj(f).text_length(t, 1) * k) for t, f, k in rows))
    y = (H - sz * tot) / 2
    ins = []
    for t, f, k in rows:
        y += sz * k * 1.3
        ins.append((8, y - sz * k * .3, t, f, sz * k, overlay.BUR if f == a else (.2, .2, .2)))
    from .textmodel import put_texts
    put_texts(p, ins)
    return d


def verify(path):
    """[(tên, thời điểm, nguyên vẹn?, phủ toàn tệp?, tin cậy?)]"""
    from pyhanko.pdf_utils.reader import PdfFileReader
    from pyhanko.sign.validation import validate_pdf_signature
    from pyhanko_certvalidator import ValidationContext
    out = []
    with open(path, "rb") as f:
        r = PdfFileReader(f, strict=False)
        for s in r.embedded_signatures:
            try:
                st = validate_pdf_signature(s, ValidationContext(allow_fetching=False))
                nm = s.signer_cert.subject.native
                out.append(dict(name=nm.get("common_name", "?"), org=nm.get("organization_name", ""), when=s.self_reported_timestamp, ok=st.intact and st.valid,
                                whole="ENTIRE_FILE" in str(st.coverage), changed=not st.bottom_line and "ENTIRE_FILE" not in str(st.coverage), trusted=bool(st.trusted), error=""))
            except Exception as ex:
                out.append(dict(name="?", org="", when=None, ok=False, whole=False, changed=True, trusted=False, error=str(ex)))
    return out


# ---------------------------------------------------------------- hàng loạt
BATCH = [("PDF → Word", "word"), ("PDF → Excel (bảng)", "excel"), ("PDF → PowerPoint", "pptx"), ("PDF → Ảnh từng trang", "img"), ("PDF → Chữ", "txt"),
         ("Nhận dạng chữ bản scan (OCR)", "ocr"), ("Nén tệp", "compress"), ("Đóng hình mờ", "mark"), ("Đánh số trang", "number"), ("Đặt mật khẩu mở tệp", "lock"), ("Xoay trang 90°", "rotate")]


def batch(files, kind, folder, arg=""):
    outs, errs = [], []
    n = len(files)
    for k, f in enumerate(files):
        nm = os.path.basename(f)
        base = os.path.splitext(nm)[0]
        to = folder or os.path.dirname(f)
        yield k, n, f"Đang xử lí “{nm}”"
        try:
            d = yield from ops.load(f, k, n)
            data = d.tobytes(encryption=fitz.PDF_ENCRYPT_NONE)
            pages = list(range(len(d)))

            def run(g):
                try:
                    while True:
                        a, b, m = next(g)
                        yield k + (min(.98, a / b) if b > 0 else .5), n, f"{nm}: {m}"
                except StopIteration as s:
                    return s.value
            path = lambda ext, suf="": ops.uniq(os.path.join(to, base + suf + ext))
            if kind == "word":
                r = yield from run(ops.pdf_to_word(data, path(".docx")))
            elif kind == "excel":
                r = yield from run(to_excel(data, path(".xlsx")))
            elif kind == "pptx":
                r = yield from run(to_pptx(data, path(".pptx")))
            elif kind == "img":
                sub = ops.uniq(os.path.join(to, base + " - ảnh"))
                os.makedirs(sub)
                yield from run(ops.pdf_to_images(data, sub, base, 200, "png"))
                r = sub
            elif kind == "txt":
                r = yield from run(ops.pdf_to_text(data, path(".txt")))
            elif kind == "compress":
                r = yield from run(ops.compress(data, path(".pdf", " - nén")))
            else:
                suf = {"ocr": " - OCR", "mark": " - hình mờ", "number": " - đánh số", "lock": " - có mật khẩu", "rotate": " - xoay"}[kind]
                r, kw = path(".pdf", suf), {}
                if kind == "ocr":
                    yield from run(ocr_pages(d, pages))
                elif kind == "mark":
                    yield from run(overlay.watermark(d, pages, dict(text=arg, size=64, color=overlay.BUR, opacity=.14, angle=45, tile=False, under=False)))
                elif kind == "number":
                    yield from run(overlay.head_foot(d, pages, dict(cells=dict(bc="Trang {n}/{N}"), size=11, color=(0, 0, 0))))
                elif kind == "rotate":
                    for i in pages:
                        d[i].set_rotation((d[i].rotation + 90) % 360)
                else:
                    kw = dict(encryption=fitz.PDF_ENCRYPT_AES_256, user_pw=arg, owner_pw=arg)
                d.save(r, garbage=3, deflate=True, **kw)
            outs.append(r)
            yield k + 1, n, f"✓ Xong “{nm}” → “{os.path.basename(r)}”"
        except Exception as ex:
            errs.append(f"{nm}: {ex}")
            yield k + 1, n, f"✗ Lỗi “{nm}”: {ex}"
    if errs and not outs:
        raise RuntimeError("\n".join(errs[:3]))
    return outs
