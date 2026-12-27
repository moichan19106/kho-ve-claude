# Thu thập và kiểm chứng link vé Claude trên X

## Việc chuyên gia sẽ làm trước khi tăng số lượt tìm

Đo riêng ba khả năng. Trang có trả bài đọc được không? Bộ đọc có lấy đủ link trong những bài đó không? Sau khi gộp link theo đích, có bao nhiêu vé mới được Claude xác nhận? Ba câu hỏi cần ba loại bằng chứng khác nhau.

| Kiểm tra | Phương pháp và công cụ | Dấu hiệu có thể kiểm tra độc lập |
|---|---|---|
| X có trả bài | Chrome DevTools Network, DOM và nhật ký lỗi. So thời điểm nhận phản hồi với lúc xuất hiện bài đầu tiên | Có ID bài và ngày đọc được. HTTP 200 kèm thông báo lỗi và không có bài là lỗi tải. Chỉ ghi “không có kết quả” khi X hiển thị thông báo tương ứng |
| Có bỏ sót link | Dùng Playwright và Chrome DevTools Protocol phát lại cùng bộ HTML có đáp án trước, thay đúng một tùy chọn mỗi lần | So tập đích thu được với danh sách đích đúng. Báo cả link bỏ sót và link ngoài lọt qua |
| Trùng và khả dụng | SQLite, ràng buộc duy nhất theo đích, đối chiếu hai chiều bằng phép trừ tập hợp. Chrome riêng đọc thông báo Claude | Mỗi đích hợp lệ mới xuất hiện đúng một lần. Đích có trong kho hoặc lưu trữ không được kiểm tra lại. Vé dùng được phải có mã vé, giờ kiểm tra và kết quả của cùng phiên |

## Yêu cầu viết lại

Trong một phiên tìm trên một tài khoản X công khai, lấy được nhiều **đích vé Claude Pro một tuần chưa có trong kho** nhất có thể từ các bài và phản hồi công khai thực sự đọc được. Giữ nguyên nguồn X và thời lượng phiên. Ưu tiên bài 3–9 tháng tuổi. Chỉ nhận link có ngày của chính bài hoặc phản hồi đủ tuổi. Không dùng ngày bài gốc thay cho ngày bình luận.

1. **Kiểm tra trang trước khi quét.** Ghi truy vấn, khoảng ngày, trạng thái mạng, số bài có ID và thời gian đến bài đầu. Nếu chỉ thấy bài gốc, ghi số phản hồi thực đọc và số X hiển thị. Không đánh dấu đã đọc đủ khi hai số lệch. Dừng nguồn khi gặp giới hạn, xác minh hoặc yêu cầu đăng nhập.
2. **Gom theo từng bài.** Dùng `MutationObserver` theo dõi các bài mới hoặc thay đổi khi cuộn. Đọc văn bản, `href`, `data-expanded-url`, tiêu đề và nhãn thẻ. Với trang tái sử dụng phần tử DOM, dùng ID bài để nhận diện. Lưu tạm từng cặp ID bài và link, ngày, lượt tìm và loại bằng chứng. Nếu một bài có link đã biết vẫn xét các link khác và phản hồi của bài đó.
3. **Lọc trước khi mở Chrome riêng.** Loại ngày thiếu hoặc quá mới trước khi gộp, để một bản đăng lại gần đây không che mất bản đủ tuổi. Chuẩn hóa URL trực tiếp, giữ nguyên chữ hoa và chữ thường của mã. So URL và bí danh với kho cùng lưu trữ. Với link rút gọn chưa biết, chỉ phân giải một lần theo danh sách miền cho phép. Tách riêng đích ngoài, chưa rõ và bị chặn. Chỉ đưa đích Claude hợp lệ có đường dẫn `/referral/` hoặc `/ref/` vào hàng kiểm tra. Gộp bằng khóa duy nhất theo phiên và URL đích. Giữ các nguồn gốc để đối chiếu.
4. **Đổi cách tìm theo kết quả trong phiên.** Theo dõi số đích mới trên từng lượt đọc thành công, tách riêng lỗi tải. Khi toàn link cũ, ưu tiên khoảng ngày ít trùng và tìm trực tiếp trong phản hồi, xen kẽ cụm “Claude guest pass”. Nếu không đọc được bài, chẩn đoán lỗi trang trước khi thay từ khóa. Không lặp lại truy vấn lỗi để tăng số lượt.
5. **Đối chiếu và báo sớm.** Kiểm tra duy nhất các đích mới bằng Chrome riêng. Báo ngay khi trang hiện “Đã áp dụng” với `fresh=1` và `state=ok` trong cùng phiên. Tách riêng hết vé, chưa rõ, đăng nhập và đang chờ. Không tự nhận ưu đãi, đổi tài khoản, lấy cookie hay chiếm màn hình. Không ghi URL vé vào báo cáo.

