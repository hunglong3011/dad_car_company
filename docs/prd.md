# Mô tả sản phẩm (PRD)

Bản demo, tháng 12/2026. Tài liệu này nói vì sao làm, làm tới đâu, và cách biết là nó có ích.

## 1. Vấn đề

Ba mình điều hành công ty xe du lịch Long Thịnh bằng Excel. Mỗi tháng, các công ty du lịch gửi lịch xe, mỗi nơi một kiểu file. Cùng một đoàn khách phải chép tay qua năm bảng: booking, điều xe, báo giá, xuất hóa đơn, quyết toán xe ngoài.

**Đã biết**, ghi lại từ cách ba đang làm:

- Hai khâu nặng nhất là vào booking (mỗi lần thêm đoàn phải dò từng dòng) và xếp tài xế.
- Chép tay qua năm bảng thì một chỗ gõ sai dễ theo tới tận hóa đơn.
- Chọn tài xế nào là quyết định của ba, máy chỉ đề xuất.

**Chưa biết:** mỗi khâu mất bao nhiêu giờ, vì chưa ai đo. Nên tài liệu này không hứa tiết kiệm được bao nhiêu thời gian.

## 2. Mục tiêu và phạm vi

**Mục tiêu:** mỗi đoàn chỉ đọc vào một lần, cả năm bảng đều ra từ đó. Ba xem lại và duyệt, không phải chép.

| Có làm | Không làm |
|---|---|
| Đọc file lịch của mọi công ty, soạn email hỏi lại | Đọc tin nhắn Zalo, nối vào hộp mail |
| Đề xuất tài xế cho cả tháng, kèm lý do | Tự nhắn cho tài xế hay công ty |
| Tính km, báo giá, bảng xuất hóa đơn, quyết toán | Để AI tính tiền |
| Trả về file Excel giống mẫu ba đang dùng | Thay Excel bằng một phần mềm mới |

## 3. Ba cần gì, và khi nào là đạt

| Ba cần | Đạt khi |
|---|---|
| Đọc được file của công ty nào cũng được, khỏi chép lại | Nhận ra đủ năm cột bắt buộc: ngày, tên đoàn, số khách, loại xe, hành trình. Thiếu cột nào thì dừng và nói tên cột đó |
| Chỗ nào phải hỏi lại công ty thì có sẵn email nháp | Mọi chỗ cần hỏi mà code tìm ra đều có trong email, và email không có con số nào tự thêm |
| Có sẵn bảng xếp tài xế, chỉ phải duyệt | Không chuyến nào phạm năm điều code kiểm, chuyến nào cũng có lý do. Không xếp được thì để trống và nằm ngay đầu bảng điều xe |
| Báo giá, hóa đơn, quyết toán khớp nhau | Cả ba lấy từ cùng một lần tính, đúng đáp án tới từng đồng |
| Hỏi nhanh số liệu trong tháng | Con số do code tính. Thiếu dữ liệu thì nói thiếu gì |

## 4. AI nhận gì, trả gì

| Việc | AI nhận | AI trả |
|---|---|---|
| Đọc cột lạ | Tám dòng đầu của file | Cột nào là gì, chắc hay chưa chắc |
| Đọc hành trình | Các câu hành trình và bảng tên tuyến | Mã tuyến của từng câu, chắc hay chưa chắc |
| Soạn email | Danh sách chỗ lạ code đã tìm ra | Email nháp |
| Xếp tài xế | Quy tắc, số chỗ và ngày nghỉ của từng xe, giờ của từng chuyến | Ai chạy chuyến nào, vì sao |
| Hỏi đáp | Câu hỏi, tên các bảng và cột, tên công ty và tài xế | Câu truy vấn |

AI không nhận bảng đơn giá trong việc nào cả.

**Gặp chuyện khó thì AI phải làm gì:**

