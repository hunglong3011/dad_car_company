// Vẽ trang demo từ dữ liệu trong data.js (python -m workflow ghi ra). Ở đây không tính tiền và không gọi AI.

const $ = (id) => document.getElementById(id);
const number = (value) => value.toLocaleString("vi-VN", { maximumFractionDigits: 2 });
const money = (value) => `${number(value)} đ`;

function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children.filter((child) => child !== null));
  return node;
}

// head là các tên cột, cột số có dấu # đứng trước. rows là các dòng, looks là kiểu của từng dòng nếu có
function table(head, rows, looks = []) {
  const kinds = head.map((title) => (title.startsWith("#") ? "num" : ""));
  const cell = (tag, value, i) => el(tag, { className: kinds[i] }, value);
  return el("table", {},
    el("thead", {}, el("tr", {}, ...head.map((title, i) => cell("th", title.replace("#", ""), i)))),
    el("tbody", {}, ...rows.map((row, r) => el("tr", { className: looks[r] || "" }, ...row.map((value, i) => cell("td", value, i))))));
}

const flag = (text) => el("span", { className: "flag" }, text);
const flagged = (text, sure) => (sure ? text : el("span", {}, `${text} `, flag("chưa chắc")));

// Danh sách nút bên trái, bấm nút nào thì gọi show với món đó. first là món mở sẵn, -1 cũng là món đầu
function picks(box, items, label, show, first = 0) {
  const buttons = items.map((item, i) => el("button", { type: "button", onclick: () => { pick(i); reveal(box.nextElementSibling); } }, ...label(item)));
  function pick(index) {
    buttons.forEach((button, i) => button.setAttribute("aria-pressed", i === index));
    show(items[index]);
  }
  box.append(...buttons);
  pick(Math.max(first, 0));
}

// Trên điện thoại phần chi tiết nằm dưới danh sách, không cuộn tới thì bấm xong tưởng như không có gì xảy ra
const reveal = (panel) => matchMedia("(max-width: 800px)").matches && panel.scrollIntoView();

function choices(select, items, label, show, first = 0) {
  select.append(...items.map((item, i) => el("option", { value: i }, label(item))));
  select.onchange = () => show(items[select.value]);
  select.value = Math.max(first, 0);
  show(items[select.value]);
}

// Model nào làm việc nào: "claude-haiku-5-5" thành "Claude Haiku 5.5"
for (const box of document.querySelectorAll("[data-task]")) {
  const [, name, ...version] = THANG.model[box.dataset.task].split("-");
  box.querySelector("dt").append(el("small", {}, ` Claude ${name[0].toUpperCase()}${name.slice(1)} ${version.join(".")}`));
}

// Bước 1

function showMail(mail) {
  const parts = [
    el("h3", {}, `${mail.file}, ${mail.so_doan} đoàn`),
    el("p", {}, mail.nho_ai
      ? "File có tên cột lạ nên nhờ AI đọc. AI chỉ trả về cột nào là gì, code mới là bên chép dữ liệu."
      : "Kiểu cột này đã quen nên code đọc luôn, không hỏi AI."),
    el("div", { className: "scroll" }, table(["Cột trong file", "Quy trình hiểu là"], mail.cot.map((column) => [column.cot, flagged(column.la, column.chac_chan)]))),
  ];
  const strange = mail.cho_la.filter((item) => item.doan);
  if (strange.length) {
    parts.push(el("h3", {}, "Chỗ lạ code tìm ra"), el("ul", {}, ...strange.map((item) =>
      el("li", {}, el("b", {}, `${item.doan}: `), `${item.chu} `, item.hoi ? flag("Cần hỏi") : null))));
  }
  if (mail.thay_doi.length) {
    parts.push(el("h3", {}, "Khác gì so với lần gửi trước"), el("div", { className: "scroll" },
      table(["Đoàn", "Đổi gì", "Trước", "Sau"], mail.thay_doi.map((change) => [change.tour, change.what, change.old, change.new]))));
  }
  if (mail.email) {
    const { tieu_de, noi_dung, so_cho, can_sua } = mail.email;
    parts.push(
      el("h3", {}, "Email AI soạn để ba gửi"),
      el("div", { className: "paper" }, el("p", {}, el("b", {}, tieu_de)), el("pre", {}, noi_dung)),
      el("p", {}, can_sua.length
        ? `Code dò lại và thấy phải sửa trước khi gửi: ${can_sua.join(" ")}`
        : `Code dò lại: email nhắc đủ ${so_cho} chỗ cần hỏi và không có con số nào tự thêm.`),
    );
  }
  $("mail").replaceChildren(...parts);
}

