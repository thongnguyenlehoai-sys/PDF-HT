import "./lib/bu.js";
import * as pdfjs from "./lib/pdf.min.mjs";
import { HINH } from "./hinh.js";
import { may, nghe, laApp } from "./may.js";
import { svgD, net, day, khung, doi, coDan, trung, gon, nhan, GIAN } from "./hinhhoc.js";
import { docLai, ghi, coChuKiSo } from "./pdfluu.js";
const LIB = new URL("lib/", location.href).href;
pdfjs.GlobalWorkerOptions.workerSrc = "lib/tho.mjs";

const $ = s => document.querySelector(s), el = (t, c, h) => { const e = document.createElement(t); if (c) e.className = c; if (h != null) e.innerHTML = h; return e; };
const hinh = k => `<svg class="h" viewBox="0 0 24 24">${HINH[k]}</svg>`;
const thoat = s => s.replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const nho = (k, v) => { try { if (v === undefined) return JSON.parse(localStorage.getItem(k)); localStorage.setItem(k, JSON.stringify(v)); } catch { return null; } };
document.querySelectorAll("[data-h]").forEach(b => b.insertAdjacentHTML("afterbegin", hinh(b.dataset.h)));
const cuon = $("#cuon"), tam = $("#tam");

// ---------------------------------------------------------------- trạng thái
let T = null;                                      // tệp đang mở {doc, ten, ghi, goc, khoa, trang:[{w,h,M}], luu: ds lúc lưu}
let ds = [], qua = [], sau = [];                   // đối tượng; lịch sử (mỗi lần sửa là một mảng mới)
let chon = null, cong = "xem", z = 1;
const LE = 10, MAU = ["#0B57D0", "#D32F2F", "#111111", "#0E9F6E", "#7B1230"], MAUTO = ["#FFE000", "#7CF08A", "#FF9EC6", "#8FD3FF"];
const tc = Object.assign({ but: { m: MAU[0], w: 2.2 }, to: { m: MAUTO[0], w: 14 }, chu: { m: "#111111", s: 14, f: "serif" }, ngon: true }, nho("tuychon") || {});
const FONT = { serif: "HTcochan", sans: "HTkhongchan" };
const nhoTc = () => nho("tuychon", tc);
const sua = () => T && ds !== T.luu;

let tb;
function bao(t, ms = 2600) { const b = $("#bao"); b.textContent = t; b.classList.add("on"); clearTimeout(tb); tb = setTimeout(() => b.classList.remove("on"), ms); }
function cho(t) { $("#cho").hidden = !t; if (t) $("#cho span").textContent = t; }

// ---------------------------------------------------------------- bảng trượt
let dongBang = null;
function bang(dung, khiDong) {
  const p = $("#phu"), b = el("div", "bang"); p.replaceChildren(b); p.hidden = false;
  dongBang = v => { p.hidden = true; p.replaceChildren(); dongBang = null; khiDong?.(v); };
  p.onclick = e => { if (e.target === p) dongBang(); };
  dung(b, v => dongBang?.(v)); return b;
}
function danhSach(tieude, muc) {
  bang((b, dong) => { b.append(el("h3", "", tieude)); for (const [h, t, f] of muc) { const m = el("button", "muc", hinh(h) + `<span>${t}</span>`); m.onclick = () => { dong(); f(); }; b.append(m); } });
}
const hoi = (tieude, noi, nut) => new Promise(xong => bang((b, dong) => {
  b.append(el("h3", "", thoat(tieude)), el("p", "", thoat(noi))); const h = el("div", "hang");
  nut.forEach(([t, v], i) => { const n = el("button", i ? "" : "chinh", t); n.onclick = () => dong(v); h.append(n); }); b.append(h);
}, xong));
const nhap = (tieude, o = {}) => new Promise(xong => bang((b, dong) => {
  b.append(el("h3", "", thoat(tieude))); const i = el("input"); Object.assign(i, { type: "text", ...o }); b.append(i);
  const h = el("div", "hang"), k = el("button", "chinh", "Đồng ý"); k.onclick = () => dong(i.value); h.append(k); b.append(h);
  i.onkeydown = e => { if (e.key === "Enter") dong(i.value); }; setTimeout(() => { i.focus(); i.select(); }, 60);
}, xong));

