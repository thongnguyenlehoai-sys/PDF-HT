"""Tìm tệp font phù hợp: font LaTeX (Latin Modern) kèm sẵn + font trong máy Mac."""
import glob
import json
import os
import re
import sys

BASE = getattr(sys, "_MEIPASS", os.path.join(os.path.dirname(__file__), "..", ".."))
ASSETS = os.path.abspath(os.path.join(BASE, "assets"))
LM = os.path.join(ASSETS, "fonts")
from . import nen
SUPPORT = nen.support_dir()
SUPP = "/System/Library/Fonts/Supplemental/"
_index = None

FAMILIES = {
    "Latin Modern Roman (LaTeX)": [LM + "/lmroman10-" + x + ".otf" for x in ("regular", "bold", "italic", "bolditalic")],
    "Latin Modern Sans (LaTeX)": [LM + "/lmsans10-" + x + ".otf" for x in ("regular", "bold", "oblique", "boldoblique")],
    "Times New Roman": [SUPP + "Times New Roman" + x + ".ttf" for x in ("", " Bold", " Italic", " Bold Italic")],
    "Arial": [SUPP + "Arial" + x + ".ttf" for x in ("", " Bold", " Italic", " Bold Italic")],
    "Arial Narrow": [SUPP + "Arial Narrow" + x + ".ttf" for x in ("", " Bold", " Italic", " Bold Italic")],
    "Courier New": [SUPP + "Courier New" + x + ".ttf" for x in ("", " Bold", " Italic", " Bold Italic")],
    "Verdana": [SUPP + "Verdana" + x + ".ttf" for x in ("", " Bold", " Italic", " Bold Italic")],
    "Tahoma": [SUPP + "Tahoma" + x + ".ttf" for x in ("", " Bold", "", " Bold")],
    "Georgia": [SUPP + "Georgia" + x + ".ttf" for x in ("", " Bold", " Italic", " Bold Italic")],
}
_OFF = "/Applications/Microsoft Word.app/Contents/Resources/DFonts/"
FAMILIES["Calibri"] = [_OFF + x for x in ("Calibri.ttf", "Calibrib.ttf", "Calibrii.ttf", "Calibriz.ttf")]
if nen.WIN:
    _W = nen.font_dirs()[0] + os.sep
    FAMILIES.update({k: [_W + x for x in v] for k, v in {
        "Times New Roman": ("times.ttf", "timesbd.ttf", "timesi.ttf", "timesbi.ttf"),
        "Arial": ("arial.ttf", "arialbd.ttf", "ariali.ttf", "arialbi.ttf"),
        "Arial Narrow": ("ARIALN.TTF", "ARIALNB.TTF", "ARIALNI.TTF", "ARIALNBI.TTF"),
        "Courier New": ("cour.ttf", "courbd.ttf", "couri.ttf", "courbi.ttf"),
        "Verdana": ("verdana.ttf", "verdanab.ttf", "verdanai.ttf", "verdanaz.ttf"),
        "Tahoma": ("tahoma.ttf", "tahomabd.ttf", "tahoma.ttf", "tahomabd.ttf"),
        "Georgia": ("georgia.ttf", "georgiab.ttf", "georgiai.ttf", "georgiaz.ttf"),
        "Calibri": ("calibri.ttf", "calibrib.ttf", "calibrii.ttf", "calibriz.ttf")}.items()})
FAMILIES = {k: v for k, v in FAMILIES.items() if os.path.exists(v[0])}


def family_file(fam, bold=False, italic=False):
    fs = FAMILIES.get(fam) or FAMILIES.get("Times New Roman") or next(iter(FAMILIES.values()))
    f = fs[bool(bold) + 2 * bool(italic)]
    return f if os.path.exists(f) else fs[0]


def _norm(n):
    return re.sub(r"[^a-z0-9]", "", n.lower().replace("psmt", "").replace("mt", ""))


def index():
    """{tên font chuẩn hoá: đường dẫn} của các font trong máy (có lưu đệm)."""
    global _index
    if _index is not None:
        return _index
    cache = os.path.join(SUPPORT, "fonts.json")
    try:
        _index = json.load(open(cache))
        return _index
    except Exception:
        _index = {}
    from fontTools.ttLib import TTFont
    for d in nen.font_dirs():
        for f in glob.glob(d + "/*.[to]tf"):
            try:
                t = TTFont(f, lazy=True)
                for nid in (6, 4):
                    n = t["name"].getDebugName(nid)
                    if n:
                        _index[_norm(n)] = f
                t.close()
            except Exception:
                pass
    try:
        os.makedirs(SUPPORT, exist_ok=True)
        json.dump(_index, open(cache, "w"))
    except OSError:
        pass
    return _index


def match(pdf_name, bold=None, italic=None, serif=True, override=False):
    """Tệp font gần nhất với tên font trong PDF."""
    n = pdf_name.split("+")[-1]
    low = n.lower()
    b = bold if bold is not None else bool(re.search(r"bold|bx|black|heavy", low))
    i = italic if italic is not None else bool(re.search(r"ital|obli|slant|ti\d|bi\d", low))
    lm = re.match(r"(lm(?:roman|sans|mono)[a-z]*\d+)-?(\w*)", low)
    if lm and not override:
        f = f"{LM}/{lm.group(1)}-{lm.group(2) or 'regular'}.otf"
        if os.path.exists(f):
            return f
    if re.match(r"lmsans|cmss|vnss|sfss", low):
        return family_file("Latin Modern Sans (LaTeX)", b, i)
    if re.match(r"lm|cm[a-z]*\d|vn[a-z]+\d|sf[a-z]+\d|ec[a-z]+\d|nimbusromno9l_lm", low):
        return family_file("Latin Modern Roman (LaTeX)", b, i)
    if not override:
        f = index().get(_norm(n))
        if f and os.path.exists(f):
            return f
    if "times" in low or "nimbusrom" in low or "termes" in low or "utm" in low:
        return family_file("Times New Roman", b, i)
    for key, fam in (("narrow", "Arial Narrow"), ("arial", "Arial"), ("helv", "Arial"), ("nimbussan", "Arial"), ("heros", "Arial"),
                     ("calibri", "Calibri"), ("cour", "Courier New"), ("verdana", "Verdana"), ("tahoma", "Tahoma"),
                     ("georgia", "Georgia"), ("cambria", "Times New Roman")):
        if key in low and fam in FAMILIES:
            return family_file(fam, b, i)
    return family_file("Times New Roman" if serif else "Arial", b, i)
