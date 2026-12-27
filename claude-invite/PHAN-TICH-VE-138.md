# Vé Claude từng báo áp dụng đến hết phiên #138

Ngày 27/12/2026 · Giờ Việt Nam · Đối chiếu dữ liệu đã lưu, không kiểm tra lại vé.

**45 mã riêng biệt xuất hiện trong lịch sử hoặc file xuất vé áp dụng.** Trong số đó, 43 mã có báo cáo phiên đối chiếu được. Hai mã còn lại chỉ có bằng chứng từ file xuất cũ. Kho hoạt động còn một mã mang trạng thái áp dụng là #944, kiểm tra lúc 12:00:39 ngày 27/12. Trạng thái có thể đã thay đổi.

## Cách đếm

| Bằng chứng | Số mã |
|---|---:|
| V3 có kết quả áp dụng trong ít nhất một lần kiểm tra | 30 |
| Hai file xuất V2 khớp số lượng trong báo cáo phiên ngày 24/12, gồm 13 và 9 mã | 22 |
| Trùng giữa hai nhóm trên, chỉ tính một lần | −9 |
| Tổng đối chiếu được với các phiên | **43** |
| Bản sao file xuất theo ngày của V2 có thêm #40 và #41, thiếu báo cáo phiên tương ứng | +2 |
| Tổng khi tính cả file xuất theo ngày | **45** |

Đối chiếu theo mã đích và bí danh. Bản sao của trình duyệt riêng và các file xuất V3 không bổ sung mã nào. Trong 45 mã có 39 mã gắn nguồn X, 5 mã dán vào kho và 1 mã nhập tay. Nhãn nhập tay hoặc dán không cho biết trang gốc. Hiện có 38 mã mang trạng thái không khả dụng, 5 chưa rõ, 1 đã lưu trữ vẫn giữ nhãn áp dụng và 1 trong kho hoạt động vẫn giữ nhãn áp dụng.

## Cách tìm nào từng cho kết quả

Để đánh giá việc tìm vé mới, chỉ tính lần xuất hiện có `fresh=1` và kết quả `ok` ngay trong phiên đó. Mẫu V3 loại 13 vé X chưa có kết quả và 4 vé bị lưu trữ. Vẫn tính các lần chỉ hiện đăng nhập, không rõ kết quả hoặc lỗi vào mẫu, vì các lần đó không đem lại vé áp dụng. Nhóm tháng dựa theo ngày đăng đang lưu, có thể là ngày sớm hơn nếu kho gặp lại cùng link.

| Nhóm V3 | Đã áp dụng / link mới có kết quả | Tỷ lệ |
|---|---:|---:|
| X tháng 6/2026 | 5/39 | 12,8% |
| X tháng 7/2026 | 4/56 | 7,1% |
| X tháng 8/2026 | 2/18 | 11,1% |
| X tháng 6–8 gộp lại | **11/113** | **9,7%** |
| X các tháng còn lại | 3/350 | 0,9% |
| Nguồn công khai khác do kho ghi nhận, không tính nhập tay | 0/284 | 0% |

Trong V3 có 15 mã thành công ngay khi mới vào kho, gồm 14 từ X và 1 nhập tay. Các con số trên mô tả những mã đã tìm thấy. Không thể dùng chúng để ước tính chắc chắn số vé còn lại trên X.

- **Kiểm tra ảnh hưởng của phiên #104.** Cả phiên có 4/13 mã X áp dụng. Nhóm URL do agent bổ sung có 4/12, tiện ích có 0/1. Cả bốn mã áp dụng ghi ngày từ 26/6 đến 1/7. Không có dữ liệu gắn từng mã của agent với loại bài cụ thể. Bỏ toàn bộ phiên này, tháng 6–8 vẫn đạt 7/101 so với 3/349 ở các tháng khác.
- **Tín hiệu gần đây yếu hơn.** Sau #104, 30 mã mới từ X đều chưa cho kết quả áp dụng. Chỉ 5 thuộc tháng 6–8. Riêng #138 có 220 bài và phản hồi X chưa từng ghi nhận. Từ 86 lượt link gửi vào kho, 43 đã có, 42 đã lưu trữ, chỉ còn 1 mã mới. 72 mã mới còn lại đến từ nguồn khác. X dừng khi trả HTTP 429. Không có căn cứ kết luận đã đọc hết X.
- **Kiểm tra lại vé cũ.** Trong 260 mã có kết quả đầu tiên rõ ràng là không khả dụng rồi được kiểm tra lại với kết quả rõ ràng, chỉ #493 có lần sau báo áp dụng. Không đủ bằng chứng để suy ra chu kỳ cấp lại. Không tính lượt kiểm tra lại vào mục tiêu vé mới.

## Phép thử nên ưu tiên nếu có phiên tìm tiếp theo

1. Khi X cho phép truy cập, thử tìm URL lời mời trong phản hồi, từng ngày một. Ưu tiên **9/6, 23/6, 13/7, 22/7, 4/8, 9/8, 12/8, 15/8, 20/8, 27/8, 29/8** năm 2026. Đây là 11 ngày chưa có vé gắn nguồn X trong kho và chưa thấy tiện ích hoàn tất truy vấn URL trong phản hồi ở khoảng dài tối đa 3 ngày. Các lượt tìm rộng hơn có thể đã bao phủ một phần. Nhật ký không bao quát mọi lượt thủ công.
2. Xen kẽ cùng khoảng ngày với một cách tìm khác. Tìm bài xin vé không chứa link, sau đó đọc phản hồi có người chia sẻ lời mời. Chỉ lấy ngày của chính phản hồi, giữ tuổi tối thiểu 3 tháng và bỏ qua mọi đích đã có hoặc đã lưu trữ. Đây là giả thuyết cần kiểm tra. Việc đọc thêm bình luận dưới bài *cho* vé ở #138 chỉ đem về một mã mới.
3. Ghi riêng thời gian, số đích mới sau loại trùng, số kết quả chưa rõ và số áp dụng cho từng cách. So sánh số đích mới trên mỗi 10 phút và số vé áp dụng trên mỗi 10 phút. Khi kết quả lặp, chuyển khoảng ngày hoặc đổi cách tìm. Dừng nguồn khi gặp giới hạn hoặc yêu cầu xác minh.

Mốc 10 phút dùng để so sánh hiệu suất. Không đặt giới hạn mới cho phiên. Báo cáo này không thay đổi kho, không mở phiên và không đặt lịch.