// ---------------------------------------------------------------- bố trí trang
let vt = [], rongMax = 1, node = new Map(), dangVe = null, tVe = 0;
function boTri() {                                 // vị trí từng trang theo độ phóng z
  let y = LE; vt = T.trang.map(t => { const r = { y, w: t.w * z, h: t.h * z }; y += r.h + LE; return r; });
  const W = cuon.clientWidth, w = Math.max(W, rongMax * z + 2 * LE);
  for (const r of vt) r.x = (w - r.w) / 2;
  tam.style.width = w + "px"; tam.style.height = Math.max(y, cuon.clientHeight) + "px";
}
const zRong = () => (cuon.clientWidth - 2 * LE) / rongMax;
function thay() { const a = cuon.scrollTop, b = a + cuon.clientHeight; return vt.reduce((r, v, i) => (v.y < b && v.y + v.h > a && r.push(i), r), []); }
function trangHienTai() { const m = cuon.scrollTop + cuon.clientHeight * .4; const i = vt.findIndex(v => v.y + v.h + LE > m); return i < 0 ? vt.length - 1 : i; }
let tSo;
function dat() {                                   // chỉ giữ các trang gần màn hình
  if (!T) return;
  const H = cuon.clientHeight, a = cuon.scrollTop - H, b = cuon.scrollTop + 2 * H;
  vt.forEach((v, i) => {
    let n = node.get(i);
    if (v.y < b && v.y + v.h > a) {
      if (!n) { const d = el("div", "trang"); n = { d, svg: document.createElementNS("http://www.w3.org/2000/svg", "svg") }; n.svg.setAttribute("viewBox", `0 0 ${T.trang[i].w} ${T.trang[i].h}`); n.svg.setAttribute("preserveAspectRatio", "none"); d.append(n.svg); tam.append(d); node.set(i, n); veDt(i); }
      Object.assign(n.d.style, { left: v.x + "px", top: v.y + "px", width: v.w + "px", height: v.h + "px" });
      if (n.ro && n.ro.z !== z) { n.ro.c.remove(); n.ro = null; }
    } else if (n) { n.task?.cancel(); n.d.remove(); node.delete(i); }
  });
  const s = $("#so"); s.textContent = `${trangHienTai() + 1} / ${vt.length}`; s.hidden = false; clearTimeout(tSo); tSo = setTimeout(() => s.hidden = true, 1600);
  clearTimeout(tVe); tVe = setTimeout(veTiep, 60);
}
const TOI = 11e6;                                  // giới hạn điểm ảnh mỗi trang, tránh hết bộ nhớ
async function veTiep() {
  if (!T || dangVe) return;
  const nay = T, dpr = devicePixelRatio || 1, trong = thay(), ganh = [...new Set([...trong, ...node.keys()])].filter(i => node.has(i));
  for (const i of ganh) {
    const n = node.get(i), t = T.trang[i]; let s = z * dpr; const max = Math.sqrt(TOI / (t.w * t.h)); const thua = s > max; if (thua) s = max;
    let viec = null;
    if (!n.s || Math.abs(n.s - s) / s > .02) viec = async () => {
      const c = el("canvas"); c.width = Math.round(t.w * s); c.height = Math.round(t.h * s);
      if (!await ve(n, i, c, s)) return; n.c?.remove(); n.d.prepend(c); n.c = c; n.s = s;
    };
    else if (thua && trong.includes(i)) {          // phóng rất to: vẽ thêm riêng phần đang nhìn cho nét
      const v = vt[i], x = Math.max(0, cuon.scrollLeft - v.x), y = Math.max(0, cuon.scrollTop - v.y), w = Math.min(v.w - x, cuon.clientWidth), h = Math.min(v.h - y, cuon.clientHeight);
      const o = n.ro; if (w > 1 && h > 1 && (!o || o.z !== z || x < o.x - 1 || y < o.y - 1 || x + w > o.x + o.w + 1 || y + h > o.y + o.h + 1)) viec = async () => {
        const c = el("canvas", "ro"), zz = z; c.width = Math.round(w * dpr); c.height = Math.round(h * dpr); Object.assign(c.style, { left: x + "px", top: y + "px", width: w + "px", height: h + "px" });
        if (!await ve(n, i, c, zz * dpr, [1, 0, 0, 1, -x * dpr, -y * dpr])) return; n.ro?.c.remove(); n.ro = null; if (zz === z) { n.svg.before(c); n.ro = { c, z: zz, x, y, w, h }; }
      };
    }
    if (viec) { dangVe = viec(); try { await dangVe; } catch (e) { console.error(e); n.s ||= s; } dangVe = null; if (T === nay) tVe = setTimeout(veTiep, 0); return; }
  }
}
async function ve(n, i, canvas, s, transform) {
  const pg = await T.doc.getPage(i + 1); if (node.get(i) !== n) return false;
  n.task = pg.render({ canvas, viewport: pg.getViewport({ scale: s }), transform });
  try { await n.task.promise; } catch (e) { if (e?.name === "RenderingCancelledException") return false; throw e; }
  return node.get(i) === n;
}
function phong(k, cx, cy) {                        // phóng quanh điểm (cx,cy) trên màn hình
  const z0 = z, x = cuon.scrollLeft + cx, y = cuon.scrollTop + cy; let i = vt.findIndex(v => v.y + v.h + LE > y); if (i < 0) i = vt.length - 1;
  const v = vt[i], px = (x - v.x) / z, py = (y - v.y) / z;
  z = Math.max(zRong() * .5, Math.min(zRong() * 12, k)); if (z === z0) return; boTri(); dat();
  cuon.scrollLeft = vt[i].x + px * z - cx; cuon.scrollTop = vt[i].y + py * z - cy; dat(); datGo(); if (chon) veDt(chon.p);
}
function toi(i, y = 0) { cuon.scrollTop = vt[i].y + y * z - LE; dat(); }
new ResizeObserver(() => {
  if (!T) return; const i = trangHienTai(), v = vt[i], fy = (cuon.scrollTop - v.y) / v.h, vua = Math.abs(z / (T.zr || 1) - 1) < .01;
  if (vua && Math.abs(cuon.clientWidth - T.rw) > 1) z = zRong(); T.zr = zRong(); T.rw = cuon.clientWidth;
  boTri(); cuon.scrollTop = vt[i].y + fy * vt[i].h; dat(); if (go) hienGo();
}).observe(cuon);
cuon.addEventListener("scroll", dat, { passive: true });

// ---------------------------------------------------------------- vẽ đối tượng (SVG)
function svgDt(o) {
  if (o.k === "chu") return `<text font-family="${FONT[o.f]}" font-size="${o.s}" fill="${o.m}" xml:space="preserve" style="white-space:pre">` + o.t.split("\n").map((d, i) => `<tspan x="${o.x}" y="${o.y + (i * GIAN + .98) * o.s}">${thoat(d)}</tspan>`).join("") + "</text>";
  const d = net(o).map(svgD).join(""); return `<path d="${d}" fill="none" stroke="${o.m}" stroke-width="${day(o)}" stroke-linecap="round" stroke-linejoin="round"${o.k === "to" ? ' stroke-opacity=".38" style="mix-blend-mode:multiply"' : ""}/>`;
}
function veDt(i) {
  const n = node.get(i); if (!n) return;
  let s = (tk?.kq || []).filter(k => k.p === i).map(k => `<rect x="${k.x}" y="${k.y}" width="${k.w}" height="${k.h}" fill="${k === tk.kq[tk.i] ? "#E0A93B" : "#FBE27A"}" style="mix-blend-mode:multiply"/>`).join("");
  s += ds.filter(o => o.p === i && o !== go?.cu).map(svgDt).join("");
  if (chon && chon.p === i) {
    const [a, b, c, d] = khung(chon), e = 5 / z, r = 9 / z;
    s += `<rect x="${a - e}" y="${b - e}" width="${c - a + 2 * e}" height="${d - b + 2 * e}" fill="#A62B4E12" stroke="#A62B4E" stroke-width="${1.6 / z}" stroke-dasharray="${5 / z} ${4 / z}"/><circle cx="${c + e}" cy="${d + e}" r="${r}" fill="#E0A93B" stroke="#fff" stroke-width="${2.4 / z}"/>`;
  }
  n.svg.innerHTML = s;
}
const veHet = () => { for (const i of node.keys()) veDt(i); };
function dat_ds(moi, giuChon = null) {             // mọi thay đổi đều đi qua đây
  qua.push(ds); if (qua.length > 300) qua.shift(); sau = []; ds = moi; chon = giuChon; capNhat();
}
let tNhap;
function capNhat() {
  veHet(); $("#b_undo").disabled = !qua.length; $("#b_redo").disabled = !sau.length;
  const v = T ? (sua() ? "Chưa lưu thay đổi" : `${T.trang.length} trang`) : ""; $("#ten span").textContent = v; veKieu();
  clearTimeout(tNhap); if (T) tNhap = setTimeout(luuNhap, 700);
}
function luuNhap() { clearTimeout(tNhap); if (!T) return; sua() ? may.nhap(JSON.stringify({ ten: T.ten, ghi: T.ghi, moi: T.moi, ds })) : may.xoaNhap(); }
document.addEventListener("visibilitychange", () => { if (document.hidden) { if (go) xongGo(); luuNhap(); } });
$("#b_undo").onclick = () => { xongGo(); if (!qua.length) return; sau.push(ds); ds = qua.pop(); chon = null; capNhat(); };
$("#b_redo").onclick = () => { xongGo(); if (!sau.length) return; qua.push(ds); ds = sau.pop(); chon = null; capNhat(); };

