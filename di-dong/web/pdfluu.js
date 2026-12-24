// Ghi nét vẽ, chữ, chữ kí vào PDF dưới dạng chú thích chuẩn: phần mềm nào cũng xem được,
// và PDF-HT mở lại vẫn sửa, xoá được từng thứ.
import { duong, net, day, khung, nhan, nghich, GIAN } from "./hinhhoc.js";
const L = () => window.PDFLib;
const n2 = x => (Math.abs(x) < 5e-5 ? "0" : (+x.toFixed(3)).toString());
const rgb = m => [1, 3, 5].map(i => parseInt(m.slice(i, i + 2), 16) / 255);
const KHOA = "PDFHTM";

function coKhoa(b) {                               // tìm nhanh dấu riêng, khỏi phân tích tệp khi không cần
  const k = [...KHOA].map(c => c.charCodeAt(0));
  for (let i = b.indexOf(k[0]); i >= 0; i = b.indexOf(k[0], i + 1)) if (k.every((c, j) => b[i + j] === c)) return true;
  return false;
}
const mo = b => L().PDFDocument.load(b, { updateMetadata: false, throwOnInvalidObject: false });
const chuoi = o => { const { PDFString, PDFHexString } = L(); return o instanceof PDFHexString || o instanceof PDFString ? o.decodeText() : null; };
const soKhung = a => { const r = a.lookup(L().PDFName.of("Rect")); return r ? r.asArray().map(x => x.asNumber()) : []; };
function dauAP(doc, a) {                           // dấu vân tay của hình vẽ: máy khác đã sửa thì không khớp nữa
  const { PDFName, PDFDict, PDFRawStream, decodePDFRawStream } = L();
  const ap = a.lookup(PDFName.of("AP")); const s = ap instanceof PDFDict ? ap.lookup(PDFName.of("N")) : null;
  if (!s) return -1;
  try { const u = s instanceof PDFRawStream ? decodePDFRawStream(s).decode() : s.getUnencodedContents(); let h = 0; for (const c of u) if (c > 32) h = (h * 31 + c) | 0; return h; } catch { return -1; }
}

export async function docLai(b) {                  // → {goc: PDF đã gỡ phần của mình, ds: các đối tượng sửa được}
  if (!coKhoa(b)) return { goc: b, ds: [] };
  const { PDFName, PDFDict } = L();
  let doc; try { doc = await mo(b); } catch { return { goc: b, ds: [] }; }
  const ds = [];
  doc.getPages().forEach((pg, p) => {
    const an = pg.node.Annots(); if (!an) return;
    for (let i = an.size() - 1; i >= 0; i--) {
      let a; try { a = an.lookup(i); } catch { continue; }
      if (!(a instanceof PDFDict)) continue;
      const t = chuoi(a.lookup(PDFName.of(KHOA))); if (!t) continue;
      try {
        const { o, r, h } = JSON.parse(t), R = soKhung(a);
        if (!r.every((x, j) => Math.abs(x - R[j]) < .06) || h !== dauAP(doc, a)) continue;
        ds.push({ ...o, p }); const ref = an.get(i); an.remove(i);
        if (ref instanceof L().PDFRef) doc.context.delete(ref);
      } catch { /* không phải của mình */ }
    }
  });
  ds.sort((a, b) => a.p - b.p || (a.i ?? 0) - (b.i ?? 0)); ds.forEach(o => delete o.i);
  if (!ds.length) return { goc: b, ds };
  return { goc: await doc.save({ useObjectStreams: false, addDefaultPage: false, updateFieldAppearances: false }), ds };
}

export async function coChuKiSo(b) {
  const k = [..."/ByteRange"].map(c => c.charCodeAt(0));
  for (let i = b.indexOf(47); i >= 0; i = b.indexOf(47, i + 1)) if (k.every((c, j) => b[i + j] === c)) return true;
  return false;
}

