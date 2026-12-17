#!/bin/zsh
# Tạo tệp cài PDF-HT-<phiên bản>.dmg để gửi cho máy Mac khác (chip Apple, macOS 13 trở lên).
# Không đụng tới bản đang cài trong /Applications.
set -e
export PDFHT_SRC="${0:A:h}" PDFHT_WORK="$HOME/.pdfht/phat-hanh" COPYFILE_DISABLE=1 PYTHONDONTWRITEBYTECODE=1
V="$HOME/.pdfht/venv-phat-hanh"
if [ ! -x "$V/bin/python" ]; then
  echo "▶ Tạo môi trường Python riêng (dùng Python và thư viện chạy được từ macOS 13)…"
  python3 -m venv "$HOME/.pdfht/uv" && "$HOME/.pdfht/uv/bin/pip" install -q uv
  U="$HOME/.pdfht/uv/bin/uv"
  export UV_PYTHON_INSTALL_DIR="$HOME/.pdfht/python"
  "$U" python install --no-bin 3.12
  "$U" venv -q --python "$(ls -d "$UV_PYTHON_INSTALL_DIR"/cpython-3.12.*/bin/python3.12 | head -1)" "$V"
  sed -E -e 's/^(numpy|opencv-python-headless)==.*/\1/' -e 's/^PySide6_Essentials==.*/PySide6_Essentials==6.9.3/' "$PDFHT_SRC/requirements.txt" > "$V/yeu-cau.txt"
  echo dmgbuild >> "$V/yeu-cau.txt"
  MACOSX_DEPLOYMENT_TARGET=13.0 "$U" pip install -q --python "$V/bin/python" --python-platform aarch64-apple-darwin --only-binary :all: --no-binary dmgbuild -r "$V/yeu-cau.txt"
fi
rm -rf "$PDFHT_WORK" && mkdir -p "$PDFHT_WORK"
echo "▶ Vẽ biểu tượng…"
"$V/bin/python" "$PDFHT_SRC/dong-goi/bieu_tuong.py" "$PDFHT_WORK/PDF-HT.iconset" "$PDFHT_WORK/PDF-HT.icns"
"$V/bin/python" "$PDFHT_SRC/dong-goi/bieu_tuong_tep.py" "$PDFHT_WORK/tep.iconset" "$PDFHT_WORK/PDF-HT-tep.icns"
"$V/bin/python" "$PDFHT_SRC/dong-goi/nen_dmg.py" "$PDFHT_WORK"
echo "▶ Đóng gói…"
"$V/bin/pyinstaller" -y --log-level ERROR --distpath "$PDFHT_WORK/dist" --workpath "$PDFHT_WORK/tmp" "$PDFHT_SRC/dong-goi/PDF-HT.spec"
A="$PDFHT_WORK/dist/PDF-HT.app"
xattr -cr "$A"
codesign --force --deep -s - "$A"
codesign --verify --deep "$A"
echo "▶ Nén mã nguồn (giấy phép AGPL yêu cầu gửi kèm)…"
mkdir "$PDFHT_WORK/kem"
(cd "$PDFHT_SRC" && zip -qrX "$PDFHT_WORK/kem/Mã nguồn.zip" src assets dong-goi dong_goi.sh tao_bo_cai.sh phat_hanh.sh requirements.txt requirements-win.txt .github "HƯỚNG DẪN.md" -x "*/__pycache__/*" "*.DS_Store")
cp "$PDFHT_SRC/dong-goi/CÁCH CÀI.txt" "$PDFHT_SRC/dong-goi/GIẤY PHÉP.txt" "$PDFHT_WORK/kem/"
N="$(/usr/libexec/PlistBuddy -c 'Print CFBundleShortVersionString' "$A/Contents/Info.plist")"
mkdir -p "$PDFHT_SRC/Bộ cài"
O="$PDFHT_WORK/PDF-HT-$N.dmg"
echo "▶ Tạo tệp cài…"
"$V/bin/dmgbuild" -s "$PDFHT_SRC/dong-goi/dmg.py" "PDF-HT $N" "$O" > /dev/null
cp "$O" "$PDFHT_SRC/Bộ cài/"
/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister -u "$A" > /dev/null 2>&1 || true
rm -rf "$PDFHT_WORK/dist" "$PDFHT_WORK/tmp"
echo "✓ Xong: Bộ cài/PDF-HT-$N.dmg ($(du -h "$O" | cut -f1))"
