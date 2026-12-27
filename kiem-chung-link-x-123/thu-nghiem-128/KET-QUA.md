# Vì sao có mã hợp lệ nhưng không có vé Pro?

Ngày 27/12/2026, giờ Việt Nam. Đã mở 16 link khác nhau của phiên #128 trong Google Chrome ẩn danh, hồ sơ có sẵn Profile 25. Không có vé nào hiện xác nhận áp dụng. Giữ nguyên dữ liệu kho, không đăng nhập hay nhận ưu đãi.

## Kiểm tra trực tiếp bằng Chrome DevTools

| Phản hồi trên đúng mã | Số link | Kết quả trên trang |
|---|---:|---|
| `campaign` thuộc Guest Pass, `is_valid: false` | 10 | Không còn hợp lệ. Không nêu nguyên nhân hay số lượt còn lại. |
| `campaign: claude_invite_contest`, `is_valid: true` | 4 | Chuyển đến đăng nhập. Không có xác nhận áp dụng Guest Pass. |
| Nội dung JSON là `null` | 2 | Không còn hợp lệ. Chưa biết vì sao máy chủ không trả bản ghi. |

**Điểm mới là phải nhận diện chương trình trước khi đọc cờ hợp lệ.** Bốn link cuộc thi là toàn bộ bốn trường hợp `login` của phiên #128. Ngày đăng thuộc khoảng diễn ra [Claude 4 Invite Sweepstakes](https://support.claude.com/en/articles/11140763-claude-4-invite-sweepstakes-official-rules). Theo thể lệ, chủ link có cơ hội trúng thưởng khi giới thiệu người mới. [Điều khoản Guest Pass](https://www.anthropic.com/legal/guest-pass-terms) mô tả chương trình riêng và các nguyên nhân như thay đổi điều kiện người gửi, hết hạn, thu hồi hoặc hết lượt.

Trong 65 vé chưa lưu trữ đang mang nhãn `login`, có 62 vé có ngày đăng từ 22/05 đến 04/06/2025. Đây là đối chiếu ngày lịch với thời gian cuộc thi công bố theo giờ miền Đông Mỹ. Chỉ 4 trong số đó được kiểm tra chiến dịch trực tiếp ở đây. Không tự đổi nhãn cho 58 vé còn lại.

### Bằng chứng đã che mã

Thời gian là lúc đọc phản hồi trong DevTools. Bấm cột phản hồi để xem số liệu Network và cột giao diện để xem DOM cùng mã trạng thái HTTP. Bản ghi trang dùng giờ UTC. Trên trang đăng nhập có dòng chữ về giới hạn sử dụng, không phải thông báo đã áp dụng vé.

| Vé | Nguồn | Ngày đăng | Đọc lúc | Phản hồi | Giao diện |
|---|---|---|---|---|---|
| #931 | Linux DO | 2026-03-10 | 04:00:44 | Guest Pass B · false | Không còn hợp lệ |
| #932 | Reddit | 2026-06-12 | 03:57:44 | Guest Pass A · false | Không còn hợp lệ |
| #933 | Reddit | 2026-06-09 | 03:58:39 | Guest Pass B · false | Không còn hợp lệ |
| #949 | Blog | 2026-07-06 | 03:59:01 | Guest Pass B · false | Không còn hợp lệ |
| #957 | Blog | 2026-08-18 | 03:58:18 | Guest Pass B · false | Không còn hợp lệ |
| #959 | R10 | 2026-10-19 | 03:59:57 | Guest Pass B · false | Không còn hợp lệ |
| #963 | Reddit | 2026-10-23 | 03:57:14 | null | Không còn hợp lệ |
| #972 | Bluesky | 2026-10-02 | 04:00:28 | Guest Pass B · false | Không còn hợp lệ |
| #1012 | Blog | 2026-02-07 | 03:58:00 | null | Không còn hợp lệ |
| #1016 | Telegram | 2026-07-14 | 03:59:24 | Guest Pass B · false | Không còn hợp lệ |
| #1019 | Telegram | 2025-05-24 | 04:03:30 | Cuộc thi · true | Đăng nhập |
| #1021 | Telegram | 2025-05-29 | 04:01:38 | Cuộc thi · true | Đăng nhập |
| #1023 | Telegram | 2025-05-23 | 04:02:43 | Cuộc thi · true | Đăng nhập |
| #1024 | Telegram | 2025-05-28 | 04:03:06 | Cuộc thi · true | Đăng nhập |
| #1025 | Telegram | 2026-08-09 | 03:59:42 | Guest Pass A · false | Không còn hợp lệ |
| #1048 | R10 | 2026-11-08 | 04:00:13 | Guest Pass B · false | Không còn hợp lệ |

