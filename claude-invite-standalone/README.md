# Kho vé Claude · Trình duyệt riêng

**Bản thử cho Windows · 25/12/2026.** Bản này chạy song song với bản 3.3.3. Phiên #45 đã đọc được X thật và người dùng đã dừng phiên. Phiên mới chỉ tìm X khi bộ kiểm tra vé sẵn sàng. Mở ứng dụng chỉ mở bảng điều khiển. Nếu bảng đang mở từ trước khi cập nhật, đóng và mở lại để nhận bản sửa.

## Mở trên máy đã cài

Nhấp đúp **Kho vé Claude - Trình duyệt riêng** trên Desktop hoặc tìm tên này trong menu Start. Biểu tượng **Kho vé Claude** vẫn mở bản cũ. Nếu bị mất lối tắt, chạy `.\install.ps1 -ShortcutsOnly` trong thư mục đã cài. Cũng có thể mở trực tiếp từ PowerShell.

```powershell
.\.venv\Scripts\pythonw.exe -B .\Kho-ve-rieng.pyw
```

Lần đầu mở bảng hoặc dùng lệnh khởi tạo, ứng dụng sao chép kho V3 bằng SQLite Backup và kiểm tra tính toàn vẹn. Nếu phiên cuối V3 chưa kết thúc, ứng dụng giữ nguyên V3 và chờ. Nếu máy chưa có V3, ứng dụng tạo kho trống. Hai kho **không tự đồng bộ**. Mở bản riêng lần nữa sẽ dùng lại kho riêng.

- Kho riêng nằm tại `%LOCALAPPDATA%\ClaudeInviteCheck\Standalone`. Cơ sở dữ liệu, hồ sơ `Chrome-X` và tệp xuất chứa dữ liệu riêng tư. Gói ZIP chỉ chứa mã, giao diện, biểu tượng, hướng dẫn và bài thử.
- Để quay về bản cũ, dừng phiên riêng nếu có rồi mở **Kho vé Claude** cũ. Giữ thư mục Standalone để bảo toàn thay đổi sau khi sao chép. Không ghi đè kho V3 bằng cơ sở dữ liệu riêng.

## Cài từ ZIP trên máy Windows

Giải nén trước khi chạy. Cần Python 3.12 trở lên với lệnh `python`, Chrome tại `%ProgramFiles%\Google\Chrome\Application\chrome.exe`, Microsoft Edge WebView2 và kết nối tải thư viện. Đã thử với Python 3.12. Trong PowerShell tại thư mục chứa tệp cài, chạy

```powershell
.\install.ps1
```

Trình cài tạo `.venv`, cài Chromium của Playwright và thêm lối tắt trên Desktop và trong menu Start. Dùng `-Shortcut:$false` nếu muốn bỏ qua cả hai lối tắt. Trình cài không tự tìm vé hay mở hồ sơ X.

## Điều khiển

