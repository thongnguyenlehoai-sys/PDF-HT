"""Biểu tượng vẽ bằng SVG, hai tông: burgundy + vàng."""
from PySide6.QtCore import QByteArray, QSize, Qt, QRectF
from PySide6.QtGui import QIcon, QPixmap, QPainter
from PySide6.QtSvg import QSvgRenderer

# a = nét chính, b = nét nhấn (vàng)
P = {
 "open": '<path class="a" d="M3 19V6a1 1 0 0 1 1-1h5l2 2.5h8a1 1 0 0 1 1 1V10"/><path class="b" d="M3 19l3-8.5h16L19 19z"/>',
 "save": '<path class="a" d="M4 5a1 1 0 0 1 1-1h11l4 4v11a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1z"/><path class="a" d="M8 4v5h7V4"/><path class="b" d="M8 20v-6h8v6"/>',
 "saveas": '<path class="a" d="M13 20H5a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1h11l4 4v4"/><path class="a" d="M8 4v5h7V4"/><path class="b" d="M15 18h6m-3-3 3 3-3 3"/>',
 "print": '<path class="a" d="M7 9V3h10v6M7 17H4v-7a1 1 0 0 1 1-1h14a1 1 0 0 1 1 1v7h-3"/><path class="b" d="M7 14h10v7H7z"/>',
 "select": '<path class="a" d="M5 3l14 8-6 1.5L10 19z"/><path class="b" d="M13 13l5 6"/>',
 "hand": '<path class="a" d="M7 12V6.500a1.500 1.500 0 0 1 3 0V11V4.500a1.500 1.500 0 0 1 3 0V11V5.500a1.500 1.500 0 0 1 3 0V12V8.500a1.500 1.500 0 0 1 3 0V15a6 6 0 0 1-6 6h-1c-2.500 0-4-1-5.500-3L4 14.200a1.600 1.600 0 0 1 2.500-2z"/>',
 "edit": '<path class="a" d="M4 6V4h12v2M10 4v13M8 17h4"/><path class="b" d="M14 19l.6-3 6-6 2.300 2.300-6 6z"/>',
 "zoomout": '<circle class="a" cx="10.500" cy="10.500" r="6.500"/><path class="a" d="M15.500 15.500L21 21"/><path class="b" d="M7.500 10.500h6"/>',
 "zoomin": '<circle class="a" cx="10.500" cy="10.500" r="6.500"/><path class="a" d="M15.500 15.500L21 21"/><path class="b" d="M7.500 10.500h6M10.500 7.500v6"/>',
 "fitw": '<rect class="a" x="3" y="5" width="18" height="14" rx="1.500"/><path class="b" d="M6 12h12M8.500 9.500L6 12l2.500 2.500M15.500 9.500L18 12l-2.500 2.500"/>',
 "fitp": '<rect class="a" x="6" y="3" width="12" height="18" rx="1.500"/><path class="b" d="M12 6v12M9.500 8.500L12 6l2.500 2.500M9.500 15.500L12 18l2.500-2.500"/>',
 "cuaso": '<path class="a" d="M8 8V4h13v11h-4"/><path class="b" d="M3 9h13v11H3zM3 12.500h13"/>',
 "two": '<rect class="a" x="3" y="4" width="8" height="16" rx="1"/><rect class="b" x="13" y="4" width="8" height="16" rx="1"/>',
 "full": '<path class="a" d="M4 9V4h5M15 4h5v5"/><path class="b" d="M20 15v5h-5M9 20H4v-5"/>',
 "rotate": '<path class="a" d="M20 12a8 8 0 1 1-2.500-5.800"/><path class="b" d="M20.500 3v4.500H16"/>',
 "search": '<circle class="a" cx="10.500" cy="10.500" r="6.500"/><path class="b" d="M15.500 15.500L21 21"/>',
 "replace": '<path class="a" d="M4 6V4h11v2M9.500 4v9"/><path class="b" d="M9 17h11l-3-3M20 20H9"/>',
 "read": '<path class="a" d="M12 6C9 4 6 4 3 5v14c3-1 6-1 9 1z"/><path class="b" d="M12 6c3-2 6-2 9-1v14c-3-1-6-1-9 1z"/>',
 "undo": '<path class="a" d="M4 10h10a6 6 0 0 1 0 12h-3"/><path class="b" d="M8 5l-4.500 5L8 15"/>',
 "redo": '<path class="a" d="M20 10H10a6 6 0 0 0 0 12h3"/><path class="b" d="M16 5l4.500 5L16 15"/>',
 "addtext": '<path class="a" d="M4 6V4h12v2M10 4v15M7.500 19h5"/><path class="b" d="M19 13v7M15.500 16.500h7"/>',
 "formula": '<path class="a" d="M14 4c-3-1-4 1-4.500 4L7.500 20M6 10h7"/><path class="b" d="M14 13l6 7M20 13l-6 7"/>',
 "image": '<rect class="a" x="3" y="4" width="18" height="16" rx="2"/><circle class="b" cx="8.500" cy="9" r="1.800"/><path class="b" d="M4 18l6-6 4 4 3-3 4 4"/>',
 "pen": '<path class="a" d="M4 20l1-4.500L16.500 4 20 7.500 8.500 19z"/><path class="b" d="M14 6.500l3.500 3.500"/>',
 "marker": '<path class="a" d="M9 14l-2 2 2.500 2.500L12 17l8-8.500L16.500 5z"/><path class="b" d="M3 21h9"/>',
 "eraser": '<path class="a" d="M8 20l-4.500-4.500a1.500 1.500 0 0 1 0-2L13 4a1.500 1.500 0 0 1 2 0l5 5a1.500 1.500 0 0 1 0 2L11 20z"/><path class="b" d="M8.500 8.500l7 7M11 20h10"/>',
 "line": '<path class="a" d="M4 20L20 4"/>',
 "arrow": '<path class="a" d="M4 20L19 5"/><path class="b" d="M11 4.500h8.500V13"/>',
 "darrow": '<path class="a" d="M5 19L19 5"/><path class="b" d="M12 4.500h7.500V12M4.500 12v7.500H12"/>',
 "oval": '<ellipse class="a" cx="12" cy="12" rx="9" ry="7"/>',
 "rect": '<rect class="a" x="3" y="5" width="18" height="14" rx="1"/>',
 "tri": '<path class="a" d="M12 4l9 16H3z"/>',
 "para": '<path class="a" d="M7 6h14l-4 12H3z"/>',
 "star": '<path class="b" d="M12 3l2.700 6 6.300.6-4.800 4.200L17.700 20 12 16.600 6.300 20l1.500-6.200L3 9.600l6.300-.6z"/>',
 "poly": '<path class="a" d="M4 18L8 6l9-2 4 9-7 7z"/><circle class="b" cx="8" cy="6" r="1.500"/><circle class="b" cx="21" cy="13" r="1.500"/>',
 "merge": '<rect class="a" x="4" y="3" width="6.500" height="8" rx="1"/><rect class="a" x="13.500" y="3" width="6.500" height="8" rx="1"/><path class="b" d="M7 13v3h10v-3M12 16v5M9.500 18.500L12 21l2.500-2.500"/>',
 "insert": '<path class="a" d="M6 3h8l4 4v14H6z"/><path class="b" d="M3 13h9M9 10l3 3-3 3"/>',
 "blank": '<path class="a" d="M6 3h8l4 4v14H6z"/><path class="b" d="M12 10v7M8.500 13.500h7"/>',
 "split": '<circle class="a" cx="6" cy="6" r="2.500"/><circle class="a" cx="6" cy="18" r="2.500"/><path class="b" d="M8 7.500L20 18M8 16.500L20 6"/>',
 "splitmark": '<path class="a" d="M6 3h12v18l-6-4-6 4z"/><path class="b" d="M3 11h18"/>',
 "extract": '<path class="a" d="M12 21H5V3h8l4 4v4"/><path class="b" d="M13 17h8M18 14l3 3-3 3"/>',
 "crop": '<path class="a" d="M7 2v15h15"/><path class="b" d="M2 7h15v15"/>',
 "move": '<rect class="a" x="3" y="4" width="8" height="11" rx="1"/><path class="b" d="M17 4v16M14 7l3-3 3 3M14 17l3 3 3-3"/>',
 "copy": '<rect class="a" x="3" y="3" width="12" height="14" rx="1.500"/><rect class="b" x="9" y="7" width="12" height="14" rx="1.500"/>',
 "trash": '<path class="a" d="M4 6h16M9 6V3.500h6V6M6 6l1 15h10l1-15"/><path class="b" d="M10 10v7M14 10v7"/>',
 "number": '<path class="a" d="M5 3h14v18H5z"/><path class="b" d="M9 17h6M12 13v4M10.500 14l1.500-1"/>',
 "compress": '<path class="a" d="M4 4h16v4H4zM4 16h16v4H4z"/><path class="b" d="M12 8v8M9.500 10.500L12 13l2.500-2.500"/>',
 "lock": '<rect class="a" x="5" y="11" width="14" height="10" rx="2"/><path class="b" d="M8 11V8a4 4 0 0 1 8 0v3"/>',
 "word2pdf": '<path class="a" d="M3 4h8v9H3z"/><path class="a" d="M5 7l1 4 1-3 1 3 1-4"/><path class="b" d="M13 14h8v7h-8zM14 8h4v4M16 10.500l2 2 2-2"/>',
 "pdf2word": '<path class="b" d="M3 4h8v9H3z"/><path class="a" d="M13 12h8v9h-8zM15 15l1 4 1-3 1 3 1-4"/><path class="b" d="M5 16v3h5M8 17l2 2-2 2"/>',
 "img2pdf": '<rect class="a" x="3" y="3" width="11" height="9" rx="1"/><path class="b" d="M4 11l3-3 3 3 2-2 2 2M17 8h3v4M17.500 10l2.500 2.500L22 10"/><path class="a" d="M12 15h9v6h-9z"/>',
 "pdf2img": '<path class="a" d="M3 3h9v7H3z"/><path class="b" d="M6 13v4h4M8 15l2 2-2 2"/><rect class="a" x="12" y="13" width="10" height="8" rx="1"/><path class="b" d="M13 20l3-3 2 2 2-2 2 2"/>',
 "pdf2txt": '<path class="a" d="M5 3h9l5 5v13H5z"/><path class="b" d="M8 11h8M8 14h8M8 17h5"/>',
 "present": '<rect class="a" x="3" y="4" width="18" height="12" rx="1.500"/><path class="b" d="M10 7.500v5l4.500-2.500z"/><path class="a" d="M12 16v4M8 21h8"/>',
 "laser": '<circle class="a" cx="12" cy="12" r="3"/><path class="b" d="M12 3v3M12 18v3M3 12h3M18 12h3M5.600 5.600l2 2M16.400 16.400l2 2M18.400 5.600l-2 2M7.600 16.400l-2 2"/>',
 "grid": '<path class="a" d="M4 4h16v16H4z"/><path class="b" d="M9.300 4v16M14.700 4v16M4 9.300h16M4 14.700h16"/>',
 "ruler": '<path class="a" d="M2 15L15 2l7 7L9 22z"/><path class="b" d="M6 11l2 2M9 8l3 3M12 5l2 2"/>',
 "protractor": '<path class="a" d="M2 18a10 10 0 0 1 20 0z"/><path class="b" d="M12 18l5-6M12 8v2M6 12l1.300 1"/>',
 "calc": '<rect class="a" x="5" y="2" width="14" height="20" rx="2"/><path class="b" d="M8 6h8v3H8z"/><path class="a" d="M8.500 13h.01M12 13h.01M15.500 13h.01M8.500 17h.01M12 17h.01M15.500 17h.01"/>',
 "board": '<rect class="a" x="3" y="3" width="18" height="13" rx="1.500"/><path class="b" d="M7 12c2-5 3 2 5-2s3-1 5-2"/><path class="a" d="M8 21l2-5M16 21l-2-5"/>',
 "timer": '<circle class="a" cx="12" cy="13" r="8"/><path class="b" d="M12 9v4l3 2"/><path class="a" d="M9 2h6"/>',
 "palette": '<path class="a" d="M12 3a9 9 0 1 0 0 18c2 0 2-1.500 1.500-2.500S14 16 15.500 16H18a3 3 0 0 0 3-3c0-5.500-4-10-9-10z"/><path class="b" d="M8 8.500h.01M7 13h.01M12 7h.01M16 9h.01"/>',
 "help": '<circle class="a" cx="12" cy="12" r="9"/><path class="b" d="M9.500 9.500c0-3.500 5-3 5 0 0 2-2.500 2-2.500 4M12 17h.01"/>',
 "keys": '<rect class="a" x="2" y="6" width="20" height="12" rx="2"/><path class="b" d="M6 10h.01M10 10h.01M14 10h.01M18 10h.01M8 14h8"/>',
 "menu": '<path class="a" d="M5 3l8 4.500-3.500 1L8 12z"/><path class="b" d="M13 11h8M13 15h8M13 19h8"/>',
 "default": '<path class="a" d="M6 3h8l4 4v14H6z"/><path class="b" d="M9 14l2.500 2.500L16 11.500"/>',
 "info": '<circle class="a" cx="12" cy="12" r="9"/><path class="b" d="M12 11v6M12 7.500h.01"/>',
 "underline": '<path class="a" d="M7 4v7a5 5 0 0 0 10 0V4"/><path class="b" d="M5 20h14"/>',
 "strike": '<path class="a" d="M17 7c-1-4-10-4-10 1 0 4 10 3 10 8s-9 5-10.500 0"/><path class="b" d="M3 12h18"/>',
 "note": '<path class="a" d="M4 4h16v12h-8l-5 5v-5H4z"/><path class="b" d="M8 8.500h8M8 12h5"/>',
 "hl": '<path class="b" d="M3 20h18M5 16l1-10h1l5 10"/><path class="a" d="M6 13h5M15 5l5 5-6 6-4 0"/>',
 "thumbs": '<rect class="a" x="4" y="4" width="7" height="7" rx="1"/><rect class="b" x="13" y="4" width="7" height="7" rx="1"/><rect class="b" x="4" y="13" width="7" height="7" rx="1"/><rect class="a" x="13" y="13" width="7" height="7" rx="1"/>',
 "bookmark": '<path class="a" d="M6 3h12v18l-6-5-6 5z"/>',
 "snap": '<path class="a" d="M6 3v8a6 6 0 0 0 12 0V3h-4v8a2 2 0 0 1-4 0V3z"/><path class="b" d="M6 7h4M14 7h4"/>',
 "angle": '<path class="a" d="M4 20h17M4 20L16 5"/><path class="b" d="M11 20a7 7 0 0 0-2.600-5.500"/>',
 "first": '<path class="a" d="M6 5v14M18 6l-7 6 7 6"/>', "prev": '<path class="a" d="M15 5l-7 7 7 7"/>',
 "next": '<path class="a" d="M9 5l7 7-7 7"/>', "last": '<path class="a" d="M18 5v14M6 6l7 6-7 6"/>',
 "up": '<path class="a" d="M5 15l7-7 7 7"/>', "down": '<path class="a" d="M5 9l7 7 7-7"/>',
 "close": '<path class="a" d="M6 6l12 12M18 6L6 18"/>', "check": '<path class="a" d="M4 12.500l5.500 5.500L20 6.500"/>',
 "plus": '<path class="a" d="M12 5v14M5 12h14"/>', "clear": '<path class="a" d="M4 20h16M6 16L15 5l4 4-8 8"/><path class="b" d="M3 3l5 5M8 3L3 8"/>',
 "dash": '<path class="a" stroke-dasharray="3.500 3" d="M3 12h18"/>', "fill": '<path class="a" d="M4 12l8-8 8 8-8 8z"/><path class="b" d="M7 12h10l-5 5z"/>',
 "bar": '<rect class="a" x="4" y="3" width="6" height="18" rx="2"/><path class="b" d="M7 7h.01M7 12h.01M7 17h.01M14 12h7"/>',
 "pages": '<path class="a" d="M8 3h9l3 3v12H8z"/><path class="b" d="M5 7v14h11"/>',
 "folder": '<path class="a" d="M3 19V6a1 1 0 0 1 1-1h5l2 2.500h8a1 1 0 0 1 1 1V19z"/>',
 "stamp": '<path class="a" d="M9 13c1-2 0-4 0-6a3 3 0 0 1 6 0c0 2-1 4 0 6h3a2 2 0 0 1 2 2v2H4v-2a2 2 0 0 1 2-2z"/><path class="b" d="M4 21h16"/>',
 "signature": '<path class="a" d="M3 16c3-9 6-12 7-9s-5 9-3 9 3-5 5-5-1 5 1 5 2-3 3.500-3 0 3 4.500 2"/><path class="b" d="M3 21h18"/>',
 "watermark": '<path class="a" d="M6 3h8l4 4v14H6z"/><path class="b" d="M9 18l6-9M9 14l3-4.500M12 18.500l3-4.500"/>',
 "headfoot": '<path class="a" d="M5 3h14v18H5z"/><path class="b" d="M8 6.500h8M8 17.500h8"/>',
 "bates": '<path class="a" d="M6 3h8l4 4v14H6z"/><path class="b" d="M10.500 11l-1 7M14.500 11l-1 7M8.500 13.200h7M8 16h7"/>',
 "link": '<path class="a" d="M10 14a4 4 0 0 0 6 0l3-3a4 4 0 0 0-6-6l-1 1"/><path class="b" d="M14 10a4 4 0 0 0-6 0l-3 3a4 4 0 0 0 6 6l1-1"/>',
 "replacepg": '<rect class="a" x="3" y="3" width="9" height="12" rx="1"/><rect class="b" x="12" y="9" width="9" height="12" rx="1"/><path class="b" d="M15 3c3 0 4 1 4 4M17.500 5.500L19 7l1.500-1.500"/>',
 "swap": '<path class="a" d="M4 8h14M15 4l4 4-4 4"/><path class="b" d="M20 16H6M9 12l-4 4 4 4"/>',
 "mix": '<path class="a" d="M3 6h3c5 0 5 12 10 12h4M17 15l3 3-3 3"/><path class="b" d="M3 18h3c5 0 5-12 10-12h4M17 3l3 3-3 3"/>',
 "reverse": '<rect class="a" x="4" y="4" width="10" height="7" rx="1"/><rect class="a" x="4" y="13" width="10" height="7" rx="1"/><path class="b" d="M19 5v14M16.500 7.500L19 5l2.500 2.500M16.500 16.500L19 19l2.500-2.500"/>',
 "flatten": '<path class="b" d="M12 3l9 5-9 5-9-5z"/><path class="a" d="M3 13l9 5 9-5M3 18l9 4 9-4"/>',
 "oli": '<path class="b" d="M7.500 3v11M12 3v11M16.500 3v11M3 6.700h18M3 10.300h18"/><path class="a" d="M3 3h18v11H3z"/><path class="b" stroke-dasharray=".1 2.700" d="M3 18h18M3 21.500h18"/>',
 "pgrid": '<rect class="a" x="3" y="3" width="5" height="6"/><rect class="a" x="10" y="3" width="5" height="6"/><rect class="b" x="17" y="3" width="5" height="6"/><rect class="a" x="3" y="13" width="5" height="6"/><rect class="b" x="10" y="13" width="5" height="6"/><rect class="a" x="17" y="13" width="5" height="6"/>',
 "sign": '<circle class="a" cx="12" cy="9" r="6"/><path class="b" d="M9.500 9l2 2 3.500-4"/><path class="a" d="M9 14.500L7.500 22l4.500-2.500L16.500 22 15 14.500"/>',
 "verify": '<path class="a" d="M12 2l8 3v6c0 5-3.500 9-8 11-4.500-2-8-6-8-11V5z"/><path class="b" d="M8.500 11.500l2.500 2.500 4.500-5"/>',
 "compare": '<rect class="a" x="3" y="4" width="8" height="16" rx="1"/><rect class="b" x="13" y="4" width="8" height="16" rx="1"/><path class="a" d="M5.500 9h3M5.500 12h3"/><path class="b" d="M15.500 9h3M15.500 15h3"/>',
 "batch": '<path class="a" d="M8 3h9l3 3v10H8z"/><path class="a" d="M5 7v12h11"/><path class="b" d="M12 8v5l4-2.500z"/>',
 "attach": '<path class="a" d="M20 11l-8.500 8.500a5 5 0 0 1-7-7L13 4a3.400 3.400 0 0 1 5 5l-8.500 8.500a1.700 1.700 0 0 1-2.500-2.500L14.500 8"/>',
 "field_text": '<rect class="a" x="2" y="7" width="20" height="10" rx="2"/><path class="b" d="M6 10v4M5 10h2M5 14h2"/>',
 "field_check": '<rect class="a" x="4" y="4" width="16" height="16" rx="3"/><path class="b" d="M8 12l3 3 5-6"/>',
 "field_radio": '<circle class="a" cx="12" cy="12" r="8.500"/><circle class="b" cx="12" cy="12" r="3.500"/>',
 "field_combo": '<rect class="a" x="2" y="7" width="20" height="10" rx="2"/><path class="b" d="M14 10.500l2.500 2.500 2.500-2.500"/>',
 "field_list": '<rect class="a" x="4" y="3" width="16" height="18" rx="2"/><path class="b" d="M8 8h8M8 12h8M8 16h8"/>',
 "field_auto": '<rect class="a" x="2" y="11" width="14" height="9" rx="2"/><path class="b" d="M18 2l1 3 3 1-3 1-1 3-1-3-3-1 3-1zM6 15.500h6"/>',
 "wave": '<path class="a" d="M7 3v7a5 5 0 0 0 10 0V3"/><path class="b" d="M3 20c2-3 3-3 4.500 0s3 3 4.500 0 3-3 4.500 0 2.500 3 4.500 0"/>',
 "callout": '<path class="a" d="M9 3h12v9H9z"/><path class="b" d="M9 10L3 20M3 15.500V20l4.500-1.500M12 6.500h6M12 9h4"/>',
 "measure": '<rect class="a" x="2" y="11" width="20" height="8" rx="1"/><path class="a" d="M6 11v3M10 11v4M14 11v3M18 11v4"/><path class="b" d="M3 6h18M5.500 3.500L3 6l2.500 2.500M18.500 3.500L21 6l-2.500 2.500"/>',
 "camera": '<path class="a" d="M4 8V4h4M16 4h4v4M20 16v4h-4M8 20H4v-4"/><path class="b" d="M8 10h2l1-1.500h2l1 1.500h2v5.500H8z"/>',
 "area": '<path class="a" stroke-dasharray="3 2.500" d="M3 5h18v14H3z"/><path class="b" d="M7 10h10M7 14h7"/>',
 "redact": '<path class="a" d="M6 3h8l4 4v14H6z"/><path class="b" d="M9 12.500h6M9 17h4"/>',
 "white": '<rect class="a" x="3" y="6" width="18" height="12" rx="2"/><path class="b" d="M7 14l3-4M11 14l3-4M15 14l2-3"/>',
 "unlock": '<rect class="a" x="5" y="11" width="14" height="10" rx="2"/><path class="b" d="M8 11V8a4 4 0 0 1 7.500-2"/>',
 "ocr": '<path class="a" d="M3 8V4h4M17 4h4v4M21 16v4h-4M7 20H3v-4"/><path class="b" d="M8 9V8h8v1M12 8v8M10.500 16h3"/>',
 "speak": '<path class="a" d="M4 9h4l5-4v14l-5-4H4z"/><path class="b" d="M16 9a4 4 0 0 1 0 6M18.500 6.500a8 8 0 0 1 0 11"/>',
 "count": '<path class="a" d="M3 16L6.500 6h1L11 16M4.500 13h5"/><path class="b" d="M14 8h7M14 12h7M14 16h7"/>',
 "excel": '<rect class="a" x="3" y="3" width="18" height="18" rx="2"/><path class="b" d="M3 9h18M3 15h18M9 3v18M15 3v18"/>',
 "ppt": '<rect class="a" x="3" y="4" width="18" height="13" rx="1.500"/><path class="b" d="M10 14V7.500h2.500a2 2 0 0 1 0 4H10"/><path class="a" d="M8 21l4-4 4 4"/>',
 "web": '<circle class="a" cx="12" cy="12" r="9"/><path class="b" d="M3 12h18M12 3c3.500 4 3.500 14 0 18M12 3c-3.500 4-3.500 14 0 18"/>',
 "more": '<path class="a" d="M6 3h8l4 4v14H6z"/><path class="b" d="M9 15h.01M12 15h.01M15 15h.01"/>',
 "eye": '<path class="a" d="M2 12c4-7 16-7 20 0-4 7-16 7-20 0z"/><circle class="b" cx="12" cy="12" r="3"/>',
 "badge1": '<circle class="a" cx="12" cy="12" r="9"/><path class="b" d="M10 9l2.500-2v10"/>',
 "badgeA": '<circle class="a" cx="12" cy="12" r="9"/><path class="b" d="M8.500 16.500L12 7l3.500 9.500M9.800 13.500h4.400"/>',
 "omega": '<path class="a" d="M4 20h5v-2.500a7 7 0 1 1 6 0V20h5"/>',
 "loupe": '<circle class="a" cx="10" cy="10" r="7"/><path class="a" d="M15 15l6 6"/><path class="b" d="M7 9a3.500 3.500 0 0 1 3-2.500"/>',
 "scroll": '<rect class="a" x="6" y="3" width="12" height="18" rx="6"/><path class="b" d="M12 7v8M9.500 12.500L12 15l2.500-2.500"/>',
 "clip": '<path class="a" d="M8 5H5v16h14V5h-3"/><path class="b" d="M9 3h6v4H9zM9 12h6M9 16h4"/>',
 "update": '<path class="a" d="M4 13a8 8 0 0 0 15.500 2.800M20 11a8 8 0 0 0-15.500-2.800"/><path class="b" d="M12 8v7M9 12.500l3 3 3-3"/>',
 "revert": '<path class="a" d="M4 12a8 8 0 1 0 2.500-5.800"/><path class="b" d="M3.500 3v4.500H8M12 8v4l3 2"/>',
 "cafe": '<path class="a" d="M4 9h12v6a5 5 0 0 1-5 5H9a5 5 0 0 1-5-5zM16 10.500h1.500a2.500 2.500 0 0 1 0 5.500H16"/><path class="b" d="M7.500 3c-1 1.300 1 2 0 3.300M12 3c-1 1.300 1 2 0 3.300"/>',
 "comments": '<path class="a" d="M3 4h14v10H9l-4 4v-4H3z"/><path class="b" d="M20 8v10h-2v3l-3-3h-4"/>',
 "quick": '<path class="a" d="M3 6h11M3 11h7M3 16h5"/><path class="b" d="M16 8l-4 7h4l-1.500 6 6-8.500h-4L19 8z"/>',
 "date": '<rect class="a" x="3" y="5" width="18" height="16" rx="2"/><path class="a" d="M8 3v4M16 3v4"/><path class="b" d="M3 10h18M8 14h.01M12 14h.01M16 14h.01M8 17h.01M12 17h.01"/>',
 "cross": '<path class="a" d="M5 5l14 14M19 5L5 19"/>', "box": '<rect class="a" x="4" y="4" width="16" height="16" rx="2"/>', "dot": '<circle class="a" cx="12" cy="12" r="4"/><circle class="a" cx="12" cy="12" r="1.500"/>',
 "minus": '<path class="a" d="M4 12h16"/>', "broom": '<path class="a" d="M14 3l-4 8M7 11l8 4-2 6H5c2-3 2-6 2-10z"/><path class="b" d="M9 21l1-4M16 18h5M17 14h4"/>',
 "textview": '<rect class="a" x="4" y="3" width="16" height="18" rx="2"/><path class="b" d="M8 8h8M12 8v8M10.500 16h3"/>',
 "crossprint": '<path class="a" d="M7 8V3h10v5M7 16H4V9a1 1 0 0 1 1-1h14a1 1 0 0 1 1 1v7h-3"/><path class="b" d="M7 13h10v4H7zM9 17v4h10"/>',
}
_cache = {}


