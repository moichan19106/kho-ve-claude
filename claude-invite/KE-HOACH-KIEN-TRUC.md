# Kho vé Claude — Kế hoạch kiến trúc thu thập từ X

**Bản đề xuất ngày 25/12/2026 · Chưa triển khai.** Tài liệu này không thay đổi cách chạy của 3.3.3. Các lựa chọn kỹ thuật và tiêu chí thử bên dưới cần được duyệt trước khi viết mã. Các lệnh đang dùng nằm trong [hướng dẫn agent](HUONG-DAN-AGENT.md).

## 1. Mục tiêu và ranh giới

Người dùng giao một lượt tìm trong N phút. Hệ thống tự tìm bài công khai và phản hồi trên X, đối chiếu kho, kiểm tra ứng viên mới trong môi trường riêng và báo ngay khi có bằng chứng vé Claude Pro một tuần đã áp dụng. Trong suốt lượt tìm, người dùng tiếp tục sử dụng máy bình thường.

Ba câu hỏi cần trả lời riêng khi nghiệm thu

1. **Tool có chạy đúng không?** Có bằng chứng tìm thật qua giao diện, đọc đúng nội dung, không chiếm desktop, tôn trọng lệnh dừng, lưu đúng trạng thái và số liệu.
2. **Cách tìm có hiệu quả không?** Đo số bài chưa gặp, đích mới và vé mới xác nhận được trên cùng lượng thời gian. Phân biệt phần tiện ích, agent bổ sung và kiểm tra lại.
3. **Vé nào đã được xác nhận?** Chỉ kết luận theo bằng chứng từng vé tại thời điểm kiểm tra. Phiên có thể chạy đúng mà không có vé còn lượt. Một vé may mắn cũng không chứng minh kiến trúc đạt yêu cầu.

Giữ X trực tiếp, tìm bài gốc, phản hồi, thẻ Claude, kho SQLite, lưu trữ và chức năng kiểm tra lại. Chưa mở rộng Facebook hay Reddit. Không tự đặt trần trang/giờ, nghỉ bắt buộc nhiều phút, thay nguồn bằng nhập file hoặc tự lập lịch. Không tự đổi VPN, chuyển tài khoản, lấy cookie, vượt xác minh hoặc nhận ưu đãi.

## 2. Bằng chứng cần dùng để thiết kế

| Quan sát | Kết luận có thể dùng |
| --- | --- |
| #27 đặt 15 phút, chạy 5 phút 33,663 giây từ 04:37:25 đến 04:42:59. Lượt 9 ghi “Tab đã đóng hoặc chuyển trang”. | Phiên dừng sớm. Chưa có bằng chứng xác định ai đóng tab hay X chặn. Cần ghi sự kiện điều hướng, đóng tab, mất kết nối và kết quả kiểm tra trang đích riêng. |
| 59 lượt thấy link trừ 5 loại theo ngày và 9 lặp còn 45. Trong đó 24 đã có, 20 lưu trữ, 1 gộp vào vé cũ. | Số đích mới bằng 0. Phải đo từ lúc thấy bài đến lúc xác định đích. |
| 21/25 ID bài xếp hàng từng nằm trong lịch sử. Bộ nhớ phiên chỉ nhận ra 2. | Có 19 bài từng xếp hàng bị coi như chưa gặp. Chưa thể nói cả 21 bài đã đọc xong. |
| Tìm riêng ngày 01–14/08 thấy 28 địa chỉ, 17 chưa có trong kho. Cả 17 là link rút gọn. 9 chưa rõ, 8 chờ. Một mẫu t.co trả 403 kèm CAPTCHA. | Cần thử khoảng ngày hẹp và tách lỗi mở rộng link khỏi lỗi tìm X. Chưa đủ dữ liệu để coi 17 địa chỉ là 17 vé hoặc kết luận mọi link đều bị chặn. |
| #19 có thêm 15 + 16 link do agent gửi ngoài bộ đọc trang. Trong thử nghiệm #27 agent từng đưa tab Kho vé lên trước. | Đo từng nguồn gửi riêng. Quy tắc không chiếm desktop áp dụng cho cả agent, bộ tìm và bộ kiểm tra. |

Điểm cần thay ở mã hiện có

