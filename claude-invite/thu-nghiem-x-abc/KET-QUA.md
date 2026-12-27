# Thử nghiệm tìm Guest Pass trên X · #140 và #141

27/12/2026 · Giờ Việt Nam · **0/10 vé mới áp dụng. Chưa có phương pháp thắng.**

Chỉ có một bộ A/B/C đủ ba lượt, đều tìm trong phản hồi. Khi so cùng thời gian, B tìm được thêm 12 đích cũ. Cả 12 nằm ngoài tuần A tìm. Dữ liệu chưa chứng minh X giấu bài trong tuần đó khi có bộ lọc ngày. C cũng chưa cuộn tới bài đủ tuổi. Không thể dùng kết quả này để bác bỏ chiến thuật cuộn dài.

## Đã chạy những gì

| Phiên | Giờ bắt đầu – kết thúc | Thực chạy / cài đặt | Đọc trên X | Kho nhận | Kết quả |
|---|---|---|---|---|---|
| #140 | 16:20:16–16:21:35 | 78,907 giây / 240 phút | 27 ID riêng gồm cả mẫu đối chứng | 15 link | 2 đã có, 13 lưu trữ |
| #141 | 16:24:45–16:24:59 | 13,819 giây / 240 phút | 5 ID khi tìm bài gốc | 1 link | 1 lưu trữ |

- Tab nền của tiện ích dùng cùng hồ sơ Chrome, chế độ Latest, khoảng tuổi do ngày từng bài hoặc phản hồi xác định từ 27/03 đến hết 27/09/2026. Trước mỗi phiên có cùng 1.115 hồ sơ vé và 1.879 bí danh gồm cả URL đích. Hai danh sách được kiểm tra khớp nhau.
- Lượt X do bộ đọc thực nghiệm thực hiện. Trong `brief` đọc `partner.blocks` và `inputs.agent`. Bộ đọc mặc định không tìm song song, nên `passed=0`. Hai phiên đều có `gap=0`. Không lấy tổng lượt gửi làm số đích. Tổng cộng 16 ID đủ tuổi khác nhau đều có trong lịch sử trước phép thử, 14 đích Claude xác định đều đã có trong kho hoặc lưu trữ. Một đường dẫn rút gọn khác đã lưu trữ, không xác định được đích. Không khôi phục hoặc thử lại.
- #140 dừng khi phải nhường tab đối chứng đầu tiên. Nhật ký không phân biệt được tab bị đóng hay chuyển sang đang chọn. #141 bắt đầu đúng lượt còn thiếu. Ở cả ba lượt của #141, Chrome báo `active=true`. Bộ đọc rời tab, không điều khiển tab đang được chọn. Không có bằng chứng ai hoặc điều gì đã chọn các tab.
- Tôi đã để bộ thử đếm ba lần nhường tab liên tiếp như lỗi tải, kể cả một lượt có dữ liệu. Điều này làm #141 kết thúc sớm với lý do chung sai. Đã sửa trong [bộ thử](./study.js) và phát lại ba bản ghi thành công. Giữ nguyên lịch sử. Không ghi nhận HTTP 429 ở hai phiên. Chưa chạy lại trên X sau sửa.
- Chỉ hoàn tất 1/9 bộ A/B/C dự kiến. Bộ thứ hai bị gián đoạn. Chưa kiểm tra cân bằng thứ tự hay tập giữ riêng. Không có kết quả ngoài X mới trong hai phiên. Không có vé mới, vé cũ được kiểm tra lại, vé chờ hoặc lượt xác nhận Claude trong cả hai phiên.

## So sánh có cùng thời gian

Giữ cùng truy vấn `url:"claude.ai/referral" filter:replies`, chỉ đổi ngày. Mỗi lượt dành tối đa 45 giây. Khi không thấy thêm ID trong khoảng 12 giây và giao diện không báo đang tải, bộ đọc kết thúc lượt. Điều đó chưa chứng minh X hết kết quả. Chọn chung **17,063 giây đầu** tính từ lúc mở mỗi lượt, bằng lượt ngắn nhất, để so các ID đủ tuổi, đích và kết quả. Tổng ID mọi tuổi trong bảng tính theo toàn lượt.

