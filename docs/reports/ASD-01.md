# ASD-01 — Architecture & System Design MVP

Ngày 04/12/2026. COMPLETED — nghiệm thu cấp tài liệu D-106. Snapshot tiếp quản ece45efbbef2412d50ff085a34ab1202d73a75ea. D-097 nghiệm thu SRS; D-098–D-104 phê duyệt nền, bảo mật và chính sách. D-105 chủ dự án yêu cầu bỏ khảo sát E-ASD-01/E-ASD-02 khỏi điều kiện chặn thiết kế/phát triển; không phải nghiệm thu ASD. Lịch sử các checkpoint cũ nằm trong Git.

## Kết quả theo subtask

| Subtask | Kết quả |
|---|---|
| .1 | Kiến trúc nền D-098 |
| .2 | Mô hình dữ liệu vật lý dự kiến, PK/FK/index, hiệu lực, RLS |
| .3 | Xác thực, action/scope/field, tenant isolation |
| .4 | Thiết kế luồng nghiệp vụ HT/TH/gia đình/CP/BN/điều hành |
| .5 | Sổ nguồn, giao dịch atomic, khóa kỳ và audit |
| .6 | Hợp đồng route, file, báo cáo |
| .7 | D-099–D-104 APPROVED, tiêu chí kiểm chứng giữ nguyên |
| .8 | Tái kiểm tài liệu, trình nghiệm thu theo D-105 |

## Kiểm định tập trung

- Kế thừa review thiết kế tại checkpoint trước: mô hình dữ liệu, ràng buộc tenant, quyền, lịch sử gia đình, Tiễn–Đón, giao dịch quỹ, khóa kỳ, báo cáo, kiểm chứng D-095/D-096. Lần này chỉ thay điều kiện khảo sát và mốc kiểm chứng, không thay mô hình/luồng/chính sách.
- Kiểm trực tiếp 72 FR/NFR duy nhất, 479 TC dự kiến duy nhất, 72 hàng ma trận đúng ID, tên và số TC từng mục; quyết định D-001–D-105 liên tục. Giữ nguyên toàn bộ nội dung FR/NFR và TC. Kiểm liên kết tài liệu nội bộ phần thay đổi.
- Bằng chứng ảnh terminal 04/12: 2 vCPU, RAM 3,8 GiB, swap 2 GiB, root 58 GiB/52 GiB available, PostgreSQL 16 online; ba timer backup và 3/3 tiến trình Result=success, ExecMainStatus=0. Không suy đạt tải/restore hoặc toàn bộ quota 250 GiB. Giữ nền để phát triển, kiểm chứng vận hành đúng mốc. Không thay hạ tầng, chi phí hay dùng dữ liệu thật.
- Không còn yêu cầu chủ dự án trả lời khảo sát E-ASD-01/E-ASD-02. Không thêm nghiệp vụ kế toán pháp định. Giữ D-099–D-104, nghĩa vụ pháp lý thực sự áp dụng và an toàn dữ liệu; chưa chạy code, migration, CI, load hoặc restore.

## Definition of Done cấp thiết kế

| Tiêu chí | Kết quả |
|---|---|
| Đầu ra thiết kế đủ làm đầu vào UX/UI và kế hoạch phát triển | PASS cấp tài liệu theo review đã thực hiện |
| D-098–D-105 được phê duyệt | PASS |
| Truy vết 72/72 yêu cầu, 479 TC dự kiến | PASS độ bao phủ |
| Tiêu chí đo D-095/D-096 | PASS cấp thiết kế |
| Blocker thiết kế | Không còn từ khảo sát đã bỏ |
| Kiểm định vận hành thực tế | Chưa thực hiện, đúng mốc D-105 |
| Nghiệm thu ASD | COMPLETED — D-106 APPROVED |

D-106: chủ dự án phê duyệt nghiệm thu Architecture & System Design MVP cấp tài liệu, giữ baseline nghiệp vụ/bảo mật, giao UX/UI Design; xem [UX-01](UX-01.md). Không nghiệm thu phần mềm hay cấp quyền production. Nguồn: [ARCHITECTURE](../ARCHITECTURE.md), [DECISIONS](../DECISIONS.md), [SRS](../SRS.md), [ROADMAP](../ROADMAP.md), [WORKFLOW](../../WORKFLOW.md).

## Bổ sung truy vết nghiệp vụ Site v145 — 01/01/2027
**Phạm vi: tài liệu, chưa triển khai/kiểm thử Django.** Báo cáo và số liệu nghiệm thu phía trên là baseline lịch sử; phần quy tắc mâu thuẫn được thay theo D-125–D-132 tại [DECISIONS](../DECISIONS.md), [BRD](../BRD.md), [SRS](../SRS.md) và [ARCHITECTURE](../ARCHITECTURE.md).

- Thay đổi: Thiết kế bổ sung tại ARCHITECTURE: Event/participants, hộ phụ, địa lý, nhiệm kỳ nguồn, roster BN, meeting/tasks/PDF, đa quỹ và migration; không coi schema thiết kế cũ đủ cho v145.
- Kiểm chứng bổ sung: V145-01–08 tại [SRS](../SRS.md#đặc-tả-bổ-sung-site-v145--d-125d-132-01012027); chưa chạy, không ghi PASS; cần kiểm nguồn/model/service/UI, quyền và regression trước triển khai.
- Không thay trạng thái nghiệm thu baseline, không tự mở lại task hoặc cấp quyền deploy.