- Guest Pass A là `claude_code_guest_pass`, Guest Pass B là `claude_code_guest_pass_a47c`. Đã đọc tên chiến dịch trực tiếp ở #932 và #933 khi mở lại, cùng mã đối chiếu chiến dịch như lần đầu. Với nhóm cuộc thi, tên chiến dịch được đọc ở #1021. Các mẫu còn lại được so sánh bằng 16 ký tự đầu của SHA-256 trên tên chiến dịch. Bản ghi không giữ mã mời.
- Cửa sổ ẩn danh riêng cho từng mẫu. DevTools mở trước khi điều hướng. Chỉ đọc Fetch do trang tự gửi, so khớp đúng mã, không gọi riêng dịch vụ của Claude. Cả 16 yêu cầu đều trả HTTP 200. #1019 được mở lại với Keep log để giữ phản hồi qua chuyển hướng. Lần mở đầu và lần mở sau đều đến trang đăng nhập. Tổng cộng 19 lượt mở cho 16 mã.
- Chọn mẫu có chủ đích từ 129 vé của phiên #128, gồm 2 mã có ký tự cuối ít gặp, 4 vé chỉ hiện đăng nhập và 10 mẫu khác trên 6 nguồn. Không nhân tỷ lệ mẫu lên toàn kho. 113 mã khác trong phiên chưa được kiểm tra bằng phương pháp này.
- Cả hai mã ít gặp (#963, #1012) khớp nguyên văn với danh sách đã lưu, nhưng đều trả `null`. Chỉ hai quan sát, chưa đủ cơ sở loại mã tự động. Trong 39 mã thiếu đối chứng từ danh sách, năm mã được chọn (#933, #957, #1025, #1048, #1021) đều trả đúng mã. Danh sách chỉ giúp đối chiếu dữ liệu đã lưu, không thay thế bản chụp bài gốc.
- Cả 6 mẫu tháng 6–8/2026 từ Reddit, Blog và Telegram đều thuộc nhóm Guest Pass và trả `false`. Giả thuyết toàn bộ link ngoài X bị chép sai không phù hợp với các mẫu này. Chưa xác định được nguyên nhân khác biệt tỷ lệ.

## Thử lại trên dữ liệu đã lưu

**Tìm phản hồi trực tiếp trên X.** Trong bản chat cũ (lưu riêng), truy vấn URL kèm `filter:replies` từ 22/06 đến trước 01/07 xuất hiện ngay trước lô 11 link (#760–770) của phiên #104. Nhật ký ghi 11 vé thêm lúc 14:41:56–14:42:01 ngày 26/12. Bốn vé có kết quả áp dụng trong phiên đó. Đây là bằng chứng cho một lô, chưa có thử nghiệm đối chứng ngẫu nhiên.

Trong các bản ghi chẩn đoán còn lưu của #121, #125, #126 và #127, có 36 lượt mở luồng bình luận ở trạng thái đọc thiếu, có số phản hồi dự kiến dương và đủ hai bộ đếm. Tổng số hiển thị là 118, bộ đọc ghi nhận 0 phản hồi ở các lượt đó. Đây là tổng bộ đếm của các lượt đọc thiếu, có thể có bài lặp. Không suy ra có 118 link hoặc mọi lần mở luồng đều thất bại.

**Kiểm tra độ nhạy theo thời gian.** Xét các vé mới của nguồn X theo ngày bài đang lưu từ 27/03 đến 27/09/2026, tính theo tất cả hàng mới kể cả chưa rõ. Cả hai chế độ kiểm tra của kho đều được tính. Đây là phép phân tích lịch sử khác với bảng chỉ tính `ok` và `dead` của Chrome riêng trong [báo cáo trước](../doi-chieu-chrome.html).

| Tập lịch sử | Bài tháng 6–8 | Các ngày còn lại trong khoảng |
|---|---:|---:|
| Toàn bộ | 11/114 | 0/30 |
| Bỏ toàn bộ #104 | 7/102 | 0/29 |

Bảy kết quả còn lại tập trung trong bốn phiên (#4, #15, #19, #65). Các tháng có độ phủ khác nhau. Không thể kết luận nguồn X hoặc tháng đăng gây ra khác biệt. Trong 273 vé toàn kho từng `dead` rồi được kiểm tra lại với kết quả xác định `ok` hoặc `dead`, chỉ 1 vé có lần sau trở thành `ok`. Đây là số liệu trên nhóm đã được chọn kiểm tra lại, không phải xác suất được cấp thêm lượt.

**Thử bộ đọc HTML.** Đưa 129 địa chỉ đầy đủ qua bộ đọc Python ở ba dạng văn bản, liên kết HTML có tham số và dấu câu. Cả 387 đầu ra khớp. Phép thử này bắt đầu từ mã đã lưu, nên không xác nhận mã gốc trên bài. Trong 14 tình huống HTML giả lập gồm cả trường hợp khó, bộ đọc hiện tại đúng 8. Mẫu thử cục bộ đúng 14 khi ưu tiên đích liên kết, xử lý ngắt dòng và bỏ qua nội dung script. Mẫu thử chưa tích hợp vào tiện ích. Thẻ dẫn ra ngoài có thể chứa chuyển hướng hợp lệ, cần kiểm tra từng loại trước khi áp dụng.

## Phép thử tiếp theo được đề xuất

1. Ưu tiên truy vấn trực tiếp URL trong phản hồi trên X. Xen kẽ với truy vấn bài gốc cùng khoảng ngày, giữ đọc bình luận. Bắt đầu ở các khoảng ít trùng trong tháng 6–8 và có nhóm so sánh trong phần còn lại của mốc 3–9 tháng. Giữ cách kiểm tra, cách chọn ngày và tiêu chuẩn kết quả như nhau.
2. Ghi riêng số bài mới đọc được, số đích mới sau đối chiếu kho, loại chiến dịch nếu quan sát được và số vé mới báo áp dụng trên mỗi phút. Tách lỗi nguồn, bài không tải được, phản hồi `null`, mã không khả dụng và chiến dịch khác. Chỉ tính thành công khi đúng đích có thông báo áp dụng, `fresh=1` và `state=ok` trong cùng phiên.
3. Dùng DevTools để kiểm tra mẫu. Trong thử nghiệm này, tiện ích chỉ ghi mã HTTP và giao diện. Nội dung phản hồi được đọc trong DevTools. Không loại cả tháng, nguồn hay mã chỉ theo ký tự cuối. Dừng phiên khi người dùng yêu cầu và dừng nguồn khi gặp giới hạn hoặc xác minh.

Chưa mở phiên tìm mới. Có thể tái kiểm tra số liệu cục bộ từ thư mục dự án bằng hai lệnh sau. Cần bản chat đã lưu và SQLite trên máy. Hai lệnh không mở Chrome hoặc kết nối mạng.

```powershell
python -X utf8 -B kiem-chung-link-x-123/thu-nghiem-128/audit.py
python -X utf8 -B kiem-chung-link-x-123/thu-nghiem-128/replay_html.py
```
