# Tầm nhìn, phạm vi sản phẩm và yêu cầu nghiệp vụ — baseline đang hoàn thiện

## Tổng quan sản phẩm

ECHURCH.SPACE là website quản lý Hội Thánh Tin Lành, phục vụ nhiều Hội Thánh độc lập. Mỗi Hội Thánh đăng ký và quản lý dữ liệu của mình; người dùng truy cập theo quyền được cấp. Mục tiêu: đơn giản, linh hoạt, dễ dùng, dễ bảo trì; phần mềm thích ứng với Hội Thánh, không ép Hội Thánh theo mô hình cố định.

## Phạm vi sản phẩm và MVP

Phạm vi nghiệp vụ hiện tại (đang hoàn thiện BRD): quản lý Hội Thánh; nhân khẩu/tín hữu; tổ chức; điều hành; tài chính; Cơ Đốc Giáo Dục. Phân quyền và báo cáo là chức năng dùng chung. Không mặc nhiên đưa thêm phân hệ hoặc công nghệ. MVP và ưu tiên chi tiết sẽ được chốt sau phân tích nghiệp vụ. Không coi danh mục này là xác nhận đã triển khai.

## Quy ước nghiệp vụ

Quy ước: APPROVED là quyết định đã được chủ dự án xác nhận rõ; RECORDED là yêu cầu/định hướng đã trao đổi cần hoàn thiện; OPEN là chưa chốt. Không dùng ví dụ minh họa làm cấu hình mặc định.

## BA-01 — Cơ cấu tổ chức
- RECORDED: mỗi Hội Thánh độc lập, có nhiều Chi Phái, Ban Ngành, Ban Chuyên Trách; Chi Phái và Ban Ngành có Ban Điều Hành.
- Yêu cầu trực tiếp: tên, số lượng và thành phần Ban Ngành do từng Hội Thánh tạo theo quy mô; không có danh mục Ban cố định. Ban Thiếu Nhi có thể không chia lớp hoặc có số lượng/tên lớp tùy chỉnh. Cơ cấu TCN bám cơ cấu thực tế.
- OPEN: quy trình thay đổi cơ cấu, tổ chức Ban Chuyên Trách chi tiết; không mặc định các đề xuất tách/sáp nhập là đã duyệt.

## BA-02 — Tín hữu
- RECORDED: một hồ sơ tín hữu trong một Hội Thánh; sinh hoạt đúng một Chi Phái và một Ban Ngành chính; nữ có thể tham gia thêm Ban Phụ Nữ. Không nhân bản hồ sơ vì nhiều vai trò.
- OPEN: các trường hồ sơ, trạng thái sinh hoạt, luồng nhập liệu và ngoại lệ chi tiết.

## BA-03 — Chi Phái
- RECORDED: danh sách tín hữu, Ban Điều Hành, tài chính độc lập. OPEN: chức vụ và quy trình quản lý cụ thể.

## BA-04 — Ban Ngành
- APPROVED: Hội Thánh cấu hình tuổi tối thiểu/tối đa cho từng Ban phân theo tuổi, cho phép không giới hạn tuổi trên; tự phân bổ tín hữu dựa vào ngày sinh và khoảng tuổi. Ban không phân theo tuổi quản lý riêng.
- APPROVED: cấu hình ngày thông báo và ngày giới hạn Tiễn–Đón; xét tuổi tại ngày giới hạn; không chuyển ngay ngày sinh nhật. Thông báo danh sách người tiễn/đón cho quản trị và Ban Điều Hành; sau ngày giới hạn tự cập nhật danh sách. Có thể lặp hằng năm.
- APPROVED: lưu lịch sử chuyển Ban; cảnh báo thiếu ngày sinh, khoảng tuổi chồng lấn hoặc thiếu, và chức vụ bị ảnh hưởng; không tự chuyển nếu thiếu ngày sinh. Giữ Chi Phái, Ban Phụ Nữ bổ sung và đăng ký lớp TCN; bảo toàn lịch sử sinh hoạt, tài chính và hoạt động. Có thể áp dụng cùng cơ chế cho lớp Thiếu Nhi khi cấu hình tuổi.
- Yêu cầu trực tiếp: không cố định Ban hoặc số lớp. Mốc tuổi/ngày cụ thể do Hội Thánh đặt, không hardcode.
- OPEN: chi tiết xử lý ngoại lệ/điều chỉnh thủ công sẽ đặc tả đúng giai đoạn.

## BA-05 — Ban Chuyên Trách
- RECORDED: đơn vị thực hiện nhiệm vụ chuyên môn, ví dụ Ban Trường Chúa Nhật; tài chính độc lập. OPEN: quy trình phân công và quản lý.

## BA-06 — Điều hành
- Yêu cầu trực tiếp: Ban Trị Sự gồm 5 người được bầu từ Ban Chấp Sự; hiển thị Chấp sự [Tên] — [chức danh BTS].
- RECORDED: Chi Phái/Ban Ngành có Ban Điều Hành; một người có thể đảm nhiệm nhiều vai trò từ một hồ sơ.
- OPEN: danh sách chức danh, nhiệm kỳ, quy trình bầu và phân quyền.

## BA-07 — Tài chính
- Yêu cầu trực tiếp: tài chính Hội Thánh, Chi Phái, Ban Ngành, Ban Chuyên Trách độc lập.
- PROPOSED: sổ thu chi đơn giản theo từng quỹ, ngày, số tiền, danh mục, nội dung, số dư đầu kỳ và báo cáo. Quy trình chuyển quỹ, chứng từ, quyền sửa/duyệt chưa chốt; không mặc định kế toán kép.

## BA-08 — Cơ Đốc Giáo Dục
- Yêu cầu trực tiếp: đổi tên phân hệ Trường Chúa Nhật thành Cơ Đốc Giáo Dục, quản lý mọi lớp học Hội Thánh.
- TCN: lớp tương ứng từng Ban Ngành thực tế; nếu Ban Thiếu Nhi có lớp trực thuộc, tạo lớp TCN tương ứng từng lớp; nếu không chia, một lớp tương ứng Ban. Danh sách học viên đăng ký đầu năm học riêng, không lấy trực tiếp toàn bộ thành viên Ban; điểm danh theo danh sách đăng ký.
- Thánh Kinh Hè và Chứng Đạo: có cơ chế tạo và quản lý lớp riêng, không phụ thuộc danh sách TCN.
- APPROVED liên quan BA-04: chuyển Ban không tự động chuyển lớp TCN.
- PROPOSED: quản lý chương trình/đợt/lớp/giáo viên/buổi học và lưu lịch sử bằng cơ chế dùng chung; chi tiết chờ chốt.

## BA-09 — Người dùng và quyền hạn
- RECORDED: phân quyền theo Hội Thánh và phạm vi trách nhiệm; cách ly dữ liệu.
- OPEN: vai trò, ma trận quyền, luồng cấp/thu hồi quyền.

## BA-10 — Thống kê và báo cáo
- OPEN: chỉ số, nội dung và phạm vi báo cáo theo nghiệp vụ được chốt.
