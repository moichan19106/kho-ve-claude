# Phiên X #136 · 27/12/2026

**0 vé mới đã áp dụng.** Trong một phiên đặt 30 phút, X trả HTTP 429 cho SearchTimeline ở lượt 22. Phiên bắt đầu 04:59:23 và kho ghi kết thúc lúc 05:14:38, sau 15 phút 15 giây. Tất cả thời gian theo giờ Việt Nam. Không tự chạy bù.

## Kết quả đã xác nhận

- **#1062** là đích mới duy nhất. Bài đăng ngày 27/09/2026, tìm thấy khi đọc nhóm bài gốc theo URL, lượt 10. Sau khi phân giải link rút gọn, Chrome ẩn danh xác nhận đúng mã Guest Pass với `is_valid: false` lúc 05:05:59. Không có dữ liệu để xác định nguyên nhân hay số lượt còn lại.
- Chỉ tìm X và chỉ kiểm tra vé mới. Tuổi bài tối thiểu 3 tháng, yêu cầu ngày của chính bài hoặc phản hồi. Không kiểm tra lại vé cũ, không nhận ưu đãi. Hàng đợi còn 0.
- Kho ghi 31 lượt do agent bổ sung và 1 lượt từ tiện ích. Trong 32 lượt đó, 28 thuộc lưu trữ, 3 đã có trong kho, 1 là đích mới. Chênh lệch đối chiếu bằng 0.

## Đối chiếu lượt đọc

| Nhóm truy vấn của tiện ích | Lượt hoàn thành | Lượt thấy link | Qua lọc |
| --- | ---: | ---: | ---: |
| URL trong phản hồi | 8 | 30 | 0 |
| URL trong bài gốc | 2 | 16 | 1 |
| Từ khóa và nhóm khác | 11 | 6 | 0 |
| Tổng | 21 | 52 | 1 |

Có 15 lượt đọc được nội dung, 6 lượt X báo không có kết quả. Lượt thứ 22 gặp giới hạn. Trong 52 lần thấy link, tiện ích loại 2 theo ngày, 15 lặp, 34 đã biết. Các số này đếm lượt, một đích có thể xuất hiện nhiều lần. Các truy vấn bổ sung của agent được đếm riêng.

Sáu luồng bình luận trong tiện ích chỉ hiện bài gốc khi hết thời gian chờ. Luồng thứ bảy bị gián đoạn khi nguồn dừng. Tìm riêng theo mã của ba cuộc trò chuyện đầu không trả thêm phản hồi. Không đủ bằng chứng để kết luận các luồng ấy không có vé. Phiên này chưa cho thấy ưu tiên phản hồi hiệu quả hơn bài gốc.

## Kiểm chứng bản 3.3.8 trước phiên

- Đã xác nhận phiên bản trong Default và Profile 25. Phiên #136 sử dụng Default. Giữ nguyên các truy vấn cũ, chỉ thay thứ tự ở phiên mới. Thử lại với 225 mục lịch sử giữ đủ 421 truy vấn thông thường.
- Đọc trực tiếp bằng Google Chrome ẩn danh trước phiên, không ghi kho. Mẫu #931 khớp Guest Pass không hợp lệ, #1019 khớp mã cuộc thi chuyển đến đăng nhập, #963 trả `null`. Xem [đối chiếu DevTools trước đó](KET-QUA.md).
- Trên máy chủ thử cục bộ, Chrome riêng xử lý đúng 7 mẫu gồm 403, 429, mã hợp lệ, mã không hợp lệ, `null`, cuộc thi và sai mã. Bộ thử JavaScript đạt 61/61. Đây là kiểm thử phần mềm, không cộng vào kết quả tìm thật.
- Các số tổng hợp lấy từ `manage.py brief`, `jobs.progress`, `queue`, `tickets` và `x_attribution`. Báo cáo không chứa URL lời mời, mã vé đầy đủ hoặc nội dung phản hồi thô.
