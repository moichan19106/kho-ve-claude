# Thử nghiệm trình duyệt độc lập cho Kho vé Claude

**Bàn giao ngày 25/12/2026 · Dừng ở bước 2 của [kế hoạch kiến trúc](../KE-HOACH-KIEN-TRUC.md).** Bản chạy thực tế vẫn là 3.3.3. Thư mục này chưa nối vào extension, nút Tìm vé, CLI hay SQLite đang dùng.

## Kết quả đo

| Hạng mục | Bằng chứng | Giới hạn |
| --- | --- | --- |
| Mốc đối chứng | Đã sao lưu mã và SQLite, kiểm tra toàn vẹn 486 vé, 946 địa chỉ và 44 phiên. Sau khi giải nén 3.3.3 và đọc bản sao, so sánh hai chiều từng bảng đều khớp. | Chưa có di chuyển dữ liệu phiên bản mới để kiểm tra hoàn tác sau nâng cấp. |
| #19 | Bộ đọc đưa 81 lượt qua lọc. Cộng 15 và 16 do agent bổ sung được 112. Kho loại hoặc gộp 71, còn 41 mới, 1 từng áp dụng. | Kích thước hai lô lấy từ nhật ký. SQLite cũ không tự phân biệt hai lô. |
| #27 | Đọc lại lịch sử trước phiên nhận ra 21 ID từng gặp, 4 ID lần đầu. Trong 45 lượt qua lọc không có đích mới. | Đây là kiểm chứng dữ liệu đầu vào, chưa sửa bộ nhớ của tiện ích. |
| Trình duyệt tìm | Chromium cục bộ đã thực hiện bấm, nhập, gửi, chọn Mới nhất, đọc bài, bấm vào bài, mở phản hồi, quay lại và khôi phục vị trí. Thử thiếu ô, truy vấn sai, rỗng, không hiện bài, đăng nhập, 403, 429, xác minh và hủy. | Tình huống cục bộ dùng trang thử do Playwright phục vụ. Không chứng minh giao diện X thật hoạt động. |
| Bộ kiểm tra | Bộ thử headless với máy chủ HTTPS cục bộ đã qua các tình huống thông báo áp dụng, hết, chuyển hướng, đăng nhập, xác minh và giới hạn. | Chưa nối bộ kiểm tra với mẫu đọc X. Chưa kiểm tra vé thật bằng mẫu. |
| Windows | Lần chạy lại bộ thử tìm có 146 lần lấy mẫu, bộ kiểm tra có 350. Không thấy cửa sổ con hiển thị hay chiếm quyền nhập. | Chỉ lấy mẫu. Bộ theo dõi đếm thay đổi con trỏ và clipboard toàn hệ thống, không đọc nội dung và không quy thay đổi cho một tiến trình. Không chứng nhận tuyệt đối không can thiệp. |
| Truy cập X | Mở Khám phá trong hồ sơ riêng gặp HTTP 403 trước bước bấm ô tìm. 0 bài, 0 link, không tạo job. | Lần đo đầu chưa ghi loại tài nguyên. Không kết luận CAPTCHA, tình trạng tài khoản hoặc nguyên nhân khác. Mẫu đã bổ sung trường loại tài nguyên và tên miền để chẩn đoán về sau. |

**Giữ trạng thái dừng.** Mẫu đã ghi nguyên nhân vào `%LOCALAPPDATA%\ClaudeInviteCheck\Experiment\attention.json`. Khi có tệp này mẫu dừng trước khi tạo trình duyệt. Không xóa dấu dừng để chạy lại. Không tự chuyển hồ sơ, proxy hoặc trình duyệt khác để thử X. Đây là cờ của mẫu riêng, không điều khiển 3.3.3. Không mở Chrome người dùng để xử lý thay. Chưa có phiên tìm thật 15 phút của mẫu.

## Điều phối theo Google Flow của CapCraft

Đã thử cục bộ bằng Google Chrome có giao diện trên Windows. Bản mẫu dùng [flow_host.py](flow_host.py) và [lane.py](lane.py). Đối chiếu nhánh mã đang dùng tại `crates/capcraft-flow/src`. Mục ảnh và clip trong DEVELOPMENT.md còn mô tả thu nhỏ và mô phỏng focus. Đường chạy hiện tại trong mã giữ cửa sổ hoạt động và có thể khôi phục khi bị thu nhỏ.

