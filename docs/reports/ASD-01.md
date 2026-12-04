# ASD-01 — Architecture & System Design MVP

Ngày 04/12/2026. IN_PROGRESS — checkpoint, không phải báo cáo nghiệm thu. Đầu vào D-097, 72 FR/NFR và 479 TC dự kiến tại SRS, BRD, D-001–D-096. Phạm vi theo ROADMAP và AGENTS. Snapshot tiếp quản 70e1c4f42ac9208f3526eddf809e99d6c4188d69.

## Kết quả

- .1: phương án nền modular monolith/Django/PostgreSQL/server-rendered và tenant chung DB/schema; D-098 dự kiến cần duyệt, chưa chọn RLS hay schema vật lý.
- .2–.6: thiết kế logic dự thảo cho dữ liệu, gia đình D-094, scope, Tiễn–Đón, nhân sự, quỹ, giao tiếp, báo cáo và file tại [ARCHITECTURE](../ARCHITECTURE.md). Chưa đủ thiết kế vật lý/API chi tiết, chưa kết luận hoàn thành.
- .7: D-095/D-096 giữ cổng chính sách/thông số; chưa xác minh tài nguyên và tải thực tế; không đặt giá trị đã duyệt.
- .8: 72 mã được ánh xạ sơ bộ theo nhóm SRS, chưa kiểm định từng mã/ca.

## Kiểm tra và giới hạn

Tái kiểm SRS khi chuyển giai đoạn tại [SRS-11](SRS-11.md): 72 mục chi tiết, 72 mã ma trận và 479 TC duy nhất, D-001–096 liên tục. Đối chiếu D-094/D-095/D-096 với phương án logic, không thay nghiệp vụ. Chưa kiểm định tích hợp ASD, chưa chạy test, CI, VPS, backup hoặc restore. Không tạo dữ liệu mẫu thật, không sửa mã nguồn/cấu hình.

## Việc tiếp theo

Trình D-098 phương án trọng yếu (phạm vi và rủi ro trong ARCHITECTURE); tiếp tục các phần độc lập và thu thập căn cứ D-095/D-096; hoàn thiện mô hình vật lý, hợp đồng giao tiếp, truy vết từng yêu cầu và tiêu chí kiểm thử; xin phê duyệt chính sách/thông số bắt buộc, kiểm định tập trung rồi trình nghiệm thu. Không chuyển UX/UI hoặc code trước DoD. Các mã ASD-01.x là subtask của một task lớn, không mở các vòng nghiệm thu riêng.

## Xác minh lưu checkpoint

Commit chuyển giai đoạn: 01f1f7c1dbc7cc1088671511833e97dc0ba1498b. Đã đọc lại nhánh main và xác nhận 72 mã yêu cầu, 479 TC duy nhất, 97 quyết định duy nhất, AGENTS.md không đổi (blob 3a460b95dff6ae6524521ff164f25c4484562e23); diff chỉ gồm 7 tài liệu thuộc phạm vi, không sửa code. Repository theo cơ cấu D-012 không có PROGRESS.md; ROADMAP và WORKFLOW là nguồn tiến độ. Không tạo thêm PROGRESS.md. Đã làm rõ các ghi chú trạng thái trước D-097 là lịch sử, không còn điều hướng hiện hành.
