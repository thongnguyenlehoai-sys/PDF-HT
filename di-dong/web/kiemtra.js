// Máy có bộ duyệt web quá cũ thì app.js không chạy được: báo rõ thay vì để màn hình đứng im.
setTimeout(function () {
  if (window.HT) return;
  var b = document.getElementById("bao"); b.className = "on"; b.style.pointerEvents = "auto";
  b.textContent = "Máy cần cập nhật “Android System WebView” và “Chrome” trong Google Play rồi mở lại PDF-HT.";
}, 6000);
