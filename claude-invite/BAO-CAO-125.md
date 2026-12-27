# Thử nghiệm tìm vé đa nguồn #125

Ngày 26/12/2026, giờ Việt Nam. Kho dùng Chrome riêng để kiểm tra từng đích mới. Không đăng nhập, kích hoạt ưu đãi hay thay đổi VPN. Báo cáo chỉ ghi số liệu tổng hợp.

## Quan sát trước khi thay đổi mã

Chrome 159 qua DevTools Protocol trên hồ sơ thử tách biệt ghi trạng thái tài liệu, số bài có ngày và số link. Hai hồ sơ Chrome đang dùng không mở cổng DevTools. Với hai hồ sơ này, tiện ích theo dõi webRequest và DOM của các tab nền. Thử trước phiên trên hai khoảng 7 ngày riêng cho thấy Default có 2 bài có ngày, một tài khoản X báo lỗi trang dù SearchTimeline trả 200. Không dùng hai truy vấn khác nhau để kết luận nguyên nhân lỗi nằm ở tài khoản.

| Kênh | Quan sát thực tế |
|---|---|
| Thanh tìm kiếm Bing | Nhập truy vấn URL giới hạn Reddit và ngày. 10 kết quả, 0 kết quả có chuỗi URL mục tiêu trong phần hiển thị. |
| Google | Trả 429 và cảnh báo lưu lượng bất thường. Đã dừng. |
| DuckDuckGo | Chưa xác nhận được kết quả phù hợp trong DOM. |
| Reddit | Tìm bình luận bị hết thời gian chờ. Công cụ tìm web thấy bài nhưng thiếu ngày chính xác của từng phản hồi để nhập. |
| Facebook | Chrome thử trả 404, yêu cầu trên Default bị ngắt. |
| Bluesky | Trang chưa tải xong, API không kết nối được. |
| Threads, DEV | Có HTTP 200, chưa thấy bài kèm thời gian đủ để nhập. |
| Mastodon, Stack Exchange | Không có kết quả đủ điều kiện trong những phản hồi API đã thử. |
| Hacker News | Có đích trong URL bài và nội dung bình luận. Đã đối chiếu trường ngày tạo của từng bản ghi. |
| GitHub | Tìm nội dung bài công khai. Dừng sau HTTP 403 khi phân trang nhóm /ref/. |
| Lemmy | Tìm qua API công khai trong lúc phiên đang chạy. 10 đích khác nhau từ truy vấn đầu, trong đó 1 đích lưu trữ. |

Không gửi yêu cầu tính phí tới API kho lưu trữ X. Không có thông tin xác thực API X hoặc Reddit được cấu hình cho lần thử. Không suy ra nguồn không có vé chỉ từ trang lỗi, chưa tải đủ hoặc kết quả tìm kiếm trống.

## Kết quả đối chiếu

Phiên #125 bắt đầu lúc 20:43:16, kết thúc lúc 20:49:16, đủ 360 giây. 13 hàng có fresh=1 trong hàng đợi, tất cả có giờ kiểm tra trong phiên, trạng thái trong kho và hàng đợi trùng nhau. Cả 13 dùng đường dẫn /referral/. Không có hàng nào có state=ok.

| Nguồn | Đích mới | Không khả dụng | Chỉ đăng nhập | Đã áp dụng |
|---|---:|---:|---:|---:|
| X | 0 | 0 | 0 | 0 |
| Lemmy | 9 | 9 | 0 | 0 |
| Hacker News | 2 | 1 | 1 | 0 |
| GitHub | 2 | 2 | 0 | 0 |
| **Tổng** | **13** | **12** | **1** | **0** |

Các lượt gọi API lặp lại để đối chứng có thể tính thêm vào số lần gặp link cũ. Bảng trên đếm đích mới theo hàng đợi. Không có vé chờ kiểm tra. Lần chạy này bổ sung bộ đọc Lemmy khi phiên đã bắt đầu, sau bước phân tích mạng của Lemmy. Các số liệu Lemmy đã đối chiếu trực tiếp với queue và tickets.

### Độ phủ X

- Default đọc 49 mục, phát hiện 43 lượt link. Tiện ích bỏ qua 38 lượt đã có và 5 lượt lặp. Không còn lượt chuyển vào kho. Trường gap của X để trống vì không có lô gửi.
- 23 lượt tìm có 10 lượt đọc được và 13 lượt trang báo không có kết quả. Gồm 8 lượt tìm bài gốc /referral/, 4 lượt tìm phản hồi /referral/, 2 lượt /ref/, 8 lượt guest pass và 1 lượt tìm cụm từ khác. Lịch đã đổi ưu tiên 8 lần. Có 12 khoảng một ngày, 10 khoảng ba ngày và một khoảng hai ngày ở biên. Khoảng 7 ngày đã dùng ở bước chẩn đoán trước phiên.
- Cả 7 lượt mở trang bình luận đều chỉ đọc được một phần. Tổng số phản hồi hiển thị trên các bài là 35, bộ đọc quan sát được 0 phản hồi trong các trang đó. Khi hết giờ còn 22 bài trong danh sách chờ đọc. Không biết trong phần chưa đọc có bao nhiêu vé.
- một tài khoản X dừng sau 3 lỗi giao diện, mỗi lượt đều ghi SearchTimeline 200 và 0 bài. Default vẫn tiếp tục. Không có bằng chứng xác định vì sao hai hồ sơ khác nhau.

### Kết luận

Ưu tiên gom URL trực tiếp, đặc biệt từ bài và bình luận công khai Lemmy, đối chiếu ngày và kho chung trước khi mở Chrome. Trên X, ưu tiên tìm trực tiếp trong phản hồi và đánh giá lỗi tải các trang bình luận. Chưa có cơ sở để ước tính phần trăm thu hồi trên mạng thật hoặc kết luận rằng mạng nào có tỷ lệ vé áp dụng cao nhất. Bộ phát lại #123 cục bộ thu đúng 4/4 đích khi gom rộng, không có lượt mở trùng.