picks($("mails"), THANG.mail, (mail) => [el("b", {}, mail.cong_ty), el("small", {}, `${mail.nguoi_gui}: ${mail.tieu_de}`)], showMail,
  THANG.mail.findIndex((mail) => mail.file === "dau-chan-nho.xlsx"));

const routes = [...THANG.tuyen].sort((a, b) => a.chac_chan - b.chac_chan);
$("routes").append(table(["Công ty viết", "Tuyến trong bảng km", "#Km"], routes.map((route) => [
  route.cau, flagged(route.tuyen.join(" + ") || "Xe không chạy", route.chac_chan), route.km ? number(route.km) : "",
])));

// Bước 2

$("tours").append(table(["Mã đoàn", "Tên đoàn", "Công ty", "#Khách", "#Xe", "Ngày", "Tài xế"], THANG.doan.map((tour) => [
  tour.ma, tour.ten, tour.cong_ty, number(tour.khach), `${tour.xe} chỗ`, tour.ngay, tour.huy ? "Hủy" : tour.tai_xe,
]), THANG.doan.map((tour) => (tour.huy ? "dim" : ""))));

// Bước 3

const DAY = 24 * 3600 * 1000;
const time = (text) => new Date(text.length > 10 ? text : `${text}T00:00`);
const first = new Date(2030, 2, 1);
const last = new Date(Math.max(...THANG.chuyen.map((trip) => time(trip.den))));
const days = Math.ceil((last - first) / DAY);
const place = (from, to) => `left:${((from - first) / DAY / days) * 100}%;width:${((to - from) / DAY / days) * 100}%`;
const hour = (text) => text.replace(/^\d+-(\d+)-(\d+)T(\d+):(\d+)$/, "$2/$1 $3h$4"); // "2030-03-12T06:40" thành "12/03 06h40"

function drawBoard() {
  const outside = new Set(THANG.tai_xe.filter((driver) => !driver.nha).map((driver) => driver.ten));
  const bars = new Map();
  function show(trip) {
    for (const [other, bar] of bars) bar.setAttribute("aria-pressed", other === trip);
    $("trip").replaceChildren(
      el("p", {}, el("b", {}, `${trip.ma}, ${trip.ten}`), el("br"),
        `${trip.khach} khách, đặt xe ${trip.xe} chỗ, bận từ ${hour(trip.tu)} đến ${hour(trip.den)}`),
      el("p", {}, "AI chọn ", el("b", {}, trip.tai_xe || "chưa ai"), `. Lý do AI ghi: “${trip.ly_do}”`));
  }
  const dates = [...Array(days).keys()].map((i) => new Date(2030, 2, 1 + i));
  const dayName = (date) => (date.getDate() === 1 ? `1/${date.getMonth() + 1}` : date.getDate());
  const head = dates.map((date) => el("span", { style: place(date, new Date(+date + DAY)) }, dayName(date)));
  const board = el("div", { style: `--days:${days}` }, el("div", { className: "row" }, el("b", {}, "Tài xế"), el("div", { className: "track" }, ...head)));
  for (const driver of THANG.tai_xe) {
    const track = el("div", { className: "track" });
    for (const day of driver.nghi) track.append(el("span", { className: "off", style: place(time(day), new Date(+time(day) + DAY)) }));
    for (const trip of THANG.chuyen.filter((trip) => trip.tai_xe === driver.ten)) {
      const long = time(trip.den) - time(trip.tu) > DAY; // thanh ngắn quá thì không đủ chỗ ghi số
      const short = long ? trip.ma.replace("VELUNA ", "").split("/")[0] : "";
      const bar = el("button", { type: "button", title: `${trip.ma}, ${trip.ten}`, style: place(time(trip.tu), time(trip.den)), onclick: () => show(trip) }, short);
      bar.className = outside.has(driver.ten) ? "outside" : "";
      bars.set(trip, bar);
      track.append(bar);
    }
    board.append(el("div", { className: "row" }, el("b", {}, driver.ten), track));
  }
  $("board").append(board);
  const opened = THANG.chuyen.find((trip) => outside.has(trip.tai_xe)) || THANG.chuyen[0];
  show(opened);
  const middle = bars.get(opened).getBoundingClientRect().left - $("board").getBoundingClientRect().left - $("board").clientWidth / 2;
  $("board").scrollLeft = middle; // màn hình hẹp thì mở ra là thấy ngay chuyến đang chọn

  const hired = THANG.chuyen.filter((trip) => outside.has(trip.tai_xe)).length;
  const rounds = THANG.loi_moi_vong;
  $("roster-result").textContent = `Tháng này có ${THANG.chuyen.length} chuyến, ${hired} chuyến phải thuê xe ngoài. `
    + (rounds[0] === 0 ? "AI xếp một lần là code không thấy chỗ sai nào. " : `Số chỗ sai sau mỗi vòng: ${rounds.join(", rồi ")}. `)
    + "Bấm vào một chuyến để đọc lý do.";
}
drawBoard();