- `extension/core.js` tạo URL tìm kiếm. `extension/runner.js` mở URL, giữ bộ nhớ bình luận trong RAM và điều phối bằng tab bảng điều khiển.
- `native/store.py` dựng danh sách bài từng gặp từ tối đa 8 phiên trong 24 giờ. Đây chỉ là dữ liệu xếp thứ tự. Không dùng nó để kết luận đã đọc xong một bài.
- `native/dedicated.py` nhận diện 429 nhưng có thể làm mất nguyên nhân 403 khi xử lý chuyển hướng. `native/isolated.ps1` tạo cửa sổ riêng. Cờ ẩn cửa sổ chưa phải bằng chứng không chiếm màn hình.

## 3. Kiến trúc đề xuất

| Thành phần | Trách nhiệm | Bằng chứng đầu ra |
| --- | --- | --- |
| Bảng điều khiển và CLI | Gửi lệnh, đọc báo cáo, cho phép dừng. Đóng giao diện không làm mất tiến độ. | Mã phiên và lệnh đã được xác nhận |
| Tiến trình điều phối cục bộ | Một chủ phiên duy nhất, quản lý thời gian, hàng đợi, trạng thái nguồn và phục hồi. | Thời gian thực, bước đang chạy, lý do dừng |
| Bộ chọn truy vấn | Chọn nhóm từ khóa, khoảng ngày và loại bài theo độ phủ còn thiếu. | Truy vấn đã chọn và lý do chọn |
| Trình duyệt đọc X | Dùng phiên trình duyệt dành riêng cho tool, thao tác trên giao diện X. | ID bài, ngày, ID bài cha, nguồn phát hiện, dấu hiệu phản hồi và bằng chứng truy vấn được áp dụng |
| Kho SQLite | Ghi lịch sử bài, lượt thấy, URL, bí danh, hàng đợi và kết quả theo giao dịch. | Truy vết từ một vé về bài và lần kiểm tra |
| Bộ xác định đích và kiểm tra | Xác định đích được hỗ trợ, đối chiếu lại, kiểm tra trang Claude trong ngữ cảnh sạch riêng. | Đích chuẩn, kết quả, nguyên nhân và thời điểm |
| Báo cáo và bàn giao | Đọc cùng dữ liệu đã ghi, phân tách kết quả từng luồng. | Báo cáo trong phiên, cuối phiên và bản tóm tắt cho agent mới |

**Quyết định cần kiểm chứng đầu tiên** là khả năng thao tác giao diện X trong Chromium không hiện cửa sổ, với hồ sơ dành riêng cho công cụ. Đề xuất dùng Playwright đã có trong dự án. Trình duyệt kiểm tra vé không dùng chung phiên đăng nhập X. Nếu X cần người dùng đăng nhập, báo nhu cầu thiết lập riêng. Không tự chuyển sang Chrome cá nhân. Nếu thử nghiệm không đọc được X trong môi trường đó, dừng bước triển khai và trình phương án chạy giao diện trong môi trường desktop cách ly. Chưa coi phương án nào đã khả thi trên máy thật.

### 3.1. Luồng tìm qua giao diện

1. Kiểm tra phiên đang chạy, thời hạn, trạng thái nguồn và quyền truy cập. Mở trang X hoặc mục Khám phá trong trình duyệt riêng. Không tạo sẵn URL kết quả tìm kiếm.
2. Tìm ô tìm kiếm theo vai trò và nhãn, bấm vào ô, nhập nội dung, gửi bằng Enter hoặc nút tìm. Chọn mục Mới nhất khi truy vấn yêu cầu. Kiểm tra lại nội dung ô, bộ lọc và trạng thái trang trước khi đọc. URL do chính X tạo sau thao tác chỉ dùng làm bằng chứng điều hướng.
3. Đọc các bài hiện có trước khi cuộn. Mở bài cần đọc phản hồi bằng phần tử của bài, mở thêm phản hồi khi có nội dung chưa đọc rồi quay lại và xác nhận vị trí. Không bấm liên kết nhận ưu đãi.
4. Nếu thiếu ô tìm, sai truy vấn, không có kết quả, chưa tải xong hoặc yêu cầu xác minh, ghi các trạng thái riêng. Không âm thầm chuyển sang gán URL tìm kiếm hay thao tác bàn phím toàn hệ thống.
5. Mỗi lần chỉ thực hiện một thao tác điều hướng X. Chờ trạng thái nội dung phù hợp rồi mới tiếp tục. Độ dài cuộn có phần chồng lấn, thời gian đọc thay đổi theo số bài mới, thời gian tải và việc mở phản hồi. Thêm biến thiên ngẫu nhiên trong khoảng cấu hình. Kiểm thử dùng chuỗi ngẫu nhiên có thể tái hiện. Hủy được mọi lần chờ. Không dùng ngẫu nhiên để vượt giới hạn truy cập.

