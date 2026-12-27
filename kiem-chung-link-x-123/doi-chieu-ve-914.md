# Đối chiếu mã giả với vé #914

**Cập nhật ngày 27/12/2026, giờ Việt Nam.** Đã mở trực tiếp #914 trong Google Chrome ẩn danh. Lúc 03:47:00, Claude báo “Liên kết giới thiệu này không còn hợp lệ”. Cùng thông báo xuất hiện với mã tự đặt và #769 từng áp dụng. Trong Network của DevTools, #914 và #769 trả về đúng mã cùng `is_valid: false`. Mã tự đặt trả về `null`. Chưa xác nhận được nguyên nhân hai vé không còn hợp lệ.

[Xem đối chiếu theo nguồn](./doi-chieu-chrome.html)

## Bằng chứng trước khi mở trực tiếp

Phần bên dưới ghi lại lần đối chiếu bằng dữ liệu lịch sử trước 03:47, chưa mở lại vé hay thay đổi kho.

**Cùng câu “This referral link is no longer valid” đã xuất hiện với mã tự đặt và được người nhận báo lại với link thật.** Chỉ từ câu này, không thể xác định mã có từng được cấp hay còn bao nhiêu lượt.

| Mẫu | Quan sát | Nguồn bằng chứng |
|---|---|---|
| Mã tự đặt gồm 10 ký tự sau `/referral/` | Chrome hiển thị câu trên lúc 03:18:03 ngày 27/12. | Windows UI Automation đọc chữ trên giao diện Chrome riêng. Không có bản ghi Network của lần này. |
| Vé #914 | Người nhận báo đúng câu trên trong phản hồi số 5. Chủ bài trả lời ở phản hồi số 6 rằng ưu đãi chỉ dành cho ba người đầu tiên. | [Chủ đề R10 ngày 30/07/2026](https://www.r10.net/yapay-zeka/4839706-3-kisilik-claude-pro-7-gun.html). Ba phản hồi trước đó đều cảm ơn người gửi. Không có ảnh bộ đếm lượt của người gửi. |
| Link đã từng hoạt động và còn lượt theo người gửi | Người gửi cho biết đã dùng 1/3 lượt, còn 2 lượt khi thấy cùng câu báo lỗi ngày 12/03. Ngày 10/04, người này cập nhật link hoạt động trở lại. | [Bình luận của andreasgangso trong báo cáo #32239](https://github.com/anthropics/claude-code/issues/32239). Đây là lời người dùng, chưa xác nhận nguyên nhân kỹ thuật. |

## Đối chiếu với kho

Địa chỉ trong bài gốc R10 trùng chính xác với địa chỉ chính của vé #914, gồm cả chữ hoa và chữ thường. Kho nhập vé trong phiên #126 và kiểm tra lúc 22:42:05 ngày 26/12 ở phiên #127. Kết quả `dead` chỉ giữ lý do chung. Nguyên văn thông báo cho vé này đến từ người nhận trên R10. Vé #914 không thuộc nhóm 129 vé của phiên #128.

Trong lịch sử riêng của kho, vé #493 từng được ghi `dead` lúc 04:50:12 ngày 25/12 và `ok` lúc 16:41:32 cùng ngày. Nhật ký không chứng minh nguyên nhân thay đổi.

## Giới hạn của lần thử trước bằng hồ sơ tạm

Mã giả và vé #769 đều gặp màn xác minh khi ghi bằng DevTools. Các bản ghi này không có thông báo về trạng thái vé. Hệ thống kiểm duyệt tự động từ chối lệnh mở Chrome ẩn danh thông thường với lý do “blocked by policy”.
