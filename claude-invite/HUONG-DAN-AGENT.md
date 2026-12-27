# Thao tác với Kho vé Claude V3

Thư mục dự án là `claude-invite`. Mở **Kho vé Claude** trên Desktop hoặc chọn tiện ích **Vé Claude** trong Chrome.

## Tiếp quản phiên mới

Từ thư mục dự án chạy `python -B native/manage.py brief`. Lệnh chỉ đọc SQLite, không mở Chrome, khởi tạo kho hay đổi trạng thái. Đọc `lastJob` và `recentX` riêng vì phiên gần nhất có thể chỉ kiểm tra lại kho. `workerAgeMs` là tuổi tín hiệu từ bảng Chrome, không chứng minh X truy cập được. Nếu tín hiệu cũ, kiểm tra lại trạng thái trước khi nói phiên vẫn chạy. Nếu người dùng yêu cầu dừng phiên, ưu tiên lệnh dừng.

| Yêu cầu trong ngữ cảnh Kho vé | Việc agent phải làm |
| --- | --- |
| Đọc log, kiểm tra lỗi, sửa tool | Đối chiếu báo cáo với mã và yêu cầu mới nhất. Thử thay đổi trên dữ liệu cục bộ. Không suy ra yêu cầu tìm thật. |
| Tìm vé, tự tìm đi | Agent trực tiếp đọc X và đối chiếu kho theo quy trình bên dưới. Theo dõi đến khi có kết quả hoặc kết thúc, báo rõ nếu bị chặn. |
| Test tìm vé N phút | Chạy một phiên tìm thật trên X với đúng thời lượng, xác nhận mã phiên, nguồn, tiến độ và kết quả. Không thay bằng test mô phỏng. |
| Tiếp đi | Bám vào tác vụ vừa được giao. Giữ phiên đang chạy. Chỉ tiếp tục phiên tạm dừng khi đúng yêu cầu và nguyên nhân đã được giải quyết. Nếu tác vụ không rõ, làm rõ trước khi tạo phiên khác. |
| Rollback về nguyên bản | Đối chiếu bản sao, khôi phục đúng phiên bản yêu cầu, kiểm tra lại mã và bản đang nạp. Không kèm tính năng mới hay tự khởi chạy lại. |

### Những quyết định đã chốt ngày 25/12/2026

- Mục tiêu là tìm vé Claude Pro một tuần từ bài và phản hồi công khai trên X, loại trùng rồi kiểm tra độc lập. Chỉ tính thành công mới khi cùng phiên có `fresh=1` và `state=ok`. Đếm riêng vé cũ kiểm tra lại. Không cam kết phiên nào cũng có vé.
- Người dùng đã bác bỏ việc 3.4 chuyển X thành nhập ngoại tuyến, trần 12 trang/giờ và nghỉ bắt buộc 2 phút. Mốc rollback là **3.3.2**. Giữ tìm X trực tiếp, đọc bình luận, nhận diện thẻ rút gọn và quyền dừng của người dùng. Không tự thêm hạn mức, bỏ tính năng hoặc đánh đồng thử cục bộ với tìm thật.
- Bản 3.3.3 thay đổi nhịp theo nội dung và thêm độ ngẫu nhiên. Khi đánh giá, kiểm tra cả trang tải chậm, bài lặp, lỗi nguồn, dừng, tiếp tục và dữ liệu kho. Không coi nhịp ngẫu nhiên là bảo đảm tránh xác minh. Dừng nguồn khi X giới hạn, yêu cầu đăng nhập hay xác minh.
- Mốc lịch sử **#26** đã dừng theo yêu cầu sau 8 phút 42 giây. 100 lượt thấy link, 1 loại theo ngày, 15 lặp, 38 đã có, 42 đã lưu trữ, 4 mới đều không khả dụng. Không tự chạy nốt 30 phút. Luôn dùng `brief` cho hiện trạng.
- Trong **#19**, nhật ký lúc 02:39:08 và 02:39:44 giờ Việt Nam ghi hai lô agent bổ sung 15 và 16 link. Vì vậy số kho xử lý lớn hơn số qua lọc của tiện ích 31. Không quy hết cho tiện ích hay suy ra lỗi mất dữ liệu. Từ 3.3.3, `inputs.panel`, `agent` và `unmarked` đếm riêng các lượt kho nhận, trước khi gộp trùng. Đây là nguồn gửi link, chưa phân bổ kết quả từng vé theo người gửi.

