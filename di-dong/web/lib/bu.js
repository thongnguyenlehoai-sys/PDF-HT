// Bù các hàm mà bộ duyệt web cũ trên Android chưa có (PDF.js cần tới). Nạp trước PDF.js, cả ở luồng phụ.
const them = (o, k, f) => { if (o && !(k in o)) Object.defineProperty(o, k, { value: f, writable: true, configurable: true }); };
them(Promise, "withResolvers", function () { let resolve, reject; const promise = new this((a, b) => { resolve = a; reject = b; }); return { promise, resolve, reject }; });
them(globalThis.AbortSignal, "any", ds => {
  const c = new AbortController(); for (const s of ds) { if (s.aborted) { c.abort(s.reason); break; } s.addEventListener("abort", () => c.abort(s.reason), { once: true, signal: c.signal }); } return c.signal;
});
them(ArrayBuffer.prototype, "transfer", function (n = this.byteLength) { const r = new ArrayBuffer(n); new Uint8Array(r).set(new Uint8Array(this, 0, Math.min(n, this.byteLength))); structuredClone(this, { transfer: [this] }); return r; });
them(ArrayBuffer.prototype, "transferToFixedLength", ArrayBuffer.prototype.transfer);
them(globalThis.ReadableStream?.prototype, Symbol.asyncIterator, async function* () { const r = this.getReader(); try { for (;;) { const { done, value } = await r.read(); if (done) return; yield value; } } finally { r.releaseLock(); } });
