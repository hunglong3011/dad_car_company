# Chấm phần AI

Quy trình giao cho AI năm việc. Bài này trả lời ba câu: AI làm có đúng không, nên dùng model nào cho rẻ, và chỗ nào vẫn phải có code hoặc người kiểm.

## Cách chấm

- **Dữ liệu:** lịch xe giả của tháng 3/2030, gồm 6 file của 5 công ty.
- **Ba model:** Claude Haiku 5.5, Sonnet 5.6 và Opus 5.6. Mỗi model làm cả năm việc một lần, cùng một đề bài. Riêng đề bài đọc hành trình phải viết lại một lần sau khi Haiku làm thử, kể ở phần cuối bài.
- **Đáp án** nằm trong [`evaluation/dap-an.json`](../evaluation/dap-an.json): cột nào là gì, câu hành trình nào là tuyến nào, và câu truy vấn mẫu cho 12 câu hỏi. Đáp án này cũng do AI soạn theo dữ liệu gốc. Phần tuyến, km và tiền đã được một AI khác tính lại từ đầu và khớp, nhưng chưa có người nào dò từng dòng.
- **Việc xếp tài xế** không có một đáp án đúng duy nhất. Vì vậy đo bằng số chỗ sai mà code bắt được, tiền thuê xe ngoài, và xe nhà có chạy đều không. Kết quả được so với một cách xếp chỉ dùng code, trong [`evaluation/rules_only.py`](../evaluation/rules_only.py).
- **Câu trả lời** lấy từ ba model chạy trong Claude Code, với đúng đề bài và dữ liệu mà chương trình gửi đi. Chưa lần nào gọi qua API.

## Bảng điểm

| Đo gì | Haiku 5.5 | Sonnet 5.6 | Opus 5.6 | Chỉ dùng code |
|---|---|---|---|---|
| 1. Đọc cột lạ, số cột đúng | 39/39 | 39/39 | 39/39 |  |
| Số cột AI báo chưa chắc | 3 | 2 | 2 |  |
| 2. Đọc hành trình, số câu đúng | 53/53 | 53/53 | 53/53 |  |
| Số câu AI báo chưa chắc | 2 | 1 | 1 |  |
| 3. Soạn email, số chỗ cần hỏi | 7 | 7 | 7 |  |
| Số chỗ quên hoặc tự thêm số | 0 | 0 | 0 |  |
| 4. Xếp tài xế, số chỗ sai sau mỗi vòng | 2 → 0 | 0 | 0 | 0 |
| Số chuyến thuê xe ngoài | 5 | 5 | 5 | 5 |
| Tiền thuê xe ngoài | 15.418.500 đ | 12.818.500 đ | 12.818.500 đ | 15.418.500 đ |
| Ngày làm của xe nhà, ít nhất và nhiều nhất | 20 và 31 | 22 và 30 | 21 và 27 | 21 và 31 |
| 5. Hỏi đáp, số câu đúng | 12/12 | 12/12 | 12/12 |  |

## Chọn model

Đọc cột, đọc hành trình, soạn email và hỏi đáp: ba model bằng điểm nhau, nên dùng Haiku vì rẻ nhất.

Xếp tài xế: dùng Sonnet. Nó xếp đúng ngay vòng đầu và giá bằng một nửa Opus. Opus chia ngày làm đều hơn một chút, nhưng tiền thuê xe ngoài thì như nhau, và chia đều chỉ là điều cuối cùng trong quy tắc. Haiku thì vướng đúng lỗi dưới đây.

## Lỗi đáng nhớ nhất: Haiku bỏ quên một chiếc xe

Lúc đầu code chỉ kiểm bốn điều: chuyến nào cũng có người chạy, xe đủ chỗ, không trùng giờ, không chạy ngày nghỉ. Bảng xếp của Haiku qua hết bốn điều đó.

Nhưng khi dò lại thì từ 18/03 tới cuối tháng, tài xế DOANH không có chuyến nào. Trong khi đó Haiku thuê một xe 16 chỗ ở ngoài cho VELUNA 23/3 (đoàn số 23 của tháng 3, không phải ngày 23/3), với lý do nghe rất chắc: “xe nhà đều đang chạy”.

Từ đó code có thêm điều thứ năm: không được thuê ngoài khi còn xe nhà trống suốt chuyến. Code báo hai đoàn thuê ngoài trong lúc DOANH còn trống, là VELUNA 23/3 và 24/3. Hai đoàn này trùng ngày nên DOANH chỉ nhận được một. Haiku giao VELUNA 23/3 cho DOANH và giữ nguyên xe thuê cho VELUNA 24/3, như vậy là đúng.

Rút ra hai điều:

- Lý do AI viết nghe hợp lý chưa chắc đã đúng. Điều gì kiểm được bằng code thì phải để code kiểm.
- Kiểm đủ luật cấm chưa đủ. Phải kiểm cả điều mà ba quan tâm, ở đây là đừng tốn tiền thuê ngoài khi xe nhà còn trống.

