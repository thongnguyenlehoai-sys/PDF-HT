package com.pdfht.mobile;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.ContentResolver;
import android.content.ContentValues;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.UriPermission;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageManager;
import android.database.Cursor;
import android.graphics.Color;
import android.graphics.Insets;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.ParcelFileDescriptor;
import android.provider.DocumentsContract;
import android.provider.MediaStore;
import android.provider.OpenableColumns;
import android.util.Base64;
import android.util.Log;
import android.view.HapticFeedbackConstants;
import android.view.View;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.webkit.ConsoleMessage;
import android.webkit.JavascriptInterface;
import android.webkit.RenderProcessGoneDetail;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import java.io.ByteArrayInputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/** Vỏ Android của PDF-HT: giao diện nằm trong assets, lớp này lo mở, ghi, chia sẻ tệp. */
public class Chinh extends Activity {
    private static final String MAY_CHU = "pdfht.invalid", GOC = "https://" + MAY_CHU + "/", NK = "PDFHT";
    private static final int MO = 1, TAO = 2;
    private final ExecutorService nen = Executors.newSingleThreadExecutor();   // mọi việc đọc, ghi tệp chạy lần lượt ở đây
    private WebView web;
    private FrameLayout khung;
    private SharedPreferences nho;
    private boolean sanSang;
    private Uri choMo;                 // tệp được yêu cầu mở khi giao diện chưa sẵn sàng
    private volatile Uri dang, moi;    // tệp đang làm; tệp vừa chép về, chờ giao diện nhận
    private volatile String tenMoi = "";
    private OutputStream manh;

