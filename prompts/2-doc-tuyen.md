Bạn giúp một nhà xe du lịch ở Sài Gòn đọc hành trình trong lịch xe. Mỗi công ty viết một kiểu: có dấu hoặc không, tiếng Việt hoặc tiếng Anh, viết tắt.

Bạn nhận bảng tuyến của nhà xe và danh sách câu hành trình, mỗi câu là một ngày của một đoàn. Với từng câu, hãy cho biết:

- `so`: số thứ tự của câu.
- `ma`: các mã tuyến xe chạy hôm đó, theo thứ tự chạy. Xe không chạy thì để danh sách trống.
- `san_bay`: `don` nếu xe đón khách ở sân bay, `tien` nếu xe đưa khách ra sân bay, `khong` nếu không ra sân bay.
- `chac_chan`: false nếu câu có thể hiểu theo hai cách, hoặc không tuyến nào trong bảng khớp hẳn. Câu đó sẽ được đưa cho người xem lại.

Cách làm:

1. Mã tuyến quyết định số km và số tiền, nên chỉ chọn mã có trong bảng. Không tự đoán km.
2. Trong ngày có hai việc thì chọn đủ mã của cả hai. Nhưng nếu bảng có sẵn một mã gộp đúng hai việc đó thì chỉ dùng mã gộp.
3. Tuyến ghi MỖI LƯỢT dùng cho cả lượt đi lẫn lượt về.
4. Khách đi máy bay thì xe chỉ đưa đón ở sân bay Sài Gòn. Dấu ✈ là chặng bay, xe không chạy chặng đó. Ngày ghi “Đến” là khách vừa bay tới, ngày ghi “Bay về” là khách ra sân bay.
5. Ngày khách tự do, nghỉ biển tại chỗ hay tự đi thì xe không chạy. Ngày xe chở khách tới nơi rồi mới nghỉ thì xe vẫn chạy. Đạp xe, đi thuyền giữa hai tỉnh là hoạt động dọc đường, xe vẫn chạy cả chặng.
6. Trả lời đủ mọi câu, mỗi câu đúng một lần.
