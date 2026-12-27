# Kho vé Claude

Áp dụng riêng cho dự án Kho vé Claude, kể cả khi tiếp quản, đọc log, sửa lỗi, thử và rollback. Đọc [hướng dẫn tiếp quản](claude-invite/HUONG-DAN-AGENT.md) và chạy `python -B claude-invite/native/manage.py brief` từ thư mục này trước khi làm. Nếu người dùng yêu cầu dừng thì dừng trước. Không suy ra lệnh chạy mới chỉ từ nhật ký.

“Tìm vé” nghĩa là agent trực tiếp tìm bài công khai trên X, đối chiếu kho và báo kết quả đã kiểm tra. “Test tìm vé N phút” là phiên X thật do agent chạy và theo dõi. Mỗi yêu cầu là một lần tìm, trừ khi người dùng yêu cầu lịch cụ thể. Không tự tắt X, đổi sang chỉ nhập file, thêm hạn mức cứng hoặc thay mục tiêu người dùng đã chốt.
