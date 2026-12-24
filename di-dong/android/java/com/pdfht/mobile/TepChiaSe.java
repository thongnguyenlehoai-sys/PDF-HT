package com.pdfht.mobile;

import android.content.ContentProvider;
import android.content.ContentValues;
import android.database.Cursor;
import android.database.MatrixCursor;
import android.net.Uri;
import android.os.ParcelFileDescriptor;
import android.provider.OpenableColumns;
import java.io.File;
import java.io.FileNotFoundException;

/** Đưa bản PDF vừa chuẩn bị cho app khác (Zalo, Gmail…) đọc, chỉ đọc và chỉ đúng tệp đã bấm chia sẻ. */
public class TepChiaSe extends ContentProvider {
    static final String TEN = "com.pdfht.mobile.chiase";

    static File thuMuc(android.content.Context c) { return new File(c.getCacheDir(), "chiase"); }

    private File tep(Uri u) throws FileNotFoundException {
        String t = u.getLastPathSegment();
        if (t == null || t.contains("/") || t.contains("\\") || t.startsWith(".")) throw new FileNotFoundException();
        File f = new File(thuMuc(getContext()), t);
        if (!f.isFile()) throw new FileNotFoundException();
        return f;
    }

    @Override public boolean onCreate() { return true; }
    @Override public String getType(Uri u) { return String.valueOf(u.getLastPathSegment()).endsWith(".png") ? "image/png" : "application/pdf"; }

    @Override public Cursor query(Uri u, String[] cot, String s, String[] a, String o) {
        if (cot == null) cot = new String[]{OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE};
        MatrixCursor c = new MatrixCursor(cot);
        try {
            File f = tep(u);
            MatrixCursor.RowBuilder r = c.newRow();
            for (String x : cot) r.add(OpenableColumns.DISPLAY_NAME.equals(x) ? f.getName() : OpenableColumns.SIZE.equals(x) ? (Object) f.length() : null);
        } catch (FileNotFoundException e) { /* trả bảng rỗng */ }
        return c;
    }

    @Override public ParcelFileDescriptor openFile(Uri u, String kieu) throws FileNotFoundException {
        if (!"r".equals(kieu)) throw new FileNotFoundException("chỉ đọc");
        return ParcelFileDescriptor.open(tep(u), ParcelFileDescriptor.MODE_READ_ONLY);
    }

    @Override public Uri insert(Uri u, ContentValues v) { throw new UnsupportedOperationException(); }
    @Override public int delete(Uri u, String s, String[] a) { throw new UnsupportedOperationException(); }
    @Override public int update(Uri u, ContentValues v, String s, String[] a) { throw new UnsupportedOperationException(); }
}
