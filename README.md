# Smart Home | Nhà của tôi

**Trần Dương Công Vinh** · MSSV **24119216**  
Trường Đại học Sư phạm Kỹ thuật TP. Hồ Chí Minh

Ứng dụng Python + PyQt5 mô phỏng nhà thông minh cục bộ. Cảnh nhà, thiết bị và biểu đồ
đều được vẽ bằng Qt. Ứng dụng không kết nối phần cứng hay dịch vụ bên ngoài.
**Công suất chỉ để minh họa, không phải số đo thực.**

## Chạy trên Windows
1. Cài Python 3.10–3.13 (khuyến nghị Python 3.12).
2. Tải cả thư mục từ Drive, giải nén nếu Drive tạo file ZIP. Giữ các tệp trong cùng thư mục.
3. Nếu đã có PyQt5, chạy `py SmartHome.py` trong thư mục dự án. Biểu đồ không cần
   thư viện bổ sung. Nếu thiếu PyQt5, chạy `py -m pip install -r requirements.txt` trước.
   Có thể nhấp đúp `run.bat` hoặc thay `py` bằng `python` nếu máy không có lệnh `py`.

## Biểu đồ công suất
Bấm **Biểu đồ công suất** ở đầu màn hình để mở cửa sổ riêng. Chọn **Tổng công suất**
hoặc một thiết bị, rồi thử thay đổi công tắc hay thanh trượt trên màn hình chính.
Biểu đồ cập nhật mỗi giây theo giờ hệ thống (HH:mm:ss) và công suất mô phỏng (W),
kể cả khi bật **Giảm chuyển động**. Ứng dụng chỉ giữ 60 giây gần nhất trong bộ nhớ.

## Dùng thử
- **Đèn RGB:** bật/tắt, kéo độ sáng và bấm biểu tượng màu để đổi màu. Cửa sổ nhà
  phản ánh trạng thái và màu đèn.
- **Quạt:** bật/tắt và chọn 1–4 mức, cánh quạt đổi tốc độ quay.
- **Điều hòa:** đặt 16–30 °C, minh họa luồng gió khi bật.
- **Máy bơm:** bồn khởi đầu đầy. Bấm **Xả 20%** rồi bật bơm. Nước dâng tới
  100% thì bơm tự ngắt. Có thể bật/tắt khi bồn chưa đầy.
- **Về nhà**, **Đi ngủ**, **Tắt hết**: áp dụng nhanh trạng thái thiết bị.
- **Giảm chuyển động**: dừng hiệu ứng trang trí nhưng điều khiển và mô phỏng bơm vẫn chạy.
- Nhấn **Tab** để chuyển điều khiển, **Space** để bấm, phím mũi tên để chỉnh thanh trượt.

## Cấu trúc
- `SmartHome.py` quản lý trạng thái, điều khiển, bộ định thời và cửa sổ biểu đồ.
- `illustrations.py` vẽ cảnh, bốn thiết bị và biểu đồ bằng QPainter.
- `logo_hcmute.png`: logo trường dùng ở đầu giao diện. Giữ cùng thư mục với tệp Python.
- `test_smarthome.py`: kiểm thử chức năng bằng QtTest; chạy `py -m unittest -v`.
- `requirements.txt`, `run.bat`: cài và chạy trên Windows.
