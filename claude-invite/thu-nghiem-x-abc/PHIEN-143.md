# Đọc phản hồi ngay khi cuộn X

**Kết luận cho phiên #143** · Ngày 27/12/2026, giờ Việt Nam. Có thể bỏ bước tự động mở từng bài trong lần thử này mà vẫn giữ được cả 230 đích Claude xác định. Mở riêng các bài mất thêm 22 phút 02 giây.

| Nơi đọc | Lượt | Thời gian ở trang | Cặp bài và đích | Đích khác nhau | Đích mới so với kho đầu phiên |
|---|---:|---:|---:|---:|---:|
| Kết quả tìm kiếm, gồm phản hồi | 58 | 19 phút 06 giây | 245 | 230 | 0 |
| Trang hội thoại | 70 | 22 phút 02 giây | 64 | 60 | 0 |

Cả 60 đích ở trang hội thoại đều có trên trang tìm kiếm tính đến cuối phiên. Một đích được thấy ở hội thoại trước. Cách tính theo thứ tự phát hiện sẽ ghi công cho hội thoại một lần. Khi xét phần chỉ hội thoại có, con số là 0. Tám lượt hội thoại phải nhường tab và một lượt thiếu dữ liệu giao diện. Một trang tìm cũng thiếu dữ liệu giao diện, hai trang báo trống.

Trong dữ liệu tìm kiếm X trả về có 41 phản hồi gắn được với 40 đích. Mở hội thoại tìm thêm hai phản hồi ngày 24/04. Cả hai dẫn đến #35, đã thấy từ phản hồi ngày 23/04 ngay lúc 16:58:35 trên trang tìm kiếm. Xem [từng cặp bài và đích](./bao-cao/cap-143.csv) và [từng đích](./bao-cao/dich-143.csv). Cột `search` và `thread` cho biết đích có trong dữ liệu thu được tại trang nào.

## Độ phủ và giới hạn

- Bộ thử đọc nội dung trang trong khi cuộn và phản hồi Network do chính trang yêu cầu. Trong riêng trang tìm kiếm, giao diện cho 172 đích và Network cho 227 đích. Sau gộp trùng có 230. Không thể suy ra cả 230 đều đã hiện trên màn hình. Trong toàn phiên, có thêm 10 đích đọc được qua giao diện khi mở hội thoại, đều đã có trong dữ liệu tìm kiếm.
- Trong [15 cặp bài và đích từ #140–141](./bao-cao/mau-143.csv), lần này gặp lại 12. Ba phản hồi còn thiếu đăng ngày 14, 17 và 25/09. Truy vấn URL chỉ tìm phản hồi bằng mọi ngôn ngữ dừng ở ngày 11/09. Mẫu này chưa đo được tỷ lệ bỏ sót của X trên cùng khoảng ngày.
- [58 truy vấn](./bao-cao/luot-143.csv) dùng các từ khóa và ngôn ngữ khác nhau. Không có đối chứng bỏ cả hai mốc ngày trong #143. Chưa chứng minh cách nào tăng số đích mới hoặc số vé áp dụng trên mỗi phút. Cả hai chỉ số ở X đều bằng 0.
- Từ 16:58:27 đến 17:43:50, chạy 45 phút 23 giây trong tối đa 240 phút, gồm cả chờ và chuyển trang. Đã dừng phần mở bài theo góp ý sau khi hết truy vấn. Kho nhận 428 đường dẫn X, gồm 220 đã biết, 205 lưu trữ và 3 dẫn ra ngoài. Chênh lệch bằng 0. Còn 11 đường dẫn không quy được về đích Claude, kể cả 3 đường dẫn ra ngoài.

## Vé đã kiểm tra

- **#944** do người dùng từng dán. Lần kiểm tra #142 lúc 16:56:50 cho tín hiệu `guestValid` và trang đúng đích báo “Đã áp dụng”. Đây là vé cũ, chưa nhận ưu đãi hộ người dùng. Vé có thể đổi trạng thái.
- **#143 đạt 0/10 vé mới áp dụng**. Kho ghi 10 mã mới trong nhóm Blog, gồm 1 từ note.com và 9 từ phản hồi LinkedIn. Chín mã cho tín hiệu `guestInvalid` ngay. Chrome không đọc được #1137 lần đầu. Lần kiểm tra riêng #144 lúc 17:44:12 xác nhận `guestInvalid` cho #1137. Không còn mã mới chờ hoặc chưa rõ. Tín hiệu này không chỉ ra nguyên nhân mất hiệu lực.
- Một số nguồn web trả 403 hoặc yêu cầu đăng nhập. Đã ngừng dùng các nguồn đó khi gặp hạn chế. Không có cơ sở coi dữ liệu này là toàn bộ bài chia sẻ trên các nền tảng.

## Kiểm tra lại số liệu tại máy

Chạy `python -B claude-invite/thu-nghiem-x-abc/doi_chieu_143.py` để tính lại từ nhật ký phiên và kho cục bộ. Thêm `--csv` để xuất lại bảng. Không xuất mã mời.

Sau #143, chế độ thử nghiệm `--find-and-test` chỉ mở trang tìm kiếm, giữ tìm phản hồi và đã bổ sung truy vấn đến hết ngày đủ tuổi. Đã kiểm thử cục bộ bằng `test_search.js` và `test_reader.py`, gồm cả bài bị gỡ khỏi giao diện giữa hai lần đọc. Các thay đổi sau phiên chưa chạy lại trên X thật. Tiện ích chính giữ nguyên.