// ---------------------------------------------------------------- công cụ
function datCong(c) {
  xongGo(); if (T?.khoa && c !== "xem") return bao("Tệp này có đặt mật khẩu nên bản điện thoại chỉ xem được.", 3800);
  cong = c; chon = null; document.querySelectorAll("#cong button").forEach(b => b.classList.toggle("on", b.dataset.c === c)); veHet(); veKieu();
  if (c === "ki") chonKi();
}
document.querySelectorAll("#cong button").forEach(b => b.onclick = () => datCong(b.dataset.c));
function veKieu() {
  const k = $("#kieu"), c = go ? "chu" : chon ? "chon" : cong; k.replaceChildren(); k.hidden = true; if (!T) return;
  const nut = (cls, h, on, f, ten) => { const b = el("button", cls + (on ? " on" : ""), h); if (ten) b.setAttribute("aria-label", ten); b.onpointerdown = e => { if (go) e.preventDefault(); }; b.onclick = f; k.append(b); return b; };
  const mau = (ds_, m, f) => ds_.forEach(x => nut("mau", `<i style="background:${x}"></i>`, x === m, () => f(x), "Màu " + x)), vach = () => k.append(el("div", "vach"));
  const ngon = () => { if (tc.co_but) { vach(); nut("vien", tc.ngon ? "Ngón tay: vẽ" : "Ngón tay: cuộn", false, () => { tc.ngon = !tc.ngon; nhoTc(); veKieu(); }); } };
  if (c === "but" || c === "to") {
    const t = tc[c]; mau(c === "but" ? MAU : MAUTO, t.m, x => { t.m = x; nhoTc(); veKieu(); }); vach();
    (c === "but" ? [1.2, 2.2, 4, 7] : [9, 14, 22]).forEach(w => nut("net", `<i style="height:${c === "but" ? w * 1.3 : w * .8}px"></i>`, w === t.w, () => { t.w = w; nhoTc(); veKieu(); }, "Nét " + w)); ngon();
  } else if (c === "tay") { k.append(el("small", "", "Rê qua nét vẽ, chữ hoặc chữ kí để xoá.")); ngon(); }
  else if (c === "chu") {
    if (!go) k.append(el("small", "", "Chạm vào chỗ cần gõ."));
    const t = go ? go.o : tc.chu, d = x => { Object.assign(tc.chu, x); nhoTc(); if (go) { Object.assign(go.o, x); hienGo(); } veKieu(); };
    if (go) nut("vien", hinh("check") + "Xong", false, () => xongGo());
    nut("vien", "A−", false, () => d({ s: Math.max(6, Math.round(t.s) - 1) }), "Chữ nhỏ hơn"); k.append(el("small", "", `${Math.round(t.s)}`)); nut("vien", "A+", false, () => d({ s: Math.min(96, Math.round(t.s) + 1) }), "Chữ to hơn");
    vach(); mau(["#111111", MAU[0], MAU[1]], t.m, m => d({ m })); vach();
    nut("vien", '<span style="font-family:HTcochan">Có chân</span>', t.f === "serif", () => d({ f: "serif" })); nut("vien", '<span style="font-family:HTkhongchan">Không chân</span>', t.f === "sans", () => d({ f: "sans" }));
  } else if (c === "chon") {
    const thay_ = o => dat_ds(ds.map(x => x === chon ? o : x), o);
    if (chon.k === "chu") nut("vien", hinh("edit") + "Sửa chữ", false, () => moGo(chon.p, chon.x, chon.y, chon));
    nut("vien", "−", false, () => thay_(coDan(chon, 1 / 1.12)), "Nhỏ hơn"); nut("vien", "+", false, () => thay_(coDan(chon, 1.12)), "To hơn");
    nut("vien", hinh("trash") + "Xoá", false, () => dat_ds(ds.filter(x => x !== chon))); vach();
    mau(chon.k === "to" ? MAUTO : MAU, chon.m, m => thay_({ ...chon, m }));
  } else if (c === "ki") { k.append(el("small", "", choKi ? "Chạm vào chỗ cần kí." : "Chọn chữ kí trước.")); nut("vien", hinh("signature") + "Chữ kí khác", false, chonKi); }
  else return;
  k.hidden = false;
}

// ---------------------------------------------------------------- gõ chữ
let go = null; const oDo = document.createElement("canvas").getContext("2d");
const rongChu = (t, s, f) => { oDo.font = `100px ${FONT[f]}`; return Math.max(...t.split("\n").map(d => oDo.measureText(d).width)) * s / 100; };
function moGo(p, x, y, cu) {
  xongGo(); const a = document.createElement("textarea"); a.id = "go"; a.rows = 1; a.setAttribute("autocapitalize", "sentences"); a.spellcheck = false;
  go = { a, cu, o: cu ? { ...cu } : { k: "chu", p, x, y: y - tc.chu.s * .7, t: "", m: tc.chu.m, s: tc.chu.s, f: tc.chu.f } };
  chon = null; a.value = go.o.t; a.oninput = datGo; tam.append(a); veDt(p); a.focus(); hienGo(); veKieu();
}
function datGo() {
  if (!go) return; const { a, o } = go, v = vt[o.p], dong = a.value.split("\n").length;
  Object.assign(a.style, { left: v.x + o.x * z + "px", top: v.y + o.y * z + "px", fontFamily: FONT[o.f], fontSize: o.s * z + "px", color: o.m, width: rongChu(a.value || " ", o.s, o.f) * z + o.s * z * .8 + "px", height: dong * o.s * z * GIAN + 3 + "px" });
}
function hienGo() {                                // giữ ô gõ nằm trên bàn phím
  datGo(); const a = go.a, t = a.offsetTop, b = t + a.offsetHeight, l = a.offsetLeft;
  if (b > cuon.scrollTop + cuon.clientHeight - 12) cuon.scrollTop = b - cuon.clientHeight + 24; if (t < cuon.scrollTop + 8) cuon.scrollTop = t - 16;
  if (l < cuon.scrollLeft || l > cuon.scrollLeft + cuon.clientWidth - 60) cuon.scrollLeft = l - 30; dat();
}
function xongGo() {
  if (!go) return; const { a, cu, o } = go, t = a.value.normalize("NFC").replace(/\s+$/, ""); go = null; a.remove();
  if (!t) { cu ? dat_ds(ds.filter(x => x !== cu)) : (veDt(o.p), veKieu()); return; }
  const n = { ...o, t, rong: rongChu(t, o.s, o.f) };
  if (cu && JSON.stringify(cu) === JSON.stringify(n)) { veDt(o.p); veKieu(); return; }
  dat_ds(cu ? ds.map(x => x === cu ? n : x) : [...ds, n]);
}

