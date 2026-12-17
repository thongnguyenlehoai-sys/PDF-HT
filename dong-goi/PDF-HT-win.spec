# -*- mode: python -*-
# Đóng gói PDF-HT cho Windows (chạy trên máy Windows của GitHub, xem .github/workflows/phat-hanh.yml).
import os
import sys
P = os.environ["PDFHT_SRC"]
W = os.environ["PDFHT_WORK"]
sys.path.insert(0, P + "/src")
from pdfht.phienban import VERSION
from PyInstaller.utils.hooks import collect_data_files, collect_submodules
from PyInstaller.utils.win32.versioninfo import VSVersionInfo, FixedFileInfo, StringFileInfo, StringTable, StringStruct, VarFileInfo, VarStruct
a = Analysis([P + "/dong-goi/khoi_dong.py"], pathex=[P + "/src"],
             datas=[(P + "/assets", "assets"), (W + "/PDF-HT-tep.ico", ".")] + collect_data_files("docx") + collect_data_files("ziamath") + collect_data_files("ziafont")
             + collect_data_files("latex2mathml") + collect_data_files("pptx") + collect_data_files("pyhanko"),
             hiddenimports=collect_submodules("pdfht") + ["cv2", "docx", "fontTools.subset", "ziamath", "openpyxl", "pptx"]
             + collect_submodules("pyhanko", filter=lambda n: "cli" not in n and "pkcs11" not in n) + collect_submodules("pyhanko_certvalidator"),
             excludes=["tkinter", "pdf2docx", "fire", "pymupdf4llm", "pymupdf.layout", "onnxruntime", "matplotlib", "IPython", "pytest", "xlsxwriter",
                       "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtOpenGL", "Vision", "Quartz", "objc"])
pyz = PYZ(a.pure)
n = tuple(int(x) for x in (VERSION + ".0.0.0").split(".")[:4])
info = VSVersionInfo(ffi=FixedFileInfo(filevers=n, prodvers=n), kids=[
    StringFileInfo([StringTable("042a04b0", [StringStruct("CompanyName", "PDF-HT"), StringStruct("FileDescription", "PDF-HT"),
                                             StringStruct("FileVersion", VERSION), StringStruct("ProductName", "PDF-HT"),
                                             StringStruct("ProductVersion", VERSION), StringStruct("OriginalFilename", "PDF-HT.exe")])]),
    VarFileInfo([VarStruct("Translation", [0x042a, 1200])])])
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="PDF-HT", console=False, icon=W + "/PDF-HT.ico", version=info)
coll = COLLECT(exe, a.binaries, a.datas, name="PDF-HT")