// maTran[p]: phép đổi toạ độ PDF → mắt nhìn của trang p (đã tính cả cờ xoay, khung cắt)
export async function ghi(goc, ds, maTran, layFont) {
  const { PDFName, PDFHexString, PDFString } = L();
  if (!ds.length) return goc;
  const doc = await mo(goc), cx = doc.context, font = {};
  doc.registerFontkit(window.fontkit);
  for (const o of ds) if (o.k === "chu" && !font[o.f]) { const { b, cat } = await layFont(o.f); font[o.f] = await doc.embedFont(b, { subset: cat }); }
  const mode = cx.register(cx.obj({ Type: "ExtGState", CA: .38, ca: .38, BM: "Multiply" })), stt = {};
  for (const o of ds) {
    const M = nghich(maTran[o.p]), pg = doc.getPage(o.p), c = rgb(o.m).map(n2).join(" ");
    const [x0, y0, x1, y1] = khung(o), le = o.k === "chu" ? o.s * .3 : day(o);
    const g = [[x0 - le, y0 - le], [x1 + le, y0 - le], [x1 + le, y1 + le], [x0 - le, y1 + le]].map(p => nhan(M, p));
    const r = [Math.min(...g.map(p => p[0])), Math.min(...g.map(p => p[1])), Math.max(...g.map(p => p[0])), Math.max(...g.map(p => p[1]))].map(x => +x.toFixed(3));
    let s = `q ${M.map(x => (+x.toFixed(6)).toString()).join(" ")} cm\n`; const res = {};
    if (o.k === "chu") {
      res.Font = { F1: font[o.f].ref };
      s += `BT ${c} rg /F1 ${n2(o.s)} Tf\n`;
      o.t.split("\n").forEach((d, i) => { if (d) s += `1 0 0 -1 ${n2(o.x)} ${n2(o.y + (i * GIAN + .98) * o.s)} Tm ${font[o.f].encodeText(d)} Tj\n`; });
      s += "ET\n";
    } else {
      if (o.k === "to") { res.ExtGState = { G0: mode }; s += "/G0 gs "; }
      s += `${c} RG ${n2(day(o))} w 1 J 1 j\n`;
      for (const p of net(o)) {
        let a = p[0];
        for (const d of duong(p)) {
          if (d[0] === "Q") { const [, qx, qy, x, y] = d; s += [a[0] + 2 / 3 * (qx - a[0]), a[1] + 2 / 3 * (qy - a[1]), x + 2 / 3 * (qx - x), y + 2 / 3 * (qy - y), x, y].map(n2).join(" ") + " c\n"; a = [x, y]; }
          else { s += `${n2(d[1])} ${n2(d[2])} ${d[0] === "M" ? "m" : "l"}\n`; a = [d[1], d[2]]; }
        }
        s += "S\n";
      }
    }
    s += "Q";
    const form = cx.register(cx.flateStream(s, { Type: "XObject", Subtype: "Form", BBox: r, Resources: res, ...(o.k === "to" ? { Group: { S: "Transparency", Type: "Group" } } : {}) }));
    const a = cx.obj({ Type: "Annot", Subtype: { chu: "FreeText", ki: "Stamp" }[o.k] || "Ink", Rect: r, F: 4, C: rgb(o.m), AP: { N: form }, P: pg.ref });
    a.set(PDFName.of("T"), PDFHexString.fromText("PDF-HT")); a.set(PDFName.of("M"), PDFString.fromDate(new Date()));
    if (o.k === "chu") { a.set(PDFName.of("Contents"), PDFHexString.fromText(o.t)); a.set(PDFName.of("DA"), PDFString.of(`/Helv ${n2(o.s)} Tf ${c} rg`)); }
    else if (o.k !== "ki") {
      a.set(PDFName.of("InkList"), cx.obj([o.pts.flatMap(p => nhan(M, p)).map(x => +x.toFixed(2))])); a.set(PDFName.of("BS"), cx.obj({ W: o.w, S: "S" }));
      if (o.k === "to") a.set(PDFName.of("CA"), cx.obj(.38));
    } else a.set(PDFName.of("Name"), PDFName.of("PDFHT"));
    const { p, id, ...sach } = o; stt[p] = (stt[p] ?? -1) + 1;
    let h = 0; for (const ch of new TextEncoder().encode(s)) if (ch > 32) h = (h * 31 + ch) | 0;
    a.set(PDFName.of(KHOA), PDFHexString.fromText(JSON.stringify({ o: { ...sach, i: stt[p] }, r, h })));
    pg.node.addAnnot(cx.register(a));
  }
  return doc.save({ useObjectStreams: false, addDefaultPage: false, updateFieldAppearances: false });
}
