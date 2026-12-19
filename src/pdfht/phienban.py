"""Số phiên bản và nơi phát hành (GitHub) — sửa ở đây khi ra bản mới."""
import os

VERSION = "1.3.1"
# Kho GitHub chứa các bản phát hành, dạng "tên-tài-khoản/PDF-HT". Để trống thì tắt tự cập nhật.
REPO = os.environ.get("PDFHT_REPO", "thongnguyenlehoai-sys/PDF-HT")
