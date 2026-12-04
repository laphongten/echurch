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
| Chứng minh điều kiện khả thi hạ tầng, backup/offsite | PARTIAL E-ASD-01 — inventory và kết quả 3/3 tiến trình backup đã có, còn thiếu snapshot/restore/region/plan/budget/offsite và capacity |
| Xác định áp dụng chính sách lưu giữ/pháp lý cụ thể | PARTIAL E-ASD-02 — có ma trận nghĩa vụ, còn thiếu thông tin chủ thể, loại tài liệu và nơi lưu |
| Báo cáo/nguồn/checkpoint nhất quán | Kiểm tra trước commit và read-back sau push |
| Nghiệm thu giai đoạn | chưa trình, không đạt đầy đủ DoD |

E-ASD-01: cần inventory chỉ đọc đúng VPS, DB/storage/backup/region/quota/chi phí, đối chiếu capacity. E-ASD-02: cần xác nhận chủ thể vận hành/HT, phân loại tài liệu, căn cứ xử lý, trẻ em, nơi lưu/hold và nghĩa vụ đánh giá tác động. Chi tiết và tiêu chí tiếp nhận tại [ARCHITECTURE](../ARCHITECTURE.md). Không xin phê duyệt lại D-099–D-104; nếu phát sinh thay đổi chính sách/chi phí/kiến trúc trọng yếu thì trình riêng theo AGENTS. Tiếp tục phần độc lập đã hoàn thành, phần thiếu nguồn bị chặn. Chưa trình D-105, không mở UX/UI/code. Tài liệu chỉnh trực tiếp: ARCHITECTURE, DECISIONS, SRS (chỉ bàn giao), ROADMAP, WORKFLOW, ASD-01. Lịch sử Git giữ báo cáo trước.

## Tiếp quản E-ASD-01/E-ASD-02 — 04/12/2026

Snapshot 5e8c794f7b0dc1047b4f9d5f87efce99ef4ba128. Đọc AGENTS → WORKFLOW → nguồn liên quan. Chủ dự án giao xử lý tối đa Auto-Approval, không thay VPS/chi phí. Thu lại bằng chứng lịch sử terminal 24/11/2026: 2 vCPU, RAM 3,8 GiB, root 58 GiB, free 55 GiB lúc chụp, swap 2 GiB sau thiết lập. Không coi là live. Đối chiếu quota 250 GiB với root lịch sử: tối thiểu thiếu 192 GiB nếu cùng filesystem, chưa kể overhead; 55/5=11 chỉ là giới hạn lý thuyết bỏ qua mọi chi phí, không khẳng định khả năng vận hành. Không chứng minh tải 20 rps/RPO/RTO; không dùng máy chủ dự án khác. Chưa có kết nối đúng VPS hoặc inventory mới; không cài connector/agent lên VPS.

Rà soát thêm Luật 91/2025/QH15 Điều 20–23/37/38, các nghĩa vụ có điều kiện 60 ngày/72 giờ, Luật Kế toán và Luật 07/2026/QH16 hiệu lực 01/01/2027; bổ sung ma trận chủ thể/vai trò, căn cứ, trẻ em, đánh giá tác động, luồng xuyên biên giới, sự cố, tài chính, retention/hold. Không xác nhận pháp lý của HT khi thiếu hồ sơ; không thu dữ liệu cá nhân thật. Nguồn, phương thức thu inventory chỉ đọc, điều kiện tiếp nhận và phạm vi tại [ARCHITECTURE](../ARCHITECTURE.md).

Kiểm định tập trung phần thay đổi: đối chiếu 72 mã/479 TC baseline với ma trận, 104 quyết định liên tục và nguyên vẹn; kiểm số học 50×5=250, 250−58=192, 55÷5=11; giữ scope, không đổi AGENTS/BRD/SRS/DECISIONS/code. Chỉ sửa 4 tài liệu hiện hành. Không chạy ứng dụng, CI, load, backup hay restore. Kết luận: E-ASD-01 và E-ASD-02 PARTIAL, phần bằng chứng còn thiếu bị chặn; DoD chưa đạt, ASD-01 IN_PROGRESS, không trình D-105. Cần inventory/offsite hiện hành và xác nhận chủ thể/luồng dữ liệu/kế toán; không cần duyệt lại D-099–104. Không mở UX/UI hoặc code.

## Tiếp nhận ảnh inventory VPS — 04/12/2026

Snapshot Git ecf00afba937e04488f50baa6ab5309501a369f6. Ảnh terminal lúc 04:07:29 UTC: 2 vCPU, RAM 3,8 GiB/3,1 GiB available, 735 MiB used, swap 2 GiB/0 used, disk 60 GiB, ext4 root 58 GiB/5,7 GiB used/52 GiB available/10%, psql client 16.15, cluster 16 online. Ba timer dev/prod/offsite kích hoạt gần nhất 03/12 19:00:04/19:15:04/19:30:04 UTC, kế tiếp 04/12 19:00/19:15/19:30 UTC. Đọc ảnh trực tiếp; không truy cập VPS qua AI, không lưu ảnh/URL/ID quản trị. Kết quả timer không chứng minh service thành công hoặc khả năng restore; chưa xác minh server minor, region/plan/budget/offsite. Đối chiếu 250−52=198 GiB thiếu nếu media cùng root, chưa kể overhead; không xác định số HT an toàn hoặc giảm quota. Chi tiết và lệnh đọc metadata service tại [ARCHITECTURE](../ARCHITECTURE.md). E-ASD-01 PARTIAL; E-ASD-02 không có bằng chứng mới, vẫn PARTIAL. Giữ ASD-01 IN_PROGRESS, không trình D-105, không sửa VPS/chi phí/decisions hoặc mở giai đoạn khác. Kiểm định tài liệu phần ảnh hưởng và đọc lại Git sau push; không chạy ứng dụng, load, backup, restore.

## Tiếp nhận kết quả backup — 04/12/2026

Snapshot Git ab5902817a3105810317c8ac7eafac67d503b294. Đọc ảnh systemctl show: dev/prod/offsite Result=success, ExecMainCode=1 (CLD_EXITED), ExecMainStatus=0. Bắt đầu 03/12 UTC 19:00:04/19:15:04/19:30:04; kết thúc 19:00:04/19:15:04/19:30:27. Khớp 3/3 timer; offsite 23 giây. PASS cấp tiến trình gần nhất, không phải bằng chứng nội dung snapshot, checksum, offsite copy, RPO/RTO hoặc restore. Không lưu ảnh/URL quản trị, không chạy lệnh trên VPS. E-ASD-01 PARTIAL, cần snapshot/offsite provider/region/quota, VPS region/plan/budget và capacity; E-ASD-02 PARTIAL chưa có xác nhận mới. ASD-01 IN_PROGRESS, chưa trình D-105. Đối chiếu 72 FR/NFR, 479 TC dự kiến và 104 quyết định, không thay baseline, không sửa code/hạ tầng/chi phí. Chi tiết [ARCHITECTURE](../ARCHITECTURE.md).
