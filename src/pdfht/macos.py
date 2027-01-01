"""Ghép nối với macOS: menu chuột phải Finder, nút PDF trong hộp thoại in, ứng dụng mặc định."""
import ctypes
import ctypes.util
import os
import plistlib
import shutil
import subprocess
import sys

BUNDLE = "vn.pdfht.app"
SERV = os.path.expanduser("~/Library/Services")
PDFS = os.path.expanduser("~/Library/PDF Services")
NAMES = {"PDF-HT – Ghép thành 1 PDF": "--merge", "PDF-HT – Chuyển sang PDF": "--topdf"}


def app_path():
    p = sys.executable
    k = p.find(".app/")
    return p[:k + 4] if k > 0 else "/Applications/PDF-HT.app"


def _workflow(path, title, flag):
    c = os.path.join(path, "Contents")
    os.makedirs(c, exist_ok=True)
    exe = os.path.join(app_path(), "Contents/MacOS/PDF-HT")
    with open(c + "/Info.plist", "wb") as f:
        plistlib.dump({"NSServices": [{"NSMenuItem": {"default": title}, "NSMessage": "runWorkflowAsService", "NSRequiredContext": {"NSApplicationIdentifier": "com.apple.finder"},
                                       "NSSendFileTypes": ["public.item"]}]}, f)
    act = {"action": {"AMAccepts": {"Container": "List", "Optional": True, "Types": ["com.apple.cocoa.string"]}, "AMActionVersion": "2.0.3",
                      "AMApplication": ["Automator"],
                      "AMParameterProperties": {"COMMAND_STRING": {}, "CheckedForUserDefaultShell": {}, "inputMethod": {}, "shell": {}, "source": {}},
                      "AMProvides": {"Container": "List", "Types": ["com.apple.cocoa.string"]}, "ActionBundlePath": "/System/Library/Automator/Run Shell Script.action",
                      "ActionName": "Run Shell Script",
                      "ActionParameters": {"COMMAND_STRING": f'"{exe}" {flag} "$@" >/dev/null 2>&1 &', "CheckedForUserDefaultShell": True, "inputMethod": 1,
                                           "shell": "/bin/zsh", "source": ""},
                      "BundleIdentifier": "com.apple.RunShellScript", "CFBundleVersion": "2.0.3", "CanShowSelectedItemsWhenRun": False,
                      "CanShowWhenRun": True, "Category": ["AMCategoryUtilities"], "Class Name": "RunShellScriptAction",
                      "InputUUID": "0A1B2C3D-0000-4000-8000-000000000001", "Keywords": ["Shell"], "OutputUUID": "0A1B2C3D-0000-4000-8000-000000000002",
                      "UUID": "0A1B2C3D-0000-4000-8000-000000000003", "UnlocalizedApplications": ["Automator"], "arguments": {}, "isViewVisible": 1}}
    doc = {"AMApplicationBuild": "523", "AMApplicationVersion": "2.10", "AMDocumentVersion": "2", "actions": [act], "connectors": {},
           "workflowMetaData": {"applicationBundleIDsByPath": {}, "applicationPaths": [], "inputTypeIdentifier": "com.apple.Automator.fileSystemObject",
                                "outputTypeIdentifier": "com.apple.Automator.nothing", "presentationMode": 15, "processesInput": 0,
                                "serviceInputTypeIdentifier": "com.apple.Automator.fileSystemObject", "serviceOutputTypeIdentifier": "com.apple.Automator.nothing",
                                "serviceProcessesInput": 0, "systemImageName": "NSActionTemplate", "useAutomaticInputType": 0,
                                "workflowTypeIdentifier": "com.apple.Automator.servicesMenu"}}
    with open(c + "/document.wflow", "wb") as f:
        plistlib.dump(doc, f)


def install():
    """Cài menu chuột phải và mục trong nút PDF của hộp thoại in."""
    os.makedirs(SERV, exist_ok=True)
    for t, flag in NAMES.items():
        _workflow(os.path.join(SERV, t + ".workflow"), t, flag)
    os.makedirs(PDFS, exist_ok=True)
    ln = os.path.join(PDFS, "Mở bằng PDF-HT")
    if os.path.islink(ln):
        os.remove(ln)
    if not os.path.exists(ln):
        os.symlink(app_path(), ln)
    subprocess.run(["/System/Library/CoreServices/pbs", "-update"], capture_output=True)


def hide_title(win):
    """Ẩn dòng tên cửa sổ của macOS (đã có logo riêng)."""
    try:
        o = ctypes.CDLL(ctypes.util.find_library("objc"))
        o.sel_registerName.restype = ctypes.c_void_p
        o.sel_registerName.argtypes = [ctypes.c_char_p]
        send = ctypes.CFUNCTYPE(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)(("objc_msgSend", o))
        send_i = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_long)(("objc_msgSend", o))
        w = send(int(win.winId()), o.sel_registerName(b"window"))
        if w:
            send_i(w, o.sel_registerName(b"setTitleVisibility:"), 1)
    except Exception:
        pass


_thuc = [None]


def giu_thuc(on):
    """Đang đếm giờ thì xin macOS đừng cho ứng dụng "ngủ gật" (App Nap) khi nằm dưới cửa sổ khác. Máy vẫn được ngủ bình thường."""
    try:
        if bool(_thuc[0]) == on:
            return
        o = ctypes.CDLL(ctypes.util.find_library("objc"))
        o.sel_registerName.restype = o.objc_getClass.restype = ctypes.c_void_p
        o.sel_registerName.argtypes = o.objc_getClass.argtypes = [ctypes.c_char_p]
        P = ctypes.c_void_p
        goi = lambda *k: ctypes.CFUNCTYPE(P, P, P, *k)(("objc_msgSend", o))
        sel = o.sel_registerName
        pi = goi()(o.objc_getClass(b"NSProcessInfo"), sel(b"processInfo"))
        if on:
            vi = goi(ctypes.c_char_p)(o.objc_getClass(b"NSString"), sel(b"stringWithUTF8String:"), "Đồng hồ đếm ngược".encode())
            # NSActivityUserInitiatedAllowingIdleSystemSleep
            t = goi(ctypes.c_uint64, P)(pi, sel(b"beginActivityWithOptions:reason:"), 0x00FFFFFF & ~(1 << 20), vi)
            _thuc[0] = goi()(t, sel(b"retain"))
        else:
            t, _thuc[0] = _thuc[0], None
            goi(P)(pi, sel(b"endActivity:"), t)
            goi()(t, sel(b"release"))
    except Exception:
        pass


def uninstall():
    for t in NAMES:
        shutil.rmtree(os.path.join(SERV, t + ".workflow"), ignore_errors=True)
    ln = os.path.join(PDFS, "Mở bằng PDF-HT")
    if os.path.islink(ln):
        os.remove(ln)


def set_default():
    """Đặt PDF-HT làm ứng dụng mở PDF mặc định. True nếu hệ thống nhận."""
    try:
        cf = ctypes.CDLL(ctypes.util.find_library("CoreFoundation"))
        cs = ctypes.CDLL(ctypes.util.find_library("CoreServices"))
        cf.CFStringCreateWithCString.restype = ctypes.c_void_p
        cf.CFStringCreateWithCString.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_uint32]
        s = lambda t: cf.CFStringCreateWithCString(None, t.encode(), 0x08000100)
        cs.LSSetDefaultRoleHandlerForContentType.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p]
        return cs.LSSetDefaultRoleHandlerForContentType(s("com.adobe.pdf"), 0xFFFFFFFF, s(BUNDLE)) == 0
    except Exception:
        return False
