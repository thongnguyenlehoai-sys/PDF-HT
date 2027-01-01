"""Các lệnh bổ sung của cửa sổ chính (chú thích, trang, biểu mẫu, chuyển đổi, bảo vệ, tiện ích)."""
import datetime
import math
import os
import subprocess
import tempfile
import pymupdf as fitz
from PySide6.QtCore import Qt, QTimer, QPointF
from PySide6.QtGui import QGuiApplication, QImage, QColor
from PySide6.QtWidgets import QFileDialog, QMessageBox, QMenu, QInputDialog, QLineEdit, QComboBox, QCheckBox, QApplication
from . import ops, fonts, annots, overlay, extra, more, oli
from . import dialogs as D
from . import dlg2 as G
from .document import Document, IMG, open_any
from .progress import run_task
from .printing import PrintDialog

TIPS = {"oli": "Kéo một khung để kẻ, hoặc bấm một cái vào chỗ trống để tự kẻ đầy. Kẻ xong viết được ngay.", "link": "Kéo một khung quanh chỗ muốn gắn liên kết.", "redact": "Kéo khung quanh phần cần che. Xong bấm “Xoá hẳn” ở thẻ Bảo vệ.", "white": "Kéo khung quanh phần muốn phủ trắng.",
        "region": "Kéo khung quanh phần cần lấy chữ.", "area": "Kéo khung quanh vùng cần tô sáng.", "sign": "Kéo khung chỗ hiện chữ kí số.",
        "measure": "Kéo từ điểm đầu tới điểm cuối để đo. Giữ ⇧ để đo ngang hoặc dọc.", "callout": "Kéo từ chỗ cần chỉ tới chỗ đặt lời chú, rồi gõ chữ.",
        "place": "Bấm vào trang để đặt. Nhấn Esc khi xong."}