// ---------------------------------------------------------------- chữ kí
const tung = e => { const v = e.getCoalescedEvents?.(); return v?.length ? v : [e]; };   // đủ mọi điểm giữa hai khung hình
let choKi = null;
function chonKi() {
  choKi = null; const co = nho("chuki") || []; if (!co.length) return veChuKi();
  bang((b, dong) => {
    b.append(el("h3", "", "Chọn chữ kí")); const d = el("div"); d.id = "ds_ki";
    co.forEach((c, i) => { const o = el("div"), n = el("button", "mk", `<svg viewBox="-4 -4 ${c.r * 100 + 8} 108">${svgDt({ k: "ki", x: 0, y: 0, w: c.r * 100, h: 100, net: c.net, d: c.d, m: c.m })}</svg>`), x = el("button", "xk", hinh("close")); x.setAttribute("aria-label", "Xoá chữ kí này"); n.setAttribute("aria-label", "Dùng chữ kí này");
      n.onclick = () => { choKi = c; dong(); bao("Chạm vào chỗ cần kí."); }; x.onclick = () => { co.splice(i, 1); nho("chuki", co); dong(); chonKi(); }; o.append(n, x); d.append(o); });
    const h = el("div", "hang"), m = el("button", "chinh", "Vẽ chữ kí mới"); m.onclick = () => { dong(); veChuKi(); }; h.append(m); b.append(d, h);
  }, () => { veKieu(); });
}
function veChuKi() {
  let nets = [], m = MAU[0];
  bang((b, dong) => {
    b.append(el("h3", "", "Vẽ chữ kí")); const s = document.createElementNS("http://www.w3.org/2000/svg", "svg"); s.id = "ve_ki"; let n = null;
    const ve_ = () => s.innerHTML = nets.map(p => `<path d="${svgD(p)}" fill="none" stroke="${m}" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/>`).join("");
    const d = e => { const r = s.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
    s.onpointerdown = e => { s.setPointerCapture(e.pointerId); n = { id: e.pointerId, p: [d(e)] }; nets.push(n.p); ve_(); };
    s.onpointermove = e => { if (n?.id === e.pointerId) { for (const q of tung(e)) n.p.push(d(q)); ve_(); } }; s.onpointerup = s.onpointercancel = () => n = null;
    const mm = el("div", "hang"); mm.style.marginBottom = "12px"; const h = el("div", "hang");
    MAU.slice(0, 3).forEach(x => { const q = el("button", "mau" + (x === m ? " on" : ""), `<i style="background:${x}"></i>`); q.style.cssText = "flex:none;min-width:0;width:44px;height:44px;padding:0;background:none" ; q.setAttribute("aria-label", "Màu " + x); q.onclick = () => { m = x; mm.querySelectorAll(".mau").forEach(t => t.classList.toggle("on", t === q)); ve_(); }; mm.append(q); });
    const k = el("button", "chinh", "Dùng chữ kí này"), x = el("button", "", "Vẽ lại"); x.onclick = () => { nets = []; ve_(); };
    k.onclick = () => {
      const g = nets.flat(); if (g.length < 4) return bao("Hãy kí vào khung trước.");
      const xs = g.map(p => p[0]), ys = g.map(p => p[1]), a = Math.min(...xs), c = Math.min(...ys), w = Math.max(12, Math.max(...xs) - a), hh = Math.max(12, Math.max(...ys) - c);
      choKi = { r: w / hh, d: 3.2 / w, m, net: nets.map(p => gon(p, .5).map(([u, v]) => [+((u - a) / w).toFixed(4), +((v - c) / hh).toFixed(4)])) };
      nho("chuki", [choKi, ...(nho("chuki") || [])].slice(0, 6)); dong(); bao("Chạm vào chỗ cần kí.");
    }; h.append(k, x); b.append(s, mm, h);
  }, () => veKieu());
}

// ---------------------------------------------------------------- cử chỉ
const ngon = new Map(); let viec = null, da = null, chamTruoc = 0;
function diem(e) {                                 // màn hình → {p, x, y} trên trang
  const r = cuon.getBoundingClientRect(), x = e.clientX - r.left + cuon.scrollLeft, y = e.clientY - r.top + cuon.scrollTop;
  let i = vt.findIndex(v => y < v.y + v.h + LE / 2); if (i < 0) i = vt.length - 1; const v = vt[i]; return { p: i, x: (x - v.x) / z, y: (y - v.y) / z, trong: x >= v.x && x <= v.x + v.w && y >= v.y && y <= v.y + v.h };
}
const duoi = (d, r = 7) => { for (let i = ds.length - 1; i >= 0; i--) if (ds[i].p === d.p && trung(ds[i], d.x, d.y, r / z)) return ds[i]; };
const trenMan = (d, p) => ({ x: (d.p === p ? d.x : d.x + (vt[d.p].x - vt[p].x) / z), y: d.y + (vt[d.p].y - vt[p].y) / z });
function xoaQua(d) { const x = ds.filter(o => !(o.p === d.p && trung(o, d.x, d.y, 8 / z))); if (x.length !== ds.length) { ds = x; veDt(d.p); } }
cuon.addEventListener("pointerdown", e => {
  if (!T || e.target.id === "go") return; e.preventDefault(); cancelAnimationFrame(da); if (go) { xongGo(); viec = { k: "bo" }; ngon.set(e.pointerId, e); return; }
  if (e.pointerType === "pen" && !tc.co_but) { tc.co_but = true; tc.ngon = false; nhoTc(); veKieu(); }
  if (e.pointerType === "touch" && viec?.but) return;                              // đang viết bằng bút: bỏ qua lòng bàn tay
  if (e.pointerType === "pen") ngon.clear();
  ngon.set(e.pointerId, e); try { cuon.setPointerCapture(e.pointerId); } catch { /* sự kiện giả lập */ }
  if (ngon.size === 2) { huyViec(); const [a, b] = [...ngon.values()]; viec = { k: "chum", kc: Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY), z, mx: (a.clientX + b.clientX) / 2, my: (a.clientY + b.clientY) / 2 }; return; }
  if (ngon.size > 2) return;
  const d = diem(e), but = e.pointerType !== "touch", duocVe = but || tc.ngon || !tc.co_but, g = { x0: e.clientX, y0: e.clientY, t0: e.timeStamp, id: e.pointerId, but: e.pointerType === "pen" };
  if (chon) {
    const q = trenMan(d, chon.p), [a, b, c, h] = khung(chon), r = 16 / z;
    if (Math.hypot(q.x - c - 5 / z, q.y - h - 5 / z) < 24 / z) return void (viec = { ...g, k: "co", o: chon, cu: ds, dai: Math.hypot(c - a, h - b) });
    if (q.x > a - r && q.x < c + r && q.y > b - r && q.y < h + r) return void (viec = { ...g, k: "doi", o: chon, cu: ds, q });
  }
  if ((cong === "but" || cong === "to") && duocVe) {
    if (!d.trong) return void (viec = { ...g, k: "cuon", x: e.clientX, y: e.clientY, vx: 0, vy: 0, t: e.timeStamp });
    viec = { ...g, k: "ve", p: d.p, pts: [[d.x, d.y]], n: document.createElementNS("http://www.w3.org/2000/svg", "path") };
    node.get(d.p).svg.append(viec.n); veNet();
  } else if (cong === "tay" && duocVe) { viec = { ...g, k: "tay", cu: ds }; xoaQua(d); }
  else viec = { ...g, k: "cuon", x: e.clientX, y: e.clientY, vx: 0, vy: 0, t: e.timeStamp };
});
function veNet() { const t = tc[cong]; const o = { k: cong, pts: viec.pts, m: t.m, w: t.w }; viec.n.setAttribute("d", svgD(o.pts)); for (const [k, v] of Object.entries({ fill: "none", stroke: t.m, "stroke-width": t.w, "stroke-linecap": "round", "stroke-linejoin": "round", "stroke-opacity": cong === "to" ? .38 : 1 })) viec.n.setAttribute(k, v); if (cong === "to") viec.n.style.mixBlendMode = "multiply"; }
function huyViec() {
  if (!viec) return; if (viec.k === "ve") viec.n.remove(); if (viec.cu && ds !== viec.cu) { ds = viec.cu; if (viec.o) chon = viec.o; veHet(); } viec = null;
}
cuon.addEventListener("pointermove", e => {
  if (!ngon.has(e.pointerId) || !viec) return; ngon.set(e.pointerId, e);
  if (viec.k === "chum") {
    if (ngon.size < 2) return; const [a, b] = [...ngon.values()], kc = Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY), mx = (a.clientX + b.clientX) / 2, my = (a.clientY + b.clientY) / 2, r = cuon.getBoundingClientRect();
    cuon.scrollLeft -= mx - viec.mx; cuon.scrollTop -= my - viec.my; viec.mx = mx; viec.my = my; phong(viec.z * kc / Math.max(20, viec.kc), mx - r.left, my - r.top); return;
  }
  if (e.pointerId !== viec.id) return; const d = diem(e);
  if (viec.k === "cuon") {
    if (!viec.dong && Math.hypot(e.clientX - viec.x0, e.clientY - viec.y0) < 7) return; viec.dong = true;
    const dx = viec.x - e.clientX, dy = viec.y - e.clientY, dt = Math.max(1, e.timeStamp - viec.t); cuon.scrollLeft += dx; cuon.scrollTop += dy;
    viec.vx = .7 * viec.vx + .3 * dx / dt; viec.vy = .7 * viec.vy + .3 * dy / dt; viec.x = e.clientX; viec.y = e.clientY; viec.t = e.timeStamp;
  } else if (viec.k === "ve") {
    for (const q of tung(e)) { const u = trenMan(diem(q), viec.p), c = viec.pts.at(-1); if (Math.hypot(u.x - c[0], u.y - c[1]) * z > 1.2) viec.pts.push([u.x, u.y]); } veNet();
  } else if (viec.k === "tay") xoaQua(d);
  else if (viec.k === "doi") {
    if (!viec.dong && Math.hypot(e.clientX - viec.x0, e.clientY - viec.y0) < 5) return; viec.dong = true; const q = trenMan(d, viec.o.p), n = doi(viec.o, q.x - viec.q.x, q.y - viec.q.y); ds = viec.cu.map(x => x === viec.o ? n : x); chon = n; veDt(n.p);
  } else if (viec.k === "co") { viec.dong = true; const q = trenMan(d, viec.o.p), [a, b] = khung(viec.o), n = coDan(viec.o, Math.max(.05, Math.hypot(Math.max(1, q.x - a - 5 / z), Math.max(1, q.y - b - 5 / z)) / viec.dai)); ds = viec.cu.map(x => x === viec.o ? n : x); chon = n; veDt(n.p); }
});
function nha(e) {
  if (!ngon.delete(e.pointerId) || !viec) return; const v = viec;
  if (v.k === "chum" || v.k === "bo") { if (!ngon.size) viec = null; else if (v.k === "chum") viec = { k: "bo" }; return; }
  if (e.pointerId !== v.id) return; if (e.type === "pointercancel") return huyViec(); viec = null;
  if (v.k === "ve") { v.n.remove(); const t = tc[cong === "to" ? "to" : "but"], r = x => +x.toFixed(2); return dat_ds([...ds, { k: cong, p: v.p, m: t.m, w: t.w, pts: gon(v.pts, .35 / z).map(([x, y]) => [r(x), r(y)]) }]); }
  if (v.k === "tay") { if (ds !== v.cu) { const m = ds; ds = v.cu; dat_ds(m); } return; }
  if (v.k === "doi" || v.k === "co") { if (v.dong) { const m = ds, c = chon; ds = v.cu; dat_ds(m, c); } else if (v.o.k === "chu") moGo(v.o.p, v.o.x, v.o.y, v.o); return; }
  if (v.dong) return quan(v, e.timeStamp); cham(e);
}
cuon.addEventListener("pointerup", nha); cuon.addEventListener("pointercancel", nha);
function quan(v, t) {                              // cuộn theo quán tính
  if (t - v.t > 60) return; let { vx, vy } = v, a = performance.now();
  const b = n => { const dt = Math.min(40, n - a); a = n; cuon.scrollLeft += vx * dt; cuon.scrollTop += vy * dt; const k = Math.exp(-dt / 340); vx *= k; vy *= k; if (Math.hypot(vx, vy) > .03) da = requestAnimationFrame(b); }; da = requestAnimationFrame(b);
}
function cham(e) {
  const d = diem(e), o = duoi(d), r = cuon.getBoundingClientRect();
  if (cong === "chu") { if (chon) { chon = null; veHet(); veKieu(); return; } if (o?.k === "chu") return moGo(o.p, o.x, o.y, o); if (d.trong) moGo(d.p, d.x, d.y); return; }
  if (cong === "ki" && choKi && d.trong) {
    const W = T.trang[d.p].w, w = Math.min(W * .32, 60 * choKi.r), n = { k: "ki", p: d.p, x: d.x - w / 2, y: d.y - w / choKi.r / 2, w, h: w / choKi.r, m: choKi.m, d: choKi.d, net: choKi.net }; choKi = null; dat_ds([...ds, n], n); datCongNhe("xem"); chon = n; veHet(); veKieu(); return bao("Kéo để dời, kéo chấm vàng để phóng to.");
  }
  if (cong === "ki" && !choKi) return chonKi();
  if (o && !T.khoa) { chon = o; veHet(); veKieu(); return; } if (chon) { chon = null; veHet(); veKieu(); return; }
  if (cong === "xem") { if (e.timeStamp - chamTruoc < 320) { chamTruoc = 0; const f = zRong(); phong(z > f * 1.2 ? f : f * 2.4, e.clientX - r.left, e.clientY - r.top); } else chamTruoc = e.timeStamp; }
}
function datCongNhe(c) { cong = c; document.querySelectorAll("#cong button").forEach(b => b.classList.toggle("on", b.dataset.c === c)); }
cuon.addEventListener("wheel", e => { if (!T) return; if (e.ctrlKey) { e.preventDefault(); const r = cuon.getBoundingClientRect(); phong(z * Math.exp(-e.deltaY / 300), e.clientX - r.left, e.clientY - r.top); } else { cuon.scrollTop += e.deltaY; cuon.scrollLeft += e.deltaX; } }, { passive: false });
document.addEventListener("contextmenu", e => { if (e.target.tagName !== "INPUT" && e.target.tagName !== "TEXTAREA") e.preventDefault(); });

