# Kho vé Claude · Có nên bỏ bộ lọc ngày trên X?

Đối chiếu đến phiên #139 ngày 27/12/2026, giờ Việt Nam. Đây là phân tích lịch sử và thiết kế phép thử. Chưa chạy tìm mới.

**Mình sẽ thử giữ một mốc `until` và bỏ `since` trước khi dành cả phiên để lướt từ hôm nay về quá khứ.** Cách này cho phép cuộn liên tục từ ngay vùng đủ tuổi. So sánh trực tiếp với cả cách chia ngày hiện tại lẫn cách bỏ hẳn ngày. Vẫn lấy ngày của chính bài hoặc phản hồi để xét điều kiện đưa vào kho.

## Điều một chuyên gia tìm kiếm sẽ làm trước

Tách ba câu hỏi. X trả về những bài nào? Bộ đọc lấy được đích nào từ các bài đó? Trong những đích mới với kho, Claude xác nhận bao nhiêu Guest Pass? Một bài mới có thể dẫn về mã cũ. Một mã thật có thể thuộc cuộc thi. Đếm link gộp cả ba vấn đề.

**Tạo bộ đối chứng có đáp án.** Chọn mẫu bài và phản hồi còn công khai từ nhiều cách phát hiện, có ngày, ID và đích đã xác minh. Giữ riêng một phần để kiểm tra sau khi chọn chiến thuật. Bao gồm thẻ rút gọn, bài trùng đích và mã cuộc thi. Che đáp án với bộ tìm. Dùng lại nội dung đã lưu để kiểm thử bộ đọc, dùng bài còn truy cập được để kiểm thử tìm kiếm. Không mở lại vé cũ để tính thành tích.

**Đo trước khi loại trùng.** Lưu riêng nơi đăng, cách phát hiện, cách nhập, ngày đăng, thời điểm thấy, ID bài, ID hội thoại, nhóm truy vấn và mã đích nội bộ. Cùng một đích xuất hiện trên hai mạng phải giữ được cả hai dấu vết. Chụp danh sách đích, bí danh và lưu trữ vào đầu phép thử. Mọi cách tìm so với cùng danh sách này. Mỗi đích mới chỉ kiểm tra một lần, chỉ cộng một lần vào mục tiêu.

## Điều dữ liệu đã trả lời

### X đang mất kết quả ở bước nào?

#136, #138 và #139 gửi 32 + 86 + 12 lượt X vào kho. Chỉ 2 đích mới, cả 2 đều không áp dụng. Trong #138, 72 đích mới khác đến từ ngoài X. Tính cả 73 đích, có 63 Guest Pass khớp mã nhưng `is_valid: false`, 3 mã cuộc thi, 1 phản hồi `null` và 6 trường hợp thiếu tín hiệu phân loại. Phản hồi âm không chỉ rõ đã hết lượt, hết hạn hay người mời mất điều kiện.

Phiên #63 ngày 25/12 đặt tuổi tối thiểu bằng 0. Trong 101 đích X mới có kết quả, 91 đích thuộc bài dưới 3 tháng và chứa thành công duy nhất. Chỉ 10 đích nằm trong khoảng 3–9 tháng. Đây là ví dụ thực tế cho việc số link tăng mạnh nhưng phần phù hợp mục tiêu có thể rất nhỏ. Cài đặt tuổi bằng 0 chưa cho biết từng câu tìm đã dùng bộ lọc nào.

Trong 321 lượt tiện ích có bản ghi khoảng ngày từ #95 đến #139, **321 dùng cả hai mốc**. Bảng dưới chỉ lấy 290 lượt đọc xong hoặc trang báo trống. 31 lượt còn lại được tách riêng.

| Khoảng ngày | Lượt hoàn tất | Lượt thấy link | Đích mới gắn được với lượt | Đã áp dụng |
|---|---:|---:|---:|---:|
| 1–3 ngày | 130 | 216 | 0 | 0 |
| Trên 3 ngày | 160 | 564 | 27 | 0 |

