# Kho vé Claude V3

Mở **Kho vé Claude** trên Desktop. Bạn cũng có thể bấm biểu tượng tiện ích trong Chrome. Hai cửa sổ dùng chung kho SQLite trên máy.

Mở [Tim-10-ve.cmd](./Tim-10-ve.cmd) để tìm 10 vé mới từ bài và phản hồi công khai đủ một tháng. [Hướng dẫn tìm đa nguồn](./TIM-10-VE.md) giải thích cách đếm, cách dừng và cách dùng nguồn web khi X bị giới hạn.

![Kho vé với dữ liệu minh họa](preview.png)

## Tìm và kiểm tra vé từ 3.3.8

Phiên X mới ưu tiên URL `/referral/` trong phản hồi. Trong khoảng tuổi đã chọn, ứng dụng ưu tiên tháng 6–8/2026 theo kết quả của phiên #104. Khi còn đủ dữ liệu, cứ hai khoảng ưu tiên sẽ có một khoảng ở tháng khác để đối chiếu. Nếu cùng khoảng ngày có truy vấn bài gốc, ứng dụng đặt truy vấn ấy sau lượt đọc phản hồi. Các lượt tìm rộng, URL `/ref/`, từ khóa và ngôn ngữ khác vẫn được giữ. Phiên đang dở tiếp tục theo thứ tự đã lưu.

Khi mở vé, trình kiểm tra đối chiếu thông báo trên trang với phản hồi mà Claude gửi cho đúng mã. **Mã Guest Pass hợp lệ** chỉ là kết quả kiểm tra mã. Cột **Đã áp dụng** cần xác nhận trên trang. Mã của Claude Invite Contest được xếp vào **Khác chương trình**. Phản hồi `null`, mã không khớp và chương trình chưa nhận diện thuộc **Chưa rõ**. Nếu thiếu phản hồi mã, ứng dụng dùng thông báo trên trang như trước. Không suy ra số lần còn lại hoặc lý do mã mất hiệu lực.

Chế độ **Chrome riêng** mở DevTools trong cửa sổ kiểm tra riêng để đọc phản hồi qua Network. Cửa sổ có thể hiện thoáng qua và khởi động chậm hơn. Ở chế độ **Ẩn danh**, tiện ích chỉ theo dõi phản hồi trong tab kiểm tra do nó tạo. Ứng dụng chỉ lưu kết quả phân loại và số lượt, không lưu nội dung phản hồi. Các vé cũ giữ kết quả đã ghi đến lần kiểm tra tiếp theo.

## Thử nghiệm hai hồ sơ từ 3.3.7

Phiên thử dùng hai hồ sơ đọc X, một kho chung và một trình kiểm tra. Hồ sơ chính điều khiển phiên. Hồ sơ phụ chỉ gửi ứng viên đủ tuổi. Từng hồ sơ đọc các tuần xen kẽ từ 3 đến 9 tháng trước theo mặc định. Tuần chưa đọc được chia thành khoảng 7 ngày, tuần đã đọc chia thành 3 ngày, tuần từng có đích mới chia thành từng ngày. Một số khoảng ở ranh giới có thể ngắn hơn. Lịch khởi đầu xen kẽ bài gốc, phản hồi, hai dạng URL, “Claude guest pass” và cụm từ khác. Tỷ trọng thực tế còn tùy kết quả và thời lượng.

Thử nghiệm hai hồ sơ chỉ bật bằng dòng lệnh hoặc tệp chạy đa nguồn. Để thử lại khi có yêu cầu, mở bảng Kho vé trong hồ sơ chính, đóng bảng Kho vé ở hồ sơ phụ và dùng PowerShell từ thư mục dự án. Ví dụ dưới đây chạy 6 phút. Biến `$job.id` là mã phiên vừa tạo. Thay `Profile 25` bằng tên thư mục hồ sơ phụ đã cài tiện ích nếu máy khác.

