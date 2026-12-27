# Kho vé Claude

Ứng dụng Windows và tiện ích Chrome để quản lý lời mời Claude, gộp các đường dẫn trùng đích và kiểm tra trạng thái từng lời mời. Kho SQLite được lưu trên máy của bạn.

![Giao diện Kho vé Claude với dữ liệu minh họa](./claude-invite/preview.png)

## Cài bản V3

Bạn cần Windows, Chrome 120 trở lên, Python 3.12, PowerShell 7 và Microsoft Edge WebView2 Runtime.

1. Tải mã nguồn vào thư mục cố định. Mở `chrome://extensions`, bật **Chế độ dành cho nhà phát triển** và chọn **Tải tiện ích đã giải nén**.
2. Chọn thư mục [claude-invite/extension](./claude-invite/extension) và chép ID tiện ích.
3. Từ thư mục gốc của repo, chạy lệnh sau trong PowerShell 7 rồi dán ID khi được hỏi.

```powershell
.\claude-invite\install.ps1
```

4. Mở tiện ích, kiểm tra trạng thái **Đã nối với kho** rồi dùng lối tắt **Kho vé Claude** trên Desktop.

Xem [hướng dẫn sử dụng và gỡ cài đặt](./claude-invite/README.md). Nếu dùng [tệp chạy cho hai hồ sơ](./claude-invite/TIM-10-VE.md), hãy kiểm tra tên thư mục hồ sơ phụ trong `Tim-10-ve.cmd`. Bản mẫu dùng `Profile 25`.

## Thành phần

| Thư mục | Nội dung |
| --- | --- |
| [claude-invite](./claude-invite) | Bản V3, tiện ích Chrome, ứng dụng desktop, công cụ dòng lệnh và kiểm thử |
| [claude-invite-standalone](./claude-invite-standalone/README.md) | Bản thử nghiệm dùng hồ sơ trình duyệt và kho riêng |
| [Thử nghiệm tìm kiếm trên X](./claude-invite/thu-nghiem-x-abc/KET-QUA.md) | So sánh cách lọc ngày và đối chiếu bài, phản hồi, đích vé |
| [Kiểm chứng trạng thái](./kiem-chung-link-x-123/thu-nghiem-128/KET-QUA.md) | So sánh dữ liệu Network với thông báo trên giao diện |
| [Phân tích kết quả](./claude-invite/kiem-chung-139/CHIEN-LUOC.md) | Phương pháp đo độ phủ và nhận diện loại lời mời |

## Đọc kết quả và bảo vệ dữ liệu

Cờ hợp lệ của mã, thông báo **Đã áp dụng** trên trang và việc nhận ưu đãi vào tài khoản là các bước khác nhau. Trạng thái có thể thay đổi sau khi kiểm tra. Chỉ sử dụng nội dung và lời mời bạn được phép truy cập.

Các [bảng kết quả](./claude-invite/thu-nghiem-x-abc/bao-cao) dùng cùng một mã thay thế cho mỗi ID bài X để có thể so sánh xuyên suốt các phiên. Số vé trong báo cáo là chỉ số nội bộ. Dữ liệu SQLite, mã lời mời thật, cookie, hồ sơ trình duyệt, nhật ký trò chuyện và bản ghi Network gốc được giữ ngoài Git. Các công cụ đối chiếu lịch sử cần bộ dữ liệu cục bộ tương ứng.

## Kiểm thử ngoại tuyến

Từ thư mục gốc, dùng Node.js để kiểm tra bộ đọc và logic xử lý bằng dữ liệu mô phỏng.

```powershell
node --test claude-invite/tests/core.test.js claude-invite/tests/runner.test.js claude-invite/tests/reply_first.test.js claude-invite/tests/scan.test.js claude-invite/thu-nghiem-x-abc/test_search.js claude-invite-standalone/tests/core.test.js
```
