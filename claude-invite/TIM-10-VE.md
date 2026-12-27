# Tìm 10 vé mới

Mở [Tim-10-ve.cmd](./Tim-10-ve.cmd) từ thư mục Kho vé Claude. Tệp chạy một lần, dùng Chrome riêng để kiểm tra. Trên máy này, tiện ích Vé Claude đã được cài cho hai hồ sơ. Công cụ dùng hồ sơ chính và yêu cầu hồ sơ phụ `Profile 25` đọc các khoảng ngày khác trên X. Nếu kho đang có một phiên, công cụ giữ nguyên phiên đó.

Trong **Kho vé Claude**, theo dõi **Mục tiêu** và chi tiết theo nguồn. Khi có vé áp dụng, tìm số vé rồi chọn **Chép**. Trạng thái có thể đổi sau khi kiểm tra. Công cụ không đăng nhập hay nhận ưu đãi.

## Cách tính

- Mốc mặc định của tệp chạy là một tháng lịch từ ngày bắt đầu. Ví dụ phiên bắt đầu 26/12/2026 lấy bài và phản hồi có ngày riêng đến hết 26/11/2026. Không suy ngày phản hồi từ bài gốc.
- X giữ bước phân giải link rút gọn. Các bộ đọc bổ sung chỉ gửi URL Claude trực tiếp sau khi tách tham số chuyển hướng được hỗ trợ. Kho xét bí danh, vé đã có, vé lưu trữ và các lô gửi đồng thời trước khi mở trình kiểm tra.
- Chỉ đếm vé mới của chính phiên, có thông báo áp dụng cho đúng đích và thời gian kiểm tra trong phiên. Không đếm HTTP 200, màn hình đăng nhập, vé chờ từ lần trước hay kết quả cũ.
- Từ 3.3.8, X ưu tiên phản hồi có URL trực tiếp. Kho ghi riêng mã cuộc thi, phản hồi `null` và mã Guest Pass hợp lệ. Chỉ tăng mục tiêu khi trang xác nhận đã áp dụng. Chrome riêng có thể hiện DevTools trong lúc đọc phản hồi.
- Phiên dừng ở vé mới thứ 10. Các vé chưa kiểm tra giữ trạng thái chờ. Phiên cũng có thể kết thúc khi hết nội dung, hết thời gian tối đa 240 phút của Kho vé hoặc khi bạn dừng. Không tự tạo lịch chạy tiếp. Số vé thực tế phụ thuộc vào kết quả từ Claude.

## Nguồn và giới hạn

X chạy trong tab nền của tiện ích. Chrome không hiện cửa sổ khi tìm trên Bing và đọc bài R10. Công cụ còn thử API công khai của Hacker News, Lemmy và Reddit. Không cần cookie hoặc khóa tài khoản. Các nguồn khác có thể được bổ sung bằng dữ liệu đã đối chiếu ngày. Địa chỉ hiện trong kết quả tìm kiếm có thể bị rút ngắn, trang có thể tải thiếu hoặc chỉ hiện đăng nhập. Không thể suy ra số link còn thiếu từ tổng số trang đã đọc.

Tệp chạy còn tìm trong bản xem trước công khai của các kênh Telegram ở [kenh-cong-khai.txt](./kenh-cong-khai.txt). Có thể thêm hoặc xóa kênh, mỗi dòng một tên. Không dùng liên kết mời vào nhóm, tài khoản hay lịch sử chat. Chỉ đọc tin có ngày riêng trong kết quả tìm kiếm công khai. Tin yêu cầu đăng nhập hoặc thiếu ngày có thể bị bỏ sót. Khi chạy từ dòng lệnh, thêm `--telegram-list kenh-cong-khai.txt` để dùng cùng danh sách.

Dùng **Dừng** trong Kho vé hoặc Ctrl+C trong cửa sổ công cụ. Khi nguồn báo giới hạn, không mở lại nguồn đó để thử vượt giới hạn. Nếu X dừng đọc nhưng bộ thu web còn hoạt động, kho tiếp tục kiểm tra các nguồn còn lại. Nếu Claude yêu cầu xác minh hoặc giới hạn thì giữ phiên tạm dừng. Giữ bảng Kho vé mở để tiện ích tiếp tục xử lý hàng đợi.

## Dòng lệnh

Chạy từ thư mục `claude-invite`. Máy cần Chrome, Python, Playwright, PowerShell 7 và tiện ích đã đăng ký với Kho vé.

```powershell
python -X utf8 -B native/manage.py brief
python -X utf8 -B native/hunt.py --help
```

Chọn một lệnh khởi chạy phù hợp. Tùy chọn `--web-only` dành cho trường hợp X đã báo giới hạn.

```powershell
python -X utf8 -u -B native/hunt.py --goal 10 --months 1 --profile "Profile 25"
python -X utf8 -u -B native/hunt.py --goal 10 --months 1 --web-only
```

Dùng `--seed` nhiều lần để ưu tiên trang chuyên mục hoặc chủ đề công khai trên www.r10.net. Dùng `--job` với mã phiên tìm đa nguồn để gắn bộ thu khi chưa có bộ thu đang chạy. Để bổ sung dữ liệu cho phiên đang chạy, dùng `--job N --reddit-json` với JSON bài và bình luận Reddit qua đầu vào chuẩn, hoặc `--job N --feed R10` với mảng JSON có hai trường `url` và `date` theo dạng YYYY-MM-DD. Chỉ gửi bản ghi từ bài công khai đã xác nhận ngày. Không đưa link vào dòng lệnh.

## Kiểm thử cục bộ

```powershell
python -X utf8 -B tests/hunt_test.py
python -X utf8 -B tests/redirect_test.py ../kiem-chung-link-x-123/replay.py
node --test tests/core.test.js tests/scan.test.js tests/runner.test.js
```

Các kiểm thử dùng dữ liệu giả và kho tạm. Chúng kiểm tra ranh giới ngày, nội dung trích dẫn, phân giải, loại trùng và dừng đúng mục tiêu. Chỉ kết quả từ phiên thật mới xác nhận tình trạng của từng vé.
