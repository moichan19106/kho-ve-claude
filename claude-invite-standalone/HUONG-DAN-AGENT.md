# Tiếp quản bản trình duyệt riêng

**Mốc 25/12/2026** · Đã thử cục bộ và đọc được bài trên X thật trong phiên #45. Bản 3.3.3 ở thư mục `claude-invite` vẫn giữ nguyên. Không dùng lệnh của hai bản lẫn nhau. Khi làm việc trong kho gốc, đọc hướng dẫn và chạy `brief` của V3 theo AGENTS.md trước. Sau đó chạy lệnh sau từ thư mục **claude-invite-standalone**.

```powershell
.\.venv\Scripts\python.exe -B native/manage.py brief
```

Lệnh này chỉ đọc. Các lệnh khác, kể cả `status`, có thể tạo kho riêng lần đầu. Dữ liệu V3 được sao chép một lần, gồm cả lịch sử. Kiểm tra `config.engine` trong `status` hoặc `history` để phân biệt các phiên `standalone` với phiên cũ. Phiên #44 là lần kiểm tra riêng trên V3. Phiên tìm X #27 của V3 đã kết thúc sớm. Không chạy bù hoặc tự tạo phiên từ nhật ký.

## Trạng thái nguồn

- Lúc 16 giờ 11 phút 27 giây ngày 25/12/2026, phiên thật #50 chạy với `--until-first --months 3` đã đọc 69 bài và phản hồi. Có 14 link qua lọc, gồm 4 đã có, 9 lưu trữ và 1 mới. Thẻ t.co của #501 đã khớp đích Claude. Cửa sổ ẩn danh nhận HTTP 200 ở trang vé và HTTP 403 kèm yêu cầu xác minh ở bước kiểm tra mã. Tại thời điểm này #501 vẫn chờ, chưa có vé mới áp dụng. Kiểm tra lại `brief` trước khi thao tác. Khi được người dùng xác nhận mở cửa sổ xác minh, dùng chức năng **Xác minh vé** của đúng phiên.

- Lúc 13 giờ 26 phút 53 giây ngày 25/12/2026, lượt #48 xác nhận vé #494 không còn hiệu lực. Kho riêng còn 0 vé chờ và không có cảnh báo nguồn. Phiên X #45 đã dừng theo yêu cầu người dùng. Luôn đọc lại `brief` để biết trạng thái mới nhất. Khi còn cảnh báo, giữ nguyên trạng thái dừng nguồn. Không tự xác nhận, thử lại, đổi hồ sơ, dùng phiên cá nhân, lấy cookie hoặc đổi VPN. Không có lịch chạy nền định kỳ.
- `holds` là trạng thái hiện tại theo dịch vụ. `verificationHolds` ghi sự cố theo phiên, `verificationDeferred` là lý do bộ kiểm tra dừng và `holdResources` phân biệt trang chính, yêu cầu nền và thông báo xác minh. Phiên #45 chưa ghi loại yêu cầu. Không suy đoán từ riêng mã 403.
- Người dùng yêu cầu dừng tìm X khi Claude từ chối kiểm tra vé. Cảnh báo Claude chặn cả khởi động lẫn tiếp tục. Không gom thêm link khi không thể kiểm tra. Khi t.co bị giới hạn, bỏ qua link dùng nguồn này và xử lý các link trực tiếp còn kiểm tra được. Cảnh báo của X chặn tìm X.
- Nếu có phiên đang chạy, giữ đúng phiên đó. `workerAgeMs` là tuổi tín hiệu, không xác nhận có bài. Nếu tín hiệu quá 60 giây, kiểm tra `status` để xử lý phiên mất tín hiệu. Lệnh dừng của người dùng được ưu tiên.

## CLI

Dùng tiền tố `.\.venv\Scripts\python.exe -B native/manage.py`. Một yêu cầu tìm là một lần tìm. Chỉ chạy thật khi được giao, trực tiếp theo dõi đến khi kết thúc hoặc gặp chặn và báo rõ bằng chứng.