```powershell
$job = python -B native/manage.py find-x --field-test --engine dedicated --minutes 6 | ConvertFrom-Json
python -B native/manage.py attach-profile $job.id "Profile 25"
python -B native/public_feeds.py $job.id
python -B native/manage.py brief
```

Lệnh `public_feeds.py` đọc kết quả tìm kiếm công khai từ Hacker News, GitHub và Lemmy. Có thể chọn riêng bằng `--source Lemmy`. Khi một nguồn báo lỗi, lệnh dừng đọc nguồn đó. Chỉ nhập đích Claude trực tiếp có ngày đăng hợp lệ. Bỏ qua nội dung có mốc chỉnh sửa quá mới. Kho giữ kết quả cũ và loại đích đã lưu trữ. Dữ liệu API và hồ sơ phụ có thể không đầy đủ khi một trang bị lỗi, hồ sơ bị đóng hoặc thời gian kết thúc.

Trong `brief`, xem riêng `reader` của hồ sơ chính, `partner` của hồ sơ phụ, `feeds` cho lượt nhập, `feedResults` cho kết quả theo đích và `feedApplied` cho xác nhận mới. `known` có thể gồm lượt gặp lại ngay trong phiên. Không cộng lượt gặp lại vào số đích mới. Khi tạm dừng hoặc kết thúc, trang phụ ngừng đọc. Không tự mở lại nguồn bị chặn.

## Giao diện và thao tác nhanh

- Bấm biểu tượng mặt trăng hoặc mặt trời trên thanh trên cùng để đổi nền sáng và tối. Bản desktop và tiện ích Chrome dùng chung lựa chọn trên máy.
- Nhấn **Ctrl K** để tìm theo số vé hoặc link. Bấm **Xóa lọc** để xem lại toàn bộ danh sách ở mục đang mở.
- Bấm số vé để xem nguồn, ngày đăng, thời điểm kiểm tra và lý do xếp loại. Mã vé được che trên màn hình. **Chép link** sao chép địa chỉ đầy đủ.
- Nút mũi tên vòng tròn ở góc trên làm mới dữ liệu hiển thị. Nút mũi tên lên xuất hiện khi cuộn xuống danh sách.
- Trong **Lịch sử**, chọn **Dùng lại cài đặt** để xem và chỉnh cấu hình của một phiên tìm cũ. Chỉ khi bấm **Bắt đầu** thì phiên mới chạy. Các link đã có trong kho hoặc lưu trữ vẫn được loại trùng.
- Từ bản 3.3.1, dòng **lượt qua lọc** đếm các lượt còn lại sau khi lọc ngày và trùng trong phiên. Kho ghi riêng số đã có, số đã lưu trữ, địa chỉ không hợp lệ và link rút gọn được gộp sau khi kiểm tra. Phiên cũ chỉ hiển thị các số liệu đã ghi được.
- Khi trang tìm kiếm X đã tải nhưng không hiện nội dung bài, ứng dụng ghi lại lượt bị bỏ qua và chuyển sang lượt kế. Nếu tình trạng này lặp lại ba lượt liên tiếp, ứng dụng dừng phần tìm kiếm X. Mỗi nguồn vẫn dừng ngay khi gặp giới hạn, yêu cầu xác minh hay đăng nhập.
- Từ bản 3.3.2, nếu X mở `x.com/account/access`, ứng dụng giữ tab đó và ghi lý do dừng vào **Lịch sử**. Tự hoàn tất xác minh trên X, sau đó đóng tab xác minh nếu nó còn mở. Phiên đã dừng sẽ không tự chạy lại.
- Bản 3.3.3 vẫn tìm trực tiếp trên X. Khoảng nghỉ và độ dài mỗi lần cuộn có phần ngẫu nhiên, có thêm thời gian khi xuất hiện nhiều bài hoặc vừa mở phản hồi. Trang chưa hiện nội dung thì chờ. Trang tìm kiếm và trang bình luận dùng chung mốc chờ trước khi mở tab tiếp theo. Việc xác minh hoặc giới hạn truy cập vẫn có thể xảy ra.
- Từ 3.3.5, tab tìm X có thể sang lượt kế tiếp trong khi tab bình luận còn tải. Mỗi phản hồi vẫn dùng ngày của chính nó và được tính vào lượt tìm ban đầu. Nếu chưa hiện đủ phản hồi, kho ghi nhận lần đọc chưa hoàn tất. X báo giới hạn hoặc yêu cầu xác minh sẽ dừng cả hai tab đọc.
- Từ 3.3.6, phiên tìm X mới gom cả link rút gọn thiếu ngữ cảnh theo mặc định. Trong **Tùy chọn nâng cao** có thể tắt riêng cho X. Kho đối chiếu ngày, URL và bí danh, phân giải chuyển hướng HTTPS qua các miền được phép rồi mới giao đích vé hợp lệ cho trình kiểm tra. Bước phân giải chạy bằng Python trên máy, nên kết nối có thể khác Chrome khi dùng VPN dạng tiện ích.
- **Lịch sử** tách link chờ phân giải, đích ngoài, đích không phải vé, chưa rõ đích và lần bị chặn. Chỉ đích hợp lệ mới vào hàng kiểm tra. Khi có thông báo áp dụng cho vé mới, phần X hiện số vé và thời điểm kiểm tra của chính phiên đó.
- Khi tìm mới, kho ưu tiên nhóm từ khóa từng cho link mới, xen kẽ tìm theo URL và phản hồi, hạ ưu tiên các nhóm thường xuyên không trả link. Thứ tự phiên đã lưu vẫn giữ nguyên khi tiếp tục. Nếu lần tìm X gần nhất dùng Chrome riêng, biểu mẫu tìm mới sẽ chọn lại Chrome riêng. Cửa sổ kiểm tra có thể xuất hiện thoáng qua.
- Trong **Lịch sử**, dòng **Lượt gửi vào kho** tách lượt do tiện ích gửi và lượt agent bổ sung. Nếu thiếu thông tin nguồn gửi, lượt đó thuộc nhóm **Chưa phân loại**. Cả hai cách tìm đều đối chiếu cùng kho. Một link mới vào hàng đợi chỉ được tính là vé áp dụng khi trang thực sự hiện thông báo.

