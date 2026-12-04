# ASD-01 — Architecture & System Design MVP

Ngày 04/12/2026. AWAITING_APPROVAL — trình nhóm quyết định thiết kế, chưa trình nghiệm thu cuối. D-097 nghiệm thu SRS; D-098 được chủ dự án phê duyệt và giao .2–.8. Snapshot tiếp quản 51af70bd7811fc709f21ef134828d027ec007cfb. Căn cứ AGENTS, WORKFLOW, BRD, SRS, DECISIONS, ROADMAP; SRS 72 mã/479 TC dự kiến không thay đổi.

## Kết quả

| Subtask | Kết quả checkpoint |
|---|---|
| .1 | D-098 APPROVED: nền stack và shared schema |
| .2 | Đã lập mô hình dữ liệu vật lý dự kiến, bảng/cột/PK/FK/index/hiệu lực; chưa migration |
| .3 | Đã lập policy/action/scope/field, concurrency/revoke; RLS và chính sách D-099–D-101 chờ |
| .4 | Luồng HT, TH/gia đình, CP/BN, Tiễn–Đón, Mục vụ/điều hành/cơ sở |
| .5 | Sổ nguồn, transfer atomic, lock, số dư và audit |
| .6 | Hợp đồng route, file/xuất và báo cáo nguồn |
| .7 | Sáu đề xuất D-099–D-104, chưa phê duyệt |
| .8 | Đối chiếu từng 72 mã và số TC theo mục, tổng 479; chưa kiểm định nghiệm thu cuối |

Đầu ra [ARCHITECTURE](../ARCHITECTURE.md), quyết định [DECISIONS](../DECISIONS.md), tiến độ [ROADMAP](../ROADMAP.md), checkpoint [WORKFLOW](../../WORKFLOW.md). Chỉnh trực tiếp 5 tài liệu (bao gồm báo cáo này), không tạo bản sao. AGENTS, BRD, SRS, code không thay.

## Kiểm tra và bằng chứng

- Từ nguồn SRS chính thức: 72 heading FR/NFR duy nhất, 479 TC duy nhất, ánh xạ đủ 72 hàng, tổng số ca từng mục = 479. Không tái diễn giải là test đã chạy. Đối chiếu thiết kế với FR-USR-04, FR-TH-01/09/15, FR-BN-05/06, FR-BCS-03, FR-FIN-04/07/08/10/11, NFR và D-094–D-096: giữ nguồn, ba trạng thái, gia đình, ngoại lệ tuổi/chức vụ, quyền tenant/quỹ, khóa và sổ nguồn.
- Đọc accounts/models.py, requirements.txt, config/settings.py và CI: nền AbstractUser, Django 5.2.19, PostgreSQL 16/Python 3.12 từ CI; không coi cấu hình VPS/production hoặc CI pass được xác minh. Không thay mã nguồn, không chạy migration, load test, restore hay ứng dụng.
- D-099 đề xuất RLS bổ sung, D-100 xác minh, D-101 auth, D-102 tải/file, D-103 backup/ops, D-104 retention. Quy mô 50 HT/100 concurrent là giả định mục tiêu; chưa kiểm VPS/chi phí; pháp lý retention cần xác định đối tượng áp dụng và quyền chủ thể. Không tự duyệt.
- Kiểm định cấp tài liệu chưa kết luận PASS toàn ASD; còn cổng quyết định và kiểm tra chi tiết sau phê duyệt. 316 liên kết SRS là bằng chứng cũ, không tuyên bố tái kiểm toàn repo.

## Bàn giao

Chờ chủ dự án quyết định D-099–D-104 theo nhóm. Sau đó đồng bộ nguồn, xác định điều kiện chưa chốt, tái kiểm .8 tập trung, trình nghiệm thu ASD-01 riêng nếu đạt DoD. Không mở UX/UI hoặc code. Checkpoint này thay phần trình D-098 của báo cáo trước, lịch sử Git lưu nguyên bản. Không có PROGRESS.md theo D-012.
