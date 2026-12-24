# Tạo hai phông gọn cho bản điện thoại (TrueType, đủ dấu tiếng Việt, cùng độ cao dòng).
import os, glob
from fontTools.ttLib import TTFont, newTable
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools import subset
G = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
RA = os.path.join(G, "di-dong/web/font"); os.makedirs(RA, exist_ok=True)
DEJA = glob.glob(os.path.expanduser("~/.pdfht/venv/lib/python3*/site-packages/ziafont/fonts/DejaVuSans.ttf"))[0]
U = list(range(0x20, 0x250)) + list(range(0x300, 0x370)) + list(range(0x370, 0x400)) + list(range(0x1E00, 0x1F00)) + list(range(0x2010, 0x2060)) + \
    list(range(0x2070, 0x20A0)) + [0x20AB, 0x20AC, 0x2122, 0x2103] + list(range(0x2190, 0x2200)) + list(range(0x2200, 0x2300)) + [0x25A0, 0x25A1, 0x25CB, 0x25CF, 0x2605, 0x2606, 0x2713, 0x2717]
def lam(vao, ra, ten):
    f = TTFont(vao)
    o = subset.Options(); o.layout_features = []; o.name_IDs = ["*"]; o.notdef_outline = True; o.hinting = False; o.glyph_names = False
    s = subset.Subsetter(o); s.populate(unicodes=U); s.subset(f)
    if "CFF " in f:                                  # đường cong bậc ba → bậc hai
        gs, order = f.getGlyphSet(), f.getGlyphOrder(); g = {}
        for n in order:
            p = TTGlyphPen(None); gs[n].draw(Cu2QuPen(p, 0.6, reverse_direction=True)); g[n] = p.glyph()
        f["loca"] = newTable("loca"); gl = f["glyf"] = newTable("glyf"); gl.glyphOrder = order; gl.glyphs = g
        for n in order: gl[n].recalcBounds(gl)
        f["hmtx"].metrics = {n: (f["hmtx"][n][0], getattr(gl[n], "xMin", 0) or 0) for n in order}
        del f["CFF "]; f.pop("VORG", None) if hasattr(f, "pop") else None
        m = f["maxp"]; m.tableVersion = 0x00010000
        for k in "maxZones maxTwilightPoints maxStorage maxFunctionDefs maxInstructionDefs maxStackElements maxSizeOfInstructions maxComponentElements maxPoints maxContours maxCompositePoints maxCompositeContours maxComponentDepth".split(): setattr(m, k, 1 if k == "maxZones" else 0)
        f["post"].formatType = 3.0; f.sfntVersion = "\000\001\000\000"
    e = f["head"].unitsPerEm; a, d = round(.95 * e), round(.24 * e)   # chân chữ rơi đúng 0,98 cỡ chữ khi giãn dòng 1,25
    h, w = f["hhea"], f["OS/2"]; h.ascent, h.descent, h.lineGap = a, -d, 0
    w.sTypoAscender, w.sTypoDescender, w.sTypoLineGap, w.usWinAscent, w.usWinDescent = a, -d, 0, a, d
    for r in f["name"].names:
        if r.nameID in (1, 4, 16): r.string = ten
        if r.nameID == 6: r.string = ten.replace(" ", "")
    f.save(os.path.join(RA, ra)); c = f.getBestCmap()
    vi = "ĐƠƯẠẮẰẲẴẶẤẦẨẪẬẺẼẸẾỀỂỄỆỈỊỎỌỐỒỔỖỘỚỜỞỠỢỦỤỨỪỬỮỰỶỸỴÁÀÃÉÈÍÌĨÓÒÕÚÙŨÝỲÂÊÔĂ"
    assert all(ord(x) in c for x in vi + vi.lower()), ra
    print(ra, os.path.getsize(os.path.join(RA, ra)), len(c), "kí tự")
lam(os.path.join(G, "assets/fonts/lmroman12-regular.otf"), "serif", "PDFHT Co Chan")
lam(DEJA, "sans", "PDFHT Khong Chan")