def svg(name, main="#7B1230", accent="#C98A1B", w=1.7):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><style>.a{{stroke:{main};fill:none}}.b{{stroke:{accent};fill:none}}'
            f'.a,.b{{stroke-width:{w};stroke-linecap:round;stroke-linejoin:round}}</style>{P.get(name, P["info"])}</svg>')


def pixmap(name, size=24, main="#7B1230", accent="#C98A1B", dpr=2.0, w=1.7):
    k = (name, size, main, accent, dpr, w)
    if k not in _cache:
        # QtSvg không đọc <style>: gắn thuộc tính trực tiếp
        body = P.get(name, P["info"])
        common = f'fill="none" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"'
        body = body.replace('class="a"', f'stroke="{main}" {common}').replace('class="b"', f'stroke="{accent}" {common}')
        r = QSvgRenderer(QByteArray(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">{body}</svg>'.encode()))
        pm = QPixmap(QSize(int(size * dpr), int(size * dpr)))
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r.render(p, QRectF(0, 0, size * dpr, size * dpr))
        p.end()
        pm.setDevicePixelRatio(dpr)
        _cache[k] = pm
    return _cache[k]


def icon(name, size=24, main="#7B1230", accent="#C98A1B"):
    return QIcon(pixmap(name, size, main, accent))
