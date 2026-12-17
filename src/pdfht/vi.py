"""Việt hoá các nút, menu có sẵn của Qt (Có/Không/Huỷ, menu chuột phải trong ô nhập, menu ứng dụng…)."""
from PySide6.QtCore import QTranslator, QLocale

T = {
    "OK": "Đồng ý", "&OK": "Đồng ý", "Cancel": "Huỷ", "&Cancel": "Huỷ", "Yes": "Có", "&Yes": "Có", "No": "Không", "&No": "Không", "Yes to &All": "Có tất cả",
    "N&o to All": "Không tất cả", "Save": "Lưu", "&Save": "Lưu", "Save All": "Lưu tất cả", "Open": "Mở", "&Open": "Mở", "Close": "Đóng", "&Close": "Đóng", "Discard": "Bỏ", "Don't Save": "Không lưu",
    "Close without Saving": "Đóng, không lưu", "Apply": "Áp dụng", "Reset": "Đặt lại", "Restore Defaults": "Về mặc định", "Help": "Trợ giúp", "Abort": "Dừng", "Retry": "Thử lại", "Ignore": "Bỏ qua",
    "&Undo": "Hoàn tác", "Undo": "Hoàn tác", "&Redo": "Làm lại", "Redo": "Làm lại", "Cu&t": "Cắt", "Cut": "Cắt", "&Copy": "Sao chép", "Copy": "Sao chép", "&Paste": "Dán", "Paste": "Dán",
    "Delete": "Xoá", "Select All": "Chọn tất cả", "Select &All": "Chọn tất cả", "Copy &Link Location": "Chép địa chỉ liên kết", "&Step up": "Tăng", "Step &down": "Giảm", "Insert Unicode control character": "Chèn kí tự điều khiển",
    "Show Details...": "Xem chi tiết…", "Hide Details...": "Ẩn chi tiết", "Services": "Dịch vụ", "Hide %1": "Ẩn %1", "Hide Others": "Ẩn ứng dụng khác", "Show All": "Hiện tất cả",
    "Preferences...": "Tuỳ chọn…", "Preferences…": "Tuỳ chọn…", "Settings...": "Cài đặt…", "Settings…": "Cài đặt…", "Quit %1": "Thoát %1", "About %1": "Giới thiệu %1", "About": "Giới thiệu", "Quit": "Thoát",
    "Select Color": "Chọn màu", "&Basic colors": "Màu cơ bản", "&Custom colors": "Màu riêng", "&Add to Custom Colors": "Thêm vào màu riêng", "&Pick Screen Color": "Lấy màu trên màn hình",
    "Hu&e:": "Sắc độ:", "&Sat:": "Độ đậm:", "&Val:": "Độ sáng:", "&Red:": "Đỏ:", "&Green:": "Lục:", "Bl&ue:": "Lam:", "&HTML:": "Mã màu:", "Left edge": "Mép trái", "Top": "Đầu", "Bottom": "Cuối",
    "Scroll here": "Cuộn tới đây", "Page up": "Lên một trang", "Page down": "Xuống một trang", "Scroll up": "Cuộn lên", "Scroll down": "Cuộn xuống", "Page left": "Sang trái một trang", "Page right": "Sang phải một trang",
    "Scroll left": "Cuộn trái", "Scroll right": "Cuộn phải", "Right edge": "Mép phải",
}


class Vi(QTranslator):
    def translate(self, context, source, disambiguation=None, n=-1):
        return T.get(source)

    def isEmpty(self):
        return False


def install(app):
    QLocale.setDefault(QLocale("vi_VN"))
    app._vi = Vi(app)
    app.installTranslator(app._vi)