## Bằng chứng và giới hạn

**X thật, phiên #123 ngày 26/12/2026.** Phiên đặt 30 phút, chạy từ 20:06:11 đến 20:06:47 giờ Việt Nam. Cả ba lượt có `SearchTimeline 200`, `hasArticle=false` và lỗi tải trên giao diện. Không có bài để trích link. Không suy ra X không có vé. Phiên #121 trước đó từng nhận 178 lượt link, gồm 91 đã có, 73 lặp, 1 bị loại theo ngày và 13 mới. Cả 13 không dùng được. Các số này không cho biết có bao nhiêu link đã bị bỏ sót trước khâu lọc.

**Thử cục bộ.** Chạy `python -B kiem-chung-link-x-123/replay.py` từ thư mục chứa dự án. Tệp dùng mã đọc thật trong `extension/core.js` và `extension/scan.js`, Chrome qua Playwright, trang giả lập không truy cập mạng, bảng đích đã biết và SQLite trong bộ nhớ. Không thay đổi kho thật. Đầu vào gồm 12 bài giả lập với 4 đích vé mới hợp lệ, link trùng, link cũ và đã lưu trữ, link ngoài, bài quá mới và bài thiếu ngày.

| Ngữ cảnh tìm | Cách thu | URL đủ tuổi trước khi gộp | Đích ngoài | Đích mới đúng sau lọc |
|---|---|---:|---:|---:|
| Từ khóa | Chặt | 5 | 0 | 2/4 |
| Từ khóa | Rộng | 8 | 1 | 4/4 |
| URL | Chặt | 6 | 0 | 3/4 |
| URL | Rộng | 8 | 1 | 4/4 |

Điều kiện đạt trên mẫu là đủ 4 đích đúng, không đích ngoài, trùng, đã lưu trữ hay sai ngày trong tập cuối. Bộ thử dùng bảng chuyển hướng giả lập và bộ lọc tham chiếu độc lập. Tỷ lệ thu hồi trên X thật chưa đo được.

**Thử riêng thứ tự xử lý của bản 3.3.5.** Hàm `audit_queue()` dùng mã kho thật với SQLite tạm. Bộ thử giả lập chuyển hướng và đếm yêu cầu mở Chrome riêng, không mở cửa sổ kiểm tra. Bốn link rút gọn lạ dẫn tới một đích mới lặp hai lần, một đích có sẵn và một đích lưu trữ. Kho cuối cùng chỉ thêm một vé, nhưng có bốn yêu cầu mở Chrome riêng. Điều kiện nghiệm thu là đúng một yêu cầu cho đích mới và không yêu cầu nào cho hai đích cũ. Bản hiện tại chưa đạt.

Ưu tiên xử lý tại `native/dedicated.py` sau khi phân giải đích và trước khi gọi trình duyệt. Tra cả bí danh và lưu trữ, rồi dùng giao dịch SQLite để chỉ một tác vụ được quyền kiểm tra đích mới. Giữ bước đối chiếu khi lưu kết quả ở `native/store.py` để xử lý trường hợp kho thay đổi trong lúc kiểm tra. Sau khi sửa, chạy lại cùng bộ thử và kiểm tra thêm tình huống dừng rồi tiếp tục giữa hai bước.
