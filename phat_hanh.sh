#!/bin/zsh
# Phát hành bản mới lên GitHub để máy người dùng tự cập nhật.
#   1. Sửa VERSION trong src/pdfht/phienban.py (ví dụ 1.2 → 1.3)
#   2. Ghi những điểm mới vào GHI CHÚ PHÁT HÀNH.md
#   3. Chạy: ./phat_hanh.sh
# Máy Mac làm bộ cài .dmg; GitHub tự làm bộ cài Windows (khoảng 15 phút sau).
set -e
cd "${0:A:h}"
N="$(python3 -c 'import sys; sys.path.insert(0, "src"); from pdfht.phienban import VERSION; print(VERSION)')"
R="$(python3 -c 'import sys; sys.path.insert(0, "src"); from pdfht.phienban import REPO; print(REPO)')"
command -v gh > /dev/null || { echo "✋ Cần công cụ gh: chạy  brew install gh"; exit 1; }
gh auth status > /dev/null 2>&1 || { echo "✋ Chưa đăng nhập GitHub: chạy  gh auth login"; exit 1; }
[ -n "$R" ] || { echo "✋ Chưa ghi tên kho GitHub vào REPO trong src/pdfht/phienban.py"; exit 1; }
[ -s "GHI CHÚ PHÁT HÀNH.md" ] || { echo "✋ Hãy viết điểm mới vào GHI CHÚ PHÁT HÀNH.md"; exit 1; }
if gh release view "v$N" -R "$R" > /dev/null 2>&1 && gh release view "v$N" -R "$R" --json assets -q '.assets[].name' | grep -q '\.dmg$'; then
  echo "✋ Bản v$N đã phát hành rồi. Hãy tăng VERSION trong src/pdfht/phienban.py."; exit 1
fi
echo "▶ Làm bộ cài Mac PDF-HT $N…"
./tao_bo_cai.sh
echo "▶ Đưa mã nguồn lên GitHub…"
git add -A
git commit -q -m "PDF-HT $N" || true
git tag -f "v$N"
git push -q origin HEAD
git push -q -f origin "v$N"
echo "▶ Tạo bản phát hành…"
if gh release view "v$N" -R "$R" > /dev/null 2>&1; then
  gh release edit "v$N" -R "$R" --title "PDF-HT $N" --notes-file "GHI CHÚ PHÁT HÀNH.md"
  gh release upload "v$N" -R "$R" "Bộ cài/PDF-HT-$N.dmg" --clobber
else
  gh release create "v$N" -R "$R" --title "PDF-HT $N" --notes-file "GHI CHÚ PHÁT HÀNH.md" "Bộ cài/PDF-HT-$N.dmg"
fi
APK="Bộ cài/PDF-HT-Android-$(cat di-dong/PHIENBAN).apk"          # làm bằng di-dong/dong_goi_apk.sh
if [ -f "$APK" ]; then gh release upload "v$N" -R "$R" "$APK" --clobber && echo "✓ Đã kèm bản Android: $APK"; else echo "⚠ Chưa có $APK, bản phát hành thiếu Android"; fi
echo "✓ Đã phát hành bản Mac: https://github.com/$R/releases/tag/v$N"
echo "  Bản Windows: GitHub đang đóng gói, xem tiến độ tại https://github.com/$R/actions"