// Bước 4

choices($("driver"), THANG.tai_xe.filter((driver) => driver.tin_nhan), (driver) => `${driver.ten}, ${driver.cho} chỗ, làm ${driver.ngay_lam} ngày`,
  (driver) => { $("message").textContent = driver.tin_nhan; });

// Bước 5 và 6

const companies = [...new Set(THANG.bao_gia.map((quote) => quote.cong_ty))].map((name) => {
  const running = THANG.bao_gia.filter((quote) => quote.cong_ty === name && !quote.huy);
  const sum = (key) => running.reduce((total, quote) => total + quote[key], 0);
  return [name, number(running.length), number(sum("km")), money(sum("tien"))];
});
$("companies").append(table(["Công ty", "#Đoàn", "#Km", "#Báo giá"], companies));

function showTour(quote) {
  const lines = quote.dong.map((line) => [line.ngay, line.chu, line.km ? number(line.km) : "", number(line.gia),
    line.nuoc ? number(line.nuoc) : "", line.cao_toc ? number(line.cao_toc) : "", line.tien ? money(line.tien) : ""]);
  const total = ["", "Cộng", "", "", "", "", money(quote.tien)];
  $("lines").replaceChildren(table(["Ngày", "Hành trình", "#Km", "#Đơn giá", "#Nước suối", "#Cao tốc", "#Thành tiền"], [...lines, total], [...lines.map(() => ""), "sum"]));
  $("invoice").textContent = `${quote.ma}, ${quote.ten}\n\n${quote.hoa_don}`;
}

const billed = THANG.bao_gia.filter((quote) => quote.hoa_don);
choices($("tour"), billed, (quote) => `${quote.ma}, ${quote.ten}`, showTour, billed.findIndex((quote) => quote.dong.some((line) => line.cao_toc)));

// Bước 7

$("settlement").append(table(["Xe", "#Chuyến", "#Km", "#Giá thuê/km", "#Tiền thuê", "#Đã ứng", "#Còn trả"], THANG.quyet_toan.map((row) => [
  row.ten, number(row.so_chuyen), number(row.km), number(row.gia), money(row.thue), money(row.ung), money(row.con_tra),
])));

// Hỏi đáp

picks($("questions"), THANG.hoi_dap, (item) => [item.hoi], (item) => {
  const parts = [el("pre", {}, item.dap)];
  if (item.sql) parts.push(el("p", {}, "Câu truy vấn AI viết: ", el("code", {}, item.sql)));
  $("answer").replaceChildren(...parts);
});
