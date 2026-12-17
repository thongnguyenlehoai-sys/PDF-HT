"""Những chỗ khác nhau giữa macOS và Windows: mở tệp, font, phím tắt, chạy lệnh ngầm."""
import json
import os
import queue
import shutil
import subprocess
import sys
import tempfile
import threading

WIN = sys.platform == "win32"
MAC = sys.platform == "darwin"
UI_FONT = "Segoe UI" if WIN else "Helvetica Neue"
MONO = "Consolas" if WIN else "Menlo"
TEN_MAY = "Windows" if WIN else "macOS"
# Windows: chạy lệnh con không bật cửa sổ đen
NO_WIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def support_dir():
    if WIN:
        d = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "PDF-HT")
    else:
        d = os.path.expanduser("~/Library/Application Support/PDF-HT")
    return d


def cache_dir():
    if WIN:
        d = os.path.join(os.environ.get("LOCALAPPDATA") or tempfile.gettempdir(), "PDF-HT", "Cache")
    else:
        d = os.path.expanduser("~/Library/Caches/PDF-HT")
    os.makedirs(d, exist_ok=True)
    return d


def reveal(f):
    """Mở thư mục chứa tệp và chọn sẵn tệp đó."""
    if WIN:
        if os.path.isfile(f):
            subprocess.Popen(["explorer", "/select,", os.path.normpath(f)])
        else:
            os.startfile(f)
    else:
        subprocess.Popen(["open", "-R", f] if os.path.isfile(f) else ["open", f])


def open_file(f, mac_app=None):
    """Mở tệp bằng ứng dụng mặc định (trên Mac có thể chỉ định ứng dụng)."""
    if WIN:
        os.startfile(f)
    else:
        subprocess.Popen(["open"] + (["-a", mac_app] if mac_app else []) + [f])


def keys(s):
    """Đổi kí hiệu phím của Mac (⌘⌥⇧⌃) sang cách viết của Windows."""
    if not WIN or not isinstance(s, str) or not any(c in s for c in "⌘⌥⇧⌃"):
        return s
    for a, b in (("⇧⌘", "Ctrl+Shift+"), ("⌥⌘", "Ctrl+Alt+"), ("⌃⌘", "Ctrl+Win+"), ("⌘", "Ctrl+"), ("⌥", "Alt+"), ("⇧", "Shift+"), ("⌃", "Ctrl+")):
        s = s.replace(a, b)
    return s


def font_dirs():
    if WIN:
        w = os.environ.get("WINDIR", r"C:\Windows")
        return [os.path.join(w, "Fonts"), os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Windows", "Fonts")]
    return ["/System/Library/Fonts/Supplemental", "/Library/Fonts", os.path.expanduser("~/Library/Fonts"),
            "/Applications/Microsoft Word.app/Contents/Resources/DFonts"]


def which_tex():
    for p in ("/Library/TeX/texbin/pdflatex", "/usr/local/bin/pdflatex", "/opt/homebrew/bin/pdflatex"):
        if os.path.exists(p):
            return p
    return shutil.which("pdflatex")


def has_office(app):
    """Máy có Microsoft Word / Excel / PowerPoint không."""
    if MAC:
        return os.path.exists(f"/Applications/Microsoft {app}.app")
    if WIN:
        import winreg
        try:
            winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, f"{app}.Application\\CLSID"))
            return True
        except OSError:
            return False
    return False


def powershell(script, env=None, timeout=None):
    """Chạy đoạn PowerShell (Windows), trả về (mã thoát, đầu ra, lỗi)."""
    f = os.path.join(tempfile.mkdtemp(prefix="pdfht_"), "lenh.ps1")
    with open(f, "w", encoding="utf-8-sig") as o:
        o.write("$ErrorActionPreference='Stop'\n[Console]::OutputEncoding=[Text.Encoding]::UTF8\n" + script)
    try:
        r = subprocess.run(ps_args(f), capture_output=True, timeout=timeout, env=dict(os.environ, **(env or {})), creationflags=NO_WIN)
        return r.returncode, r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")
    finally:
        shutil.rmtree(os.path.dirname(f), ignore_errors=True)


def ps_args(f):
    return ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", f]