### 3.2. Chọn nơi tìm

- Mặc định ưu tiên bài 3–9 tháng tuổi nếu người dùng không chỉ định khác. Đây là ưu tiên tìm kiếm, không phải điều kiện xác nhận vé. Đổi mốc theo ngày chạy và giữ cùng múi giờ khi kiểm tra biên ngày.
- Lưu từng tổ hợp nhóm từ khóa, khoảng ngày dạng [từ ngày, trước ngày), bài gốc hay phản hồi, bộ lọc, trạng thái tải và vị trí cuối. Ghi rõ phần chưa đọc. Không đánh dấu phủ hết cả khoảng khi X mới chỉ trả một phần.
- Bắt đầu từ các biến thể URL lời mời, thẻ tên miền và cụm guest pass. Giữ trial theo tùy chọn. Thử so sánh khoảng 7–14 ngày với khoảng rộng trên các tập ngày tương đương. Độ rộng này là giả thuyết thử nghiệm.
- Xếp vùng chưa đọc và có nhiều ID mới lên trước. Nếu nhiều lượt chỉ trả ID cũ, chuyển sang vùng chưa phủ hoặc chia nhỏ khoảng có dấu hiệu bị cắt kết quả. Nếu trang lỗi, xử lý lỗi trước khi đánh giá hiệu suất từ khóa. Giữ cơ hội cho vùng chưa từng thử.
- Báo riêng tỷ lệ bài chưa gặp, số đích mới trên phút, số vé mới xác nhận trên phút và phần thời gian mất vì lỗi. Không tối ưu theo số lần cuộn hay số tab mở.

### 3.3. Chống trùng xuyên phiên

| Đối tượng | Khóa | Cách xử lý |
| --- | --- | --- |
| Bài và phản hồi X | Nguồn + ID trạng thái X | Dùng cùng ID dù đổi tên tài khoản hay URL. Phản hồi có ID riêng và liên kết bài cha. |
| Lần đọc | ID bài + phạm vi đọc + dấu hiệu nội dung | Tách từng thấy, đã xếp hàng, đang đọc, đọc dở, lỗi, đã đọc hết phần tải được. Chỉ bỏ qua khi có bằng chứng đọc đủ và chưa thấy thay đổi. |
| URL nhận được | URL đã chuẩn hóa, giữ phân biệt hoa thường của mã | Đối chiếu bí danh và lưu trữ trước khi mở. Dùng một tác vụ cho cùng URL đang chờ. |
| Vé | Đích Claude hợp lệ sau chuẩn hóa | Đối chiếu lần hai sau chuyển hướng. Nhiều URL cùng đích chỉ tính một vé. Giữ liên kết về mọi nguồn phát hiện. |
| Lô dữ liệu | Mã phiên + nguồn gửi + mã lô | Ghi nhận lô, cập nhật bộ đếm, hàng đợi và vị trí đọc trong cùng giao dịch. Gửi lại cùng lô không được tăng số đếm. |

Nhập lại ID còn lưu từ **toàn bộ** lịch sử hiện có. Bài chỉ có trong danh sách từng gặp được đánh dấu từng gặp, chưa xác nhận đọc đủ. Không thể phục hồi những ID chưa từng được ghi. Khi bài có phản hồi mới, dấu hiệu sửa đổi, đổi bộ lọc hoặc lần đọc trước chưa đủ, ưu tiên phần còn thiếu. Số phản hồi giữ nguyên không bảo đảm nội dung giữ nguyên. Trường hợp thiếu bằng chứng phải ghi rõ bất định và có cơ chế rà lại.

### 3.4. Điều kiện xác nhận và xử lý lỗi