| Cách | Thời gian thực | Tổng ID cả lượt | ID đủ tuổi ở mốc chung | Đích xác định ở mốc chung | Đích mới / áp dụng |
|---|---:|---:|---:|---:|---:|
| A · `since:2026-09-21 until:2026-09-28` | 17,063 giây | 1 | 1 | 1 | 0 / 0 |
| B · `until:2026-09-28` | 19,004 giây | 14 | 14 | 13 | 0 / 0 |
| C · Không đặt ngày | 20,007 giây | 12 | 0 | 0 | 0 / 0 |

**Tỷ lệ quan sát của cả ba cùng bằng 0 đích mới/giờ và 0 vé áp dụng/giờ.** Mẫu chỉ dài vài chục giây, không thể dùng để dự báo số vé trong một giờ.

- **A và B cùng thấy #298** ngày 25/09. Đó là phản hồi duy nhất trong khoảng 21–27/09 được cả bộ so sánh ghi nhận. Thời gian tới phản hồi đủ tuổi đầu tiên của A là 4,062 giây, B là 4,009 giây.
- **B thấy riêng 12 đích** gồm #112, #120, #121, #122, #124, #125, #128, #134, #135, #141, #145, #246. Bài sớm nhất ngày 20/07, muộn nhất trong phần riêng ngày 17/09. Hai phản hồi ngày 30/08 và 17/09 cùng trỏ tới #134. Cả 13 đích B tìm ra đều đã được nhập trước ngày 26/12.
- **C chỉ tới bài ngày 26–27/12**, bỏ qua cả 12 bài vì quá mới. C chưa có cơ hội so trên cùng vùng ngày. Tín hiệu tải thêm của X và khả năng cuộn ở tab nền chưa tách được. Không quy 13 đích C chưa thấy cho chất lượng chỉ mục.
- **Bài gốc ở #141** được tách riêng. B đọc 5 ID trong 4,383 giây. Ba bài có ngày địa phương 28/09 vẫn xuất hiện khi đặt `until:2026-09-28`. Bộ lọc cục bộ loại ba bài đó, chỉ giữ hai bài 27/09. Một bài chứa #162. A chưa chạy, C nhường tab trước khi đọc được bài. Không có phép so sánh bài gốc hợp lệ.

## Đáp án độc lập và giới hạn

Trước khi chạy đã đóng băng 1.724 ID đủ tuổi từ `x_seen`, trong đó 95 ID từng có `knownOnly`. Nhãn này chỉ xác nhận link đã biết tại thời điểm cũ. Không có bảng ánh xạ chính xác mọi ID sang từng đích trong dữ liệu cũ.

- **Đối chiếu lịch sử.** Sau phiên, lọc 95 ID bằng lịch sử #95–139, giữ đúng lượt tìm `referral` trong phản hồi, đọc xong và từng thấy link đã biết. Có [6 ID phù hợp](./bao-cao/phan-hoi-chuan.csv). A tìm lại ngày 25/09, B tìm lại 25/09 và 20/07, C chưa thấy ID nào. Cả ba chưa thấy bốn ID ngày 23/04, 24/04, 01/06 và 30/06. Bốn ngày đó đều sớm hơn mốc B cuộn tới. Chỉ 1/6 thuộc khoảng tìm của A và A thấy đúng ID đó. Không coi 6 bài này là toàn bộ X hay mặc định cả 6 còn công khai.
- **Đối chiếu trực tiếp.** Đã chọn trước 8 bài để mở trực tiếp, xác minh được 1. Ngày 27/09, #162 khớp cả ID bài và đích khi mở riêng ở #140 và khi tìm bài gốc ở #141. Đây là bài gốc. Không tính nó là phản hồi mà A/B/C bỏ sót. Bảy bài khác chưa đủ bằng chứng kiểm tra lại trực tiếp. Không đủ cơ sở ước lượng độ phủ toàn nền tảng.

## Nguồn, thời gian, tuổi và mức độ lan truyền

Dùng dữ liệu V3 đến #139. Mẫu chỉ gồm `fresh=1` có kết quả trong phiên, bỏ kết quả `archived`. Ngày đăng trong kho có thể đổi nếu gặp lại cùng mã ở bài cũ hơn. Nhóm khác loại nhãn nhập tay và đã dán vì không xác định được nền tảng.

| Cách lọc | X | Ngoài X |
|---|---:|---:|
| Trong khoảng ngày 27/03–27/09 | 11/144 | 0/166 |
| Trong đó bài tháng 6–8 | 11/113 | 0/107 |
| Cùng ngày đăng, cùng ngày kiểm tra, cùng Chrome riêng, 7 ngày đăng chung | 2/11 | 0/9 |
| Bỏ #104 rồi ghép lại theo cả ba điều kiện | 0/3 | 0/3 |