Số đích lấy từ `x_attribution` nối `queue`, có tính các phản hồi được gắn với lượt. Lô agent bổ sung nằm ngoài bảng. Các lượt ngắn hoàn tất đều từ #125 trở đi, khi kho đã lớn hơn. Bảng cho thấy hiệu suất quan sát được của cách chia nhỏ gần đây. Chưa có đối chứng bỏ ngày. Bốn thành công ở #104 nằm trong lô agent bổ sung, xem [đối chiếu lô đó](../../kiem-chung-link-x-123/thu-nghiem-128/KET-QUA.md).

**Từ khóa đầu tiên nên thử là `/referral/`.** Cả 30 đích riêng từng có `ok` trong V3 đang lưu đường dẫn này. Giữ `/ref/` và thẻ Claude rút gọn để tìm bổ sung. Trong 30 đích có 15 thành công ngay phiên mới vào kho. [Con số 45 trước đây](../PHAN-TICH-VE-138.md) còn tính V2 và file xuất cũ.

### Có phải chỉ X, Threads và Facebook có vé?

| Mẫu V3, số áp dụng ngay phiên mới / số đích mới có kết quả | X | Nguồn khác có nhãn riêng |
|---|---:|---:|
| Bài tháng 6–8/2026 | 11/113 | 0/107 |
| Chỉ Chrome riêng và 25 ngày đăng có cả hai nhóm | 6/51 | 0/36 |
| Bỏ #104 rồi tìm lại 24 ngày chung | 4/42 | 0/35 |

Mẫu giữ các kết quả đăng nhập, lỗi và chưa rõ, loại hàng chờ và kết quả `archived`. Dùng ngày đang lưu, có thể đã cập nhật khi gặp lại cùng đích. Lọc theo ngày chung chưa cân bằng số bài mỗi ngày hay mức độ lan truyền.

Một yếu tố chưa tách được là **thứ tự tìm**. Trong mẫu 25 ngày chung, cả 51 đích X đều ở #4–121, còn cả 36 đích ngoài X ở #125–138. Nếu hai mạng cùng chia sẻ một mã, nguồn đến trước có lợi thế khi đếm vé mới. Trong toàn bộ nhóm tháng 6–8 từ #125, X chỉ còn 1 mẫu mới có kết quả để so với 107 mẫu khác.

Nhãn `Đã dán` có 5 đích từng áp dụng nhưng không cho biết mạng gốc. #926 ghi `Nhập tay` dù nhật ký #126 (lưu riêng) ghi agent tìm trên R10. Điều này giải thích vì sao bảng theo nhãn có thể hiện 0 cho R10. [Lần thử Facebook và Threads](../BAO-CAO-125.md) còn gặp lỗi truy cập hoặc thiếu ngày. Chưa có mẫu so sánh tự động đủ điều kiện của hai mạng đó.

Để phân biệt ảnh hưởng của nền tảng với cách chọn bài, so các bài cùng tuần, cùng loại bài gốc hoặc phản hồi, cùng thời điểm kiểm tra. Ghi riêng bài có nhiều bản đăng lại và phản hồi chỉ xuất hiện trong một cuộc hội thoại. Đối chiếu cả các link người chọn không thành công nếu có thông tin nguồn. Nếu chỉ biết các lần thành công thì chưa tính được tỷ lệ.

### Vé từ giữa năm 2025 trở về trước thực sự báo gì?

Lấy ngày đăng đến hết 30/06/2025. Trong 72 đích chưa lưu trữ có **66 chỉ đăng nhập, 4 chưa rõ và 2 đã được bộ kiểm tra nhận diện là cuộc thi**. Thêm 21 đích lưu trữ đều chưa rõ. Cả 93 đích có kết quả đầu khớp trạng thái đang lưu, không đích nào từng báo áp dụng. Toàn kho chưa lưu trữ có 68 đích chỉ đăng nhập, trong đó 66 thuộc nhóm cũ này.

Bốn đích `login` của #128 có đủ bản ghi DevTools đã che mã. Kiểm tra lại các tệp cho cùng một chuỗi sự kiện ở cả bốn.