// ---------------------------------------------------------------- mở, lưu
async function moPdf(b, ten, ghiDuoc, nhapDs) {
  let khoa = false; const { goc, ds: cu } = await docLai(b); let saiMk = false;
  const nv = pdfjs.getDocument({ data: goc.slice(), cMapUrl: LIB + "cmaps/", cMapPacked: true, standardFontDataUrl: LIB + "standard_fonts/", wasmUrl: LIB + "wasm/", iccUrl: LIB + "iccs/", isEvalSupported: false });
  nv.onPassword = async (f) => { cho(null); const p = await nhap(saiMk ? "Mật khẩu chưa đúng, nhập lại" : "Tệp có mật khẩu", { type: "password" }); saiMk = true; if (p) { cho("Đang mở…"); f(p); } else nv.destroy(); };
  const doc = await nv.promise, info = (await doc.getMetadata().catch(() => null))?.info; khoa = saiMk || !!info?.EncryptFilterName;
  const trang = []; for (let i = 1; i <= doc.numPages; i++) { const v = (await doc.getPage(i)).getViewport({ scale: 1 }); trang.push({ w: v.width, h: v.height, M: v.transform }); }
  donTep(); const d = nhapDs || cu; T = { doc, ten, ghi: ghiDuoc, goc, khoa, trang, luu: nhapDs ? null : d }; ds = d; rongMax = Math.max(...trang.map(t => t.w));
  $("#chao").hidden = true; $("#cong").hidden = false; $("#ten b").textContent = ten; document.body.classList.add("mo"); nutDau();
  T.rw = cuon.clientWidth; T.zr = z = zRong(); boTri(); cuon.scrollTop = 0; dat(); datCongNhe("xem"); capNhat(); if (khoa) bao("Tệp có mật khẩu: bản điện thoại chỉ xem được, chưa sửa được.", 4200);
}
function donTep() {
  T?.doc.loadingTask.destroy(); for (const n of node.values()) { n.task?.cancel(); n.d.remove(); } node.clear(); go?.a.remove(); go = null; T = null; ds = []; qua = []; sau = []; chon = null; viec = null; ngon.clear(); tk = null; $("#tim").hidden = true; $("#so").hidden = true;
}
function nutDau() { for (const b of ["b_undo", "b_redo", "b_luu", "b_menu", "b_ve"]) $("#" + b).hidden = !T; }
function veChao() { donTep(); $("#chao").hidden = false; $("#cong").hidden = $("#kieu").hidden = true; $("#ten b").textContent = "PDF-HT"; $("#ten span").textContent = ""; nutDau(); veGanDay(); }
function veGanDay() {
  const g = may.ganDay(), d = $("#ganday"); d.replaceChildren(); if (!g.length) return; d.append(el("h2", "", "Mở gần đây"));
  g.forEach(({ ten, uri }) => { const b = el("button", "", hinh("pages") + `<span>${thoat(ten)}</span>`); b.onclick = () => may.moGanDay(uri); d.append(b); });
}
async function roi() {                             // có thay đổi chưa lưu thì hỏi trước. true = được đi tiếp
  xongGo(); if (!sua()) return true;
  const v = await hoi("Lưu thay đổi?", `“${T.ten}” có phần chưa lưu.`, [["Lưu", "l"], ["Không lưu", "k"], ["Ở lại", "o"]]);
  if (v === "l") return await luu("luu"); if (v !== "k") return false; may.xoaNhap(); return true;
}
nghe.bao = d => bao(d.t, 4500);
nghe.mo = async ({ ten, ghi: g, loi }) => {
  if (loi) return bao(loi, 4000); if (T && !await roi()) return; cho("Đang mở…");
  try { const b = await may.layTep(); await moPdf(b, ten, g); may.nhanTep(); may.xoaNhap(); }
  catch (e) { console.error(e); if (!/destroyed|Worker was/i.test(e?.message || "")) bao("Không mở được tệp này. Tệp có thể bị hỏng hoặc không phải PDF.", 4500); if (!T) veChao(); }
  cho(null);
};
async function layFont(f) { const b = new Uint8Array(await (await fetch("font/" + f)).arrayBuffer()); return { b, cat: b[0] !== 79 }; }   // "OTTO": phông CFF, nhúng cả phông
let choLuu = null; nghe.luu = r => { choLuu?.(r); choLuu = null; };
async function luu(kieu) {
  xongGo(); if (!T) return false; if (T.khoa && kieu !== "chiase") return bao("Tệp có mật khẩu nên chưa lưu thay đổi được."), false;
  if (kieu === "luu" && !T.ghi) kieu = "thanh"; if (kieu === "luu" && !sua()) return bao("Đã lưu rồi."), true;
  if (sua() && kieu !== "chiase" && await coChuKiSo(T.goc) && await hoi("Tệp có chữ kí số", "Lưu thay đổi sẽ làm chữ kí số trong tệp mất hiệu lực. Nên lưu thành bản khác.", [["Lưu bản khác", "k"], ["Vẫn lưu", "v"], ["Thôi", ""]]).then(v => { if (v === "k") kieu = "thanh"; return !v; })) return false;
  cho(kieu === "chiase" ? "Đang chuẩn bị…" : "Đang lưu…"); const day_ = ds;
  try {
    const b = await ghi(T.goc, ds, T.trang.map(t => t.M), layFont); const x = new Promise(r => choLuu = r);
    await may.ghi(kieu, T.ten.replace(/( - (đã sửa|bản khác))?(\.pdf)?$/i, kieu === "thanh" && !T.moi ? (T.ghi ? " - bản khác.pdf" : " - đã sửa.pdf") : "$1.pdf"), b); cho(null); const r = await x;
    if (r.loi) { bao(r.loi, 4500); return false; } if (!r.ok) return false;
    if (kieu !== "chiase") { T.luu = day_; if (r.ten) { T.ten = r.ten; T.ghi = true; T.moi = false; $("#ten b").textContent = r.ten; } capNhat(); may.xoaNhap(); bao("✓ Đã lưu " + T.ten); } return true;
  } catch (e) { console.error(e); cho(null); bao("Chưa lưu được: " + (e?.message || e), 5000); return false; }
}
async function trangTrang() {
  if (T && !await roi()) return; const d = await window.PDFLib.PDFDocument.create(); d.addPage([595.28, 841.89]); const b = await d.save({ useObjectStreams: false });
  await moPdf(b, "Trang trắng.pdf", false); T.moi = true; await may.ghi("goc", T.ten, b); datCong("but");
}
async function themTrang() {                       // chèn một trang trắng sau trang đang xem
  xongGo(); if (T.khoa) return bao("Tệp có mật khẩu nên chưa thêm trang được."); const i = trangHienTai(); cho("Đang thêm trang…");
  try {
    const d = await window.PDFLib.PDFDocument.load(T.goc, { updateMetadata: false }), t = T.trang[i]; d.insertPage(i + 1, [t.w, t.h]); const b = await d.save({ useObjectStreams: false, updateFieldAppearances: false }), ten = T.ten, g = T.ghi, moi = T.moi;
    const n = ds.map(o => o.p > i ? { ...o, p: o.p + 1 } : o); await moPdf(b, ten, g, n); T.moi = moi; await may.ghi("goc", ten, b); capNhat(); toi(i + 1); bao("Đã thêm trang trắng.");
  } catch (e) { console.error(e); bao("Chưa thêm được trang."); } cho(null);
}

