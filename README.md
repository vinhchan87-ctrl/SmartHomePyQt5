# Smart Home | Nhà của tôi

**Trần Dương Công Vinh** · MSSV **24119216**  
Trường Đại học Sư phạm Kỹ thuật TP. Hồ Chí Minh

Ứng dụng Python + PyQt5 mô phỏng nhà thông minh cục bộ. Cảnh nhà, thiết bị và biểu đồ
đều được vẽ bằng Qt. Ứng dụng không kết nối phần cứng hay dịch vụ bên ngoài.
**Thời tiết, công suất và dự báo đều là minh họa cục bộ, không phải dữ liệu đo hay dự báo thực.**

## Chạy trên Windows
1. Cài Python 3.10–3.13 (khuyến nghị Python 3.12).
2. Tải cả thư mục từ Drive, giải nén nếu Drive tạo file ZIP. Giữ các tệp trong cùng thư mục.
3. Nếu đã có PyQt5, chạy `py SmartHome.py` trong thư mục dự án. Biểu đồ không cần
   thư viện bổ sung. Nếu thiếu PyQt5, chạy `py -m pip install -r requirements.txt` trước.
   Có thể nhấp đúp `run.bat` hoặc thay `py` bằng `python` nếu máy không có lệnh `py`.

## Thời tiết mô phỏng
Thẻ trên cảnh nhà hiển thị nhiệt độ (°C), độ ẩm (%) và trạng thái bầu trời.
Mỗi phút theo đồng hồ hệ thống, ứng dụng chuyển sang một trong bốn kịch bản có sẵn.
Đây không phải thời tiết thực. Thẻ này không tác động đến thiết bị hay dự báo công suất.

## Biểu đồ và dự báo công suất
Bấm **Biểu đồ công suất** ở đầu màn hình để mở cửa sổ riêng. Chọn **Tổng công suất**
hoặc một thiết bị, rồi thử thay đổi công tắc hay thanh trượt trên màn hình chính.
Biểu đồ cập nhật mỗi giây theo giờ hệ thống (HH:mm:ss) và công suất mô phỏng (W),
kể cả khi bật **Giảm chuyển động**. Ứng dụng chỉ giữ 60 giây gần nhất trong bộ nhớ.

- **Nét liền** biểu diễn lịch sử mô phỏng. Khi đủ 12 mẫu liên tiếp, **nét đứt màu tím**
  nối tới 5 điểm dự báo, mỗi điểm cách nhau 1 giây. Hình thoi đánh dấu giá trị sau 5 giây.
  Khi thiếu mẫu hoặc gián đoạn, ứng dụng ẩn đường dự báo và hiển thị số mẫu đã có.
- Với mỗi lần cập nhật, mô hình hồi quy tuyến tính học hệ số góc và hệ số chặn từ
  12 mẫu mới nhất của chuỗi đang chọn bằng `statistics.linear_regression` của Python.
  Thẻ dưới biểu đồ hiển thị giờ bắt đầu và kết thúc, công suất dự báo (W) và xu hướng (W/s).
- Kết quả được giới hạn từ 0 W đến công suất tối đa mô phỏng của chuỗi đang xem.
  Mô hình chỉ học xu hướng ngắn hạn nên dễ sai khi bật, tắt hoặc đổi cài đặt thiết bị.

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
- `illustrations.py` vẽ cảnh, thời tiết, bốn thiết bị và biểu đồ bằng QPainter.
- `forecast.py` học từ các mẫu công suất trong bộ nhớ và tính 5 điểm dự báo.
- `logo_hcmute.png`: logo trường dùng ở đầu giao diện. Giữ cùng thư mục với tệp Python.
- `test_smarthome.py` kiểm thử mô hình và giao diện với `py -m unittest -v`.
- `requirements.txt`, `run.bat`: cài và chạy trên Windows.
