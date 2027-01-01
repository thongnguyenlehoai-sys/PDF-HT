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

    def giao_dien():
        """Ô tích phải thấy dấu ✓, nút tròn phải thấy chấm (từng mất trên Windows); hộp thoại in và đồng hồ dựng được."""
        from PySide6.QtWidgets import QApplication, QCheckBox, QRadioButton, QComboBox
        from . import theme
        app = QApplication.instance() or QApplication(["PDF-HT"])
        theme.apply(app)

        def dam(w):
            w.resize(w.sizeHint())
            im = w.grab().toImage()
            return sum(im.pixelColor(x, y).lightness() < 110 for x in range(min(im.width(), im.height() * 2)) for y in range(im.height()))
        for K in (QCheckBox, QRadioButton):
            a, b = K(), K()
            b.setChecked(True)
            a, b = dam(a), dam(b)
            assert b > a + 15, (K.__name__, a, b)
        c = QComboBox()
        c.resize(120, 34)
        im = c.grab().toImage()
        k = im.width() / 120
        assert any(im.pixelColor(x, y).lightness() < 110 for x in range(int(95 * k), int(114 * k)) for y in range(int(8 * k), int(26 * k))), "mất mũi tên"
        from .document import Document
        from .printing import PrintDialog
        p = PrintDialog(None, Document(fitz.open("pdf", s), None, "thu.pdf"), 0)
        p._preview()
        assert p.simple(p.opts()) and "%" in p.info.text()
        from . import dongho
        h = dongho.DongHo()
        h.dat(3723)
        h.bat()
        h.dung()
        assert dongho.doc_gio(h.left) == "1:02:03"

    def chup_man_hinh():
        """Chụp vùng trên Windows: phủ cả màn hình, kéo một khung, ảnh phải vào bộ nhớ tạm đúng cỡ."""
        from PySide6.QtCore import QPointF, QEvent, Qt
        from PySide6.QtGui import QMouseEvent, QGuiApplication
        from PySide6.QtWidgets import QApplication, QMainWindow
        from . import chup

        class Gia(QMainWindow):
            view = lambda self: None
            say = lambda self, t: None
        w = Gia()
        w.resize(500, 300)
        w.show()
        QApplication.processEvents()
        c = chup.Chup(w, True)
        o = c.phu[0]
        assert o.isWindow() and o.width() == o.screen().geometry().width(), "không phủ hết màn hình"
        B, N = Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton
        for t, x, y, b in ((QEvent.Type.MouseButtonPress, 20, 20, B), (QEvent.Type.MouseMove, 220, 120, B), (QEvent.Type.MouseButtonRelease, 220, 120, N)):
            QApplication.sendEvent(o, QMouseEvent(t, QPointF(x, y), QPointF(o.mapToGlobal(QPointF(x, y))), B if t != QEvent.Type.MouseMove else N, b, Qt.KeyboardModifier.NoModifier))
        im = QGuiApplication.clipboard().image()
        k = o.anh.width() / o.width()
        assert abs(im.width() - 200 * k) < 2 and abs(im.height() - 100 * k) < 2, (im.width(), im.height(), k)
        assert chup.Bao.hien is not None and chup.Bao.hien.isVisible(), "không có thông báo"

    def o_viet():
        from . import oli
        z = fitz.open()
        p = z.new_page()
        p.insert_text((60, 100), "Bai 1")
        for k in oli.KIEU:
            assert oli.tu_ke(p, (300, 400), k, 10 * oli.MM, "xanh") > 15, k
            a = next(p.annots())
            assert oli.doc_ts(z, a.xref)[0] == k
            assert len(set(p.get_pixmap(annots=True).samples)) > 5, "không thấy nét"
            p.delete_annot(a)

    from . import nen
    for n, g in (("OCR", ocr), ("Excel", lambda: drain(extra.to_excel(s, f("a.xlsx")))), ("PowerPoint", lambda: drain(extra.to_pptx(s, f("a.pptx")))), ("Trang web", lambda: drain(extra.to_html(s, f("a.html"), "a"))),
                 ("So sánh", lambda: drain(extra.compare(s, s, "a", "b"))), ("Kí số", sign), ("Giấy mẫu", lambda: more.paper("quiz", 595, 842, 1, 40)), ("Ghi chữ", lambda: overlay.text_src("Tiếng Việt")), ("Dấu", lambda: overlay.stamp_src("ĐÃ DUYỆT")),
                 ("Sang Word", word), ("Font máy", fonts_ok), ("Giao diện", giao_dien), ("Ô viết", o_viet)) + ((("Chụp màn hình", chup_man_hinh),) if nen.WIN else ()):
        try:
            g()
            print("✓", n, file=out, flush=True)
        except Exception:
            print("⚠" if n in soft else "✗", n, file=out, flush=True)
            traceback.print_exc(file=out)
            bad += n not in soft
    out.flush()
    return bad