![Chế độ tối với dữ liệu minh họa](preview-dark.png)

## Ba thao tác thường dùng

1. **Tìm vé mới** → chọn nguồn → **Bắt đầu**. Mặc định chỉ chọn X, chạy tối đa 30 phút và lấy bài từ ba tháng trở lên. Mỗi phản hồi phải có ngày riêng và đủ tuổi. X bỏ qua nội dung thiếu ngày. Có các mức 15, 30, 60 phút hoặc tự đặt 1–240 phút.
2. **Đã áp dụng** → xem kết quả từng có thông báo xác nhận → **Kiểm tra** trên một dòng để cập nhật → **Chép** để lấy đường dẫn. Trạng thái có thể thay đổi sau lần kiểm tra. Các vé ghi “Từ V2” chưa có thời điểm kiểm tra đầy đủ.
3. **Gỡ** trên dòng đã dùng. Vé chuyển sang **Lưu trữ** và bị loại khỏi kho hoạt động, hàng chờ và file xuất mới. Nếu nhầm, bấm **Hoàn tác** trong 9 giây hoặc **Lưu trữ → Khôi phục** bất cứ lúc nào. Gỡ không sửa các file TXT cũ. Các link rút gọn đã biết cũng bị loại. Link rút gọn mới trỏ tới vé cũ chỉ nhận ra sau khi xác định đích.

Dán link vào ô tìm kiếm để tìm đúng dòng. Cũng có thể nhập số vé, ví dụ `#0042`. Mỗi trang hiển thị tối đa 50 dòng. Bấm dấu **?** để xem hướng dẫn trong ứng dụng.

## Xem lại kho và đọc kết quả