Thời gian trên [20 hàng ghép được](./bao-cao/cung-ngay.csv) lấy từ sự kiện kiểm tra trong đúng phiên. Với từng cặp cùng ngày đăng, X đều được kiểm tra sớm hơn từ 4 giờ 20 phút đến 7 giờ 38 phút. Hai thành công đều ở #104. Thời điểm, thứ tự phát hiện và cách người chọn bài còn lẫn với hiệu ứng nền tảng. Không suy ra Threads hoặc Facebook ít vé từ các hàng không có nguồn gốc.

Trong 14 phản hồi đủ tuổi của bộ đầu, 13 hiển thị 0 lượt đăng lại, 1 hiển thị 1. Không thu được số lượt xem. Một đích xuất hiện trong hai phản hồi. Cả 14 ID đã gặp trước đó. Dữ liệu này trực tiếp bác bỏ giả định rằng ít lượt đăng lại đồng nghĩa với mã chưa có trong kho. Chưa đủ để kết luận ảnh hưởng tới tỷ lệ áp dụng.

## Kiểm tra Guest Pass

Không có ứng viên mới để mở Claude trong #140–141. Phần dưới là kiểm chứng lại [bằng chứng DevTools đã lưu của #128](../../kiem-chung-link-x-123/thu-nghiem-128/KET-QUA.md) và thử bộ phân loại bằng dữ liệu tạm. Không tính vào mục tiêu.

| Tín hiệu Network | Trang đích | Xử lý |
|---|---|---|
| Đúng Guest Pass, mã khớp, `is_valid: false` · 10 mẫu | Không khả dụng | Không hợp lệ lúc kiểm tra. Không biết lý do |
| `claude_invite_contest`, mã khớp, `is_valid: true` · 4 mẫu | Chuyển đến đăng nhập | Tách cuộc thi, không tính vé Pro |
| Phản hồi `null` · 2 mẫu | Không khả dụng | Chưa có bản ghi trả về. Chưa đủ để kết luận mã bịa |
| Chỉ thấy trang đăng nhập, không có bằng chứng loại trừ | `/login` | Giữ `login`. Mã hợp lệ đơn thuần chưa xác nhận áp dụng |
| Xác nhận đúng loại, đúng đích và trang báo áp dụng trong phiên mới | Đã áp dụng | Chỉ tính một lần, có giờ kiểm tra và `fresh=1`, `queue.result='ok'` |

## Dữ liệu và kiểm chứng

- [Từng lượt, thời lượng, HTTP và ngắt tab](./bao-cao/tat-ca-luot.csv) · [Bài và phản hồi đủ tuổi theo lượt](./bao-cao/tat-ca-bai.csv) · [Đích theo cách tìm ở #140](./bao-cao/dich.csv) · [Đích tìm riêng ở #141](./bao-cao/dich-141.csv).
- [Danh sách 95 ID đối chứng ban đầu](./bao-cao/doi-chung.csv) · [Sáu phản hồi lịch sử cùng truy vấn](./bao-cao/phan-hoi-chuan.csv) · [Nhóm so theo thời gian](./bao-cao/cung-ngay.csv). Tiền tố `X-` giữ nguyên độ chính xác ID dài khi đọc bằng bảng tính. `D` là mở đối chứng trực tiếp. `not_seen_by` chỉ nghĩa là không quan sát được trong lượt đã đọc.
- Từ thư mục gốc của repo chạy `python -X utf8 -B claude-invite/thu-nghiem-x-abc/measure.py --export` và `python -X utf8 -B claude-invite/thu-nghiem-x-abc/baseline.py` để tính lại bằng tệp cục bộ và SQLite. Hai lệnh này không tìm online. `measure.py` dùng tệp của #140–141 trong thư mục dữ liệu Kho vé V3 và đối chiếu bí danh hiện có.
- Đã chạy `claude-invite/tests/referral_test.py` với kho tạm và `kiem-chung-link-x-123/thu-nghiem-128/audit.py` với bằng chứng đã lưu. Không sử dụng cookie xuất ra, không kích hoạt ưu đãi, không lập lịch hay thay đổi tính năng ứng dụng chính.