1. Xem cảnh báo nguồn trên màn hình chính. Khi gặp hạn chế, chỉ bấm **Xác nhận đã xử lý** nếu đã kiểm tra rằng nguồn cho truy cập lại. Xác nhận không tự chạy lại. Đừng xóa tệp cảnh báo hoặc tự đổi IP.
2. Khi cần đăng nhập X và nguồn cho phép, chọn **Tìm vé mới → Mở hồ sơ X để đăng nhập**. Chỉ thao tác này mở cửa sổ đăng nhập trên desktop chính. Tự hoàn tất rồi đóng cửa sổ đó trước khi bắt đầu. Không dùng Chrome cá nhân cho bước này.
3. Chọn thời lượng, tuổi bài và **Bắt đầu**. Mặc định tìm bài từ 3 tháng tuổi, chia khoảng 14 ngày, tìm riêng bài gốc và phản hồi. Trình đọc bấm ô tìm, nhập, gửi, xác nhận Mới nhất, mở bài và quay lại trong Chrome ở desktop riêng. Mỗi vé được kiểm tra bằng một cửa sổ **Chrome ẩn danh** mới trên desktop cách ly. Ứng dụng kiểm tra chế độ ẩn danh trước khi gửi link. Hồ sơ đăng nhập X vẫn riêng biệt.
4. Có thể đóng bảng khi đang chạy. Mở lại để **Tạm dừng**, **Tiếp tục** hoặc **Dừng**. Khi tiếp tục, khoảng đọc dở có thể được đọc lại từ đầu. Kho giữ kết quả đã ghi và chống trùng. Nếu t.co bị giới hạn, link rút gọn còn chờ, link Claude trực tiếp vẫn được kiểm tra nếu nguồn của chúng cho phép.
5. **Lịch sử** tách vé mới và vé cũ kiểm tra lại. Bản riêng chỉ báo áp dụng khi nhận diện thông báo áp dụng, gói Pro và thời hạn một tuần. Trạng thái cũ nhập từ V3 giữ nguyên. Kết quả chỉ phản ánh thời điểm kiểm tra. Công cụ không bấm nhận ưu đãi.
6. Khi Claude từ chối truy cập với HTTP 403, ứng dụng giữ vé đang chờ và dừng tìm X. Trang vé có thể hiện thông báo ngay cả khi yêu cầu kiểm tra mã bị từ chối. Trong trường hợp đó ứng dụng không ghi vé đã áp dụng hay hết hiệu lực. Ứng dụng chỉ xác nhận kết quả trên đúng trang vé đã tải thành công, sau khi yêu cầu kiểm tra mã kết thúc và thông báo đã ổn định.
7. Nếu có nút **Xác minh vé**, nhấn để mở cửa sổ Chrome ẩn danh trên desktop chính. Chỉ hoàn thành yêu cầu xác minh nếu trang hiển thị. Không cần đăng nhập hay nhận ưu đãi. Giữ trang mở để ứng dụng đọc kết quả ngay cả khi không thấy yêu cầu xác minh. Nếu đóng cửa sổ trước khi có kết quả hoặc sau 3 phút vẫn chưa xác nhận được, ứng dụng giữ nguyên cảnh báo.
8. Sau khi xác nhận được thông báo của Claude, ứng dụng ghi kết quả vé. Phiên tìm đã dừng không tự chạy lại. Để chỉ kiểm tra link đang chờ, chọn **Kiểm tra lại kho → Chỉ link đang chờ kiểm tra**.

### Dừng khi có một vé mới

Chọn **Tìm vé mới → Thời gian → Đến vé mới đầu tiên**. Ứng dụng tìm trong các khoảng ngày đã chọn, không đặt đồng hồ đếm ngược. Phiên kết thúc ngay khi kho xác nhận một vé X mới có thông báo đã áp dụng Claude Pro 7 ngày. Trước khi tính vé mới, ứng dụng đối chiếu cả bí danh trong V3 ở chế độ chỉ đọc nếu kho đó còn trên máy. Vé đã có, vé đã lưu trữ và kết quả chưa rõ không đạt mục tiêu. Các link còn chờ vẫn nằm trong kho. Khi hết khoảng tìm hoặc gặp cảnh báo, xem lý do trong lịch sử.

### Cách đọc số phản hồi

Ứng dụng đối chiếu số phản hồi trực tiếp với số hiển thị trên X. Phản hồi lồng vẫn được đọc và lấy link, nhưng được đếm riêng. Nếu chưa xác định được bài cha, bộ đọc ghi nhận mục chưa rõ và không đánh dấu bài đã đọc đủ. Dữ liệu này chỉ có ở các lượt mới. Báo cáo cũ giữ nguyên.

Nếu bài di chuyển, bộ đọc kiểm tra lại truy vấn và bộ lọc Mới nhất trước khi tiếp tục. Bài lỗi vẫn được đánh dấu chưa đọc đủ. Với thẻ t.co đã hiện trên bài, ứng dụng ghép ID bài và link rút gọn với địa chỉ Claude do chính trang X tải, rồi đối chiếu trong kho.

## Kiểm tra cục bộ

Cần thêm Node.js có trình chạy `node --test`. Chạy từ thư mục chứa tệp cài.

```powershell
.\install.ps1 -WithTests
.\.venv\Scripts\python.exe -B tests/run.py
```

Các bài thử dùng trang giả lập, máy chủ HTTPS vòng lặp và kho tạm. Để đối chiếu thêm phiên #19, #27 và việc chuyển kho, thêm `--backup` cùng đường dẫn bản sao SQLite độc lập có lịch sử tương ứng. Không dùng tệp dữ liệu đang ghi WAL làm bản sao. Xem [hướng dẫn tiếp quản](HUONG-DAN-AGENT.md) để đọc trạng thái và giới hạn kiểm chứng.