class Feat:
    # ------------------------------------------------------------------ dùng chung
    def feat_init(self):
        self._placer = None
        self.last_radio = ""
        self.reader = self.loupe = None
        self.scale = 1.0
        self.asc = QTimer(self)
        self.asc.setInterval(30)
        self.asc.timeout.connect(self._autoscroll)
        self.asc_v = 1

    def hook(self, v):
        """Nối tín hiệu của một thẻ mới mở."""
        v.rectDone.connect(lambda t, i, r: self._rect(v, t, i, r))
        v.segDone.connect(lambda t, i, s: self._seg(v, t, i, s))
        v.placed.connect(lambda i, u: self._placed(v, i, u))
        v.linkMenu.connect(lambda i, l: self._edit_link(v, i, l))
        v.keViet.connect(lambda i, r, u: self._ke(v, i, r, u))
        v.keMenu.connect(lambda m, i, x: self._menu_ke(v, m, i, x))

    # ------------------------------------------------------------------ ô ly, dòng chấm để viết
    OLI_TIP = "Kẻ ô ly, dòng chấm để viết lên bảng trắng hoặc PDF đang mở (⇧⌘K)"

    def menu_oli(self):
        """Menu chọn kiểu kẻ, cỡ ô, màu; dấu ✓ cập nhật mỗi lần mở."""
        m = QMenu(self)
        ds = []
        for k, t in oli.KIEU.items():
            ds.append((m.addAction(t, lambda k=k: self.ke_o(k)), 0, k))
        m.addSeparator()
        c = m.addMenu("Cỡ ô, khoảng cách dòng")
        for o in oli.CO:
            ds.append((c.addAction(f"{o} mm" if o else "Tự động theo trang", lambda o=o: self._dat_ke(1, o)), 1, o))
        c = m.addMenu("Màu kẻ")
        for k, (t, _) in oli.MAU.items():
            ds.append((c.addAction(t, lambda k=k: self._dat_ke(2, k)), 2, k))
        m.addSeparator()
        m.addAction("Thêm trang kẻ sẵn vào sau trang này", self.trang_ke)
        m.addAction("Xoá ô viết ở trang này", self.xoa_ke)

        def moi():
            for a, n, x in ds:
                a.setCheckable(True)
                a.setChecked(self.o.ke[n] == x)
        m.aboutToShow.connect(moi)
        return m

    def chon_oli(self, b):
        """Bật menu kẻ ô từ thanh bút nổi."""
        m = self.menu_oli()
        m.aboutToHide.connect(lambda: QTimer.singleShot(0, self._sync))
        m.popup(b.mapToGlobal(b.rect().topRight()))

    def _dat_ke(self, n, x):
        self.o.ke[n] = x
        self.o.s.setValue("oli", " ".join(map(str, self.o.ke)))
        self.ke_o()

    def ke_o(self, kieu=None):
        if kieu:
            self.o.ke[0] = kieu
            self.o.s.setValue("oli", " ".join(map(str, self.o.ke)))
        if self.need():
            self.tool("oli")

    def _ke(self, v, i, r, u):
        """Kéo khung (r) hoặc chỉ bấm (r = None: tự kẻ đầy khoảng trống quanh chỗ bấm)."""
        d, pg = v.doc, v.doc.d[i]
        k, o, mau = self.o.oli(pg)
        if r is None and v.o_viet_hit(i, u):
            self.say("Chỗ này đã có ô viết. Chuột phải lên ô để đổi kiểu, cỡ ô, màu hoặc xoá.")
            return
        d.begin("Kẻ ô viết")
        try:
            n = oli.tao(pg, r, k, o, mau) if r is not None else oli.tu_ke(pg, fitz.Point(u) * pg.rotation_matrix, k, o, mau)
        except Exception as ex:
            d.abort()
            d.pagesChanged.emit(None)
            self.say(f"Chưa kẻ được: {ex}")
            return
        if not n:
            d.cancel()
            self.say("Chỗ này không đủ trống để tự kẻ. Thầy cô kéo một khung ở chỗ muốn viết, hoặc chọn cỡ ô nhỏ hơn.")
            return
        d.end([i])
        v.set_tool("pen")                                    # kẻ xong là viết được ngay
        self.say(f"Đã kẻ {n} dòng. Viết luôn bằng bút; tẩy nét bút không mất ô. Chuột phải lên ô để đổi hoặc xoá.")

    def _menu_ke(self, v, m, i, x):
        """Mục chuột phải trên một khung ô viết."""
        ts = oli.doc_ts(v.doc.d, x)
        if not ts:
            return

        def doi(**kw):
            v.sel = []
            v.doc.begin("Đổi ô viết")
            pg = v.doc.d[i]
            oli.doi(pg, pg.load_annot(x), **kw)
            v.doc.end([i])

        def muc(t, ds, cur, f):
            c = m.addMenu(t)
            for nhan, gt in ds:
                a = c.addAction(nhan, lambda gt=gt: f(gt))
                a.setCheckable(True)
                a.setChecked(gt == cur)
        muc("Kiểu kẻ", [(t, k) for k, t in oli.KIEU.items()], ts[0], lambda k: doi(kieu=k))
        muc("Cỡ ô, khoảng cách dòng", [(f"{o} mm", o) for o in oli.CO if o], round(ts[1] / oli.MM), lambda o: doi(o=o * oli.MM))
        muc("Màu kẻ", [(t, k) for k, (t, _) in oli.MAU.items()], ts[2], lambda k: doi(mau=k))
        m.addAction("Di chuyển, kéo rộng thêm (E)", lambda: self._chon_ke(v, i, x))
        m.addAction("Xoá ô viết này", lambda: (setattr(v, "sel", []), v._del_annot(i, x)))

    def _chon_ke(self, v, i, x):
        from .view import Sel
        v.set_tool("edit")
        v.sel = [Sel(i, "annot", a[2], x) for a in v.annots_of(i) if a[0] == x]
        v.selChanged.emit()
        v.viewport().update()
        self.say("Kéo để di chuyển; kéo ô vuông ở mép để thêm hoặc bớt ô. Xong bấm B để viết tiếp.")

    def trang_ke(self):
        """Chèn một trang cùng khổ, kẻ kín, ngay sau trang đang xem."""
        v = self.need()
        if not v:
            return
        r, k = v.doc.d[v.cur].rect, v.cur + 1

        def f(d):
            pg = d.new_page(k if k < len(d) else -1, width=r.width, height=r.height)
            kieu, o, mau = self.o.oli(pg)
            oli.tu_ke(pg, (r.width / 2, r.height / 2), kieu, o, mau)
        self._edit("Thêm trang kẻ sẵn", f)
        v.goto(k)
        v.set_tool("pen")

    def xoa_ke(self):
        v = self.need()
        if not v:
            return
        i = v.cur
        xs = list(v.o_viet(i))
        if not xs:
            self.say("Trang này chưa có ô viết.")
            return
        v.sel = []
        v.doc.begin("Xoá ô viết")
        for x in xs:
            v.doc.d[i].delete_annot(v.doc.d[i].load_annot(x))
        v.doc.end([i])
        self.say("Đã xoá ô viết, nét bút vẫn còn.")

    def may(self, what):
        """Thẻ hiện tại nếu tệp cho phép làm việc này."""
        v = self.need()
        if v and not v.doc.allow(what):
            QMessageBox.information(self, "PDF-HT", v.doc.why(what))
            return None
        return v

    def job(self, label, title, make, pages=None, done=""):
        """Chạy việc nặng có thanh tiến độ rồi ghi vào lịch sử hoàn tác. make(doc) → generator."""
        v = self.view()
        v.doc.begin(label)
        try:
            ok, r = run_task(self, title, make(v.doc.d), quiet=True)
        except Exception:
            v.doc.abort()
            v.doc.pagesChanged.emit(None)
            raise
        if ok:
            v.doc.end(pages)
            if done:
                self.say(done)
        else:
            v.doc.abort()
            v.doc.pagesChanged.emit(None)
        return ok, r

    def pagesdlg(self, title, ok, icon, default="all", extra_=None):
        v = self.need()
        if not v:
            return None
        d = D.PagesDlg(self, title, v.doc, v.cur, self._sel(), ok, icon, default, extra_)
        return d.pages() if d.exec() else None

    def open_bytes(self, data, title):
        doc = Document(fitz.open(stream=data, filetype="pdf"), None, title)
        doc.dirty = True
        return self.dich().add_doc(doc)

    # ------------------------------------------------------------------ đặt dấu
    def start_place(self, make, keep=False, w=None, note="Con dấu", say=None):
        v = self.need()
        if not v:
            return
        self.tool("place")
        self._placer = dict(make=make, keep=keep, w=w, note=note)
        self.say(say or TIPS["place"])

    def _placed(self, v, i, u):
        p = self._placer
        if not p:
            return
        try:
            src = p["make"]()
        except Exception as ex:
            QMessageBox.warning(self, "PDF-HT", f"Không tạo được dấu: {ex}")
            return
        v.doc.begin("Con dấu")
        try:
            x, r = overlay.put_stamp(v.doc.d, i, (u.x, u.y), src, p["w"], p["note"])
        except Exception as ex:
            v.doc.abort()
            v.doc.pagesChanged.emit(None)
            QMessageBox.warning(self, "PDF-HT", f"Không đặt được: {ex}")
            return
        v.doc.end([i])
        if not p["keep"]:
            self._placer = None
            v.set_tool("select")
            from .view import Sel
            v.sel = [Sel(i, "annot", r, x)]
            v.selChanged.emit()
            v.viewport().update()
            self.say("Đã đặt. Kéo để di chuyển, kéo ô vuông để phóng to / thu nhỏ, Delete để xoá.")

    def stamp(self):
        v = self.need()
        if v:
            d = G.StampDlg(self)
            if d.exec():
                b = d.src().tobytes()
                self.start_place(lambda: fitz.open(stream=b, filetype="pdf"))

    def signature(self):
        v = self.need()
        if v:
            d = G.SignDlg(self)
            if d.exec():
                b = d.src().tobytes()
                self.start_place(lambda: fitz.open(stream=b, filetype="pdf"), note="Chữ kí", w=120, say="Bấm vào chỗ kí tên.")

    def mark_tool(self, kind):
        c = self.o.color
        self.start_place(lambda: overlay.mark_src(kind, c), keep=True, note="Dấu điền")

    def date_tool(self):
        self.start_place(lambda: overlay.text_src(f"{datetime.date.today():%d/%m/%Y}"), note="Ngày")

    def symbol(self, t):
        c = self.o.color
        self.start_place(lambda: more.symbol_src(t, c), keep=True, note="Kí hiệu")

    def badge(self, letters):
        st = dict(k=0)
        c = self.o.color

        def make():
            st["k"] += 1
            k = st["k"]
            return more.badge_src("ABCDEFGHIJKLMNOPQRSTUVWXYZ"[(k - 1) % 26] if letters else str(k), c)
        self.start_place(make, keep=True, note="Đánh dấu", say="Mỗi lần bấm là một " + ("chữ" if letters else "số") + " tiếp theo. Nhấn Esc khi xong.")

    def quick_menu(self):
        m = QMenu(self)
        self._fill_quick(m)
        m.aboutToShow.connect(lambda: self._fill_quick(m))
        return m

    def _quick(self):
        q = self.o.s.value("quick") or []
        return [q] if isinstance(q, str) else list(q)

    def _fill_quick(self, m):
        m.clear()
        for t in self._quick():
            m.addAction(t, lambda t=t: self.start_place(lambda: overlay.text_src(t), keep=True, note="Chữ"))
        if self._quick():
            m.addSeparator()
        m.addAction("Thêm câu mới…", self._quick_add)
        if self._quick():
            m.addAction("Xoá hết", lambda: self.o.s.setValue("quick", []))

    def _quick_add(self):
        t, ok = QInputDialog.getText(self, "Chữ nhanh", "Câu hay dùng (ví dụ: Đã xem, Lớp 9A1, tên trường…):")
        if ok and t.strip():
            self.o.s.setValue("quick", self._quick() + [t.strip()])
            self.start_place(lambda: overlay.text_src(t.strip()), keep=True, note="Chữ")

    # ------------------------------------------------------------------ công cụ kéo khung / kéo đoạn
    def _rect(self, v, t, i, r):
        d = v.doc
        if t == "link":
            g = G.LinkDlg(self, len(d), v.cur)
            if g.exec():
                d.begin("Liên kết")
                d.d[i].insert_link({**g.spec(), "from": r})
                d.end([i])
                self.say("Đã gắn liên kết. Dùng công cụ Chọn (Q) rồi bấm để mở; chuột phải để sửa hoặc xoá.")
        elif t == "redact":
            d.begin("Che nội dung")
            extra.add_redact(d.d, i, [r])
            d.end([i])
        elif t == "white":
            def f(doc):
                pg = doc[i]
                pg.wrap_contents()
                pg.draw_rect(r, color=None, fill=(1, 1, 1))
            d.begin("Phủ trắng")
            f(d.d)
            d.end([i])
        elif t == "area":
            d.begin("Tô sáng")
            pg = d.d[i]
            a = pg.add_rect_annot(r)
            a.set_colors(stroke=None, fill=self.o.hcolor)
            a.set_border(width=0)
            a.set_info(title="PDF-HT", subject="Tô vùng")
            a.update(blend_mode="Multiply", opacity=.6)
            d.end([i])
        elif t == "region":
            if not d.allow("copy"):
                self.say(d.why("copy"))
                return

            def g():
                yield 0, 0, "Đang đọc chữ trong vùng chọn"
                return extra.ocr_region(d.d, i, r)
            ok, got = run_task(self, "Lấy chữ từ vùng chọn", g(), quiet=True)
            if ok:
                s, scan = got
                G.TextDlg(self, "Chữ trong vùng chọn", "Nhận dạng từ hình (OCR)." if scan else "Lấy trực tiếp từ tệp.", s or "(không thấy chữ nào)", "Vùng chọn").exec()
        elif t == "sign":
            self._sign_at(v, i, r)
        elif t.startswith("field:"):
            self._add_field(v, t[6:], i, r)

    def _seg(self, v, t, i, s):
        a, b = s
        if t == "callout":
            v.add_annot(i, dict(kind="line", pts=[(b.x, b.y), (a.x, a.y)], color=self.o.color, width=max(1.4, min(2.4, self.o.width)), end=True))
            m = v.doc.d[i].rotation_matrix
            p, q = fitz.Point(a) * m, fitz.Point(b) * m
            v.start_text(i, fitz.Point(q.x + 4, q.y + (8 if q.y >= p.y else -6)) * ~m)
            return
        cm = math.dist(a, b) / 72 * 2.54 * self.scale
        txt = f"{cm:.2f}".rstrip("0").rstrip(".").replace(".", ",") + " cm"
        src = overlay.text_src(txt, 11, self.o.color, "Arial")
        v.doc.begin("Vẽ")
        try:
            annots.create(v.doc.d[i], dict(kind="line", pts=[(a.x, a.y), (b.x, b.y)], color=self.o.color, width=1.2, start=True, end=True))
            L = max(1e-6, math.dist(a, b))
            nx, ny = (b.y - a.y) / L, -(b.x - a.x) / L
            if ny > 0:
                nx, ny = -nx, -ny
            off = 9 + abs(nx) * src[0].rect.width / 2
            overlay.put_stamp(v.doc.d, i, ((a.x + b.x) / 2 + nx * off, (a.y + b.y) / 2 + ny * off), src, None, "Số đo")
        except Exception as ex:
            v.doc.abort()
            v.doc.pagesChanged.emit(None)
            self.say(f"Chưa đo được: {ex}")
            return
        v.doc.end([i])
        self.say(f"Độ dài: {txt}.")

    def set_scale(self):
        k, ok = QInputDialog.getDouble(self, "Tỉ lệ đo", "1 cm trên giấy ứng với bao nhiêu cm thật?", self.scale, .001, 1000000, 3)
        if ok:
            self.scale = k
            self.tool("measure")

    def _edit_link(self, v, i, l):
        g = G.LinkDlg(self, len(v.doc), v.cur, l)
        if g.exec():
            v.doc.begin("Liên kết")
            pg = v.doc.d[i]
            pg.delete_link(next(x for x in pg.get_links() if x["xref"] == l["xref"]))
            pg.insert_link({**g.spec(), "from": l["from"]})
            v.doc.end([i])

    # ------------------------------------------------------------------ chú thích
    def hide_annots(self):
        self.o.hide = self.b_hide.isChecked()
        for v in self.views:
            v.sel = []
            v.viewport().update()
            v.rt.start(0)
        self.say("Đang ẩn nét vẽ và chú thích (chỉ ẩn trên màn hình)." if self.o.hide else "Đã hiện lại nét vẽ và chú thích.")

    def mark_hits(self):
        v = self.need()
        if not v:
            return
        if not v.hits:
            self.open_find(False)
            self.say("Gõ từ cần tìm trước, rồi bấm lại “Tô kết quả tìm”.")
            return
        hits = list(v.hits)
        v.doc.begin("Tô sáng")
        for h in hits:
            pg = v.doc.d[h["page"]]
            a = pg.add_highlight_annot(h["rect"])
            a.set_colors(stroke=self.o.hcolor)
            a.update()
        v.doc.end(sorted({h["page"] for h in hits}))
        self.say(f"Đã tô sáng {len(hits)} chỗ.")

    def list_comments(self):
        if self.need():
            self.side.show_tab(3)

    def sum_comments(self):
        v = self.need()
        if not v:
            return
        c = more.comments(v.doc.d)
        if not c:
            self.say("Tệp này chưa có chú thích nào.")
            return
        out, last = [], None
        for i, _, k, s, _ in c:
            if i != last:
                out.append(("\n" if out else "") + f"TRANG {i + 1}")
                last = i
            out.append(f"  • {k}" + (f": {s}" if s else ""))
        G.TextDlg(self, "Tổng hợp chú thích", f"{v.doc.title} — {len(c)} chú thích", "\n".join(out), self._base() + " - chú thích").exec()

    # ------------------------------------------------------------------ trang
    def toggle_pagegrid(self, on=None):
        v = self.need()
        g = self.pgrid
        if not v:
            return
        on = g.isHidden() if on is None else on
        if on:
            g.th.set_doc(v.doc, v.cur)
            g.place()
            g.show()
            g.raise_()
            g.th.set_cur(v.cur)
            g._count()
            g.th.setFocus()
        else:
            g.hide()
            v.setFocus()
        self.b_pgrid.setChecked(on)

    def reverse_pages(self):
        v = self.need()
        if not v:
            return
        s = self._sel()
        o = list(range(len(v.doc)))
        if s:
            for a, b in zip(s, reversed(s)):
                o[a] = b
        else:
            o.reverse()
        if self._edit("Đảo ngược", lambda d: d.select(o)):
            self.say(f"Đã đảo ngược {'các trang đang chọn' if s else 'toàn bộ trang'}.")

    def swap_pages(self):
        v = self.need()
        if v:
            d = G.SwapDlg(self, v.doc, v.cur)
            if d.exec():
                o = list(range(len(v.doc)))
                a, b = d.a.value() - 1, d.b.value() - 1
                o[a], o[b] = o[b], o[a]
                if self._edit("Hoán đổi trang", lambda q: q.select(o)):
                    self.say(f"Đã đổi trang {a + 1} với trang {b + 1}.")

    def _load(self, path, title):
        def g():
            yield 0, 1, f"Đang đọc “{os.path.basename(path)}”"
            src = yield from ops.load(path, 0, 1)
            return src
        return run_task(self, title, g(), quiet=True)

    def replace_pages(self):
        v = self.need()
        if not v:
            return
        d = G.ReplaceDlg(self, v.doc, v.cur, self._sel())
        if not d.exec():
            return
        t = d.pages()
        ok, src = self._load(d.f.path(), "Thay thế trang")
        if not ok:
            return
        try:
            s = ops.parse_ranges(d.r.text(), len(src)) if d.r.text().strip() else list(range(len(src)))
        except ValueError as ex:
            QMessageBox.warning(self, "PDF-HT", str(ex))
            return

        def f(doc):
            n = len(doc)
            for p in s:
                doc.insert_pdf(src, from_page=p, to_page=p)
            new = list(range(n, n + len(s)))
            o = []
            for i in range(n):
                if i not in t:
                    o.append(i)
                    continue
                k = t.index(i)
                if k < len(new):
                    o.append(new[k])
                if k == len(t) - 1:
                    o += new[len(t):]
            doc.select(o)
        if self._edit("Thay thế trang", f):
            v.goto(t[0])
            self.say(f"Đã thay {len(t)} trang bằng {len(s)} trang.")

    def mix_pages(self):
        v = self.need()
        if not v:
            return
        d = G.MixDlg(self, v.doc)
        if not d.exec():
            return
        ok, src = self._load(d.f.path(), "Trộn trang")
        if not ok:
            return

        def f(doc):
            n, m = len(doc), len(src)
            doc.insert_pdf(src)
            b = list(range(n, n + m))
            if d.rev.isChecked():
                b.reverse()
            o = []
            for k in range(max(n, m)):
                if k < n:
                    o.append(k)
                if k < m:
                    o.append(b[k])
            doc.select(o)
        if self._edit("Trộn trang", f):
            self.say(f"Đã trộn. Tệp có {len(v.doc)} trang.")

    def page_size(self):
        v = self.need()
        if v:
            d = G.SizeDlg(self, v.doc, v.cur, self._sel())
            if d.exec():
                p = d.rp.pages()
                w, h = d.size()
                self.job("Đổi khổ giấy", "Đổi khổ giấy", lambda q: overlay.resize_pages(q, p, w, h, d.auto.isChecked(), d.fit.isChecked()), None, f"Đã đổi khổ {len(p)} trang.")

    def watermark(self):
        v = self.need()
        if v:
            d = G.WatermarkDlg(self, v.doc, v.cur, self._sel())
            if d.exec():
                p, o = d.rp.pages(), d.opts()
                self.job("Hình mờ", "Đóng hình mờ", lambda q: overlay.watermark(q, p, o), p, f"Đã đóng hình mờ {len(p)} trang.")

    def background(self):
        v = self.need()
        if v:
            d = G.BackgroundDlg(self, v.doc, v.cur, self._sel())
            if d.exec():
                p = d.rp.pages()
                c, im = (None, d.img.path()) if d.k2.isChecked() else (d.c.rgb(), None)
                self.job("Nền trang", "Đặt nền trang", lambda q: overlay.background(q, p, c, im), p, f"Đã đặt nền {len(p)} trang.")

    def headfoot(self):
        v = self.need()
        if v:
            d = G.HeadFootDlg(self, v.doc, v.cur, self._sel())
            if d.exec():
                p, o = d.rp.pages(), d.opts()
                o["name"] = self._base()
                self.o.s.setValue("headfoot", o["cells"])
                self.job("Đầu & chân trang", "Đầu trang & chân trang", lambda q: overlay.head_foot(q, p, o), p, f"Đã đặt đầu/chân trang cho {len(p)} trang.")

    def bates(self):
        v = self.need()
        if not v:
            return
        d = G.BatesDlg(self, v.doc, v.cur, self._sel())
        if not d.exec():
            return
        p = d.rp.pages()
        a, b, n, w, pos = d.a.text(), d.b.text(), d.n.value(), d.d.value(), d.pos.currentData()

        def g(q):
            for k, i in enumerate(p):
                yield k, len(p), f"Đang đánh mã trang {i + 1}"
                for _ in overlay.head_foot(q, [i], dict(cells={pos: f"{a}{n + k:0{w}d}{b}"}, size=10, color=(0, 0, 0), fam="Arial", kind="Bates")):
                    pass
        self.job("Số Bates", "Đánh mã số trang", g, p, f"Đã đánh mã {a}{n:0{w}d}{b} → {a}{n + len(p) - 1:0{w}d}{b}.")

    def peel(self, kind, name):
        v = self.need()
        if not v:
            return
        if kind not in overlay.layers(v.doc.d):
            QMessageBox.information(self, "PDF-HT", f"Tệp này không có {name} do PDF-HT đặt.")
            return
        st = dict(n=0)

        def g(q):
            for i in range(len(q)):
                yield i, len(q), f"Đang gỡ {name} trang {i + 1}"
                st["n"] += overlay.peel(q, i, {kind})
        self.job("Gỡ", f"Gỡ {name}", g, list(range(len(v.doc))), f"Đã gỡ {name}.")

    def flatten(self):
        v = self.need()
        if v and QMessageBox.question(self, "Làm phẳng", "Gắn chết mọi nét vẽ, con dấu, ô biểu mẫu vào trang?\nSau khi lưu sẽ không sửa riêng từng nét được nữa.") == QMessageBox.StandardButton.Yes:
            if self._edit("Làm phẳng", lambda d: d.bake()):
                self.say("Đã làm phẳng tệp.")

    # ------------------------------------------------------------------ biểu mẫu
    def _add_field(self, v, kind, i, r):
        names = overlay.field_names(v.doc.d)
        g = G.FieldDlg(self, kind, names, self.last_radio)
        if not g.exec():
            return
        n = g.n.text().strip()
        if kind == "radio":
            self.last_radio = n
        v.doc.begin("Ô biểu mẫu")
        try:
            overlay.add_field(v.doc.d, i, r, kind, n, g.choices(), g.size.value(), g.multi.isChecked())
        except Exception as ex:
            v.doc.abort()
            v.doc.pagesChanged.emit(None)
            QMessageBox.warning(self, "PDF-HT", f"Chưa tạo được ô: {ex}")
            return
        v.doc.end([i])
        self.say(f"Đã đặt ô “{n}”. Kéo tiếp để đặt ô khác; nhấn Q để điền thử, E để di chuyển ô.")

    def detect_fields(self):
        p = self.pagesdlg("Dò ô tự động", "Dò", "field_auto")
        if p:
            ok, n = self.job("Dò ô biểu mẫu", "Dò ô biểu mẫu", lambda q: more.detect_fields(q, p), p)
            if ok:
                self.say(f"Đã tạo {n} ô từ các chỗ chấm và ô vuông." if n else "Không thấy chỗ chấm “……” hay ô vuông nào.")

    def reset_form(self):
        v = self.need()
        if v:
            if not overlay.field_names(v.doc.d):
                self.say("Tệp này không có ô biểu mẫu.")
                return
            if self._edit("Xoá phần đã điền", lambda d: overlay.clear_fields(d)):
                self.say("Đã xoá trắng các ô.")

    def forms_excel(self):
        fs, _ = QFileDialog.getOpenFileNames(self, "Chọn các phiếu đã điền", D.last_dir(), "PDF (*.pdf)")
        if fs:
            out, _ = QFileDialog.getSaveFileName(self, "Lưu bảng tổng hợp", os.path.join(os.path.dirname(fs[0]), "Tổng hợp phiếu.xlsx"), "Excel (*.xlsx)")
            if out:
                run_task(self, f"Gộp {len(fs)} phiếu", more.forms_to_excel(fs, out))

    # ------------------------------------------------------------------ chuyển đổi
    def export(self, kind):
        v = self.may("copy")
        if not v:
            return
        E = {"excel": ("Excel", "xlsx"), "pptx": ("PowerPoint", "pptx"), "html": ("Trang web", "html"), "rtf": ("Văn bản RTF", "rtf"), "csv": ("CSV", "csv"), "md": ("Markdown", "md"), "json": ("JSON", "json")}
        name, ext = E[kind]
        mode = True
        if kind == "pptx":
            b = QMessageBox(self)
            b.setText("Chuyển sang PowerPoint")
            b.setInformativeText("Mỗi trang thành một slide. Công thức và hình luôn được giữ dạng ảnh.")
            x, y = b.addButton("Chữ sửa được", QMessageBox.ButtonRole.AcceptRole), b.addButton("Giữ y hệt trang (ảnh)", QMessageBox.ButtonRole.AcceptRole)
            b.addButton("Huỷ", QMessageBox.ButtonRole.RejectRole)
            b.exec()
            if b.clickedButton() not in (x, y):
                return
            mode = b.clickedButton() is x
        out = self._out(f"Lưu tệp {name}", "", ext, f"{name} (*.{ext})")
        if not out:
            return
        s, t = v.doc.snap(), self._base()
        g = {"excel": lambda: extra.to_excel(s, out), "csv": lambda: extra.to_excel(s, out, True), "pptx": lambda: extra.to_pptx(s, out, mode), "html": lambda: extra.to_html(s, out, t),
             "rtf": lambda: extra.to_rtf(s, out), "md": lambda: extra.to_markdown(s, out), "json": lambda: extra.to_json(s, out, t)}[kind]()
        run_task(self, f"PDF → {name}", g)

    def save_images(self):
        v = self.may("copy")
        if v:
            f = QFileDialog.getExistingDirectory(self, "Lưu ảnh vào thư mục", D.last_dir())
            if f:
                run_task(self, "Lấy ảnh trong tệp", extra.images_of(v.doc.snap(), f, self._base()))

    def from_clipboard(self):
        md = QGuiApplication.clipboard().mimeData()
        if md.hasUrls() and any(u.isLocalFile() for u in md.urls()):
            self._dropped([u.toLocalFile() for u in md.urls()])
            return
        t = tempfile.mkdtemp(prefix="pdfht_")
        anh = QGuiApplication.clipboard().image() if md.hasImage() else None
        if anh is not None and not anh.isNull():
            p = os.path.join(t, "Ảnh dán.png")
            anh.save(p)
        elif md.hasText() and md.text().strip():
            p = os.path.join(t, "Chữ dán.txt")
            with open(p, "w", encoding="utf-8") as f:
                f.write(md.text())
        else:
            self.say("Bộ nhớ tạm đang trống. Hãy sao chép ảnh hoặc chữ trước.")
            return
        ok, d = self._load(p, "Tạo PDF")
        if ok:
            self.open_bytes(d.tobytes(), "Dán từ bộ nhớ.pdf")

    def new_pdf(self):
        d = G.NewDlg(self)
        if d.exec():
            w, h = d.s.currentData()
            q = more.paper(d.k.currentData(), w, h, d.n.value(), d.q.value())
            self.open_bytes(q.tobytes(deflate=True, garbage=3), d.k.currentText() + ".pdf")

    # ------------------------------------------------------------------ bảo vệ
    def redact_find(self, pattern=None, name=""):
        v = self.need()
        if not v:
            return
        import re
        if pattern is None:
            name, ok = QInputDialog.getText(self, "Che theo từ khoá", "Từ hoặc cụm từ cần che ở mọi trang:", text=v.sel_text().strip()[:80])
            if not ok or not name.strip():
                return
            pattern = r"\s+".join(re.escape(w) for w in name.split())
        got = more.find_rects(v.doc.d, pattern)
        n = sum(len(x) for x in got.values())
        if not n:
            QMessageBox.information(self, "PDF-HT", f"Không thấy “{name}” trong tệp.")
            return
        v.doc.begin("Che nội dung")
        for i, rs in got.items():
            extra.add_redact(v.doc.d, i, rs)
        v.doc.end(sorted(got))
        v.goto(min(got))
        self.say(f"Đã đánh dấu {n} chỗ (khung đỏ). Xem lại rồi bấm “Xoá hẳn”.")

    def redact_apply(self):
        v = self.need()
        if not v:
            return
        m = extra.redact_marks(v.doc.d)
        if not m:
            QMessageBox.information(self, "PDF-HT", "Chưa có chỗ nào được đánh dấu để che.")
            return
        if QMessageBox.question(self, "Xoá hẳn", f"Xoá hẳn nội dung dưới {len(m)} vùng đã đánh dấu và tô đen?\n\nSau khi lưu và đóng tệp sẽ không lấy lại được.") != QMessageBox.StandardButton.Yes:
            return
        self.job("Xoá nội dung che", "Xoá nội dung bị che", extra.apply_redact, None, f"Đã xoá {len(m)} vùng.")

    def redact_cancel(self):
        v = self.need()
        if v:
            m = extra.redact_marks(v.doc.d)
            if m:
                v.doc.begin("Bỏ đánh dấu che")
                for i, x in m:
                    pg = v.doc.d[i]
                    pg.delete_annot(pg.load_annot(x))
                v.doc.end(sorted({i for i, _ in m}))
            self.say(f"Đã bỏ {len(m)} chỗ đánh dấu.")

    def scrub(self):
        v = self.need()
        if not v:
            return
        d = G.ScrubDlg(self, v.doc)
        if not d.exec():
            return
        c = {k: w.isChecked() for k, w in d.c.items()}

        def f(doc):
            doc.scrub(metadata=c["metadata"], xml_metadata=c["metadata"], attached_files=c["attached_files"], embedded_files=c["attached_files"], javascript=c["javascript"],
                      thumbnails=c["thumbnails"], remove_links=c["links"], hidden_text=False, redactions=False, clean_pages=False, reset_fields=False, reset_responses=False)
            if c["notes"]:
                for i in range(len(doc)):
                    pg = doc[i]
                    for a in list(pg.annots()):
                        pg.delete_annot(a)
        if self._edit("Xoá thông tin ẩn", f):
            self.say("Đã xoá. Bấm ⌘S để lưu.")

    def password(self):
        v = self.may("edit")
        if not v:
            return
        d = G.PassDlg(self)
        if not d.exec():
            return
        out = self._out("Lưu tệp có mật khẩu", " - có mật khẩu")
        if out:
            try:
                v.doc.save(out, d.sec())
                QMessageBox.information(self, "PDF-HT", f"Đã lưu “{os.path.basename(out)}”.\n\nThầy nhớ ghi lại mật khẩu, quên là không mở lại được.")
            except Exception as ex:
                QMessageBox.warning(self, "PDF-HT", f"Chưa lưu được: {ex}")

    def unpassword(self):
        v = self.need()
        if not v:
            return
        if v.doc.lock:
            if not self.unlock():
                return
        if not v.doc.sec:
            QMessageBox.information(self, "PDF-HT", "Tệp này không có mật khẩu.")
            return
        if QMessageBox.question(self, "Gỡ mật khẩu", f"Gỡ mật khẩu của “{v.doc.title}”?\nSau khi lưu, ai cũng mở và sửa được tệp.") == QMessageBox.StandardButton.Yes:
            v.doc.sec = None
            v.doc.dirty = True
            self._sync()
            self.say("Đã gỡ mật khẩu. Bấm ⌘S để lưu.")

    def unlock(self):
        v = self.need()
        if not v:
            return False
        if not v.doc.lock:
            self.say("Tệp này không bị khoá quyền.")
            return True
        pw, ok = QInputDialog.getText(self, "Mật khẩu quyền", "Nhập mật khẩu quyền (mật khẩu chủ) của tệp:", QLineEdit.EchoMode.Password)
        if not ok or not pw:
            return False
        try:
            if v.doc.unlock(pw):
                self.say("Đã mở khoá: thầy sửa, in, sao chép được bình thường.")
                return True
        except Exception as ex:
            QMessageBox.warning(self, "PDF-HT", str(ex))
            return False
        QMessageBox.warning(self, "PDF-HT", "Mật khẩu quyền chưa đúng.")
        return False

    def sign(self):
        if self.may("edit"):
            self.tool("sign")

    def _sign_at(self, v, i, r):
        d = G.DigitalSignDlg(self, f"{v.doc.title} — trang {i + 1}")
        if not d.exec():
            return
        out = self._out("Lưu tệp đã kí", " - đã kí")
        if out:
            ok, f = run_task(self, "Kí số", extra.sign(v.doc.snap(), out, d.f.path(), d.p.text(), i, r, d.r.text().strip()), quiet=True)
            v.set_tool("select")
            if ok:
                self.open_path(f)
                self.say("✓ Đã kí số. Đừng sửa tệp này nữa, sửa là chữ kí mất hiệu lực.")

    def verify(self):
        v = self.need()
        if not v:
            return
        if not v.doc.path or v.doc.dirty:
            QMessageBox.information(self, "PDF-HT", "Hãy lưu tệp trước khi kiểm tra chữ kí số.")
            return
        try:
            s = extra.verify(v.doc.path)
        except Exception as ex:
            QMessageBox.warning(self, "PDF-HT", f"Không kiểm tra được: {ex}")
            return
        if not s:
            QMessageBox.information(self, "PDF-HT", "Tệp này không có chữ kí số nào.")
            return
        import html
        rows = []
        for q in s:
            good = q["ok"] and not q["changed"]
            t = "✅ Hợp lệ: tệp còn nguyên từ lúc kí." if good else "⚠️ Tệp đã bị sửa sau khi kí." if q["ok"] else "❌ Chữ kí không hợp lệ: nội dung đã bị thay đổi."
            rows.append(f"<p style='font-size:15px'><b>{html.escape(q['name'])}</b>{' — ' + html.escape(q['org']) if q['org'] else ''}<br>"
                        + (f"Kí lúc {q['when'].astimezone():%H:%M ngày %d/%m/%Y}<br>" if q["when"] else "") + f"{t}<br>"
                        + ("" if q["trusted"] else "<span style='color:#85636C'>Chứng thư tự tạo hoặc chưa được máy này tin cậy, nên chưa xác minh được danh tính người kí.</span>") + "</p>")
        D.info(self, "Kiểm tra chữ kí số", "".join(rows), 560)

    # ------------------------------------------------------------------ tiện ích
    def ocr(self):
        v = self.need()
        if not v:
            return
        f = QCheckBox("Làm cả trang đã có chữ")
        p = self.pagesdlg("Nhận dạng chữ (OCR)", "Nhận dạng", "ocr", "all", lambda d: d.body.addWidget(f))
        if not p:
            return
        v.doc.begin("OCR")
        ok, r = run_task(self, "Nhận dạng chữ", extra.ocr_pages(v.doc.d, p, f.isChecked()))
        if not ok:
            v.doc.abort()
            v.doc.pagesChanged.emit(None)
        elif not r[0]:
            v.doc.cancel()
            QMessageBox.information(self, "PDF-HT", "Không có trang nào cần nhận dạng (các trang đã có chữ hoặc không thấy chữ).")
        else:
            v.doc.end(p)
            self.say(f"Đã nhận dạng {r[0]} trang. Giờ tìm kiếm, bôi đen, sao chép được. Bấm ⌘S để lưu.")

    def compare(self):
        vs = self.moi_the()                    # kể cả tệp đang mở ở cửa sổ khác
        d = G.CompareDlg(self, vs, vs.index(self.view()) if self.view() else 0)
        if not d.exec():
            return

        def g():
            src = []
            for c, f in d.w:
                k = c.currentData()
                if k >= 0:
                    src.append((vs[k].doc.snap(), vs[k].doc.title))
                else:
                    yield 0, 0, f"Đang mở “{os.path.basename(f.path())}”"
                    q = yield from ops.load(f.path(), 0, 1)
                    src.append((q.tobytes(encryption=fitz.PDF_ENCRYPT_NONE), os.path.basename(f.path())))
            r = yield from extra.compare(src[0][0], src[1][0], src[0][1], src[1][1])
            return r
        ok, r = run_task(self, "So sánh hai tệp", g(), quiet=True)
        if ok:
            data, n, pages = r
            v = self.open_bytes(data, "So sánh.pdf")
            v.doc.dirty = False
            v.doc.stateChanged.emit()
            v.message.emit(f"Có {n} chỗ khác nhau trên {pages} trang. Đỏ = bị bỏ, xanh = thêm mới." if n else "Hai tệp giống hệt nhau.")

    def batch(self, files=()):
        d = G.BatchDlg(self, files)
        if d.exec():
            fs = [r[0] for r in d.t.rows()]
            run_task(self, f"{d.k.currentText()}: {len(fs)} tệp", extra.batch(fs, d.k.currentData(), d.dir.path(), d.arg.text().strip()))

    def print_many(self):
        fs, _ = QFileDialog.getOpenFileNames(self, "Chọn các tệp cần in", D.last_dir(), f"Mọi tệp ({ops.filt(ops.ALL)})")
        if not fs:
            return

        def g():
            o = fitz.open()
            for k, f in enumerate(fs):
                yield k, len(fs), f"Đang đọc “{os.path.basename(f)}”"
                d = yield from ops.load(f, k, len(fs))
                o.insert_pdf(d)
            return o
        ok, o = run_task(self, "Chuẩn bị in", g(), quiet=True)
        if ok and PrintDialog(self, Document(o, None, f"{len(fs)} tệp.pdf"), 0).exec():
            self.say("✓ Đã gửi bản in tới máy in.")

    def read_aloud(self):
        if not self.need():
            return
        if not self.reader:
            from .gadgets import Reader
            self.reader = Reader(self, self.stack)
        r = self.reader
        r.setVisible(r.isHidden())
        if r.isVisible():
            r.adjustSize()
            r.move(self.stack.width() - r.width() - 40, self.stack.height() - r.height() - 40)
            r.raise_()

    def magnifier(self):
        if not self.need():
            return
        if not self.loupe:
            from .gadgets import Loupe
            self.loupe = Loupe(self, self.stack)
            self.loupe.move((self.stack.width() - self.loupe.width()) // 2, 80)
        self.loupe.setVisible(self.loupe.isHidden())
        self.loupe.raise_()
        if self.loupe.isVisible():
            self.say("Kéo kính lúp để soi, lăn chuột để đổi độ phóng, nháy đúp để cất.")

    def autoscroll(self, k):
        if not self.need() or not k:
            self.asc.stop()
            return
        self.asc_v = k
        self.asc.start()
        self.say("Đang tự cuộn. Nhấn Esc để dừng.")

    def _autoscroll(self):
        v = self.view()
        if not v:
            self.asc.stop()
            return
        b = v.verticalScrollBar()
        a = b.value()
        b.setValue(a + self.asc_v)
        if b.value() == a:
            self.asc.stop()
            self.say("Đã tới cuối tệp.")

    def text_view(self):
        v = self.may("copy")
        if v:
            G.TextDlg(self, "Xem dạng chữ", f"Trang {v.cur + 1}", ops.page_text(v.doc.d[v.cur]) or "(trang này không có chữ, hãy dùng OCR)", f"{self._base()} - trang {v.cur + 1}").exec()

    def count_words(self):
        v = self.need()
        if v:
            ok, r = run_task(self, "Đếm từ", more.count_words(v.doc.d), quiet=True)
            if ok:
                f = lambda x: f"{x:,}".replace(",", ".")
                QMessageBox.information(self, "Đếm từ", f"{v.doc.title}\n\nSố trang: {f(len(v.doc))}\nSố từ (tiếng): {f(r[0])}\nSố kí tự: {f(r[1])}\nSố kí tự không kể dấu cách: {f(r[2])}")

    def props(self):
        v = self.need()
        if v:
            d = G.PropsDlg(self, v.doc)
            if d.exec():
                m = dict(v.doc.d.metadata or {})
                new = {k: e.text().strip() for k, e in d.e.items()}
                if any((m.get(k) or "") != t for k, t in new.items()):
                    keep = {k: x for k, x in m.items() if k in ("creator", "producer", "creationDate", "modDate", "trapped") and x}
                    v.doc.begin("Thuộc tính")
                    v.doc.d.set_metadata({**keep, **new})
                    v.doc.end([])
                    self.say("Đã đổi thông tin tệp. Bấm ⌘S để lưu.")

    def attach(self):
        v = self.need()
        if v:
            G.AttachDlg(self, v.doc).exec()

    def auto_marks(self):
        v = self.need()
        if not v:
            return
        d = G.MarksDlg(self)
        if not d.exec():
            return
        ok, toc = run_task(self, "Dò đề mục", more.auto_marks(v.doc.d, d.a.isChecked(), d.b.isChecked(), d.c.isChecked()), quiet=True)
        if not ok:
            return
        if not toc:
            QMessageBox.information(self, "PDF-HT", "Không dò thấy đề mục nào.")
            return
        old = [] if d.k.isChecked() else v.doc.d.get_toc()
        new = sorted(old + toc, key=lambda x: x[2])
        lv = 0
        for x in new:
            x[0] = min(x[0], lv + 1)
            lv = x[0]
        v.doc.begin("Dấu trang")
        v.doc.d.set_toc(new)
        v.doc.end([])
        self._toc(v)
        self.side.show_tab(1)
        self.say(f"Đã tạo {len(toc)} dấu trang.")

    def auto_links(self):
        v = self.need()
        if v:
            ok, n = self.job("Liên kết tự động", "Dò địa chỉ web", more.auto_links, list(range(len(v.doc))))
            if ok:
                self.say(f"Đã tạo {n} liên kết." if n else "Không thấy địa chỉ web hay email nào chưa có liên kết.")

    def revert(self):
        v = self.need()
        if not v:
            return
        if not v.doc.path:
            self.say("Tệp này chưa lưu lần nào.")
            return
        if QMessageBox.question(self, "Khôi phục", f"Bỏ mọi thay đổi và lấy lại bản đã lưu của “{v.doc.title}”?") != QMessageBox.StandardButton.Yes:
            return
        try:
            d = open_any(v.doc.path, v.doc.open_pw)
        except Exception as ex:
            QMessageBox.warning(self, "PDF-HT", f"Không đọc lại được tệp: {ex or 'cần mật khẩu'}")
            return
        v.doc.undo_s.append(("Khôi phục", v.doc.snap()))
        v.doc._restore(d.tobytes(encryption=fitz.PDF_ENCRYPT_NONE))
        v.doc.end(None)
        v.doc.dirty = False
        self._sync()
        self.say("Đã lấy lại bản đã lưu.")
