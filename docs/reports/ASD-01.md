# ASD-01 — Architecture & System Design MVP

Ngày 04/12/2026. IN_PROGRESS — kiểm định tài liệu sau D-099–D-104, chưa trình nghiệm thu. Snapshot tiếp quản 94ea56c9f9b8a643056b1694591d3ef9bb028ba9. D-097 nghiệm thu SRS; D-098 kiến trúc nền; D-099–D-104 chủ dự án phê duyệt toàn bộ nội dung và điều kiện thiết kế. Phạm vi theo AGENTS/WORKFLOW/ROADMAP, không code hoặc production.

## Kết quả theo subtask

| Subtask | Kết quả |
|---|---|
| .1 | D-098 APPROVED, nền stack/shared schema |
| .2 | Mô hình vật lý dự kiến, PK/FK/index, interval và sequence cùng ngày, RLS D-099; chưa migration |
| .3 | Action/scope/field, RLS/transaction/revoke, D-100/101 đã duyệt |
| .4 | HT, TH/gia đình, CP/BN, Tiễn–Đón, Mục vụ/điều hành/cơ sở |
| .5 | Sổ nguồn, transfer atomic, lock, số dư và audit |
| .6 | Hợp đồng route, file/xuất và report |
| .7 | D-099–D-104 APPROVED; E-ASD-01/E-ASD-02 thiếu bằng chứng |
| .8 | Tái kiểm định tài liệu và truy vết từng mã, chưa đủ DoD để trình nghiệm thu |

## Kiểm định và khắc phục

- Kiểm đếm trực tiếp SRS: 72 mục FR/NFR duy nhất và 479 TC duy nhất; bảng thiết kế 72 hàng, đúng từng ID và số TC từng mục, tổng 479. Bổ sung anchor aggregate/action riêng theo từng mã thay cho mapping nhóm chung; không tạo mã TC mới.
- Kiểm tra đồng bộ quyết định D-001–D-104 liên tục, 6 quyết định mới APPROVED, giữ toàn bộ điều kiện của đề xuất tại snapshot; cập nhật trạng thái và tham chiếu SRS (không đổi nội dung FR/NFR/TC), D-094 gia đình và D-095/D-096. BRD/AGENTS giữ nguyên.
- Đối chiếu nội dung thiết kế với yêu cầu tenant/field/action (RLS và FK không thay quyền), bootstrap/recovery không mở quyền, một gia đình hiện hành/chờ rep, sequence cùng ngày, tuổi cutoff và idempotency, chức vụ không cấp quyền, tài chính hai vế/khóa kỳ, báo cáo nguồn và quyền tải. Làm rõ transaction context và thứ tự khóa, bổ sung tiêu chí tải và restore, quy trình dữ liệu cá nhân/hold, bàn giao UX/UI dự kiến. Đây là review tài liệu, không phải test runtime.
- Pháp lý: đối chiếu Luật 91/2025/QH15 và Nghị định 356/2025/NĐ-CP Điều 4, Điều 24 Luật (trẻ em), Luật Kế toán hợp nhất 41/VBHN-VPQH Điều 2/3/41; nguồn và điều kiện tại ARCHITECTURE. Không kết luận tư cách HT hoặc tuân thủ thực tế.
- Tính quy mô lý thuyết: 100.000 TH, 500.000 giao dịch/năm, 250 GiB quota file tối đa; 36.000 yêu cầu trong 30 phút tại 20 req/s. Chưa có inventory VPS/region/offsite/cost để chứng minh khả thi. Repo không chứa inventory/deploy/backup hiện hành; phiên này không có công cụ SSH đúng VPS. Không chạy ứng dụng/migration/load/restore hoặc sửa production; không coi CI là bằng chứng.

## Definition of Done và tồn tại

| Tiêu chí | Kết quả |
|---|---|
| Kiến trúc/chính sách bắt buộc D-098–D-104 được phê duyệt | PASS cấp quyết định |
| Đầu ra thiết kế và truy vết 72/72, 479 TC dự kiến | PASS độ bao phủ tài liệu; không phải test phần mềm |
| Có tiêu chí đo D-095/D-096 | PASS cấp thiết kế |
| Chứng minh điều kiện khả thi hạ tầng, backup/offsite | OPEN E-ASD-01 — thiếu inventory và giới hạn chi phí |
| Xác định áp dụng chính sách lưu giữ/pháp lý cụ thể | OPEN E-ASD-02 — thiếu thông tin chủ thể, loại tài liệu và nơi lưu |
| Báo cáo/nguồn/checkpoint nhất quán | kiểm tra read-back sau commit |
| Nghiệm thu giai đoạn | chưa trình, không đạt đầy đủ DoD |

E-ASD-01: cần inventory chỉ đọc đúng VPS, DB/storage/backup/region/quota/chi phí, đối chiếu capacity. E-ASD-02: cần xác nhận chủ thể vận hành/HT, phân loại tài liệu, căn cứ xử lý, trẻ em, nơi lưu/hold và nghĩa vụ đánh giá tác động. Chi tiết và tiêu chí tiếp nhận tại [ARCHITECTURE](../ARCHITECTURE.md). Không xin phê duyệt lại D-099–D-104; nếu phát sinh thay đổi chính sách/chi phí/kiến trúc trọng yếu thì trình riêng theo AGENTS. Tiếp tục phần độc lập đã hoàn thành, phần thiếu nguồn bị chặn. Chưa trình D-105, không mở UX/UI/code. Tài liệu chỉnh trực tiếp: ARCHITECTURE, DECISIONS, SRS (chỉ bàn giao), ROADMAP, WORKFLOW, ASD-01. Lịch sử Git giữ báo cáo trước.