### Thay đổi từ 3.3.8

- Phiên X mới có `replyFirst`. Giữ nguyên tuổi bài và phạm vi nguồn đã chọn. Thử URL trong phản hồi trước, ưu tiên phần giao với tháng 6–8/2026 và xen kẽ tháng khác. Đây là giả thuyết từ mẫu #104. Khi đánh giá, đối chiếu số đích mới, số đã áp dụng và thời gian đọc ở từng nhóm. Không suy từ tỷ lệ cũ sang phiên mới.
- `brief` ghi `referralSignals` theo cả phiên. `guestValid` chỉ xác nhận mã hợp lệ. Phải có thông báo áp dụng đúng đích mới tính thành công. `contest` tương ứng `state=other`. `noRecord`, `conflict` và `otherCampaign` cần xem lại. `unseen` nghĩa là không có phân loại từ phản hồi mã, khi đó đọc kết quả trang. Không đổi nhãn vé cũ theo ngày đăng.
- Chrome riêng sử dụng Network trong DevTools của cửa sổ kiểm tra. Không dùng hồ sơ cá nhân để chạy chế độ này. Khi phát hiện giới hạn hay yêu cầu xác minh, dừng và giữ vé trong hàng đợi. Không gửi lại yêu cầu lấy mã riêng để thử vượt giới hạn.

### Điều kiện báo kết quả

1. Xác nhận đúng phiên, thời lượng đặt và thời gian thực tế. Nêu trạng thái nguồn và lỗi. Mở được tab chưa chứng minh đã đọc được bài. Hết nội dung, người dùng dừng, lỗi nguồn và hết giờ là các kết quả khác nhau.
2. Đối chiếu `passed` (lượt thấy trừ loại ngày, lặp và link cũ đã bỏ qua tại tiện ích `excluded`) với kho. `gap` lấy `passed` cộng lượt agent và chưa phân loại, trừ lượt đã có, lưu trữ, sai định dạng, loại theo ngày tại kho (`ineligible`), gộp đích và tổng `freshX`. `reviewedX` ghi riêng kết quả kiểm tra lại các link đã có, không trừ thêm lần nữa. `null` là thiếu dữ liệu. Nếu khác 0, kiểm tra thời điểm ghi và các lô bổ sung, không sửa lịch sử để ép khớp.
3. Báo vé mới đã áp dụng kèm thời điểm, kết quả cũ kiểm tra lại, số còn chờ hoặc chưa rõ. Nếu chỉ thử bằng Chromium cục bộ, ghi rõ chưa kiểm chứng trên X thật. Không nhận ưu đãi thay người dùng.

## Khi người dùng giao cho agent tìm vé

“Tìm vé” hoặc “tự tìm đi” là yêu cầu tìm trực tiếp trên X trong phiên hiện tại. Dùng Kho vé để đối chiếu, lưu và kiểm tra kết quả. Người dùng muốn agent theo dõi đến khi có kết quả. Tránh mở một phiên tự quét rồi để người dùng tự xem log. Không tự lập lịch hay sửa mã khi chỉ được giao tìm vé.

**Không lấy vé người khác mới đăng.** Kiểm tra ngày của chính bài hoặc phản hồi chia sẻ vé trước khi đưa vào kho. Bỏ qua phản hồi mới dưới bài cũ và nội dung chưa xác định được ngày. Bắt đầu với khoảng 3–9 tháng tuổi. Không hạ tuổi bài xuống 0 tháng để chạy theo số lượng. “Vé mới” trong báo cáo nghĩa là vé chưa có trong kho.

**Vì sao tìm bài cũ?** Theo kinh nghiệm của người dùng, bài vừa đăng còn nhiều người thấy nên vé có thể hết trong vòng 30 phút. Không dùng 30 phút làm mốc bắt đầu lấy vé. Mục tiêu là tìm đường dẫn trong bài cũ đã ít người xem. Nếu Claude cấp thêm lượt cho chính đường dẫn từng hết vé, ít người sẽ quay lại dùng số lượt đó. Chưa xác nhận được cơ chế hay chu kỳ cấp thêm. Chỉ ghi nhận vé khả dụng khi kiểm tra thực tế và ghi rõ thời điểm. Nếu đường dẫn đã có trong kho, tính riêng vào nhóm kiểm tra lại.

