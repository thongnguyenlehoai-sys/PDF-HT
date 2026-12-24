// Hình học dùng chung cho màn hình (SVG) và tệp PDF. Toạ độ: điểm PDF, gốc trên-trái, theo đúng chiều mắt nhìn.
export const GIAN = 1.25;                         // giãn dòng của chữ

export function duong(p) {                         // nét tay → đường cong mượt: [["M",x,y],["Q",cx,cy,x,y],["L",x,y]]
  const r = [["M", p[0][0], p[0][1]]];
  if (p.length < 3) { const q = p[p.length - 1]; r.push(["L", q[0], q[1]]); return r; }
  for (let i = 1; i < p.length - 1; i++) {
    const c = p[i], n = p[i + 1];
    r.push(["Q", c[0], c[1], (c[0] + n[0]) / 2, (c[1] + n[1]) / 2]);
  }
  const q = p[p.length - 1]; r.push(["L", q[0], q[1]]);
  return r;
}
const f = x => +x.toFixed(2);
export const svgD = p => duong(p).map(c => c[0] + c.slice(1).map(f).join(" ")).join("");

export function net(o) {                           // các nét của đối tượng, đã đặt đúng chỗ
  if (o.k === "ki") return o.net.map(n => n.map(([x, y]) => [o.x + x * o.w, o.y + y * o.h]));
  return [o.pts];
}
export const day = o => o.k === "ki" ? Math.max(.6, o.d * o.w) : o.w;   // bề dày nét

export function khung(o) {                         // [x0,y0,x1,y1]
  if (o.k === "chu") return [o.x, o.y, o.x + o.rong, o.y + o.t.split("\n").length * o.s * GIAN];
  if (o.k === "ki") return [o.x, o.y, o.x + o.w, o.y + o.h];
  let a = 1e9, b = 1e9, c = -1e9, d = -1e9;
  for (const [x, y] of o.pts) { a = Math.min(a, x); b = Math.min(b, y); c = Math.max(c, x); d = Math.max(d, y); }
  const r = o.w / 2; return [a - r, b - r, c + r, d + r];
}
export function doi(o, dx, dy) {
  return o.pts ? { ...o, pts: o.pts.map(([x, y]) => [x + dx, y + dy]) } : { ...o, x: o.x + dx, y: o.y + dy };
}
export function coDan(o, k) {                      // phóng to, thu nhỏ quanh góc trên-trái
  if (o.k === "chu") { const s = Math.max(5, Math.min(200, o.s * k)); return { ...o, s, rong: o.rong * s / o.s }; }
  if (o.k === "ki") { const w = Math.max(16, o.w * k); return { ...o, w, h: o.h * w / o.w }; }
  const [a, b] = khung(o); return { ...o, pts: o.pts.map(([x, y]) => [a + (x - a) * k, b + (y - b) * k]) };
}
function kc(px, py, a, b) {
  const dx = b[0] - a[0], dy = b[1] - a[1], l = dx * dx + dy * dy;
  const t = l ? Math.max(0, Math.min(1, ((px - a[0]) * dx + (py - a[1]) * dy) / l)) : 0;
  return Math.hypot(px - a[0] - t * dx, py - a[1] - t * dy);
}
export function trung(o, x, y, r) {                // điểm (x,y) có chạm đối tượng không
  const [a, b, c, d] = khung(o);
  if (x < a - r || y < b - r || x > c + r || y > d + r) return false;
  if (o.k === "chu" || o.k === "ki") return true;
  const q = r + o.w / 2;
  if (o.pts.length === 1) return Math.hypot(x - o.pts[0][0], y - o.pts[0][1]) <= q;
  for (let i = 1; i < o.pts.length; i++) if (kc(x, y, o.pts[i - 1], o.pts[i]) <= q) return true;
  return false;
}
export function gon(p, e) {                        // bỏ bớt điểm thừa (Douglas–Peucker)
  if (p.length < 3) return p;
  const giu = new Uint8Array(p.length); giu[0] = giu[p.length - 1] = 1;
  const st = [[0, p.length - 1]];
  while (st.length) {
    const [i, j] = st.pop(); let m = 0, k = -1;
    for (let n = i + 1; n < j; n++) { const d = kc(p[n][0], p[n][1], p[i], p[j]); if (d > m) { m = d; k = n; } }
    if (m > e) { giu[k] = 1; st.push([i, k], [k, j]); }
  }
  return p.filter((_, i) => giu[i]);
}
export const nhan = (m, p) => [m[0] * p[0] + m[2] * p[1] + m[4], m[1] * p[0] + m[3] * p[1] + m[5]];
export function nghich([a, b, c, d, e, g]) {
  const D = a * d - b * c; return [d / D, -b / D, -c / D, a / D, (c * g - d * e) / D, (b * e - a * g) / D];
}