| Mã CapCraft tham chiếu | Quyết định trong mẫu Kho vé |
| --- | --- |
| `playwright.rs`, `chrome_flow/lane.rs` | Mỗi hồ sơ có khóa độc quyền và một hàng đợi. Các bên có thể gửi lệnh cùng lúc. Một tác nhân duy nhất điều khiển một tab. Gộp lệnh trùng trong phiên. Không sao chép hạn mức tạo ảnh hoặc số tác vụ đồng thời của Flow. |
| `browser.rs`, `cdp/tab.rs` | Mở Chrome có giao diện bằng hồ sơ thử riêng, xác nhận cửa sổ thuộc PID đã tạo, kiểm tra cổng DevTools trên loopback thuộc PID đó. Playwright điều khiển qua CDP, không điều khiển chuột hoặc bàn phím toàn máy. |
| `chrome_flow/lane.rs` | Chỉ chuyển truy vấn sau khi bên nhận xác nhận lô đã đọc. Hết hạn hoặc từ chối lô thì không ghi hoàn tất. Khi gặp giới hạn, ghi lý do dừng theo hồ sơ. Trả lệnh chưa gửi với trạng thái `held_back` để bên điều phối giữ công việc. |
| `chrome_flow/page.rs` | Bấm ô tìm, nhập, gửi, chọn Mới nhất, xác nhận và mở phản hồi qua giao diện. Sau khi quay lại, kiểm tra truy vấn, bộ lọc và vị trí. Không chờ sự kiện tải lại khi Chrome phục hồi trang từ bộ nhớ. |

**Cách ly màn hình.** Kho vé đặt Chrome thử trên desktop Win32 riêng ngay từ khi khởi động. Không chuyển desktop đang nhận nhập liệu. Trong phép thử, trang báo `visible` trên desktop thử. Windows không ghi nhận cửa sổ con hiển thị hoặc giành quyền nhập ở desktop cá nhân trong 91 lần lấy mẫu. Bộ đếm con trỏ ghi nhận thay đổi toàn hệ thống, không xác định nguồn. Không mở hay kết nối hồ sơ Chrome của CapCraft hoặc của người dùng.

**Phép thử đã qua.** Sáu lệnh gửi cùng lúc gồm một cặp trùng, một truy vấn rỗng, một truy vấn có kết quả khác, một lỗi 403 giả lập và một lệnh phải giữ lại. Một tab chỉ mở Khám phá một lần. Lệnh trùng nhận cùng kết quả. Hồ sơ bị chặn từ chối khởi động lại trước khi mở Chrome. Đã thử hủy lệnh khi đang tải, giải phóng khóa và đóng đúng tiến trình thuộc phép thử.

**Giới hạn.** Đây là bộ thử cục bộ. Hồ sơ Chrome tạm tồn tại trong một phiên và được dọn khi kết thúc. Hàm nhận lô đang thử bằng bộ nhớ, chưa ghi SQLite. Việc đăng nhập, dùng lại hồ sơ thật sau khi tắt ứng dụng, khôi phục hàng đợi qua khởi động lại và hiệu quả trên X chưa được nghiệm thu. Không bật chế độ trực tuyến của bộ thử. Không dùng thử nghiệm để xử lý hoặc bỏ qua 403.

Chỉ đánh giá lại X khi vấn đề truy cập đã được giải quyết hợp lệ và có yêu cầu thử. Chỉ chuyển sang tích hợp D–H sau khi A–C đạt theo kế hoạch. Không coi việc chạy được trình duyệt giao diện là bằng chứng X cấp quyền truy cập.

## Kiểm thử không truy cập X

Chạy từ thư mục `claude-invite` với Python 3.12, Playwright, Chromium, Google Chrome và psutil trên Windows. Bộ thử dùng hồ sơ tạm riêng, chặn phân giải tên ra mạng và phục vụ trang thử bằng route cục bộ.

```powershell
python -B tests/flow_lane_test.py
python -B tests/isolation_test.py
python -B tests/headless.py
$backup = Join-Path $env:LOCALAPPDATA 'ClaudeInviteCheck\Backups\before-isolation-20261225-052436\tickets.sqlite3'
python -B tests/replay_baseline.py $backup
```

Bản sao và hồ sơ chỉ ở máy cục bộ. Không đưa vào ZIP phát hành hay chia sẻ ra ngoài. Thư mục con `tmplw1gnpdd` trong bản sao lưu trên máy này là bản giải nén thử khôi phục có dữ liệu riêng tư. Không dùng nó thay kho đang hoạt động.