Một vé chỉ được báo **mới đã áp dụng** khi đồng thời thỏa các điều kiện sau

1. Có nguồn phát hiện thuộc phiên, đích Claude hợp lệ và mã đầy đủ. Không ghép thêm ký tự từ nhãn hiển thị bị cắt.
2. Đích đó mới trong phiên so với kho và lưu trữ trước khi nhận, chưa tính cho một bí danh khác. Nếu hai nguồn cùng gửi, chỉ một nguồn được ghi công đầu tiên.
3. Trang đích trong ngữ cảnh sạch hiển thị thông báo áp dụng phù hợp loại vé cần tìm, không có bằng chứng mâu thuẫn, thời hạn khác hay yêu cầu xác minh. Nếu chỉ xác nhận được áp dụng mà chưa xác minh được thời hạn, ghi riêng điều đó.
4. Kết quả và thời điểm được ghi thành công vào kho. Kiểm tra lại vé cũ có nhóm riêng. Không dùng nhãn của phiên trước để xác nhận khả dụng hiện tại.

| Tình huống | Hành động |
| --- | --- |
| X yêu cầu đăng nhập, xác minh hoặc giới hạn | Dừng truy cập X, giữ tiến độ và lý do qua lần mở lại. Không tự khởi chạy lại hay đổi môi trường để thử tiếp. |
| t.co trả 403, CAPTCHA hoặc 429 | Giữ mã HTTP và dấu hiệu quan sát được. Dừng bước mở rộng qua nguồn đó, giữ hàng đợi. URL Claude công khai đã đầy đủ vẫn được xử lý độc lập. Không suy ra mọi link đều bị chặn hay vé đã hết. |
| Claude yêu cầu xác minh hoặc giới hạn | Tạm dừng kiểm tra, giữ ứng viên. Không thay kết quả cũ bằng kết luận hết lượt. |
| Trang trắng, mất mạng, mất kết nối, tab bị đóng | Phân loại dựa trên sự kiện có thật. Chỉ thử lại lỗi tạm thời trong thời gian còn lại. Nếu không xác định được, ghi chưa rõ nguyên nhân. |
| Trang chỉ đăng nhập, thiếu mã, 404 hoặc thông báo không khả dụng | Lần lượt ghi chỉ đăng nhập, link thiếu mã, trang không tồn tại hoặc không khả dụng. Không gộp cả bốn thành đã dùng. |
| Người dùng dừng hoặc đến hạn | Ngừng tạo tác vụ và điều hướng, hủy chờ, lưu việc dở, đóng riêng tài nguyên tool. Tách thời gian dọn dẹp khỏi thời gian tìm. Không tự mở phiên bù. |

## 4. Điều kiện cần và đủ để nghiệm thu

Mỗi dòng bên dưới là điều kiện cần. Đề xuất chỉ nghiệm thu kỹ thuật khi **tất cả** đều có bằng chứng đạt trên cùng bản phát hành. Điều kiện hiệu quả tìm kiếm được đánh giá riêng sau đó.