1. Đọc trạng thái và lịch sử gần nhất. Nếu có phiên đang chạy, giữ nguyên phiên ấy. Kiểm tra xem có lượt tìm nào không đọc được bài hoặc chỉ thấy link cũ.
2. Đọc trang tìm kiếm X công khai qua tab nền của tiện ích trong hồ sơ người dùng đã chọn. Người dùng đang làm việc trên Desktop. Không mở cửa sổ tìm thủ công, chuyển tab, đưa Chrome lên trước, chiếm chuột, bàn phím hoặc clipboard. Khi cần đọc thêm, giữ nguyên tab đang chọn và chỉ thao tác trong tab nền của phiên. Ưu tiên tìm URL lời mời ở bài từ 3 đến 9 tháng trước và đọc các phản hồi liên quan. Chọn khoảng ngày theo ngày hiện tại, đổi khoảng khi kết quả lặp. Tuổi bài chỉ giúp chọn nơi tìm. Các thẻ chỉ hiện “From claude.ai” có thể chứa link rút gọn, cần xác nhận đích.
3. Đối chiếu cả URL rút gọn, URL đích và lưu trữ. Dùng chức năng nhập và kiểm tra của kho cho ứng viên mới. Không khôi phục vé đã gỡ. Không tự đổi VPN, lấy cookie, đăng nhập, nhận ưu đãi hoặc vượt giới hạn truy cập. Nếu gặp yêu cầu xác minh hay giới hạn, dừng nguồn tương ứng và báo rõ.
4. Khi trang hiện “Đã áp dụng”, báo sớm số vé và thời điểm kiểm tra. Phân biệt vé mới và vé cũ vừa kiểm tra lại. Không tính kết quả lưu từ phiên cũ là xác nhận mới. Nêu rõ những gì chưa kiểm tra xong. Vé có thể đổi trạng thái sau thời điểm ghi nhận.
5. Khi kết thúc, đóng riêng các tab tìm kiếm do agent tạo nếu chúng vẫn ở trang đó. Giữ nguyên các tab và tác vụ của người dùng.

## Câu lệnh mẫu người dùng có thể gửi

- “Đọc log mới nhất, cho tôi biết phiên dừng vì sao, nguồn nào gặp lỗi và kho còn bao nhiêu vé từng áp dụng.”
- “Gỡ vé số 42 khỏi kho, giữ bản lưu trữ.” Nếu người dùng muốn làm ngược lại, dùng “Khôi phục vé số 42.”
- “Kiểm tra lại các vé chờ và chỉ đăng nhập. Giữ nguyên vé đã gỡ.”
- “Tạm dừng phiên đang chạy và báo số vé còn trong hàng đợi.”

## Xem trạng thái và điều khiển

Chạy trong thư mục dự án bằng PowerShell 7. Lệnh trạng thái chỉ in số liệu tổng hợp. Không in nội dung kho, cookie hay URL lời mời vào cuộc trò chuyện.

| Lệnh | Tác dụng |
| --- | --- |
| `python -B native/manage.py brief` | Đọc tổng kho, phiên cuối và tối đa 5 phiên tìm X gần nhất |
| `python -B native/manage.py find-x --minutes 30 --engine dedicated` | Ví dụ tìm thật 30 phút trên X, kiểm tra bằng Chrome riêng theo lựa chọn của người dùng. Thay 30 bằng số phút được giao. Khi bỏ `--engine`, kho chọn lại Chrome riêng nếu phiên tìm X gần nhất dùng chế độ này, còn lại dùng ẩn danh thu nhỏ. Tuổi tối thiểu `--months` mặc định 3 tháng. Chỉ kiểm tra vé mới theo mặc định. Dùng `--recheck` khi cần kiểm tra vé cũ. |
| `python -B native/manage.py add-x 19 --term url` | Ví dụ gửi ứng viên do agent đọc trực tiếp vào phiên X đang chạy. Thay 19 bằng mã phiên hiện tại. Truyền mảng JSON gồm các trường `url`, `date` (YYYY-MM-DD của chính bài hoặc phản hồi, bắt buộc) qua stdin, không ghi link vào dòng lệnh hoặc chat. Chọn đúng nhóm url, pass hoặc trial đã bật |
| `python -B native/manage.py status` | Đếm kho và xem phiên mới nhất |
| `python -B native/manage.py history` | Xem 5 phiên gần nhất, số liệu theo nguồn và các báo cáo V2 còn trong nhật ký gần đây |
| `python -B native/manage.py pause` | Tạm dừng phiên |
| `python -B native/manage.py resume` | Tiếp tục phiên tạm dừng |
| `python -B native/manage.py stop` | Kết thúc phiên |
| `python -B native/manage.py archive 42` | Gỡ vé có số 42 khỏi kho |
| `python -B native/manage.py restore 42` | Khôi phục vé có số 42 |
| `python -B native/manage.py check 42` | Kiểm tra riêng vé 42 bằng ẩn danh thu nhỏ |

