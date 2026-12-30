# Dữ liệu giả của tháng 3/2030

Mọi thứ trong thư mục này là giả: tên khách, công ty du lịch, khách sạn, tài xế, số điện thoại, biển số, số km và giá. Chỉ có kiểu file là làm theo cách các công ty hay gửi.

| File | Là gì |
|---|---|
| `hop-thu.json` | Sáu mail của năm công ty, VELUNA gửi hai lần |
| `file-lich-xe/` | File Excel kèm trong từng mail. Mỗi công ty đặt cột một kiểu |
| `bang-km-va-don-gia.xlsx` | Km của từng tuyến và đơn giá theo loại xe |
| `tai-xe.xlsx` | Sáu xe nhà, sáu xe ngoài. Giá thuê và tiền ứng của xe ngoài là số tự đặt cho bản demo |
| `file-lam-tay/` | Booking, báo giá và bảng xuất hóa đơn của cùng tháng đó, làm theo kiểu gõ và chép tay |

## Lỗi cài sẵn

File làm tay và file lịch được cài sẵn những lỗi dễ gặp khi gõ và chép, để thử quy trình. [`tests/test_hand_made.py`](../tests/test_hand_made.py) so tên đoàn, ngày, số khách, loại xe, tài xế, khách sạn, km và tiền: file quy trình ghi ra khác file làm tay ở đúng 11 chỗ này, cộng thêm ô `J13` của bảng xuất hóa đơn, nơi file làm tay ghi thiếu tài xế thứ hai.

Khi so thì tài xế được lấy theo file làm tay, vì hai người xếp xe khác nhau vẫn có thể cùng đúng. Ghi chú gõ thêm bằng tay, như “đổi giờ zalo 27/2”, thì không so.

| File | Ô | Lỗi |
|---|---|---|
| `booking.xlsx` | C74 | Gõ sai tên khách, OSTERKAMP thành OSTERKEMP |
| | F85 | Hai dòng liền nhau ghi cùng một ngày |
| | D173 | Công ty báo bớt một khách mà quên sửa, vẫn ghi 5 thay vì 4 |
| | H193 | Ghi tài xế LẬP trong khi hôm đó LẬP đang chạy đoàn khác |
| `bao-gia.xlsx` | I40 | Loại xe ghi “Car 7s” nên công thức không tìm ra đơn giá, cả dòng thành 0 đồng |
| | J92:J95 | Đoàn đã hủy mà vẫn tính km và tiền nước |
| | J162 | Km thiếu một số 0, ghi 21 thay vì 210 |
| | M207 | Công thức cộng cả tháng bỏ sót mấy dòng cuối |
| `xuat-hoa-don.xlsx` | J2 | Tiền nước thiếu một số 0 |
| | J24 | Tổng cộng quên tiền cao tốc |
| | J82 | Ghi biển số xe của tài xế khác |

Bốn lỗi còn lại nằm trong file lịch của VELUNA. Quy trình tự nhận ra, và hỏi lại công ty ba lỗi đầu:

| Ô | Lỗi |
|---|---|
| A56:J58 | Đoàn tô xám và xóa số thứ tự, không ghi chữ nào là đã hủy |
| A119:J122 | Một đoàn gửi hai lần, số 27 và số 28 |
| B142 | Năm gõ nhầm, 2003 thay vì 2030 |
| B70:B74 | Ngày gõ dạng chữ nên Excel không hiểu là ngày |
