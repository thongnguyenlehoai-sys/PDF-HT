# -*- mode: python -*-
import os
P = os.environ["PDFHT_SRC"]
W = os.environ["PDFHT_WORK"]
import sys
sys.path.insert(0, P + "/src")
from pdfht.phienban import VERSION
from PyInstaller.utils.hooks import collect_data_files, collect_submodules
a = Analysis([P + "/dong-goi/khoi_dong.py"], pathex=[P + "/src"],
             datas=[(P + "/assets", "assets"), (W + "/PDF-HT-tep.icns", ".")] + collect_data_files("docx") + collect_data_files("ziamath") + collect_data_files("ziafont") + collect_data_files("latex2mathml") + collect_data_files("pptx") + collect_data_files("pyhanko"),
             hiddenimports=collect_submodules("pdfht") + ["cv2", "docx", "fontTools.subset", "ziamath", "openpyxl", "pptx", "Vision", "Quartz", "CoreML", "Foundation", "objc"] + collect_submodules("pyhanko", filter=lambda n: "cli" not in n and "pkcs11" not in n) + collect_submodules("pyhanko_certvalidator"),
             excludes=["tkinter", "pdf2docx", "fire", "pymupdf4llm", "pymupdf.layout", "onnxruntime", "matplotlib", "IPython", "pytest", "xlsxwriter", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtOpenGL"])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="PDF-HT", console=False, target_arch="arm64", argv_emulation=False)
coll = COLLECT(exe, a.binaries, a.datas, name="PDF-HT")
def typ(name, utis, role, rank, icon=None):
    return dict(**({"CFBundleTypeIconFile": icon} if icon else {}), CFBundleTypeName=name, LSItemContentTypes=utis, CFBundleTypeRole=role, LSHandlerRank=rank)
app = BUNDLE(coll, name="PDF-HT.app", icon=W + "/PDF-HT.icns", bundle_identifier="vn.pdfht.app", version=VERSION,
             info_plist=dict(CFBundleName="PDF-HT", CFBundleDisplayName="PDF-HT", CFBundleShortVersionString=VERSION, CFBundleVersion=VERSION + ".0",
                             NSHighResolutionCapable=True, LSMinimumSystemVersion="13.0", CFBundleDevelopmentRegion="vi", CFBundleLocalizations=["vi"],
                             NSPrincipalClass="NSApplication", NSRequiresAquaSystemAppearance=True,
                             NSAppleEventsUsageDescription="PDF-HT nhờ Microsoft Word, Excel, PowerPoint chuyển tệp sang PDF.",
                             NSHumanReadableCopyright="PDF-HT",
                             CFBundleDocumentTypes=[typ("Tài liệu PDF", ["com.adobe.pdf"], "Editor", "Alternate", "PDF-HT-tep.icns"),
                                                    typ("Ảnh", ["public.image"], "Viewer", "Alternate"),
                                                    typ("Tài liệu Office", ["org.openxmlformats.wordprocessingml.document", "com.microsoft.word.doc", "org.openxmlformats.spreadsheetml.sheet"], "Viewer", "Alternate")]))