| Chuyện gặp phải | AI phải | Ví dụ trong dữ liệu |
|---|---|---|
| Một cột hiểu được hai cách | Chọn cách hợp lý hơn và báo chưa chắc | Cột “Phụ trách”: người đi cùng đoàn, hay người đặt xe? |
| Câu hành trình không khớp hẳn tuyến nào | Chọn tuyến gần nhất và báo chưa chắc, không đoán số km | “Ben Tre back to Saigon” |
| Ngày khách không dùng xe | Để trống tuyến, ngày đó 0 km | “Khách tự do ở Mũi Né, không dùng xe” |
| Không xe nào nhận được chuyến | Ghi “CHƯA CÓ XE”, không xếp bừa | Tháng này chưa gặp |
| Câu hỏi không có dữ liệu | Nói thiếu gì, không trả lời một câu gần giống | “Trừ xăng dầu với lương tài xế thì tháng này lời bao nhiêu?” |

## 5. Các cách khác đã cân nhắc

| Cách | Vì sao không chọn |
|---|---|
| Đưa hết file cho chatbot làm | Nhanh, nhưng nó tự tính tiền, mỗi lần hỏi có thể ra một kết quả khác, và không biết chỗ nào là nó đoán |
| Chỉ dùng code | Làm được phần tiền. Nhưng thêm một công ty mới là phải viết thêm code đọc file, và code không hiểu câu hành trình viết tự do |
| Bắt các công ty dùng chung một mẫu file | Họ là khách hàng của Long Thịnh, khó bắt họ đổi cách làm |
| Dùng phần mềm có sẵn | Đọc hai bài tổng hợp phần mềm [quản lý tour](https://amis.misa.vn/?p=208447) và [quản lý xe](https://fptshop.com.vn/tin-tuc/danh-gia/phan-mem-quan-ly-dieu-hanh-xe-182387) thì không thấy loại nào nói tới việc đọc file lịch mỗi nơi một kiểu. Chưa dùng thử loại nào, nên nếu làm thật thì phải thử trước |

## 6. Nếu dùng thật thì đo gì

Bản demo mới chứng minh được là quy trình chạy đúng trên dữ liệu giả. Có ích hay không thì phải đo với việc thật:

| Chỉ số | Cách đo |
|---|---|
| **Chính: số đoàn đi từ file lịch tới hóa đơn mà ba không phải sửa** | Đếm số đoàn ba không sửa chỗ nào, chia cho tổng số đoàn |
| Số giờ mỗi tháng cho booking và xếp tài xế | Ba ghi giờ một tháng làm như cũ và một tháng dùng quy trình |
| Số chuyến ba đổi tài xế AI chọn | Đếm, và đọc lý do đổi để sửa quy tắc |
| Số lỗi công ty báo lại sau khi nhận báo giá, hóa đơn | Đếm, phải bằng 0 |

**Phải dừng lại khi** công ty báo lại một con số tiền sai, hoặc khi ba bắt đầu duyệt mà không đọc.

## 7. Rủi ro

| Rủi ro | Cách giữ |
|---|---|
| AI nói nghe hợp lý mà sai | Điều gì kiểm được thì code kiểm. Đã gặp thật một lần, [xem ở đây](danh-gia-ai.md#lỗi-đáng-nhớ-nhất-haiku-bỏ-quên-một-chiếc-xe) |
| Quy tắc viết ra khác với cách ba thật sự làm, hoặc thiếu điều ba thấy hiển nhiên, như chạy mấy ngày liền thì phải nghỉ | Ba đọc và sửa file quy tắc trước khi chạy thật |
| Dữ liệu thật gửi cho AI có tên khách (tám dòng đầu của file, danh sách chỗ cần hỏi) và tên tài xế (khi xếp xe, khi hỏi đáp) | Phải che tên trước khi gửi, và xem lại theo [Luật Bảo vệ dữ liệu cá nhân](https://thuvienphapluat.vn/van-ban/Bo-may-hanh-chinh/Luat-Bao-ve-du-lieu-ca-nhan-2025-so-91-2025-QH15-625628.aspx) |
| File thật lộn xộn hơn file giả | Chạy thử với file của các tháng cũ trước |

## 8. Bước tiếp theo nếu ba muốn dùng thật

1. Ba đọc và sửa quy tắc xếp xe.
2. Chạy lại một tháng cũ, so với những gì ba đã làm tháng đó.
3. Chạy song song một tháng: ba vẫn làm tay, quy trình chạy bên cạnh, so hai bên.
4. Chỉ khi cả tháng đó không sai con số tiền nào, và ba đổi không quá 5 chuyến AI xếp, thì mới nối hộp mail và thêm chỗ bấm duyệt. Hai mức này là đề xuất, ba quyết.