| Bằng chứng của #1019, #1021, #1023, #1024 | Đọc được gì |
|---|---|
| Network, phản hồi kiểm tra mã | HTTP 200, mã khớp, `is_valid: true`, dấu vân tay tên chiến dịch khớp `claude_invite_contest` |
| Network, điều hướng | Tài liệu trả 302 rồi tài liệu kế tiếp trả 200 |
| Trang đích | `/login`, đã tải xong. Cụm “Có áp dụng giới hạn sử dụng” là chú thích về giới hạn, không xác nhận vé |
| Console | Không có bản ghi Console riêng trong bộ bằng chứng này. Không có căn cứ nói máy chủ báo hết hạn |

Xem Network #1021 và trang đích #1021. Bốn mẫu vẫn thuộc 66 hàng `login` vì lần đối chiếu độc lập không ghi đè kho. Hai hàng `other` là hai đích khác.

64/66 hàng này có ngày từ 22/05 đến 04/06/2025, trùng ngày lịch với [thể lệ Claude 4 Invite Sweepstakes](https://support.claude.com/en/articles/11140763-claude-4-invite-sweepstakes-official-rules) theo giờ miền Đông Mỹ. Người giới thiệu nhận cơ hội dự thưởng. Không suy chiến dịch của 62 hàng còn lại từ ngày đăng. Khi có tín hiệu xác định cuộc thi thì tách khỏi Guest Pass. Nếu thiếu dữ liệu, giữ nguyên nhãn.

[Điều khoản Guest Pass](https://www.anthropic.com/legal/guest-pass-terms) nêu nhiều lý do link ngừng dùng được và cho phép cấp thêm lượt. [Chương trình tháng 12/2026](https://support.claude.com/en/articles/19096155-holiday-2026-usage-promotion) xác nhận một số thuê bao được thêm lượt. Chưa có căn cứ suy ra mọi URL cũ tự hồi theo chu kỳ. Mặc định mỗi người và tài khoản đủ điều kiện chỉ được nhận một lần. Báo “Đã áp dụng” tại thời điểm kiểm tra không bảo đảm một người cụ thể đủ điều kiện nhận.

## Phép thử mình sẽ chọn

| Cách | Phần thay đổi trên X | Câu hỏi |
|---|---|---|
| A | Cách chia khoảng `since` và `until` hiện tại | Mốc so sánh thực tế |
| B | Chỉ giữ `until` ngay sau ngày mới nhất đủ tuổi, cuộn liên tục về trước | Có giảm công đổi truy vấn, tăng đích riêng mỗi phút không? |
| C | Bỏ cả hai mốc, cuộn cùng chế độ Latest | Có trả thêm bài đủ tuổi mà A và B bỏ sót trong cùng thời gian không? |

Dùng cùng từ khóa, chế độ sắp xếp, hồ sơ và cách đọc bình luận. Đảo thứ tự A/B/C giữa các nhóm truy vấn tương đương. Tìm bài gốc và tìm trực tiếp phản hồi thành hai nhóm riêng. Lướt trang chủ X là một nguồn đề xuất khác, không dùng nó để quy kết tác động của bộ lọc ngày.

- Chỉ nhận bài hoặc phản hồi công khai có ngày riêng trong khoảng tuổi 3–9 tháng. Tính cả thời gian C phải cuộn qua bài quá mới. Nếu chưa cuộn tới vùng đủ tuổi, ghi rõ. So thêm trên riêng phần ngày cả ba thực sự đã chạm tới.
- Với mỗi cách, ghi thời gian tới bài đủ tuổi đầu tiên, số ID bài đủ tuổi, số đích mới so với kho đầu phiên, số đích chỉ mình nó tìm thấy, số Guest Pass đã xác định, số chưa rõ và số áp dụng. Đếm đích trùng giữa các cách ở phần giao. Báo riêng truy cập bị giới hạn hoặc đọc thiếu.
- Nếu C thấy thêm một bài, xác nhận ID, ngày và đích, rồi kiểm tra A đã thực sự đi qua ngày đó chưa. Một trường hợp như vậy chứng minh khác biệt trong mẫu. Để kết luận do bộ lọc, đổi thứ tự và kiểm tra lặp lại trên tập giữ riêng. Không coi hợp ba cách là toàn bộ X.
- Nếu B hoặc C liên tục thêm đích riêng trên mỗi 10 phút ở mẫu giữ riêng, ưu tiên cách đó để khám phá. Chỉ kết luận tìm vé tốt hơn khi số đích mới báo áp dụng trên mỗi giờ cũng cải thiện qua các nhóm so sánh được. Nếu tất cả đều bằng 0, chỉ báo kết quả khám phá. Mốc thời gian dùng để so hiệu suất.

## Dùng công cụ ở chỗ nào?

- **Chrome, tiện ích và SQLite.** Đọc X qua phiên trình duyệt đã chọn, đối chiếu ID bài, thẻ, liên kết và URL đích. Dùng Chrome riêng với DevTools Network và DOM để đối chiếu tín hiệu sẵn có trên trang Claude. Không xuất cookie, gọi lại dịch vụ kiểm tra mã riêng, đoán mã hay nhận ưu đãi.
- **X API nếu đã có quyền và ngân sách.** Dùng [Full-Archive Counts](https://docs.x.com/x-api/posts/counts/introduction) định vị ngày có nhiều bài khớp, rồi [Full-Archive Search](https://docs.x.com/x-api/posts/search-all-posts) phân trang trên một mẫu đối chứng. [Toán tử `url:`](https://docs.x.com/x-api/posts/search/integrate/operators) xét cả URL mở rộng, `conversation_id:` giúp tìm phản hồi. Đối chiếu ID giữa API và trình duyệt để tìm bài bị bỏ sót. [X tính phí sử dụng](https://docs.x.com/x-api/getting-started/pricing) và [giao diện tìm kiếm có thể không hiện mọi bài](https://help.x.com/en/using-x/x-search-not-working).
- **Threads và Facebook.** [Threads API của Meta](https://www.postman.com/meta/threads/documentation/dht3nzz/threads-api?entity=request-34203612-b3b2c12a-7ce6-4d86-a3c6-6d31e3b66ea1) có `keyword_search` với OAuth, TOP và RECENT. Dùng các bài công khai có nguồn đã biết làm mẫu kiểm tra khả năng tìm lại. [Meta Content Library](https://about.fb.com/news/2023/11/new-tools-to-support-independent-research/) yêu cầu tư cách nghiên cứu phù hợp. Không mặc định có quyền truy vấn toàn Facebook. Cookie duy trì phiên, không cung cấp danh mục mọi mã Claude đã phát hành.

## Bài toán viết lại

> Tìm cách tăng số đích Claude Pro 7 ngày mới thực sự báo “Đã áp dụng” trên mỗi giờ, hướng đến 10 đích. Trong một phiên X được giao, so sánh chia ngày, chỉ giữ `until` và bỏ ngày với cùng thời gian, từ khóa, cách đọc phản hồi và điều kiện tuổi 3–9 tháng. Tìm bằng chứng cụ thể cho những bài và đích riêng mà mỗi cách bỏ sót. Tách hiệu quả của nền tảng khỏi cách chọn và nhập link bằng cách đối chiếu cùng ngày đăng, loại bài và thời điểm kiểm tra.
>
> Ghi nhận mọi nguồn trước khi gộp, dùng chung mốc kho đầu phiên, xác nhận đúng chiến dịch và đích. Chỉ cộng khi cùng phiên có `fresh=1`, `queue.result='ok'` và trang báo áp dụng đúng đích kèm giờ kiểm tra. Tách cuộc thi, chỉ đăng nhập, Guest Pass không hợp lệ, chưa rõ và vé cũ. Dừng nguồn khi bị giới hạn hoặc yêu cầu xác minh. Đưa ra chiến thuật dựa trên mẫu giữ riêng và nêu rõ phần chưa đủ bằng chứng.

## Tái kiểm tra

Từ thư mục gốc của repo chạy `python -X utf8 -B claude-invite/kiem-chung-139/doi_chieu.py`. [Mã đối chiếu](./doi_chieu.py) mở SQLite chỉ đọc và kiểm tra bốn cặp tệp bằng chứng. Truy vấn lịch sử giới hạn đến #139. Ngày bài và trạng thái hiện tại trong `tickets` có thể thay đổi nếu kho tiếp tục hoạt động.