- **Kiểm tra lại kho** mặc định bỏ qua vé không khả dụng, link lỗi và mã khác chương trình. Có thể chọn chỉ các vé từng áp dụng, các vé cần kiểm tra hoặc toàn bộ kho hiện tại.
- Từ 3.3.4, **Tìm vé mới** bỏ qua các URL đã có, kể cả link rút gọn đã biết, link chờ và vé đã gỡ. Với link rút gọn lạ, kho có thể phải mở trang để xác định đích. Nếu đích đã có, kho gộp liên kết và giữ nguyên kết quả cũ. Muốn kiểm tra cả vé cũ, bật tùy chọn tương ứng trong **Tùy chọn nâng cao** hoặc dùng **Kiểm tra lại kho**.
- **Link lỗi** gồm đường dẫn thiếu mã sau `/referral/` hoặc `/ref/` và trang không tồn tại. Các lỗi này không cho biết vé đã hết lượt hay chưa. **Đích khác** và **Sai đường dẫn** vẫn nằm trong nhóm cần kiểm tra. Di chuột lên nhãn để xem giải thích.
- **Cần kiểm tra** gồm các trạng thái chờ, chỉ thấy đăng nhập và chưa rõ. Lọc riêng từng loại bằng danh sách trạng thái. Di chuột lên nhãn để đọc lý do.
- **Đã áp dụng** chỉ phản ánh thông báo từng thấy. **Không khả dụng** cần thông báo rõ ràng từ trang hoặc xác nhận Guest Pass không hợp lệ khi chuyển đến đăng nhập. Nếu màn hình chỉ yêu cầu đăng nhập và không có bằng chứng loại mã, ứng dụng ghi **Chỉ đăng nhập**. Thử thách xác minh hoặc giới hạn yêu cầu sẽ tạm dừng lượt kiểm tra.
- **Nhập link** nhận nội dung dán hoặc file TXT tối đa 2 MB mỗi lần. Dữ liệu nhập mới ban đầu ở trạng thái chờ. **Xuất TXT** ghi các link đã áp dụng trong toàn kho đang hoạt động vào file mới `Downloads\Ve-Claude-*.txt`, không phụ thuộc bộ lọc trên màn hình. File chứa link đầy đủ nên cần giữ riêng.
- **Lịch sử** hiển thị thời gian thực chạy, lý do dừng, kết quả từng nguồn, tuổi bài và thao tác gần đây. Số mục đọc và số link thấy có thể gồm nội dung lặp sau khi trang tải lại. Số vé trong kho đã được loại trùng.
- **Tìm vé mới → X** luân phiên tìm theo URL, cụm từ tiếng Anh và tám ngôn ngữ khác, cả bài gốc lẫn phản hồi. Có thể bật thêm “Claude Pro trial”. Mỗi phiên ưu tiên khoảng ngày ít được đọc, có xét tỷ lệ link trùng và kết quả các lượt trước. Khoảng đã đọc có thể được chia thành 14 ngày, 7 ngày hoặc từng ngày. Vẫn có các truy vấn rộng và bài cũ hơn một năm.
- Giữ tab **Kho vé Claude** mở trong hồ sơ Chrome đã đăng nhập X. Có thể thu nhỏ Chrome. Trang tìm kiếm và bình luận chạy trong các tab nền cùng cửa sổ. Nếu bạn chọn một tab đang được đọc, tiện ích ngừng điều khiển tab đó và để nguyên cho bạn. Mặc định tiện ích kiểm tra bằng cửa sổ ẩn danh thu nhỏ. Trong Chi tiết của tiện ích Vé Claude, bật **Cho phép ở chế độ ẩn danh**. Tiện ích chờ Chrome xác nhận cửa sổ đã thu nhỏ trước khi tải vé.
- Chrome có thể tải ít nội dung hơn ở tab nền. Tiện ích giữ nguyên tab bạn đang dùng kể cả khi bình luận tải chậm. Khi X báo giới hạn HTTP 429, tiện ích dừng đọc X ngay cả khi một phần bài đã hiển thị. Các link đã gửi vào kho vẫn được kiểm tra nếu Claude cho phép.
- **Lịch sử → Hiệu quả từng lượt X** ghi từ khóa, thời gian, số mục, lượt link, link cũ lọc tại tiện ích và số vé mới, đã áp dụng theo lượt phát hiện đầu tiên. Vé do agent bổ sung được tính trong tổng phiên. Thứ tự tìm giữ nguyên khi tạm dừng và tiếp tục.
- Khi tìm theo URL vé, X có thể chỉ hiển thị **From claude.ai** trên thẻ xem trước. Ứng dụng xét thêm các thẻ này và kiểm tra đích rút gọn. Số thẻ hiển thị trong Lịch sử có thể bao gồm link trùng. Chỉ trạng thái **Đã áp dụng** cho biết trang đã hiện thông báo áp dụng ở lần kiểm tra đó.
- Nếu ba trang bình luận X liên tiếp không hiển thị bài sau thời gian chờ, phiên dừng mở thêm bình luận X. Lịch sử ghi số bài chưa đọc. Các lượt tìm chính vẫn tiếp tục khi còn thời gian và nguồn còn truy cập được. Đăng nhập, giới hạn truy cập hoặc xác minh vẫn dừng nguồn.
- Sau một lượt đọc xong có link nhưng chưa có đích mới và đã phân giải hết, kho có thể đưa truy vấn phản hồi ở khoảng ngày ít lặp lên trước, xen kẽ tìm URL với “Claude guest pass”. Các lượt đã đọc, đang đọc và bình luận chờ vẫn giữ số lượt gốc.
- SQLite giữ ID bài và phản hồi đủ tuổi qua các phiên. Gặp lại bài vẫn kiểm tra các liên kết mới trong nội dung đang hiện. Tiện ích bỏ qua bài đã đọc đủ nếu số phản hồi còn khớp và bộ lọc tương thích. Bài lỗi, thiếu dữ liệu hoặc có thay đổi được xét lại. Khi chỉ tìm vé mới, các bài chỉ chứa link đã biết được xếp sau để ưu tiên bài mới. Các truy vấn trùng khoảng ngày với lượt chỉ thấy vé cũ cũng được hạ ưu tiên. Nếu link rút gọn lạ chuyển đến vé đã có hoặc đã gỡ, Headless có thể dừng ngay trước khi tải trang vé và kho sẽ gộp link.
- **Lịch sử → X** liệt kê số link mới và số vé đã áp dụng của từng nhóm đã chạy. Một link chỉ tính cho nhóm đầu tiên đưa nó vào kho, kể cả khi tìm thấy trong bình luận của bài thuộc nhóm đó. Các lượt tìm có thể gặp lại cùng bài, nên nhóm chạy trước có lợi thế. Phiên cũ chưa lưu thông tin này.
- Bảng Chrome ghi nhớ tối đa 500 bài X trong một giờ khi số trả lời hiện rõ và khớp với số đọc được. Đổi bộ lọc, đổi số trả lời hoặc tải lại bảng sẽ khiến bài được đọc lại khi gặp. Nếu số trả lời giữ nguyên nhưng nội dung đã sửa, có thể bỏ sót thay đổi trong giờ đó.
- **Chrome riêng** đọc cả tiêu đề, văn bản và tên nút. Khi nội dung đã hiển thị nhưng thiếu thông báo vé, ứng dụng chờ ổn định 4,5 giây. Di chuột lên trạng thái để biết nguyên nhân. Lỗi mạng, chưa tải xong, điều kiện tài khoản và thông báo mâu thuẫn vẫn nằm trong **Cần kiểm tra**. Kết quả cũ chỉ thay đổi sau khi kiểm tra lại.