def ps_file(script):
    """Ghi đoạn PowerShell ra tệp tạm (dùng nhiều lần), trả về đường dẫn."""
    import hashlib
    f = os.path.join(cache_dir(), "lenh_" + hashlib.md5(script.encode()).hexdigest()[:10] + ".ps1")
    if not os.path.exists(f):
        with open(f, "w", encoding="utf-8-sig") as o:
            o.write("$ErrorActionPreference='Stop'\n[Console]::OutputEncoding=[Text.Encoding]::UTF8\n" + script)
    return f


class Lines:
    """Đọc từng dòng của tiến trình con mà không bị treo (Windows không dùng được select với ống dẫn)."""

    def __init__(self, pipe):
        self.q = queue.Queue()
        threading.Thread(target=self._run, args=(pipe,), daemon=True).start()

    def _run(self, pipe):
        for ln in iter(pipe.readline, ""):
            self.q.put(ln)
        self.q.put(None)

    def get(self, timeout=.05):
        """Dòng mới; '' nếu chưa có gì; None nếu tiến trình đã đóng."""
        try:
            return self.q.get(timeout=timeout)
        except queue.Empty:
            return ""


# ---------------------------------------------------------------- Office trên Windows (COM)
_OFFICE_PS = {
    "Word": r'''$a = New-Object -ComObject Word.Application
$a.Visible = $false; $a.DisplayAlerts = 0
$d = $a.Documents.Open($env:PDFHT_SRC, $false, $true, $false)
try { if ($env:PDFHT_RTF) { $d.SaveAs2($env:PDFHT_DST, 6) } else { $d.ExportAsFixedFormat($env:PDFHT_DST, 17) } }
finally { $d.Close(0); if ($a.Documents.Count -eq 0) { $a.Quit() } }''',
    "Excel": r'''$a = New-Object -ComObject Excel.Application
$a.Visible = $false; $a.DisplayAlerts = $false
$w = $a.Workbooks.Open($env:PDFHT_SRC, 0, $true)
try { $w.ExportAsFixedFormat(0, $env:PDFHT_DST) }
finally { $w.Close($false); if ($a.Workbooks.Count -eq 0) { $a.Quit() } }''',
    "PowerPoint": r'''$a = New-Object -ComObject PowerPoint.Application
$p = $a.Presentations.Open($env:PDFHT_SRC, -1, 0, 0)
try { $p.SaveAs($env:PDFHT_DST, 32) }
finally { $p.Close(); if ($a.Presentations.Count -eq 0) { $a.Quit() } }''',
}


def office_proc(app, src, dst, rtf=False):
    """Bắt đầu nhờ Office (Windows) chuyển src → dst; trả về Popen."""
    env = dict(os.environ, PDFHT_SRC=os.path.abspath(src), PDFHT_DST=os.path.abspath(dst), PDFHT_RTF="1" if rtf else "")
    return subprocess.Popen(ps_args(ps_file(_OFFICE_PS[app])), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env,
                            encoding="utf-8", errors="replace", creationflags=NO_WIN)


# ---------------------------------------------------------------- Nhận dạng chữ trên Windows (Windows.Media.Ocr)
_OCR_PS = r'''Add-Type -AssemblyName System.Runtime.WindowsRuntime
$at = ([System.WindowsRuntimeSystemExtensions].GetMethods() | ? { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Await($op, [Type]$t) { $k = $at.MakeGenericMethod($t).Invoke($null, @($op)); $k.Wait(-1) | Out-Null; $k.Result }
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType=WindowsRuntime]
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics.Imaging, ContentType=WindowsRuntime]
$null = [Windows.Globalization.Language, Windows.Globalization, ContentType=WindowsRuntime]
$e = $null
if ([Windows.Media.Ocr.OcrEngine]::IsLanguageSupported([Windows.Globalization.Language]::new('vi'))) { $e = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage([Windows.Globalization.Language]::new('vi')) }
if ($e -eq $null) { $e = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages() }
if ($e -eq $null) { Write-Output 'NOLANG'; exit 3 }
$f = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($env:PDFHT_IMG)) ([Windows.Storage.StorageFile])
$s = Await ($f.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
$d = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($s)) ([Windows.Graphics.Imaging.BitmapDecoder])
$b = Await ($d.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
$r = Await ($e.RecognizeAsync($b)) ([Windows.Media.Ocr.OcrResult])
# (PowerShell không phân biệt chữ hoa/thường trong tên biến: đặt tên khác hẳn nhau)
$rongAnh = [double]$d.PixelWidth; $caoAnh = [double]$d.PixelHeight
Write-Output ('LANG ' + $e.RecognizerLanguage.LanguageTag)
foreach ($dong in $r.Lines) {
  $x0 = 1e9; $y0 = 1e9; $x1 = 0.0; $y1 = 0.0
  foreach ($tu in $dong.Words) { $q = $tu.BoundingRect; $x0 = [Math]::Min($x0, [double]$q.X); $y0 = [Math]::Min($y0, [double]$q.Y); $x1 = [Math]::Max($x1, [double]($q.X + $q.Width)); $y1 = [Math]::Max($y1, [double]($q.Y + $q.Height)) }
  Write-Output (ConvertTo-Json -Compress @([string]$dong.Text, ($x0 / $rongAnh), ($y0 / $caoAnh), ($x1 / $rongAnh), ($y1 / $caoAnh)))
}
$s.Dispose()'''