Số 42 chỉ là ví dụ. Dùng đúng số vé mà người dùng yêu cầu. Nếu chỉ có link, dán vào **Tìm theo số vé hoặc link** trong ứng dụng để đối chiếu. Vé đã gỡ vẫn có thể tìm trong **Lưu trữ**. Không xóa thủ công dòng SQLite vì còn có bảng liên kết giữa URL gốc và URL rút gọn.

`add-x` chỉ bổ sung vào đúng phiên tìm đang chạy. Nếu thấy `inactive` hoặc `trialDisabled`, kiểm tra lại trạng thái, không tạo phiên khác để nhập bù. Với tìm thủ công khi chưa có phiên, dùng Nhập link và kiểm tra riêng các vé mới, ghi nhận kết quả theo mã vé và thời điểm. Không tính cả hàng đợi cũ vào kết quả mới.

## Đọc báo cáo

- Từ 3.3.6, phiên tìm X mới có `resolveX=true` và mặc định `wideX=true`. `x_short` giữ tạm link chờ phân giải riêng với vé. Chỉ khi đã xác định URL Claude hợp lệ, kho mới gắn bí danh hoặc tạo vé và xếp hàng. `brief` trừ thêm `awaiting`, `repeatedShort`, `outside`, `notInvite`, `unresolved` khi tính `gap`. `redirectBlocked` đếm số lần bị chặn, link đó vẫn thuộc `awaiting`. `appliedX` ghi mã vé mới và thời điểm khi đúng đích có thông báo áp dụng của phiên. Không lấy giờ kiểm tra gần nhất trong kho thay cho thời điểm này.
- `cursor.X.moves` lưu các lần đổi vị trí truy vấn chưa mở sau lượt đọc có link nhưng không thêm đích mới. Lượt lỗi tải không dùng làm tín hiệu đổi ưu tiên. Khi thử cục bộ từ thư mục gốc của repo, dùng `python -B claude-invite/tests/redirect_test.py kiem-chung-link-x-123/replay.py` để so sánh trực tiếp hàng đợi với đáp án. Chỉ dùng SQLite tạm, Chrome không truy cập X thật và mô phỏng chuyển hướng cùng việc mở trình kiểm tra.

- Bản 3.3.5 cho phép tab tìm X sang lượt mới trong lúc chờ bình luận. Trong `network.thread`, `expected` là số phản hồi được báo trên bài, `replies` là số mã bài khác nhau quan sát được sau bài gốc. Đối chiếu với `result`, `loading` và `hidden`. Số mục đã đọc có thể gồm bài gốc. Khi Chrome gộp nhịp cập nhật, phiên X đã ghi nhận chạy nền chờ tín hiệu tối đa 90 giây. Các lượt kiểm tra riêng vẫn dùng mốc 60 giây.

- Bảng SQLite `x_seen` lưu ID và ngày của bài hoặc phản hồi đủ tuổi từ các trang đọc bằng bản 3.3.4. `ranges[].previous` đếm ID gặp lại từ phiên trước. Gặp lại bài vẫn xét link mới trong bài. Chỉ bỏ qua bình luận khi đã đọc đủ và số lượng còn khớp.
- Lệnh `brief` trả về `recentX[].network.search` và `network.thread` cho lần mở gần nhất của từng nhóm nếu có nhật ký mạng.

