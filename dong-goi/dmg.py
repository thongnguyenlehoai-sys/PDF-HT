import os
W, S = os.environ["PDFHT_WORK"], os.environ["PDFHT_SRC"]
format = "ULMO"
filesystem = "APFS"
files = [W + "/dist/PDF-HT.app", W + "/kem/CÁCH CÀI.txt", W + "/kem/GIẤY PHÉP.txt", W + "/kem/Mã nguồn.zip"]
symlinks = {"Applications": "/Applications"}
icon = W + "/PDF-HT.icns"
background = W + "/nen.tiff"
window_rect = ((240, 160), (680, 600))
default_view = "icon-view"
show_icon_preview = False
icon_size = 112
text_size = 13
icon_locations = {"PDF-HT.app": (180, 190), "Applications": (500, 190), "CÁCH CÀI.txt": (150, 392), "GIẤY PHÉP.txt": (340, 392), "Mã nguồn.zip": (530, 392)}