| Mã | Điều kiện | Phép thử và kết quả bắt buộc |
| --- | --- | --- |
| A | Không chiếm desktop | Trong lúc người dùng gõ ở ứng dụng khác, thử khởi động, tìm, đọc bình luận, kiểm tra, lỗi và dừng. Không cửa sổ tool tự hiện, không đổi cửa sổ đang dùng, tab cá nhân, chuột hoặc clipboard. Không ghi nội dung người dùng gõ. |
| B | Tìm X thật theo giao diện | Nhật ký ghi đúng thứ tự bấm ô, nhập, gửi, xác nhận bộ lọc, nhận bài và mở phản hồi. Cấm điều hướng trực tiếp đến URL truy vấn. Khi thiếu ô, bài thử phải báo lỗi đúng. |
| C | Nhịp theo nội dung | Thử trang trống, mạng chậm, bài dày, phản hồi tải muộn. Không cuộn khi chưa có bài. Có biến thiên khoảng chờ và độ cuộn. Không chồng lệnh hoặc bỏ qua lệnh dừng. |
| D | Chống trùng bền vững | Phát lại 25 ID của #27 với lịch sử trước phiên, nhận đúng 21 ID từng gặp và 4 ID chưa gặp theo dữ liệu còn lưu. Thử lại sau khởi động lại. Bài đọc dở và phản hồi mới vẫn được xử lý. |
| E | Đích và lưu trữ | Thử URL trực tiếp, bí danh, hai link cùng đích, đích lưu trữ, mã cắt và lô lặp. Không ghi trùng vé, không hồi sinh vé đã gỡ, không tăng bộ đếm khi gửi lại lô. |
| F | Lỗi và an toàn | Mô phỏng 403, 429, CAPTCHA, mất mạng, chuyển trang, đăng nhập và xác minh. Đúng bước bị dừng, đúng lý do, không gọi tiếp nguồn bị chặn sau khi khởi động lại. |
| G | Thời gian và điều khiển | Đóng bảng điều khiển, tạm dừng, tiếp tục, mô phỏng tiến trình bị ngắt và dừng giữa lô. Không có hai tiến trình xử lý cùng việc. Không tự kéo dài thời hạn. |
| H | Số liệu kiểm toán được | Tái hiện #27 và hai lô bổ sung #19. Không lẫn số link với số vé. Từng trạng thái truy được về nguồn và thời điểm. Báo cáo công khai không lộ URL vé, mã, cookie. |
| I | Chạy thực tế và hoàn tác | Sau khi được giao thử thật, có một phiên X 15 phút trên môi trường riêng, có bài thật được đọc và hoạt động kiểm tra được xác thực. Nếu dừng sớm, ghi đúng phần đã thử, chưa công nhận đủ 15 phút. Khôi phục bản cũ trên bản sao kho và so sánh vé, bí danh, lưu trữ, lịch sử. |

**Đủ để gọi cách tìm tốt hơn** khi so sánh các lượt tương đương về tuổi bài, thời lượng và điều kiện truy cập, đã tách phần agent bổ sung, giảm tỷ lệ mở lại bài đã đọc đủ mà không đổi và tăng số đích mới duy nhất trên mỗi phút. Đảo thứ tự thử hoặc dùng hai bản sao cùng mốc kho để lượt sau không bị thiệt vì lượt trước đã nhập link. Báo cả số vé mới áp dụng được. Chỉ tuyên bố tìm được nhiều vé dùng được hơn khi chính chỉ số đó cải thiện qua các lượt đối chứng. Chưa có cơ sở đặt cam kết số vé mỗi phiên.

## 5. Trình tự thực hiện sau khi duyệt

1. **Đo và bảo toàn.** Chốt bản đang dùng, bản rollback, bản sao kho và dữ liệu kiểm thử đã che mã. Viết phép thử #19, #27, số đo can thiệp desktop và đối chiếu số liệu trước khi đổi luồng.
2. **Chứng minh chạy riêng.** Làm mẫu tối thiểu của A–C với trang cục bộ rồi thử X thật khi được giao. Xác thực cả khâu kiểm tra vé. Nếu cần đưa Chrome cá nhân lên trước, coi mẫu chưa đạt.
3. **Sửa kho và hàng đợi.** Thực hiện D–H trên bản sao. Nhập lịch sử có nguồn gốc, phân biệt trạng thái đọc, ghi lô an toàn, lưu lỗi theo bước và xác minh khôi phục. Không sửa lịch sử cũ để ép số liệu khớp.
4. **Đổi chiến lược tìm.** Thử khoảng ngày hẹp, so sánh với nhóm đối chứng, đo trùng và chất lượng đích. Không thay đổi thêm nhiều yếu tố trong cùng phép so sánh.
5. **Kiểm chứng và phát hành.** Thực hiện I, trình báo cáo đạt/chưa đạt và giới hạn còn lại. Chỉ cập nhật bản dùng thật sau khi được duyệt. Giữ đường quay lại bản cũ và dữ liệu phát sinh sau nâng cấp.

### Bàn giao cho agent mới

Đọc hướng dẫn và báo cáo hiện tại trước khi hành động. Phân biệt rõ giai đoạn đang thiết kế, thử cục bộ, thử X thật và bản đã phát hành. Bản bàn giao cần ghi bản mã, bản thực chạy, mã phiên, thời hạn, lỗi theo nguồn, hàng đợi, kết quả mới, phần chưa chứng minh và quyết định còn chờ. Không xem tài liệu kế hoạch là lệnh triển khai hoặc lệnh chạy thử.