## AI hơn gì so với chỉ dùng code

Cách chỉ dùng code cũng ra bảng xếp không sai chỗ nào, nhưng tốn thêm 2.600.000 đ tiền thuê xe so với Sonnet. Nó xếp lần lượt từng chuyến nên tới đơn 16 chỗ ngày 12/03 thì hết xe nhà. Sonnet và Opus nhìn trước được đơn đó, nên đưa một đơn 7 chỗ ra ngoài để giữ xe nhà lại.

Một thuật toán biết nhìn trước cũng làm được như vậy. Cái được thật sự của AI nằm ở hai chỗ khác. Thứ nhất, mỗi chuyến có một câu lý do để người duyệt đọc. Thứ hai, [quy tắc](../prompts/quy-tac-xep-xe.md) viết bằng chữ: muốn đổi cách ưu tiên (điều 6 tới điều 9) thì sửa chữ là đủ. Riêng năm điều đầu thì code cũng kiểm, nên muốn đổi, ví dụ nghỉ 4 tiếng thay vì 2 tiếng, thì phải sửa thêm một con số trong code.

Lý do của Sonnet được dò từng câu với lịch xe lúc đó và đúng cả 48. Haiku đúng 45 trên 48 ở vòng đầu, sau khi sửa còn một câu sai. Người dò là một AI (Opus 5.6), chưa có ai dò lại bằng mắt.

## Những điều kết quả này chưa chứng minh được

- **Đây là dữ liệu giả của một tháng.** Điểm tối đa ở đây không có nghĩa là ngoài đời cũng đúng hết. Muốn biết thì phải chạy với lịch xe thật.
- **Mỗi model chỉ chạy một lần.** Chạy lại có thể ra khác.
- **Đề bài đọc hành trình đã được sửa một lần rồi chấm lại trên chính dữ liệu này.** Trước khi sửa, Haiku đúng 50 trên 53 câu. Cả 3 câu sai đều được nó tự báo chưa chắc, nên vẫn tới tay người duyệt. Sau khi viết rõ hơn trong đề bài, nó đúng 53 trên 53.
- **Quy tắc thiếu điều gì thì AI cũng bỏ qua điều đó.** Không câu nào nói một người chạy mấy ngày liền thì phải nghỉ. Kết quả là trong bảng của Sonnet, TRẠCH có lịch 26 ngày liền, tính cả ngày chờ khách nghỉ biển. Trong bảng của Opus, DOANH có tới 32 ngày. Đây là câu phải hỏi ba đầu tiên trước khi dùng thật.
- **Email chỉ được code kiểm hai lỗi:** hỏi sót một chỗ và tự thêm con số. Lời văn thì ba phải đọc trước khi gửi.
- **Câu truy vấn hiểu sai ý mà vẫn chạy được thì code không bắt được.** Ở đây biết là đúng 12/12 vì có đáp án để so. Với câu hỏi mới thì phải đọc lại câu truy vấn hiện bên dưới.
- **Ô hỏi đáp tính theo ngày, không theo giờ, và đáp án mẫu cũng vậy.** Hỏi “ngày 23/3 xe nhà nào còn trống?” thì nó đáp không có, dù hôm đó LẬP và ANH HOẠCH xong việc từ hơn 7 giờ sáng.
- **Cột “Phụ trách” trong file của DẤU CHÂN NHỎ** không có đáp án duy nhất, vì không rõ người đó đi cùng đoàn hay chỉ đứng ra đặt xe. Ở đó, câu trả lời được tính là đúng khi AI báo chưa chắc.

## Tốn bao nhiêu

Giá công bố tháng 12/2026, tính bằng đô la Mỹ cho một triệu token ([bảng giá của Anthropic](https://platform.claude.com/docs/en/about-claude/pricing)):

| | Haiku 5.5 | Sonnet 5.6 | Opus 5.6 |
|---|---|---|---|
| Chữ gửi vào | 0,1 | 2 | 4 |
| Chữ AI viết ra | 0,5 | 10 | 20 |

Tức là mỗi token của Sonnet đắt gấp 20 lần Haiku, của Opus gấp 40 lần.

Cả tháng hết bao nhiêu thì chưa đo được, vì chưa gọi API thật. Nhưng tính được mức trần. Một tháng có 21 lần hỏi (4 file có cột lạ, 1 lần đọc hành trình, 3 email, 1 lần xếp xe, 12 câu hỏi), mỗi lần code cho AI trả lời tối đa 32.000 token. Theo giá trên thì cả tháng không quá 0,7 đô la Mỹ. Nếu AI phải xếp xe đủ ba vòng thì không quá 1,4 đô la.

## Chạy lại

```bash
python -m evaluation
```

Lệnh này in ra đúng bảng ở trên từ các câu trả lời đã lưu, không cần API key.