// ---------------------------------------------------------------- tìm chữ
let tk = null; const bo = s => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/đ/g, "d").replace(/Đ/g, "D").toLowerCase();
async function tim(q) {
  const l = tk = { q, kq: [], i: -1 }; const k = bo(q.trim()); $("#tim_so").textContent = ""; if (!k) { tk = null; return veHet(); } const nay = T, tu = trangHienTai(); $("#tim_so").textContent = "…";
  for (let p = 0; p < T.trang.length; p++) {
    const pg = await T.doc.getPage(p + 1), c = await pg.getTextContent({ disableNormalization: false }); if (tk !== l || T !== nay) return;
    let s = "", ban = []; for (const it of c.items) { if (it.str === undefined) continue; for (const [j, ch] of [...it.str.normalize("NFC")].entries()) { const n = bo(ch) || ""; for (const x of n) { s += x; ban.push([it, j]); } } if (it.hasEOL) { s += " "; ban.push(null); } }
    for (let i = s.indexOf(k); i >= 0; i = s.indexOf(k, i + k.length)) {
      const nh = new Map(); for (let j = i; j < i + k.length; j++) if (ban[j]) { const [it, u] = ban[j], g = nh.get(it) || [u, u]; g[1] = u; nh.set(it, g); }
      let dau = true; for (const [it, [a, b]] of nh) {
        const ch = [...it.str.normalize("NFC")]; oDo.font = `100px ${FONT.serif}`; const bd = k_ => oDo.measureText(ch.slice(0, k_).join("")).width, tong = bd(ch.length) || 1, t = it.transform, hs = Math.hypot(t[0], t[1]) || 1, ux = t[0] / hs, uy = t[1] / hs, H = it.height || Math.hypot(t[2], t[3]), M = T.trang[p].M;
        const g = [[bd(a) / tong, -.22], [bd(b + 1) / tong, -.22], [bd(b + 1) / tong, .85], [bd(a) / tong, .85]].map(([f, h]) => nhan(M, [t[4] + ux * f * it.width - uy * h * H, t[5] + uy * f * it.width + ux * h * H])), xs = g.map(q_ => q_[0]), ys = g.map(q_ => q_[1]);
        l.kq.push({ p, x: Math.min(...xs), y: Math.min(...ys), w: Math.max(...xs) - Math.min(...xs), h: Math.max(...ys) - Math.min(...ys), dau }); dau = false;
      }
    }
    if (l.i < 0 && p >= tu && l.kq.length) { const d = l.kq.findIndex(k_ => k_.p >= tu); if (d >= 0) denKq(d); }
  }
  if (l.i < 0 && l.kq.length) denKq(0); demKq(); veHet(); if (!l.kq.length) $("#tim_so").textContent = "0";
}
const demKq = () => { const d = tk.kq.filter(k => k.dau); $("#tim_so").textContent = d.length ? `${tk.kq.slice(0, tk.i + 1).filter(k => k.dau).length}/${d.length}` : "0"; };
function denKq(i) { tk.i = i; const k = tk.kq[i], v = vt[k.p]; cuon.scrollTop = v.y + k.y * z - cuon.clientHeight * .35; const x = v.x + k.x * z; if (x < cuon.scrollLeft || x + k.w * z > cuon.scrollLeft + cuon.clientWidth) cuon.scrollLeft = x - 40; dat(); veHet(); demKq(); }
function buocKq(h) { if (!tk?.kq.length) return; let i = tk.i; do i = (i + h + tk.kq.length) % tk.kq.length; while (!tk.kq[i].dau); denKq(i); }
$("#tim_o").onkeydown = e => { if (e.key === "Enter") { tk && tk.q === e.target.value ? buocKq(1) : tim(e.target.value); e.target.blur(); } }; $("#tim_s").onclick = () => buocKq(1); $("#tim_t").onclick = () => buocKq(-1);
const dongTim = () => { $("#tim").hidden = true; tk = null; veHet(); }; $("#tim_x").onclick = dongTim;
function moTim() { datCong("xem"); $("#tim").hidden = false; $("#tim_o").focus(); $("#tim_o").select(); }

