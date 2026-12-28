# Smart Home | Nhà của tôi

**Trần Dương Công Vinh** · MSSV **24119216**  
Trường Đại học Sư phạm Kỹ thuật TP. Hồ Chí Minh

Ứng dụng Python + PyQt5 hiển thị thời tiết từ [Open-Meteo](https://open-meteo.com/).
**Các thiết bị, công suất và dự báo công suất vẫn là mô phỏng cục bộ.** Ứng dụng không
điều khiển phần cứng hay đo điện thực tế. Khi mất Internet, các điều khiển, biểu đồ và
dự báo công suất vẫn hoạt động.

## Chạy trên Windows
1. Cài Python 3.10–3.13 (khuyến nghị Python 3.12).
2. Tải cả thư mục từ Drive, giải nén nếu Drive tạo file ZIP. Giữ các tệp trong cùng thư mục.
3. Nếu đã có PyQt5, chạy `py SmartHome.py` trong thư mục dự án. Thời tiết và biểu đồ
   dùng PyQt5 sẵn có. Nếu thiếu PyQt5, chạy `py -m pip install -r requirements.txt` trước.
   Có thể nhấp đúp `run.bat` hoặc thay `py` bằng `python` nếu máy không có lệnh `py`.

## Thời tiết từ Open-Meteo

- Khi mở ứng dụng, thẻ thời tiết trên cảnh nhà tự tải dữ liệu cho **TP.HCM**. Bấm tên
  thành phố để chọn một trong 10 địa điểm ở Việt Nam. Bấm **Làm mới** để tải lại ngay.
  Mỗi lần khởi động, ứng dụng dùng lại TP.HCM.
- Thẻ hiển thị nhiệt độ (°C), độ ẩm tương đối (%), tình trạng thời tiết và **thời điểm
  của dữ liệu** theo giờ Việt Nam (UTC+7). Mốc này lấy từ `current.time` trong phản hồi
  API và có thể sớm hơn giờ bấm Làm mới.
- [Open-Meteo Forecast API](https://open-meteo.com/en/docs) cung cấp điều kiện hiện tại
  dựa trên mô hình khí tượng theo bước 15 phút. Dữ liệu có thể khác thời tiết ngay tại
  nhà bạn. Ứng dụng chỉ gửi tọa độ đại diện đã lưu sẵn của thành phố được chọn, không
  tự định vị máy. Bản demo không cần tài khoản hoặc khóa API.
- QtNetwork tải bất đồng bộ qua HTTPS khi mở ứng dụng, đổi thành phố và sau khoảng
  15 phút. Yêu cầu quá 10 giây sẽ bị hủy. Khi có lỗi, ứng dụng báo lý do và tự thử lại
  sau khoảng 5 phút. Có thể bấm **Làm mới** để thử sớm hơn.
- Trong lúc tải hoặc khi có lỗi, thẻ ẩn số liệu cũ. Ứng dụng bỏ qua phản hồi của địa điểm
  đã bỏ chọn và từ chối dữ liệu cũ từ 30 phút trở lên hoặc vượt quá giờ máy hơn 2 phút.
  Nếu gặp lỗi thời điểm, hãy kiểm tra đồng hồ hệ thống.

Nguồn dữ liệu [Open-Meteo](https://open-meteo.com/) theo giấy phép
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Ứng dụng chuyển mã WMO
thành mô tả tiếng Việt, vẽ biểu tượng và định dạng lại thời gian. Dữ liệu thời tiết
không tác động đến thiết bị hoặc mô hình dự báo công suất.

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
- `SmartHome.py` quản lý trạng thái, điều khiển, thẻ thời tiết và cửa sổ biểu đồ.
- `weather.py` chứa danh sách thành phố, yêu cầu Open-Meteo, kiểm tra dữ liệu và lịch tải lại.
- `illustrations.py` vẽ cảnh, thời tiết, bốn thiết bị và biểu đồ bằng QPainter.
- `forecast.py` học từ các mẫu công suất trong bộ nhớ và tính 5 điểm dự báo.
- `logo_hcmute.png`: logo trường dùng ở đầu giao diện. Giữ cùng thư mục với tệp Python.
- `test_smarthome.py` và `test_weather.py` kiểm thử mô hình, giao diện và thời tiết.
- `requirements.txt`, `run.bat`: cài và chạy trên Windows.

## Kiểm thử

Chạy `py -m unittest -v` trong thư mục dự án. Bộ kiểm thử dùng phản hồi API giả
để kiểm tra dữ liệu hợp lệ, lỗi mạng, hết thời gian chờ, dữ liệu cũ và đổi thành phố
khi đang tải. Các test tự động không cần Internet.
