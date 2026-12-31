# eChurch — Nghiệp vụ nhân sự Ban Thiếu nhi và Thiếu niên

Quyết định 31/12/2026. Bổ sung và ưu tiên áp dụng nếu quy định trước đây về nguồn nhân sự hoặc giới hạn chức danh Ban ngành mâu thuẫn với nội dung này.

## Yêu cầu nghiệp vụ

- Ban Thiếu nhi: khi thêm nhân sự Ban Điều hành, tìm và chọn tín hữu đang sinh hoạt từ danh sách toàn Hội Thánh, không giới hạn trong danh sách các em Thiếu nhi. Chấp sự đặc trách vẫn được chọn từ Ban Chấp sự đương nhiệm.
- Ban Thiếu niên: ngoài Chấp sự đặc trách và Ban Điều hành, bổ sung chức danh **Anh / Chị hướng dẫn** trong form Nhân sự điều hành. Chọn người hướng dẫn từ danh sách Hội Thánh; không giới hạn số lượng người giữ chức danh này, kể cả trong cùng nhiệm kỳ và qua nhiều lần ghi nhận.
- Không tạo hai phân công trùng người và chức danh hướng dẫn có nhiệm kỳ chồng lấn. Có thể kết thúc nhiệm kỳ của từng người độc lập; không thay đổi quy định số lượng các chức danh điều hành khác.
- Phân công nhân sự phục vụ không tự thêm người phục vụ vào danh sách thành viên theo độ tuổi, không đổi Ban ngành chính hoặc tình trạng sinh hoạt của người đó. Vẫn hiển thị nhân sự ngoài danh sách thành viên trong Nhân sự điều hành, lịch sử nhiệm kỳ và lựa chọn phân công chương trình.
- Thiếu nhi, Thiếu niên: không hiển thị block thống kê hôn nhân (bao gồm độc thân). Khôi phục block Báp-têm bên cạnh Tân tín hữu; Thiếu nhi chỉ hiện “Các em chưa đến tuổi Báp-têm”, không có số liệu; Thiếu niên luôn hiển thị số liệu theo nghiệp vụ mặc định. Dữ liệu gốc cấp Hội Thánh giữ nguyên. Cao niên không thống kê hôn nhân.
- Nhóm thống kê thành viên giữ Danh sách, Thực tế, Chưa sinh hoạt, Tỷ lệ = Thực tế / Danh sách, Giới tính và Sinh nhật tháng/quý. Độc thân thuộc nhóm Hôn nhân, không phải block riêng.

## Tiêu chí nghiệm thu

1. Tìm được tín hữu ngoài danh sách Thiếu nhi trong form thêm Ban Điều hành; sau khi lưu, nhân sự xuất hiện đúng chức danh mà tổng thành viên không tăng.
2. Chức danh Anh / Chị hướng dẫn chỉ xuất hiện trong form của Thiếu niên; thêm được nhiều người trong cùng một lần nhập và bổ sung người khác ở lần nhập sau. Chặn phân công hướng dẫn trùng người trong nhiệm kỳ chồng lấn.
3. Chấp sự đặc trách và các chức danh thông thường giữ nguyên nguồn, giới hạn hiện hành (trừ nguồn Ban Điều hành Thiếu nhi nói trên).
4. Không có thống kê hôn nhân tại Thiếu nhi và Thiếu niên; block Báp-têm của Thiếu nhi chỉ có thông báo, Thiếu niên và các ban khác hiện số liệu mặc định.
5. Kiểm tra cả khi tạo mới Ban ngành, thêm nhân sự cho Ban hiện có, đổi tên Ban ngành, ghi nhận và mở lại danh sách nhân sự.

## Phạm vi triển khai

ChatGPT Sites là bản giao diện dữ liệu demo, lưu cục bộ trên trình duyệt; quy định này cần được áp dụng tương ứng trong backend Django, phân quyền theo Hội Thánh và kiểm thử CSDL khi triển khai hệ thống thật.

## Thiết lập Ban ngành (D-126)
Sidebar Thiết lập Ban ngành tập trung theo BRD/SRS: lịch đón/tiễn chung, thông tin cơ bản, độ tuổi, ngày bầu cử và thời hạn nhiệm kỳ, cơ cấu chức danh và số lượng từng Ban. Không tùy chọn hình thức phân bổ. Giữ nguồn nhân sự Thiếu nhi từ toàn Hội Thánh và Anh/Chị hướng dẫn Thiếu niên từ toàn Hội Thánh không giới hạn, không tính vào tổng Ban. Hôn nhân không áp dụng; Thiếu nhi luôn có block thông báo Báp-têm, Thiếu niên hiển thị số liệu; Đức tin và Hoàn cảnh đặc biệt luôn có. Không thay đổi hồi tố nhân sự đương nhiệm.