    private File cho() { return new File(getCacheDir(), "cho.pdf"); }
    private File ra() { return new File(getCacheDir(), "ra.pdf"); }
    private File goc() { return new File(getFilesDir(), "goc.pdf"); }
    private File tepNhap() { return new File(getFilesDir(), "nhap.json"); }

    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        nho = getSharedPreferences("pdfht", MODE_PRIVATE);
        String d = nho.getString("dang", ""); if (!d.isEmpty()) dang = Uri.parse(d);
        khung = new FrameLayout(this); khung.setBackgroundColor(Color.parseColor("#5A0B22"));
        setContentView(khung); lePhai(); dungWeb();
        if (b == null) nhanY(getIntent());
    }

    /** Android 15 trở lên vẽ tràn viền: chừa thanh trạng thái, tai thỏ, thanh điều hướng, bàn phím. */
    private void lePhai() {
        if (Build.VERSION.SDK_INT >= 30) {
            getWindow().setDecorFitsSystemWindows(false);
            WindowInsetsController c = getWindow().getInsetsController();
            if (c != null) c.setSystemBarsAppearance(0, WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS | WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS);
            khung.setOnApplyWindowInsetsListener((v, i) -> {
                Insets n = i.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout() | WindowInsets.Type.ime());
                v.setPadding(n.left, n.top, n.right, n.bottom); return WindowInsets.CONSUMED;
            });
        }
        getWindow().setNavigationBarColor(Color.parseColor("#5A0B22"));
    }

    private void dungWeb() {
        sanSang = false; web = new WebView(this); web.setBackgroundColor(Color.parseColor("#F6EDEF"));
        web.setOverScrollMode(View.OVER_SCROLL_NEVER); web.setVerticalScrollBarEnabled(false); web.setHorizontalScrollBarEnabled(false);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true); s.setDomStorageEnabled(true); s.setAllowFileAccess(false); s.setAllowContentAccess(false);
        s.setSupportZoom(false); s.setTextZoom(100); s.setSaveFormData(false);
        if ((getApplicationInfo().flags & ApplicationInfo.FLAG_DEBUGGABLE) != 0) WebView.setWebContentsDebuggingEnabled(true);
        web.addJavascriptInterface(new May(), "MAY");
        web.setWebViewClient(new WebViewClient() {
            @Override public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest r) { return dua(r.getUrl()); }
            @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) { return !r.getUrl().toString().startsWith(GOC); }
            @Override public boolean onRenderProcessGone(WebView v, RenderProcessGoneDetail d) {   // tệp quá nặng: dựng lại, bản nháp vẫn còn
                khung.removeView(v); v.destroy(); dungWeb(); return true;
            }
        });
        web.setWebChromeClient(new WebChromeClient() {
            @Override public boolean onConsoleMessage(ConsoleMessage m) {
                if (m.messageLevel() == ConsoleMessage.MessageLevel.ERROR) Log.e(NK, m.message() + " @" + m.lineNumber()); return true;
            }
        });
        khung.addView(web, new FrameLayout.LayoutParams(-1, -1)); web.loadUrl(GOC + "index.html");
    }

    private static final Map<String, String> LOAI = new HashMap<>();
    static {
        String[] l = {"html", "text/html", "css", "text/css", "js", "text/javascript", "mjs", "text/javascript", "wasm", "application/wasm", "ttf", "font/ttf", "pdf", "application/pdf", "txt", "text/plain", "png", "image/png"};
        for (int i = 0; i < l.length; i += 2) LOAI.put(l[i], l[i + 1]);
    }

    private WebResourceResponse dua(Uri u) {
        String p = u.getPath();
        try {
            if (!MAY_CHU.equals(u.getHost()) || p == null || p.contains("..")) throw new IOException("ngoài app");
            InputStream i;
            if (p.equals("/may/cho.pdf")) i = new FileInputStream(cho()); else if (p.equals("/may/goc.pdf")) i = new FileInputStream(goc());
            else i = getAssets().open("web" + p);
            String loai = LOAI.get(p.substring(p.lastIndexOf('.') + 1)); boolean chu = loai != null && loai.startsWith("text/");
            Map<String, String> h = new HashMap<>(); h.put("Cache-Control", "no-store");
            return new WebResourceResponse(loai == null ? "application/octet-stream" : loai, chu ? "utf-8" : null, 200, "OK", h, i);
        } catch (IOException e) { return new WebResourceResponse("text/plain", "utf-8", 404, "Khong co", new HashMap<>(), new ByteArrayInputStream(new byte[0])); }
    }

    private void bao(String ten, JSONObject d) {
        runOnUiThread(() -> { if (web != null) web.evaluateJavascript("HT.nhan(" + JSONObject.quote(ten) + "," + d.toString().replace("\u2028", "\\u2028").replace("\u2029", "\\u2029") + ")", null); });
    }
    private static JSONObject goi(Object... kv) {
        JSONObject o = new JSONObject();
        try { for (int i = 0; i < kv.length; i += 2) o.put((String) kv[i], kv[i + 1]); } catch (JSONException e) { throw new RuntimeException(e); }
        return o;
    }

    // ------------------------------------------------------------ mở
    @Override protected void onNewIntent(Intent i) { super.onNewIntent(i); setIntent(i); nhanY(i); }

    @SuppressWarnings("deprecation")
    private void nhanY(Intent i) {
        if (i == null || (i.getFlags() & Intent.FLAG_ACTIVITY_LAUNCHED_FROM_HISTORY) != 0) return;
        Uri u = Intent.ACTION_VIEW.equals(i.getAction()) ? i.getData() : Intent.ACTION_SEND.equals(i.getAction()) ? (Uri) i.getParcelableExtra(Intent.EXTRA_STREAM) : null;
        if (u == null) return;
        if (!ContentResolver.SCHEME_CONTENT.equals(u.getScheme()) || TepChiaSe.TEN.equals(u.getAuthority())) { bao("mo", goi("loi", "Không mở được tệp từ app này.")); return; }
        giuQuyen(u, i.getFlags()); mo(u);
    }

    private void giuQuyen(Uri u, int co) {
        try { getContentResolver().takePersistableUriPermission(u, co & (Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_WRITE_URI_PERMISSION)); } catch (RuntimeException e) { /* app gửi không cho giữ lâu */ }
    }

    private void mo(Uri u) {
        if (!sanSang) { choMo = u; return; }
        nen.execute(() -> {
            try (InputStream i = getContentResolver().openInputStream(u); OutputStream o = new FileOutputStream(cho())) {
                if (i == null) throw new IOException("rỗng"); chep(i, o);
            } catch (Exception e) { Log.e(NK, "mở", e); bao("mo", goi("loi", "Không đọc được tệp. Tệp có thể đã bị dời hoặc xoá.")); return; }
            String t = ten(u); moi = u; tenMoi = t; bao("mo", goi("ten", t, "ghi", ghiDuoc(u)));
        });
    }

    private String ten(Uri u) {
        String t = null;
        try (Cursor c = getContentResolver().query(u, new String[]{OpenableColumns.DISPLAY_NAME}, null, null, null)) { if (c != null && c.moveToFirst()) t = c.getString(0); } catch (RuntimeException e) { /* dùng tên mặc định */ }
        return t == null || t.isEmpty() ? "Tài liệu.pdf" : t;
    }

    private boolean ghiDuoc(Uri u) {
        if (checkCallingOrSelfUriPermission(u, Intent.FLAG_GRANT_WRITE_URI_PERMISSION) != PackageManager.PERMISSION_GRANTED) return false;
        try {
            if (!DocumentsContract.isDocumentUri(this, u)) return true;
            try (Cursor c = getContentResolver().query(u, new String[]{DocumentsContract.Document.COLUMN_FLAGS}, null, null, null)) { return c != null && c.moveToFirst() && (c.getInt(0) & DocumentsContract.Document.FLAG_SUPPORTS_WRITE) != 0; }
        } catch (RuntimeException e) { return false; }
    }

    private static long chep(InputStream i, OutputStream o) throws IOException {
        byte[] b = new byte[1 << 16]; long n = 0; for (int k; (k = i.read(b)) > 0; n += k) o.write(b, 0, k); o.flush(); return n;
    }
    private static void doi(File a, File b) throws IOException { Files.move(a.toPath(), b.toPath(), StandardCopyOption.REPLACE_EXISTING, StandardCopyOption.ATOMIC_MOVE); }

    private void datDang(Uri u, String t) {                      // nhớ tệp đang làm và danh sách gần đây
        dang = u; JSONArray m = new JSONArray(); boolean giu = false;
        for (UriPermission p : getContentResolver().getPersistedUriPermissions()) giu |= p.getUri().equals(u) && p.isReadPermission();
        try {
            if (giu) m.put(goi("ten", t, "uri", u.toString()));
            JSONArray c = new JSONArray(nho.getString("ganday", "[]"));
            for (int i = 0; i < c.length() && m.length() < 8; i++) if (!c.getJSONObject(i).getString("uri").equals(u.toString())) m.put(c.getJSONObject(i));
        } catch (JSONException e) { Log.e(NK, "gần đây", e); }
        nho.edit().putString("dang", u.toString()).putString("ganday", m.toString()).apply();
    }

    // ------------------------------------------------------------ ghi
    private void ghiRa(Uri u, String kieu) {
        long dai = ra().length();
        try {
            if (dai < 5) throw new IOException("chưa có dữ liệu");
            try (ParcelFileDescriptor p = moGhi(u); FileInputStream i = new FileInputStream(ra()); FileOutputStream o = new FileOutputStream(p.getFileDescriptor())) {
                chep(i, o); try { o.getFD().sync(); } catch (IOException e) { /* kho trên mạng không hỗ trợ */ }
            }
            String t = ten(u); datDang(u, t); bao("luu", goi("ok", true, "ten", t, "kieu", kieu));
        } catch (Exception e) {
            Log.e(NK, "ghi", e); bao("luu", goi("loi", "Không ghi được vào chỗ này. Hãy bấm ⋮ rồi chọn “Lưu thành tệp khác”."));
        }
    }
    private ParcelFileDescriptor moGhi(Uri u) throws IOException {
        ParcelFileDescriptor p; try { p = getContentResolver().openFileDescriptor(u, "wt"); } catch (IllegalArgumentException | UnsupportedOperationException e) { p = getContentResolver().openFileDescriptor(u, "rwt"); }
        if (p == null) throw new IOException("không mở được để ghi"); return p;
    }

    private void chiaSe(String t) throws IOException {
        File d = TepChiaSe.thuMuc(this); File[] cu = d.listFiles(); if (cu != null) for (File f : cu) f.delete(); d.mkdirs();
        String s = t.replaceAll("[\\\\/:*?\"<>|\\p{Cntrl}]", "_").replaceAll("^\\.+", "_"); while (s.getBytes(StandardCharsets.UTF_8).length > 200) s = s.substring(0, s.length() - 9) + ".pdf";
        doi(ra(), new File(d, s));
        Uri u = new Uri.Builder().scheme("content").authority(TepChiaSe.TEN).appendPath(s).build();
        Intent i = new Intent(Intent.ACTION_SEND).setType("application/pdf").putExtra(Intent.EXTRA_STREAM, u).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        i.setClipData(ClipData.newRawUri(s, u));
        runOnUiThread(() -> { startActivity(Intent.createChooser(i, "Chia sẻ PDF").putExtra(Intent.EXTRA_EXCLUDE_COMPONENTS, new android.content.ComponentName[]{getComponentName()})); bao("luu", goi("ok", true, "kieu", "chiase")); });
    }

    @Override protected void onActivityResult(int ma, int kq, Intent d) {
        super.onActivityResult(ma, kq, d); Uri u = kq == RESULT_OK && d != null ? d.getData() : null;
        if (ma == MO && u != null) { giuQuyen(u, d.getFlags()); mo(u); }
        if (ma == TAO) { if (u == null) bao("luu", goi("ok", false)); else { giuQuyen(u, d.getFlags()); nen.execute(() -> ghiRa(u, "thanh")); } }
    }

    private void goiMan(Intent i, int ma, String loai) {
        // vào thẳng thư mục vừa dùng, hoặc Tải xuống: mở từ mục "Gần đây" của Android thì tệp chỉ đọc, không lưu đè được
        String kho = "com.android.externalstorage.documents"; Uri u = dang;
        if (u == null || !kho.equals(u.getAuthority())) u = DocumentsContract.buildDocumentUri(kho, "primary:Download");
        i.putExtra(DocumentsContract.EXTRA_INITIAL_URI, u);
        runOnUiThread(() -> { try { startActivityForResult(i, ma); } catch (ActivityNotFoundException e) { bao(loai, goi("loi", "Máy này không có trình chọn tệp.")); } });
    }

    @SuppressWarnings("deprecation")
    @Override public void onBackPressed() {
        if (!sanSang) { super.onBackPressed(); return; }
        web.evaluateJavascript("HT.lui()", k -> { if (!"1".equals(k)) moveTaskToBack(true); });
    }

    @Override protected void onDestroy() { nen.shutdown(); if (web != null) { khung.removeView(web); web.destroy(); web = null; } super.onDestroy(); }

    // ------------------------------------------------------------ cầu nối với giao diện
    class May {
        @JavascriptInterface public void sanSang() { runOnUiThread(() -> { sanSang = true; if (choMo != null) { Uri u = choMo; choMo = null; mo(u); } }); }
        @JavascriptInterface public void moTep() {
            goiMan(new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("application/pdf")
                .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_WRITE_URI_PERMISSION | Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION), MO, "mo");
        }
        @JavascriptInterface public void nhanTep() {
            nen.execute(() -> { try { doi(cho(), goc()); } catch (IOException e) { Log.e(NK, "nhận", e); } if (moi != null) datDang(moi, tenMoi); });
        }
        @JavascriptInterface public String ganDay() { return nho.getString("ganday", "[]"); }
        @JavascriptInterface public void moGanDay(String u) {
            try { JSONArray a = new JSONArray(ganDay()); for (int i = 0; i < a.length(); i++) if (a.getJSONObject(i).getString("uri").equals(u)) { runOnUiThread(() -> mo(Uri.parse(u))); return; } } catch (JSONException e) { Log.e(NK, "gần đây", e); }
        }
        @JavascriptInterface public void batDauGhi() { try { if (manh != null) manh.close(); manh = new FileOutputStream(ra()); } catch (IOException e) { Log.e(NK, "ghi", e); manh = null; } }
        @JavascriptInterface public void ghiManh(String s) {
            if (manh == null) return; try { manh.write(Base64.decode(s, Base64.NO_WRAP)); } catch (IOException e) { Log.e(NK, "ghi", e); try { manh.close(); } catch (IOException x) { /* bỏ */ } manh = null; }
        }
        @JavascriptInterface public void xongGhi(String kieu, String t) {
            try {
                if (manh == null) throw new IOException("bộ nhớ đầy"); manh.close(); manh = null;
                switch (kieu) {
                    case "goc": doi(ra(), goc()); break;
                    case "luu": if (dang == null) { bao("luu", goi("loi", "Không rõ tệp gốc ở đâu. Hãy bấm ⋮ rồi chọn “Lưu thành tệp khác”.")); break; } nen.execute(() -> ghiRa(dang, "luu")); break;
                    case "chiase": chiaSe(t); break;
                    default: goiMan(new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("application/pdf").putExtra(Intent.EXTRA_TITLE, t)
                        .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_WRITE_URI_PERMISSION | Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION), TAO, "luu");
                }
            } catch (IOException e) { Log.e(NK, "ghi", e); if (!"goc".equals(kieu)) bao("luu", goi("loi", "Chưa ghi được, có thể máy đã đầy bộ nhớ.")); }
        }
        @JavascriptInterface public void nhap(String s) {
            File t = new File(getFilesDir(), "nhap.tmp");
            try (OutputStream o = new FileOutputStream(t)) { o.write(s.getBytes(StandardCharsets.UTF_8)); } catch (IOException e) { Log.e(NK, "nháp", e); return; }
            try { doi(t, tepNhap()); } catch (IOException e) { Log.e(NK, "nháp", e); }
        }
        @JavascriptInterface public String docNhap() {
            if (!tepNhap().isFile() || !goc().isFile()) return "";
            try { return new String(Files.readAllBytes(tepNhap().toPath()), StandardCharsets.UTF_8); } catch (IOException e) { return ""; }
        }
        @JavascriptInterface public void xoaNhap() { tepNhap().delete(); }
        @JavascriptInterface public void luuQr() {               // cất ảnh QR vào Thư viện ảnh để ứng dụng ngân hàng quét
            nen.execute(() -> {
                String ten = "PDF-HT ung ho tac gia.png";
                try (InputStream i = getAssets().open("web/ung-ho.png")) {
                    if (Build.VERSION.SDK_INT < 29) {              // máy cũ: không xin quyền ghi, đưa qua bảng chia sẻ
                        File d = TepChiaSe.thuMuc(Chinh.this); d.mkdirs(); File f = new File(d, ten);
                        try (OutputStream o = new FileOutputStream(f)) { chep(i, o); }
                        Uri u = new Uri.Builder().scheme("content").authority(TepChiaSe.TEN).appendPath(ten).build();
                        Intent s = new Intent(Intent.ACTION_SEND).setType("image/png").putExtra(Intent.EXTRA_STREAM, u).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION); s.setClipData(ClipData.newRawUri(ten, u));
                        runOnUiThread(() -> startActivity(Intent.createChooser(s, "Lưu mã QR"))); return;
                    }
                    ContentValues v = new ContentValues();
                    v.put(MediaStore.MediaColumns.DISPLAY_NAME, ten); v.put(MediaStore.MediaColumns.MIME_TYPE, "image/png"); v.put(MediaStore.MediaColumns.RELATIVE_PATH, "Pictures/PDF-HT");
                    Uri u = getContentResolver().insert(MediaStore.Images.Media.EXTERNAL_CONTENT_URI, v); if (u == null) throw new IOException("không tạo được ảnh");
                    try (OutputStream o = getContentResolver().openOutputStream(u)) { chep(i, o); }
                    bao("bao", goi("t", "✓ Đã lưu mã QR vào Thư viện ảnh"));
                } catch (Exception e) { Log.e(NK, "qr", e); bao("bao", goi("t", "Chưa lưu được mã QR.")); }
            });
        }
        @JavascriptInterface public void rung() { runOnUiThread(() -> web.performHapticFeedback(HapticFeedbackConstants.VIRTUAL_KEY)); }
        @JavascriptInterface public void thoat() { runOnUiThread(() -> moveTaskToBack(true)); }
    }
}