## Khi đang chạy

Giữ tab **Kho vé Claude · V3** trong Chrome. Desktop tự mở tab khi cần. Có thể dùng các tab cá nhân khác. Chỉ chạy một phiên trong kho tại một thời điểm.

- **Tạm dừng** giữ thời gian còn lại, hàng đợi và vị trí đọc gần nhất. **Tiếp tục** mở lại trang, có thể đọc trùng một số bài vì bảng tin thay đổi. Mất kết nối Chrome quá 60 giây sẽ chuyển phiên sang tạm dừng khi ứng dụng kiểm tra lại.
- Khi Claude yêu cầu xác minh hoặc giới hạn truy cập, phiên tạm dừng và vé vẫn nằm trong hàng đợi. Kho giữ kết quả và thời điểm kiểm tra trước đó. Kết quả cũ có thể đã thay đổi. Sau khi giải quyết yêu cầu trên Chrome, chọn trình kiểm tra trong bảng phiên và bấm **Tiếp tục**. Thay đổi lựa chọn không tự chạy lại.
- **Dừng** kết thúc phiên. Các vé đã ghi vẫn còn trong kho. Khi dừng giữa chừng, một cửa sổ kiểm tra riêng có thể cần thêm ít giây để đóng. Có thể chọn kiểm tra lại nhóm chờ để xử lý phần còn lại.
- **X** cần đăng nhập trong đúng hồ sơ Chrome. Công cụ đọc bài và câu trả lời đã tải. Chỉ mở bài có địa chỉ phù hợp trên nguồn đã chọn. Nếu một bài bị lỗi mạng, công cụ bỏ qua bài đó và tiếp tục hàng đợi. Nếu trang tìm kiếm bị timeout, công cụ thử lại tối đa hai lần sau 5 và 12 giây. Khi trang yêu cầu đăng nhập, xác minh hoặc giới hạn truy cập, nguồn đó được dừng.
- **Tải nhẹ** được bật mặc định để bỏ ảnh, video và phông chữ trong tab quét. Các quy tắc áp dụng theo từng tab, được gỡ khi đọc xong. Tùy chọn này không điều khiển VPN. Nếu mạng chậm, chỉ chọn X, tắt **Lấy cả link rút gọn thiếu ngữ cảnh Claude** và cân nhắc tắt **Mở bài để đọc bình luận**.
- **Đích khác** là kết quả kiểm tra một link. Chương trình chuyển sang link kế tiếp. Chỉ khi trang kiểm tra vé thực sự yêu cầu xác minh hoặc báo giới hạn thì cả phiên mới tạm dừng vì lý do đó.
- **Facebook** mặc định tắt. Sau khi đăng nhập, có thể bật nguồn này để đọc kết quả, bài và bình luận. Trang có thể chỉ tải một phần bình luận. Bài riêng tư, nút khác ngôn ngữ hoặc bố cục mới có thể khiến kết quả thiếu.
- **Reddit** mặc định tắt. Khi bật, công cụ lần lượt đọc các trang tìm kiếm bài viết và bình luận, theo độ liên quan rồi theo ngày mới nhất. Vẫn áp dụng tuổi bài đã chọn. Lỗi kết nối một nguồn không dừng các nguồn khác.
- **VPN dạng tiện ích** cần bật trong đúng hồ sơ Chrome chứa Kho vé. Chọn **Tìm vé mới → Thử kết nối X và Reddit trong Chrome**. Bấm **Thử lại** sau khi đổi kết nối. Khi báo **Đọc được**, quay về cửa sổ Kho vé, chọn nguồn rồi bấm **Bắt đầu**. Phép thử không thu thập link. Trình kiểm tra Chrome riêng, headless và bước mở rộng link rút gọn bằng Python không tự dùng VPN của hồ sơ này. Ứng dụng không tự thay đổi VPN.
- **Tùy chọn nâng cao** có ba cách kiểm tra. Chrome riêng mở cửa sổ ẩn danh bằng hồ sơ tách biệt và có thể hiện thoáng qua. Headless chặn ảnh, phông chữ và media, có thể gặp yêu cầu xác minh. Chế độ ẩn danh của tiện ích cần bật quyền ẩn danh và đóng các cửa sổ ẩn danh cá nhân trước. Mỗi lượt kiểm tra chỉ đọc thông báo. Công cụ không tự đăng nhập, điền thông tin hay bấm nhận ưu đãi.
- Chỉ dùng với nội dung bạn có quyền truy cập và lời mời được phép sử dụng. Xem [điều khoản Guest Pass](https://www.anthropic.com/legal/guest-pass-terms).

## Dữ liệu và cài đặt

Dữ liệu nằm ở `%LOCALAPPDATA%\ClaudeInviteCheck\V3\tickets.sqlite3`. Kho lưu cả URL đầy đủ. Hạn chế chia sẻ thư mục này. `latest.json` là báo cáo tổng hợp khi phiên tạm dừng hoặc kết thúc. Ứng dụng giao tiếp với Chrome qua Native Messaging. Không cần mở cổng mạng cục bộ.

Lần đầu mở bảng Chrome V3, tiện ích nhập phiên V2 còn truy cập được và bổ sung các link thiếu từ báo cáo TXT đúng mẫu của V2 trong Downloads. Các phiên cũ có thể biến mất khi tiện ích bị tải lại. Sao lưu trước khi thay bản V2. V3 giữ nguyên file TXT gốc.

### Cài trên máy Windows khác

1. Cài Chrome, Python 3.12, PowerShell 7 và Microsoft Edge WebView2 Runtime. Giải nén vào thư mục cố định.
2. Vào `chrome://extensions`, bật chế độ nhà phát triển, bấm **Tải tiện ích đã giải nén** và chọn thư mục `extension`. Chép ID tiện ích.
3. Mở PowerShell 7 tại thư mục vừa giải nén. Chạy `.\install.ps1` và dán ID. Trình cài đặt thêm thư viện, đăng ký Native Messaging cho tài khoản Windows hiện tại và tạo lối tắt Desktop.
4. Mở bảng tiện ích, kiểm tra dòng **Đã nối với kho**. Nếu Chrome có nhiều hồ sơ, luôn mở bảng này trong hồ sơ đã cài tiện ích trước khi chạy.
5. Để gỡ đăng ký Native Messaging, chạy `python native/setup.py --remove`. Gỡ tiện ích trong Chrome và xóa lối tắt nếu muốn. Dữ liệu SQLite được giữ lại.

## Kiểm thử cục bộ

Các bài thử dùng dữ liệu mẫu, kho tạm và máy chủ nội bộ. Bộ thử cần Playwright Chromium và thư viện cryptography. Chạy từng lệnh riêng. Bài `devtools_check.py` cần Google Chrome trên máy. Bài `private_resume_test.py` dùng một desktop Windows tách biệt để thử cửa sổ ẩn danh thu nhỏ.

`devtools_check.py` dùng Chrome DevTools Protocol để đối chiếu mã HTTP trong Network với kết quả bộ đọc vé trong Runtime. Bài thử gồm thông báo đã áp dụng, vé hết, yêu cầu xác minh và lỗi HTTP 403, 429, 503. Trình duyệt thử dùng hồ sơ tạm, không kết nối với phiên Chrome cá nhân. Bài thử không xác nhận tình trạng vé thật.

```powershell
python -m pip install cryptography psutil
python -m playwright install chromium
node --test tests/core.test.js tests/runner.test.js tests/scan.test.js
pwsh -NoProfile -File tests/verdict_test.ps1
python -B tests/dedicated_test.py
python -B tests/store_test.py
python -B tests/manage_test.py
python -B tests/inventory_test.py
python -B tests/desktop_test.py
python -B tests/headless.py
python -B tests/devtools_check.py
python -B tests/private_resume_test.py
python -B tests/extension_test.py
```

Xem thêm [Hướng dẫn cho agent](HUONG-DAN-AGENT.md).