| Đối số | Công dụng |
| --- | --- |
| `brief` | Kiểm tra kho, phiên gần nhất và tối đa 5 phiên X |
| `status`, `history` | Chi tiết trạng thái, lịch sử và cài đặt |
| `trace ID` | Xem thứ tự thao tác X của phiên riêng theo lượt, không in truy vấn hoặc URL |
| `find-x --minutes N --months M` | Tìm X qua giao diện trong N phút, tuổi bài tối thiểu M tháng, mặc định 3 |
| `find-x --until-first --months M` | Một phiên tìm X, dừng ở vé mới đầu tiên đã xác nhận Pro 7 ngày, hết các lượt tìm hoặc khi nguồn cần xử lý. Không dùng cùng `--minutes`. |
| `add-x ID --term url` | Bổ sung vào phiên tìm đang chạy qua mảng JSON trên stdin, gồm url và ngày date nếu biết. Nhóm khác gồm pass và trial khi đã bật |
| `pause`, `resume`, `stop` | Tạm dừng, tiếp tục hoặc dừng phiên. Không tự tiếp tục khi nguyên nhân chưa được xử lý |
| `check ID`, `archive ID`, `restore ID` | Kiểm tra, lưu trữ hoặc khôi phục đúng vé được giao |
| `check-queued` | Khi được giao và nguồn đã hoạt động lại, kiểm tra riêng các link đang chờ trong toàn kho, bỏ qua lưu trữ |

Đối chiếu `passed` cộng lượt agent và chưa phân loại với các lượt kho xử lý và `freshX`. `gap=null` nghĩa là thiếu số liệu. Phiên V3 #19 thiếu nhãn lịch sử cho 31 lượt bổ sung của agent (15 + 16). Không sửa dữ liệu gốc. Trong bản riêng, `applied` ghi số vé, thời điểm và cờ `fresh` theo phiên. Chỉ `fresh=1` có kết quả `ok` mới là vé mới đã áp dụng. Không công bố URL, mã mời hoặc dữ liệu hồ sơ.

## Bằng chứng và việc còn chờ

- Lượt #49 ghi nhãn `rate_limit` nhưng thiếu mã HTTP và vị trí cảnh báo. Không suy ra HTTP 429 từ nhãn này. Từ bản sửa sau #49, xem `holdDetails` và `reader.evidence` để phân biệt tín hiệu HTTP, thông báo giao diện và mã lỗi do X trả trong dữ liệu trang. `reader.failed` đếm bài bị gián đoạn. `reader.expanded` đếm đích Claude của thẻ t.co được ghép theo đúng bài. Chế độ `untilFirst` còn đối chiếu các bí danh trong V3 ở chế độ chỉ đọc trước khi tính một vé áp dụng là vé mới.

- Bộ thử trong [README](README.md) dùng Chrome ở desktop tách biệt, Chromium ẩn, WebView2 và trang cục bộ. Đã thử mở lại cùng hồ sơ, thao tác tìm và đọc phản hồi tải muộn, chuyển hướng, giới hạn nguồn, dừng và chuyển quyền giữa các tiến trình.
- Đối chiếu bản sao V3 cho kết quả 486 vé gồm 229 vé lưu trữ, 946 bí danh, 44 phiên, 192 ID bài được nhập. Nạp lịch sử trước #27 rồi đưa 25 ID qua bộ đọc mới và mở lại kho cho kết quả 21 từng gặp, 4 chưa gặp. ID từng thấy chưa chứng minh đã đọc hết.
- Phiên #45 đặt 30 phút, tuổi bài tối thiểu một tháng. Lúc đầu hồ sơ đăng nhập còn mở. Sau khi hồ sơ được giải phóng, trình đọc dừng ở giây thứ 50 vì danh sách thay đổi vị trí khi quay lại. Đã sửa bước chờ đúng ID bài và vị trí ổn định. Sau sửa, nhật ký ghi 11 lần mở bài và 11 lần quay lại thành công. Lỗi cũ vẫn có thể hiện trong `errors`. Đọc `status`, `reason` và `holds` để biết lý do dừng hiện tại.
- Đến 13 giờ 01 phút 28 giây, thời gian chạy cộng dồn 143,010 giây. Kho ghi 64 ID bài và phản hồi, 53 chưa gặp, 11 từng gặp. Có 15 link rút gọn riêng biệt, loại 1 theo ngày, 12 đã có, 1 đã lưu trữ, 1 mới đang chờ kiểm tra. Đối chiếu khớp. Ứng dụng tạm dừng cả phiên khi kiểm tra qua Claude gặp 403. Chưa xác nhận được vé Pro 7 ngày. Chưa đủ bằng chứng nghiệm thu thời lượng hoặc so sánh hiệu quả với 3.3.3.
- Lúc 13 giờ 05 phút 07 giây, người dùng dừng phiên #45. Phiên đã kết thúc. Không tự chạy bù. Đã bỏ phương án tiếp tục gom link khi Claude trả 403. Các bài thử cục bộ xác nhận không gửi truy vấn thứ hai khi kiểm tra đầu tiên bị từ chối, giữ vé chờ và chặn tiếp tục sau khởi động lại.
- Đối chiếu lịch sử cho thấy 44 phiên V3 dùng chế độ dedicated. Đã đổi bộ kiểm tra của bản riêng sang Google Chrome trên desktop cách ly. Lần kiểm tra #494 lúc 13 giờ 17 phút 08 giây nhận HTTP 200 ở t.co và trang Claude, sau đó yêu cầu fetch của Claude trả HTTP 403 kèm cf-mitigated=challenge. Trạng thái trang chính không đủ để xác nhận vé.
- Theo yêu cầu người dùng, đã mở Chrome riêng cho vé #494. Lượt #46 ghi nhận thông báo “This link is no longer valid” trên đúng trang vé. Lượt #47 gặp lỗi “Đích khác trang vé” khi kiểm tra lại. Đã sửa để lần đọc không rõ kết quả không xóa xác nhận vé hết hiệu lực. Lịch sử vẫn giữ lỗi của #47.
- Lượt tự động #48 dùng mã cũ, kiểm tra lại vé trong 3,8 giây. Trang chính trả 200 và hiện thông báo vé không còn hiệu lực dù yêu cầu nền trả 403. Đây là kết quả lịch sử. Bản sửa sau #48 không chấp nhận thông báo thay thế cho kết quả kiểm tra bị từ chối.
- Khi người dùng chọn **Xác minh vé**, ứng dụng mở cửa sổ Chrome ẩn danh có giao diện, chờ người dùng xử lý và theo dõi kết quả trên chính trang đó. Kiểm tra trạng thái hiện tại bằng `brief`. Không bấm xác minh thay người dùng, không tự xóa cảnh báo, không tự đổi tài khoản hay mạng, không khởi động lại X.