// ---------------------------------------------------------------- nút trên cùng
$("#b_luu").onclick = () => luu("luu"); $("#c_mo").onclick = () => may.moTep(); $("#c_trang").onclick = trangTrang;
$("#b_ve").onclick = async () => { if (await roi()) { may.xoaNhap(); veChao(); } };
$("#b_menu").onclick = () => { xongGo(); danhSach("PDF-HT", [["link", "Chia sẻ (Zalo, email…)", () => luu("chiase")], ["saveas", "Lưu thành tệp khác", () => luu("thanh")], ["search", "Tìm chữ", moTim],
  ["pages", "Tới trang…", async () => { const n = parseInt(await nhap(`Tới trang (1–${T.trang.length})`, { inputMode: "numeric", value: String(trangHienTai() + 1) })); if (n >= 1 && n <= T.trang.length) toi(n - 1); }], ["plus", "Thêm trang trắng sau trang này", themTrang], ["open", "Mở tệp khác", () => may.moTep()], ["info", "Giới thiệu", gioiThieu], ["cafe", "Ủng hộ tác giả ly cà phê", () => camOn()]]); };
const gioiThieu = () => bang((b, dong) => { b.append(el("h3", "", "PDF-HT cho Android 0.1"), el("p", "", "Mọi việc làm ngay trên máy, không gửi tệp lên mạng. App không xin quyền truy cập Internet.<br><br>Dùng thư viện mã nguồn mở: PDF.js (Apache 2.0), pdf-lib và fontkit (MIT). ")); const h = el("div", "hang"), k = el("button", "chinh", "Đóng"); k.onclick = () => dong(); const g = el("button", "", "Xem giấy phép"); g.onclick = async () => { const t = await (await fetch("GIAY-PHEP.txt")).text(); const v = el("p", "", thoat(t)); v.style.cssText = "white-space:pre-wrap;font-size:12px;overflow-wrap:anywhere"; h.before(v); g.remove(); }; h.append(k, g); b.append(h); });
async function camOn(tu) {                         // lời cảm ơn; mã QR là ảnh ung-ho.png nếu có
  const co = await fetch("ung-ho.png").then(r => r.ok).catch(() => false);
  bang((b, dong) => {
    b.classList.add("camon"); b.append(el("div", "ly", hinh("cafe")), el("h3", "", "Cảm ơn thầy cô đã sử dụng phiên bản miễn phí!"),
      el("p", "", "Nếu thấy PDF-HT có ích, thầy cô có thể ủng hộ tác giả một ly cà phê để tiếp thêm động lực."), el("p", "", "Không cũng không sao ạ. Mọi tính năng vẫn dùng được như thường."));
    const h = el("div", "hang"), k = el("button", co ? "" : "chinh", "Đóng"); k.onclick = () => dong();
    if (co) { const q = el("img", "qr"); q.src = "ung-ho.png"; q.alt = "Mã QR ủng hộ tác giả"; const l = el("button", "chinh", "Lưu mã QR"); l.onclick = () => may.luuQr(); b.append(q, el("p", "", "Lưu mã QR vào máy, rồi mở MoMo hoặc ứng dụng ngân hàng và chọn quét mã từ ảnh.")); h.append(l); }
    if (tu) { const t = el("button", "", "Đừng hiện lại"); t.onclick = () => { nho("camonThoi", true); dong(); }; h.append(t); }
    h.append(k); b.append(h);
  });
}
$("#c_cafe").onclick = () => camOn();
function camOnTu() {                               // tự hiện ở màn hình chính, từ lần mở thứ 3, nhiều nhất 30 ngày một lần
  const n = (nho("lanMo") || 0) + 1; nho("lanMo", n); if (n < 3 || nho("camonThoi") || Date.now() - (nho("camonLuc") || 0) < 30 * 864e5) return;
  setTimeout(() => { if (T || dongBang || !$("#cho").hidden || document.hidden) return; nho("camonLuc", Date.now()); camOn(true); }, 2500);
}
nghe.lui = () => {                                 // nút lùi của Android. true = app đã xử lý
  if (dongBang) return dongBang(), true; if (go) return xongGo(), true; if (chon) return chon = null, veHet(), veKieu(), true; if (!$("#tim").hidden) return dongTim(), true;
  if (T && cong !== "xem") return datCong("xem"), true; if (T) return $("#b_ve").click(), true; return false;
};

// ---------------------------------------------------------------- khởi động
for (const f of Object.values(FONT)) document.fonts.load(`20px ${f}`, "aữ").catch(() => {});
nutDau(); veGanDay();
(async () => {
  const n = may.docNhap(); if (n) try {
    const d = JSON.parse(n); if (await hoi("Làm tiếp phần đang dở?", `“${d.ten}” có thay đổi chưa lưu từ lần trước.`, [["Làm tiếp", 1], ["Bỏ", 0]])) { cho("Đang mở…"); const { goc } = await docLai(await may.layNhap()); await moPdf(goc, d.ten, d.ghi, d.ds); T.moi = d.moi; capNhat(); } else may.xoaNhap();
  } catch (e) { console.error(e); may.xoaNhap(); } cho(null); may.sanSang(); camOnTu();
})();
if (!laApp) window.__thu = { moPdf, docLai, ghi, layFont, luu, get T() { return T; }, get ds() { return ds; }, get z() { return z; }, get vt() { return vt; }, phong, toi, tim, datCong, may };