- Trong `progress.sources.X.diagnostics`, `search` lưu từng lần mở trang tìm, `thread` lưu 16 lần mở bình luận gần nhất. `number` là số lượt trong từng nhóm. `start` là thời điểm Unix tính bằng mili giây. `readyMs`, `firstMs`, `elapsedMs` lần lượt đo từ lúc mở đến khi trang sẵn sàng, đọc mục đầu và kết thúc. `http` đếm phản hồi theo trang chính, SearchTimeline, TweetDetail, TweetResultByRestId và nhóm khác. `limit` chỉ nhóm trả 429. HTTP 200 chưa xác nhận có bài. Khi bộ đọc báo lỗi, xem thêm `hidden`, `loading`, `hasArticle` và `error`. Trường vắng mặt nghĩa là chưa có dữ liệu.

- Nếu X trả HTTP 429 trong lúc tải thêm bài, phần đọc X dừng và ghi `blocked`. Dừng cả thao tác X thủ công, theo dõi riêng kết quả Claude của các link đã nhận. Nếu Claude yêu cầu xác minh hoặc giới hạn, giữ trạng thái tạm dừng. Không tự khởi động lại. Khi đó vé chờ vẫn giữ kết quả và giờ kiểm tra trước đó. Không tính kết quả này vào phiên mới. Bảng phiên cho phép người dùng chọn trình kiểm tra khi tiếp tục.
- Từ 3.3.4, phiên mới dùng `xPlan=5`. Lịch được lưu trong `cursor.X.order` theo từ khóa, chế độ phản hồi và khoảng ngày. `perRound` tính riêng vé mới và kết quả đã áp dụng của tiện ích theo lượt, kể cả link từ bình luận. Lô agent không gán cho lượt của tiện ích. Xem `ranges` để biết ngày thực tế của từng lượt. Chỉ các lượt đọc xong hoặc có thông báo không có kết quả được tính vào lịch sử phủ khoảng ngày. Phiên cũ có thể ghi `shownThreads`. Bản chạy nền không chuyển tab khi phản hồi bị kẹt.

- Khi tạo lịch mới, truy vấn bị ngắt sau khi đọc nhiều mục nhưng thu được ít link mới hoặc gặp lại nhiều bài sẽ được hạ ưu tiên nếu chưa có vé áp dụng. Tổng mục đã đọc trong mỗi lượt bằng `blocks + replyBlocks`. `previous` tính cả bài và bình luận. Lỗi tải trang trước khi đọc được mục nào không xóa số liệu lần đọc trước. Lịch đang chạy hoặc tạm dừng vẫn giữ thứ tự cũ.

- X dùng tab nền trong cửa sổ chứa bảng Kho vé. `deferred` đếm các bài chỉ có link đã biết được xếp sau để vẫn có thể đọc bình luận mới. `cached` đếm bài được bỏ qua vì đã đọc đủ và số phản hồi còn khớp. Lịch mới xen kẽ các truy vấn đa ngôn ngữ, URL và khoảng rộng. Lịch cũ tiếp tục theo cấu hình đã lưu. Xem `round`, `totalRounds`, `blankRounds`, `partialRounds`, `skipped` và `progress.sources.X.ranges` để biết phần đã đọc. `since` gồm ngày đầu, `until` loại ngày cuối. X có thể trả kết quả thiếu. Số liệu khớp kho chỉ xác nhận các lượt đã gửi.

