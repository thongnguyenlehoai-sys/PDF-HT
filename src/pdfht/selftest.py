"""Tự kiểm tra bản đã đóng gói: PDF-HT.app/Contents/MacOS/PDF-HT --tu-kiem-tra <tệp.pdf>"""
import os
import sys
import tempfile
import traceback


def drain(g):
    try:
        while True:
            next(g)
    except StopIteration as e:
        return e.value


def run(path):
    import pymupdf as fitz
    from . import extra, overlay, more
    d = fitz.open(path)
    s = d.tobytes()
    t = tempfile.mkdtemp(prefix="pdfht_kt_")
    f = lambda n: os.path.join(t, n)
    bad = 0
    out = open(os.environ["PDFHT_KQ"], "w", encoding="utf-8") if os.environ.get("PDFHT_KQ") else sys.stdout or open(os.devnull, "w")
    soft = os.environ.get("PDFHT_KT_CANH_BAO", "").split(",")      # mục chỉ cảnh báo, không tính là hỏng

    def ocr():
        q = fitz.open()
        for pg in d:
            p = q.new_page(width=pg.rect.width, height=pg.rect.height)
            p.insert_image(p.rect, pixmap=pg.get_pixmap(dpi=200))
        n, lines = drain(extra.ocr_pages(q, range(len(q))))
        assert lines > 3, lines

    def sign():
        extra.make_identity("Người thử", "", "matkhau1", f("id.p12"))
        drain(extra.sign(s, f("ki.pdf"), f("id.p12"), "matkhau1", 0, fitz.Rect(300, 700, 500, 760), "thử"))
        r = extra.verify(f("ki.pdf"))
        assert r and r[0]["ok"] and not r[0]["changed"], r

    def word():
        from . import ops
        r = drain(ops.pdf_to_word(s, f("a.docx")))
        assert os.path.getsize(r) > 5000

    def fonts_ok():
        from . import fonts
        assert "Times New Roman" in fonts.FAMILIES and "Arial" in fonts.FAMILIES, list(fonts.FAMILIES)

    def wm():
        drain(overlay.watermark(d, [0], dict(text="THỬ", size=64, opacity=.2, angle=45, color=(.5, 0, 0), tile=False, under=False)))
    for n, g in (("OCR", ocr), ("Excel", lambda: drain(extra.to_excel(s, f("a.xlsx")))), ("PowerPoint", lambda: drain(extra.to_pptx(s, f("a.pptx")))), ("Trang web", lambda: drain(extra.to_html(s, f("a.html"), "a"))),
                 ("So sánh", lambda: drain(extra.compare(s, s, "a", "b"))), ("Kí số", sign), ("Giấy mẫu", lambda: more.paper("quiz", 595, 842, 1, 40)), ("Ghi chữ", lambda: overlay.text_src("Tiếng Việt")), ("Dấu", lambda: overlay.stamp_src("ĐÃ DUYỆT")),
                 ("Sang Word", word), ("Font máy", fonts_ok)):
        try:
            g()
            print("✓", n, file=out, flush=True)
        except Exception:
            print("⚠" if n in soft else "✗", n, file=out, flush=True)
            traceback.print_exc(file=out)
            bad += n not in soft
    out.flush()
    return bad