### Đo trực tiếp sau #48 ngày 25/12/2026

- Theo yêu cầu người dùng, kiểm tra vé chuyển sang Chrome với `--incognito --new-window`. Mỗi vé dùng một tiến trình riêng. Ứng dụng xác nhận trang tab mới của Chrome là ẩn danh trước khi mở vé trong cùng tab. Tìm X vẫn dùng hồ sơ Chrome-X. Lượt chẩn đoán chỉ đọc lúc 14 giờ 23 phút 54 giây xác nhận trang #494 trả 200 nhưng yêu cầu kiểm tra mã trả 403 kèm xác minh. Không có kết quả mới cho vé này. Đã điều chỉnh cửa sổ xác minh thủ công để cho phép chuyển trang hiển thị yêu cầu cùng nguồn, mới kiểm thử cục bộ.

- Lượt chẩn đoán chỉ đọc kho, không tạo phiên, không thay đổi `holds`. Lúc 13 giờ 50 phút 18 giây, bộ đọc đã đối chiếu một bài thật trên X với dữ liệu quan hệ mà trang tự tải. Có 7 phản hồi trực tiếp, 2 phản hồi lồng, 0 mục chưa rõ. Đã xác nhận đủ số phản hồi trực tiếp và quay lại đúng bài với độ lệch 0 pixel. Cả 6 link đã xuất hiện ở #45. Chưa đo đủ một phiên tìm dài.
- Bộ đọc phân loại từng mục hiển thị theo bài cha. Xem `directReplies`, `nestedReplies`, `unknownReplies`, `completeThreads` trong báo cáo mới. Không cộng phản hồi lồng vào bộ đếm trực tiếp. Lượt đọc thiếu dữ liệu quan hệ không được coi là đã đọc đủ.
- Lúc 13 giờ 43 phút 53 giây, trang vé #494 trả 200 nhưng yêu cầu kiểm tra mã bị từ chối. Sau khi cho Chrome tải tài nguyên trang và tài liệu nhúng HTTPS, lúc 13 giờ 50 phút 39 giây, trang vẫn trả 200 và DevTools ghi nhận hai yêu cầu nền HTTP 403 kèm yêu cầu xác minh. Không có kết quả mới cho vé #494. Không dùng trạng thái kho cũ hoặc `holds={}` để kết luận đã hết 403. Không tự thử lại sau yêu cầu xác minh.
