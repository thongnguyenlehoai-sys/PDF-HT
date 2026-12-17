#!/bin/zsh
# Đóng gói lại PDF-HT.app từ mã nguồn rồi cài vào /Applications.
# Dựng ở ~/.pdfht (ngoài Desktop) vì iCloud gắn nhãn lên tệp làm hỏng chữ kí ứng dụng.
set -e
export PDFHT_SRC="${0:A:h}" PDFHT_WORK="$HOME/.pdfht/build" COPYFILE_DISABLE=1 PYTHONDONTWRITEBYTECODE=1
V="$HOME/.pdfht/venv"
if [ ! -x "$V/bin/python" ]; then
  echo "▶ Tạo môi trường Python…"
  PY="$(command -v python3.12 || command -v python3)"
  "$PY" -m venv "$V"
fi
"$V/bin/python" -c "import PySide6, pymupdf, docx, PyInstaller, ziamath, openpyxl, pptx, pyhanko, Vision" 2>/dev/null || "$V/bin/pip" install -q -r "$PDFHT_SRC/requirements.txt"
rm -rf "$PDFHT_WORK" && mkdir -p "$PDFHT_WORK"
echo "▶ Vẽ biểu tượng…"
"$V/bin/python" "$PDFHT_SRC/dong-goi/bieu_tuong.py" "$PDFHT_WORK/PDF-HT.iconset" "$PDFHT_WORK/PDF-HT.icns"
"$V/bin/python" "$PDFHT_SRC/dong-goi/bieu_tuong_tep.py" "$PDFHT_WORK/tep.iconset" "$PDFHT_WORK/PDF-HT-tep.icns"
echo "▶ Đóng gói…"
"$V/bin/pyinstaller" -y --log-level ERROR --distpath "$PDFHT_WORK/dist" --workpath "$PDFHT_WORK/tmp" "$PDFHT_SRC/dong-goi/PDF-HT.spec"
A="$PDFHT_WORK/dist/PDF-HT.app"
xattr -cr "$A"
codesign --force --deep -s - "$A"
codesign --verify --deep "$A"
if pgrep -f /Applications/PDF-HT.app/Contents/MacOS/PDF-HT > /dev/null; then
  echo "✋ PDF-HT đang mở. Hãy lưu tệp, thoát PDF-HT rồi chạy lại lệnh này."
  exit 1
fi
echo "▶ Cài vào /Applications…"
rm -rf /Applications/PDF-HT.app
ditto "$A" /Applications/PDF-HT.app
LS=/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister
"$LS" -u "$A" > /dev/null 2>&1 || true
touch /Applications/PDF-HT.app
"$LS" -f /Applications/PDF-HT.app
echo "✓ Xong: /Applications/PDF-HT.app ($(du -sh /Applications/PDF-HT.app | cut -f1))"