- `job=null` nghĩa là V3 chưa có phiên nào. `running` đang chạy, `paused` đã giữ hàng đợi và `done` kết thúc. Xem `reason` và `elapsed` tính bằng mili giây. Phiên có thể kết thúc trước thời gian đặt nếu đã hết nội dung hoặc không đọc được nguồn nào.
- `progress.sources` ghi trạng thái nguồn. `blocks` là số mục đã đọc, `candidates` là lượt thấy link trước khi loại trùng. Đây không phải số vé mới.
- Từ 3.2.0, `job.keywords` thống kê theo nhóm X đã tìm thấy link đầu tiên. `url` gồm /referral/ và /ref/, `pass` gồm Claude guest pass và số nhiều, `trial` là Claude Pro trial. Đọc `added` và `ok` riêng. Phiên cũ chưa có số liệu theo nhóm. `progress.sources.X.repeated` là lượt trùng đã bỏ qua trong phiên, `filtered` là lượt loại theo ngày, `cached` là bài đã đọc gần đây được bỏ qua.
- `counts` trong phiên chia theo nguồn, kết quả và `fresh`. Chỉ đếm `fresh=1` và `state=ok` nếu người dùng hỏi có bao nhiêu vé mới từng báo áp dụng. `pending` đang chờ, `login` chỉ thấy đăng nhập, `unknown` chưa đủ bằng chứng, `dead` trang báo không khả dụng, `archived` bỏ qua do đã gỡ.
- Báo cáo V2 có trường `done` nhưng có thể thiếu lý do dừng. Không suy diễn việc bị chặn chỉ vì nguồn đạt 0 mục. Xem `%LOCALAPPDATA%\ClaudeInviteCheck\V3\latest.json` nếu cần bản tổng hợp của lần tạm dừng hoặc kết thúc gần nhất.
- Báo cho người dùng thời gian thực chạy, nguồn lỗi, kết quả đã xác nhận, những gì chưa rõ và trạng thái phiên sau thao tác. Không gọi các kết quả cũ là vé chắc chắn còn dùng được.

Trạng thái `broken` là link thiếu mã hoặc trang không tồn tại. Không suy ra vé đã dùng từ lỗi 404.

Khi người dùng báo đứng, đọc `job.status`, `reason`, `progress.sources`, số vé chờ và lỗi theo từng nguồn. Đếm lượt thấy link riêng với số vé đã kiểm tra. Nếu VPN gây chậm, giữ Reddit tắt và bật **Tải nhẹ** cho các tab quét X. Chỉ thay đổi trạng thái VPN khi người dùng chủ động yêu cầu. Phiên tạm dừng vẫn giữ vị trí đọc sau khi người dùng gỡ các vé đang chờ.

## Dùng giao diện

**Tìm vé mới** cho phép chọn từng nguồn hoặc cả ba. X được chọn sẵn. Facebook và Reddit chỉ bật khi được yêu cầu. Chọn thời gian, tuổi bài và nhấn **Bắt đầu**. **Kiểm tra lại kho** cho phép chọn từng nhóm trạng thái. Dùng **Lịch sử** để xem diễn biến. Giữ tab Kho vé mở lúc đang chạy.

Từ 3.2.1, X mặc định tìm theo URL lời mời và Claude guest pass. Cụm Claude Pro trial chỉ chạy cuối phiên khi bật tùy chọn tương ứng. Xếp bài chưa gặp lên trước khi đọc bình luận. Số link mới trong bảng là số link mới vào hàng đợi sau khi loại trùng. Một link rút gọn có thể được gộp sau khi xác định đích. Đọc riêng số vé đã áp dụng.

Từ 3.2.2, phiên mới tìm URL trước các cụm từ. Trong tiến độ X, số thẻ tên miền Claude có thể bao gồm link đã có trong kho. Xem số bài đã mở, lỗi, đang chờ và bỏ qua do ba trang bình luận trống liên tiếp. Phân biệt số link chờ kiểm tra với số bài chờ đọc bình luận.

Từ 3.3.1, xem thêm progress.inventory theo nguồn. Các trường known, archived, invalid, merged và mergedArchived lần lượt ghi lượt đã có trong kho, đã lưu trữ, sai định dạng, trùng đích trong kho và trùng đích trong lưu trữ. Không suy đoán các số này cho phiên cũ. Xem blankRounds và searchError của nguồn X để phân biệt lỗi trang tìm kiếm với lỗi bình luận. Trong Lịch sử, Dùng lại cài đặt mở biểu mẫu và chưa chạy phiên mới.

Nếu nguồn yêu cầu đăng nhập, người dùng tự đăng nhập trong Chrome. Với VPN dạng tiện ích, dùng **Tìm vé mới → Thử kết nối X và Reddit trong Chrome** để kiểm tra cùng hồ sơ đọc bài. Kết quả từ Python hoặc curl có thể khác. Ghi rõ lỗi từng nguồn, chẳng hạn `ERR_CONNECTION_TIMED_OUT`. Chỉ người dùng quyết định việc bật VPN. Tôn trọng giới hạn và yêu cầu xác minh. Công cụ không tự đổi IP, lấy cookie, gửi lời mời hoặc kích hoạt ưu đãi.

[Hướng dẫn sử dụng đầy đủ](README.md)