MAX_OCR = 9999   # Windows.Media.Ocr nhận ảnh tối đa khoảng 10000 điểm mỗi chiều


def ocr_windows(png):
    """PNG → [(chữ, x0, y0, x1, y1)] toạ độ 0..1 — dùng bộ nhận dạng chữ có sẵn của Windows."""
    d = tempfile.mkdtemp(prefix="pdfht_")
    f = os.path.join(d, "trang.png")
    try:
        with open(f, "wb") as o:
            o.write(png)
        r = subprocess.run(ps_args(ps_file(_OCR_PS)), capture_output=True, env=dict(os.environ, PDFHT_IMG=f), creationflags=NO_WIN, timeout=300)
        out = r.stdout.decode("utf-8", "replace").splitlines()
        if "NOLANG" in out:
            raise RuntimeError("Windows chưa có gói nhận dạng chữ. Vào Cài đặt → Thời gian và ngôn ngữ → Ngôn ngữ → thêm Tiếng Việt (kèm Nhận dạng chữ viết/OCR).")
        if r.returncode:
            raise RuntimeError("Bộ nhận dạng chữ của Windows báo lỗi: " + r.stderr.decode("utf-8", "replace")[-300:])
        rows = []
        for ln in out:
            if ln.startswith("["):
                t, x0, y0, x1, y1 = json.loads(ln)
                rows.append((t, x0, y0, x1, y1))
        return rows
    finally:
        shutil.rmtree(d, ignore_errors=True)


# ---------------------------------------------------------------- Đọc to trên Windows
SPEAK_PS = r'''Add-Type -AssemblyName System.Runtime.WindowsRuntime
$at = ([System.WindowsRuntimeSystemExtensions].GetMethods() | ? { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
$null = [Windows.Media.SpeechSynthesis.SpeechSynthesizer, Windows.Media.SpeechSynthesis, ContentType=WindowsRuntime]
$s = New-Object Windows.Media.SpeechSynthesis.SpeechSynthesizer
if ($env:PDFHT_LIST) {
  foreach ($v in [Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices) { Write-Output ($v.Language + '|' + $v.DisplayName) }
  exit 0
}
$v = [Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices | ? { $_.DisplayName -eq $env:PDFHT_VOICE } | Select-Object -First 1
if ($v) { $s.Voice = $v }
try { $s.Options.SpeakingRate = [double]::Parse($env:PDFHT_RATE, [Globalization.CultureInfo]::InvariantCulture) } catch {}
$k = $at.MakeGenericMethod([Windows.Media.SpeechSynthesis.SpeechSynthesisStream]).Invoke($null, @($s.SynthesizeTextToStreamAsync($env:PDFHT_TEXT)))
$k.Wait(-1) | Out-Null
$st = [System.IO.WindowsRuntimeStreamExtensions]::AsStreamForRead($k.Result)
$p = New-Object System.Media.SoundPlayer($st)
$p.PlaySync()'''


def voices_windows():
    """[(ngôn ngữ, tên giọng)] có trong Windows."""
    try:
        r = subprocess.run(ps_args(ps_file(SPEAK_PS)), capture_output=True, env=dict(os.environ, PDFHT_LIST="1"), creationflags=NO_WIN, timeout=20)
        return [tuple(x.strip().split("|", 1)) for x in r.stdout.decode("utf-8", "replace").splitlines() if "|" in x]
    except Exception:
        return []
