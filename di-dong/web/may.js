// Cầu nối với Android. Mở bằng trình duyệt thường thì dùng cách thay thế để thử.
const M = window.MAY;
export const laApp = !!M;
export const nghe = {};                            // app.js gắn hàm vào: mo, luu, dung
window.HT = { nhan: (ten, d) => nghe[ten]?.(d), lui: () => nghe.lui?.() ? 1 : 0 };
const cat = (b, n) => { const r = []; for (let i = 0; i < b.length; i += n) r.push(b.subarray(i, i + n)); return r; };
const b64 = u => { let s = ""; for (const c of cat(u, 8192)) s += String.fromCharCode(...c); return btoa(s); };
let tep = null;
export const may = {
  sanSang: () => M?.sanSang(),
  moTep() {
    if (M) return M.moTep();
    const i = document.createElement("input"); i.type = "file"; i.accept = "application/pdf";
    i.onchange = () => { tep = i.files[0]; if (tep) nghe.mo({ ten: tep.name, ghi: false }); }; i.click();
  },
  thuTep(ten, b) { tep = new Blob([b]); nghe.mo({ ten, ghi: false }); },
  async layTep() { return new Uint8Array(M ? await (await fetch("/may/cho.pdf?" + Date.now())).arrayBuffer() : await tep.arrayBuffer()); },
  async layNhap() { return new Uint8Array(await (await fetch("/may/goc.pdf?" + Date.now())).arrayBuffer()); },
  nhanTep: () => M?.nhanTep(),                     // chốt: tệp vừa mở thành tệp đang làm
  async ghi(kieu, ten, b) {                        // kieu: luu | thanh | chiase | goc
    if (!M) { if (kieu !== "goc") { const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([b], { type: "application/pdf" })); a.download = ten; window.__luu = b; a.click(); nghe.luu({ ok: true, ten, kieu }); } return; }
    M.batDauGhi(); for (const c of cat(b, 786432)) { M.ghiManh(b64(c)); await 0; }
    M.xongGhi(kieu, ten);
  },
  nhap: s => M ? M.nhap(s) : localStorage.setItem("nhap", s),
  docNhap: () => M ? M.docNhap() : "",
  xoaNhap: () => M?.xoaNhap(),
  ganDay: () => JSON.parse(M?.ganDay() || "[]"),
  moGanDay: u => M?.moGanDay(u),
  thoat: () => M?.thoat(),
  luuQr: () => M ? M.luuQr() : window.open("ung-ho.png"),
  rung: () => M?.rung(),
};
