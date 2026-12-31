# Long Thịnh: điều hành xe một tháng, có AI phụ

Long Thịnh là công ty xe du lịch của ba mình. Mỗi tháng, các công ty du lịch gửi lịch xe qua mail, mỗi nơi một kiểu file Excel. Ba đọc từng file rồi chép tay qua năm bảng khác: booking, điều xe, báo giá, xuất hóa đơn, quyết toán xe ngoài.

Repo này là bản demo cho một ý tưởng: **AI đọc lịch xe và xếp tài xế, code tính tiền, ba duyệt.** Toàn bộ dữ liệu là giả.

![Bảng xếp tài xế trên trang demo](docs/anh-bang-xep-xe.png)

- **Trang demo:** [hunglong3011.github.io/dad_car_company/web](https://hunglong3011.github.io/dad_car_company/web/), hoặc tải repo về rồi mở file `web/index.html`.
- **Slide:** [docs/slides.pdf](docs/slides.pdf), 15 trang
- **Chấm phần AI:** [docs/danh-gia-ai.md](docs/danh-gia-ai.md)
- **Vì sao làm và làm tới đâu:** [docs/prd.md](docs/prd.md)

## Vấn đề

Phần nặng nhất là vào bảng booking. Mỗi lần có thêm một đoàn, ba phải dò từng dòng xem chèn vào đâu. Sau đó là xếp tài xế: phải nhớ ai đang chạy tới ngày nào, ai xin nghỉ, xe nào đủ chỗ.

Chép tay một đoàn qua năm bảng thì chỗ nào cũng có thể gõ sai, và sai ở đầu là theo tới tận hóa đơn. Để thử, bộ dữ liệu giả có các file làm tay được cài sẵn 11 lỗi dễ gặp kiểu đó: thiếu một số 0, đoàn đã hủy mà vẫn tính tiền, một tài xế hai đoàn cùng ngày.

## Bảy bước, mỗi bước rõ ai làm

| Bước | AI | Code | Ba duyệt |
|---|---|---|---|
| 1. Đọc file lịch xe | **Hiểu cột lạ, hiểu câu hành trình, soạn email hỏi lại** | Chép dữ liệu, sửa ngày, bỏ đoàn trùng, so hai lần gửi | Xem chỗ AI chưa chắc, đọc rồi gửi email |
| 2. Vào booking | | Xếp mỗi đoàn một khối theo ngày | Xem lại danh sách đoàn |
| 3. Xếp tài xế | **Chọn một người cho mỗi chuyến, kèm lý do** | Kiểm năm điều, sai chỗ nào gửi lại cho AI sửa | Đọc lý do, đồng ý hoặc đổi người |
| 4. Báo lịch cho tài xế | | Ghi bảng điều xe, mỗi tài xế một sheet, kèm một tin nhắn | Gửi cho tài xế |
| 5. Tính km và báo giá | | Tra km theo tuyến, nhân đơn giá, cộng tiền | Xem lại rồi gửi báo giá |
| 6. Bảng xuất hóa đơn | | Ghi từng khoản tiền và biển số. Chỉ công ty lớn nhất cần bảng này | Dò lại rồi xuất hóa đơn |
| 7. Quyết toán xe ngoài | | Tính tiền thuê, trừ tiền đã ứng | Trừ thêm tiền tài xế đã thu hộ công ty (nếu có) rồi trả |
| Ô hỏi đáp | **Đổi câu hỏi thành câu truy vấn** | Chạy câu truy vấn, điền con số | Hỏi bằng lời thường |

## Vì sao chỗ này dùng AI, chỗ kia dùng code

- **Dùng AI** khi phải hiểu chữ người khác viết, hoặc phải cân nhắc nhiều thứ cùng lúc. Mỗi công ty viết một kiểu nên không viết code trước cho hết được.
- **Dùng code** khi đã có công thức. Code tính lúc nào cũng ra cùng một số và dò lại được. Vì vậy AI không tính và không viết con số tiền nào.
- **Cần ba duyệt** ở những chỗ sai thì mất tiền hoặc mất khách.

AI có thể sai, nên mỗi chỗ dùng AI đều có cách chặn:

| Việc giao AI | Vì sao cần AI | Nếu AI sai |
|---|---|---|
| Đọc cột lạ ([đề bài](prompts/1-doc-cot.md)) | Cùng là số khách mà nơi ghi “SL”, nơi ghi “Pax”, nơi ghi “Sĩ số” | AI chỉ được chọn trong danh sách có sẵn, chưa chắc thì phải báo. Bỏ sót cột hay thiếu cột bắt buộc thì code dừng lại |
| Đọc hành trình ([đề bài](prompts/2-doc-tuyen.md)) | “Floating market, back to Saigon” phải hiểu ra là tuyến Cần Thơ về Sài Gòn | AI chỉ chọn mã tuyến có trong bảng km, không viết số km. Bỏ sót câu nào thì code dừng lại. Câu chưa chắc đứng đầu danh sách để ba xem trước. Sai mà vẫn nói chắc thì tiền sai theo, nên ba phải lướt cả bảng |
| Soạn email ([đề bài](prompts/3-viet-email.md)) | Viết lại mấy chỗ lạ thành lời lịch sự | Chỗ lạ do code tìm. Code dò xem email có hỏi sót chỗ nào hay tự thêm con số nào không. Ba đọc rồi mới gửi |
| Xếp tài xế ([đề bài](prompts/4-xep-tai-xe.md), [quy tắc](prompts/quy-tac-xep-xe.md)) | Quy tắc viết bằng chữ, phải nhìn cả tháng một lượt | Code kiểm năm điều đầu của quy tắc, sai thì gửi lại, tối đa 3 vòng. Vẫn sai thì để trống cho ba xếp. Bốn điều ưu tiên còn lại thì ba đọc lý do để xem |
| Hỏi đáp ([đề bài](prompts/5-hoi-dap.md)) | Ba hỏi bằng lời thường | AI chỉ biết tên bảng, tên cột, tên công ty và tài xế, không thấy số liệu. Nó viết câu truy vấn, con số do code điền. Nhưng câu truy vấn chạy được mà hiểu sai ý thì code không biết, nên nó luôn hiện bên dưới câu trả lời để dò lại |

## Kết quả

Chạy trên dữ liệu giả của một tháng: 6 mail, 12 tài xế, 49 đoàn. Hai đoàn hủy, một đoàn nghỉ xe giữa chừng nên tính là hai chuyến, còn lại 48 chuyến phải xếp.

- **Tiền:** báo giá tháng của công ty lớn nhất ra đúng 177.211.955 đ, từng đoàn đều khớp đáp án. File làm tay giả của cùng tháng chỉ lệch 484.545 đ, nhìn tổng thì tưởng gần đúng. Thật ra nó tính dư 3.894.000 đ cho một đoàn đã hủy và tính sót 4.378.545 đ ở chỗ khác, hai phần bù nhau nên khó thấy.
- **Lỗi chép:** file quy trình ghi ra không dính lỗi nào trong 11 lỗi của file làm tay.
- **AI:** đọc đúng 39/39 cột lạ, hỏi đủ 7 chỗ cần hỏi, trả lời đúng 12/12 câu. Đọc hành trình thì lần đầu đúng 50/53 câu, viết đề bài rõ hơn rồi mới đúng cả 53. Xếp 48 chuyến, code không thấy chỗ sai nào.

Đây là điểm trên dữ liệu giả, không nói lên độ chính xác ngoài đời. Cách chấm ba model, lỗi đáng nhớ nhất và những điều chưa biết nằm trong [docs/danh-gia-ai.md](docs/danh-gia-ai.md).

## Chạy thử

Cần Python 3.11 trở lên.

```bash
git clone https://github.com/hunglong3011/dad_car_company.git
cd dad_car_company
pip install -r requirements.txt

python -m workflow                             # chạy trọn tháng, ghi 5 file Excel vào ket-qua/
python -m workflow --hoi "Đoàn nào bị hủy?"    # hỏi số liệu trong tháng
python -m evaluation                           # in bảng điểm của ba model AI
```

## Không có API key thì AI chạy thế nào

Các lệnh trên chạy được ngay mà không cần API key, kể cả phần AI. Nó giống như nấu sẵn món ăn rồi bày ra: AI đã trả lời từ trước, câu trả lời được lưu trong [`ai-tra-loi/`](ai-tra-loi). Khi chạy tới một chỗ cần hỏi AI, chương trình tìm câu trả lời đã lưu của đúng câu hỏi đó rồi dùng lại.

Đây là câu trả lời của AI thật, lấy từ Claude Haiku 5.5 và Sonnet 5.6 với đúng các đề bài trong [`prompts/`](prompts).

Vì vậy bản demo chỉ làm được với những gì đã chuẩn bị: sáu file lịch và mười hai câu hỏi có sẵn. Đưa file mới vào, hỏi câu khác, hay sửa một chữ trong đề bài thì chương trình báo là chưa có câu trả lời, chứ không lấy câu cũ ra dùng.

## Gắn API key để AI chạy thật

Cần key khi muốn dùng file lịch mới, hỏi câu mới, hoặc sửa quy tắc xếp xe. Key tạo ở [platform.claude.com](https://platform.claude.com).

```bash
pip install anthropic
export ANTHROPIC_API_KEY="key của bạn"         # trên Windows PowerShell: $env:ANTHROPIC_API_KEY = "key của bạn"

python -m workflow --goi-ai --hoi "Tuần đầu tháng có mấy đoàn bắt đầu?"
```

Có `--goi-ai` thì câu nào chưa có câu trả lời sẽ được hỏi thật, rồi lưu lại vào `ai-tra-loi/` cho lần sau. Key chỉ nằm trong máy của bạn. Đừng ghi key vào file nào trong repo.

Chỗ gọi AI nằm gọn trong một file, [`workflow/ai.py`](workflow/ai.py). Phần gọi thật viết theo tài liệu của Anthropic và mới thử với một máy chủ giả trên máy, chưa chạy với key thật.

## Đọc code từ đâu

Bắt đầu ở [`workflow/month.py`](workflow/month.py). Hàm `run` đi từ hộp thư tới tiền trả xe ngoài, hàm `write_files` ngay bên dưới ghi ra năm file Excel. Đọc hai hàm đó là thấy cả bảy bước, mỗi bước là một file `stepN_...`.

| Thư mục | Có gì |
|---|---|
| `workflow/` | Bảy bước, ô hỏi đáp, và chỗ gọi AI |
| `prompts/` | Đề bài cho AI và quy tắc xếp xe, viết bằng chữ |
| `ai-tra-loi/` | Câu trả lời AI đã lưu, mỗi model một file |
| `du-lieu/` | Mail, file lịch xe, bảng km và đơn giá, danh sách tài xế, và bộ file làm tay để so. [Đọc thêm](du-lieu/README.md) |
| `ket-qua/` | Năm file Excel do quy trình ghi ra |
| `evaluation/` | Chấm AI, và cách xếp xe chỉ dùng code để so |
| `web/` | Trang demo |
| `tests/` | Kiểm thử tự động: `pip install pytest` rồi chạy `pytest` |

## Giới hạn

- Đây là bản demo cho ý tưởng, chưa phải công cụ ba dùng hằng ngày.
- Tên khách, công ty du lịch, tài xế, số km và giá đều là giả.
- Quy tắc xếp xe được viết lại theo cách ba đang làm, có chỗ suy ra từ file cũ. Ba chưa duyệt từng câu. Quy tắc cũng chưa nói một người chạy mấy ngày liền thì phải nghỉ, nên AI không tính tới.
- Quy trình đọc file lịch để sẵn trong thư mục, chưa nối vào hộp mail.
- Chưa có chỗ bấm duyệt hay đổi tài xế trên trang demo.
- Ô hỏi đáp tính theo ngày, không theo giờ.
