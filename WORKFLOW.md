# ECHURCH.SPACE — Điều hướng và bàn giao công việc

Quy định làm việc, quyền hạn, kiểm soát chất lượng và Definition of Done áp dụng theo [AGENTS.md](AGENTS.md). WORKFLOW chỉ lưu điều hướng, phạm vi và checkpoint.

## 1. Điều hướng hiện tại

| Trường | Giá trị |
|---|---|
| Nhánh nguồn chính thức | `main` |
| Giai đoạn ROADMAP | Architecture & System Design |
| Active Task | ASD-01 — Architecture & System Design MVP |
| Roadmap Task | ASD-01 |
| Trạng thái Roadmap Task | IN_PROGRESS |
| Resume Task | ASD-01.8 — inventory VPS và 3/3 kết quả tiến trình backup đã xác nhận; bổ sung bằng chứng snapshot/offsite, region/plan/budget, phương án capacity và xác nhận pháp lý E-ASD-02; chưa trình D-105 |
| Phạm vi được giao | ASD-01.1–.8 theo D-097/D-098/D-099–D-104; thiết kế MVP, xử lý D-095/D-096, kiểm định và trình nghiệm thu; Auto-Approval trong quyền |
| Ngoài phạm vi | Nghiệp vụ mới chưa duyệt, BA-05/08, UX/UI chi tiết, code, production, toàn ROADMAP |
| Task kế tiếp dự kiến | UX/UI Design — chỉ sau nghiệm thu ASD và giao phạm vi |
| Mốc kiểm định | Theo [ROADMAP ASD](docs/ROADMAP.md#kế-hoạch-architecture--system-design-mvp-d-097) và AGENTS.md |

## 2. Phạm vi và căn cứ

- Chủ dự án 04/12/2026 phê duyệt nghiệm thu BA MVP, kế hoạch SRS-01–11, giao thực thi liên tục trong phạm vi đã duyệt theo Auto-Approval. Lưu D-093 vì D-091/D-092 đã dùng cho gia đình; không ghi đè.
- Đầu vào: [BRD](docs/BRD.md), [DECISIONS](docs/DECISIONS.md), [SRS](docs/SRS.md), [ARCHITECTURE](docs/ARCHITECTURE.md), [ROADMAP](docs/ROADMAP.md), [báo cáo BA MVP](docs/reports/BA-MVP.md) và báo cáo BA liên quan. Giữ 8/8 BA COMPLETED, D-091/D-092 gia đình. 72 mã SRS đã nghiệm thu (70 mã baseline + FR-HT-06/FR-CP-03), FR-TH-03 ngừng hiệu lực.
- Áp dụng Auto-Approval theo AGENTS.md mục 4.1/7/8/9. Không xin duyệt từng thao tác; chỉ trình quyết định nghiệp vụ/chính sách mới hoặc nghiệm thu bắt buộc; phần bị chặn ghi OPEN, thực hiện phần độc lập đủ điều kiện, không bỏ qua phụ thuộc. Thiết kế MVP theo D-097 đã được giao; không lập trình hay thay đổi dữ liệu/hạ tầng. Lựa chọn kiến trúc trọng yếu và chính sách/thông số D-095/D-096 phải được duyệt.

## 3. Checkpoint — 04/12/2026 (theo trình tự lịch sử; mục cuối là hiện hành)

- BA MVP COMPLETED theo D-093; bằng chứng nghiệm thu từng BA, kiểm định bổ sung D-091/D-092 và bàn giao tại [BA-MVP](docs/reports/BA-MVP.md). Không tái mở BA đã nghiệm thu.
- Nguồn gốc khi mở SRS: `c89ad26dd7f38670e402a5a783226ca962eaf916`. Bắt đầu SRS-01, chưa hoàn thành đặc tả.
- Điểm cần rà soát: mã yêu cầu hồ sơ HT và thao tác CP, độ bao phủ 70 mã; gia đình (nhiều quan hệ, hiệu lực/thay đại diện khi qua đời/chuyển đi, nhập/hợp nhất xung đột), ma trận quyền, thông số bảo mật, lưu dữ liệu, hiệu năng/khôi phục. Chưa tự phê duyệt.
- Tiếp theo: chuẩn hóa truy vết, bổ sung yêu cầu có căn cứ rõ ràng, ghi OPEN; kiểm định và tiếp tục SRS-02 theo phạm vi được giao.
- SRS-01 COMPLETED: 72/72 mã duy nhất và phân nhóm chủ trì, giữ 70 baseline, bổ sung FR-HT-06/FR-CP-03, 5 nhóm OPEN, xem [báo cáo SRS-01](docs/reports/SRS-01.md). Tiếp tục SRS-02 theo D-093.
- SRS-02 COMPLETED phần đã duyệt: 9/9 mã, 32 ca kiểm chứng dự kiến; [báo cáo SRS-02](docs/reports/SRS-02.md). OPEN-SRS-01/04 tiếp nhận tại SRS-03/10; không chốt ngưỡng/phương thức kỹ thuật. SRS-03 tiếp tục.
- SRS-03 COMPLETED phần chức năng đã duyệt: 8/8 mã, ma trận quyền, 50 ca kiểm chứng dự kiến; [báo cáo SRS-03](docs/reports/SRS-03.md). OPEN-SRS-01/04 tiếp nhận SRS-10/11, không chốt thông số. SRS-04 tiếp tục.
- SRS-04 AWAITING_APPROVAL: 14 mã có đặc tả phần đã duyệt, 71 ca dự kiến; [báo cáo SRS-04](docs/reports/SRS-04.md). OPEN-SRS-02 về nhiều quan hệ gia đình, đại diện qua đời/chuyển đi/chuyển tư cách, nhập/hợp nhất xung đột chưa chốt. Tiếp tục SRS-05 phần độc lập, không tự hoàn tất SRS-04.
- SRS-05 COMPLETED: 3 mã, 21 ca dự kiến; [báo cáo SRS-05](docs/reports/SRS-05.md). SRS-06 tiếp tục phần độc lập, giữ SRS-04 OPEN.
- SRS-06 COMPLETED: 10 mã, 59 ca dự kiến; [báo cáo SRS-06](docs/reports/SRS-06.md). SRS-07 tiếp tục phần độc lập.
- SRS-07 COMPLETED: 6 mã, 41 ca dự kiến; [báo cáo SRS-07](docs/reports/SRS-07.md). SRS-08 tiếp tục phần độc lập.
- SRS-08 COMPLETED: 11 mã, 87 ca dự kiến; [báo cáo SRS-08](docs/reports/SRS-08.md). SRS-09 tiếp tục.
- SRS-09 COMPLETED phần độc lập: 9 mã, 78 ca dự kiến; [báo cáo SRS-09](docs/reports/SRS-09.md). SRS-10 tiếp tục.
- SRS-10 AWAITING_APPROVAL: 2 mã NFR, 28 ca dự kiến; [báo cáo SRS-10](docs/reports/SRS-10.md). SRS-11 kiểm định độc lập, không bỏ OPEN.
- SRS-11 AWAITING_APPROVAL: kiểm định độc lập hoàn thành, 72/72 mã có đặc tả, 467 TC dự kiến duy nhất, không thiếu mã hoặc link trong phạm vi rà soát. 8/11 task COMPLETED, SRS-04/10/11 chờ quyết định, [báo cáo SRS-11](docs/reports/SRS-11.md). OPEN-SRS-02 gia đình; OPEN-SRS-01/04/05 xác minh/chính sách/thông số và mốc quyết định; OPEN-SRS-03 ma trận đã làm rõ phần duyệt. Không tự mở ARCHITECTURE, chưa nghiệm thu SRS.
- Chủ dự án ngày 04/12/2026 phê duyệt toàn bộ D-094/D-095/D-096, giao đồng bộ nguồn, hoàn thiện SRS-04/10, tái kiểm SRS-11 và lập báo cáo nghiệm thu; áp dụng Auto-Approval. D-094 gia đình và D-095 xác minh đã đặc tả; D-096 phê duyệt bàn giao thông số/chính sách thiết kế, không duyệt giá trị cụ thể. SRS-04/10 COMPLETED; 10/11 task SRS COMPLETED. SRS-11/giai đoạn SRS AWAITING_APPROVAL, [báo cáo SRS-11](docs/reports/SRS-11.md); tái kiểm snapshot `8abaa1bb1e53028f54cc7edf28454c59ef3a8495`: 72/72 mã đặc tả/truy vết, 479 TC dự kiến duy nhất, 96 quyết định liên tục, 316 liên kết nội bộ, 7/7 đối chiếu bổ sung đạt. Không chạy phần mềm. OPEN-SRS-01/02/03 resolved cấp đặc tả, OPEN-SRS-04/05 deferred có điều kiện D-096. Chờ nghiệm thu riêng D-097 dự kiến và giao kế hoạch/phạm vi Architecture & System Design. Không tự mở thiết kế, code, hạ tầng hoặc production.

- D-097 APPROVED ngày 04/12/2026: SRS-11 và giai đoạn SRS COMPLETED, 11/11 task, 72 mã, 479 TC dự kiến, không chạy test phần mềm. Chủ dự án giao thiết kế MVP, xem [SRS-11](docs/reports/SRS-11.md). Các ghi nhận trước đó là lịch sử.
- ASD-01 IN_PROGRESS: kế hoạch và nhóm thiết kế tại [ROADMAP](docs/ROADMAP.md), phương án tại [ARCHITECTURE](docs/ARCHITECTURE.md), [báo cáo ASD-01](docs/reports/ASD-01.md). Đã lập phương án tổng thể, khung logic dữ liệu/gia đình/quyền/điều hành/tài chính/báo cáo, truy vết nhóm; chưa thiết kế vật lý đầy đủ. D-098 dự kiến chờ phê duyệt kiến trúc trọng yếu; D-095/D-096 chờ đề xuất chi tiết và phê duyệt chính sách/thông số. Tiếp tục phần độc lập trong quyền; không tự đánh dấu COMPLETED, không code, deploy hoặc mở UX/UI.

- D-098 APPROVED ngày 04/12/2026: giữ nền Django/PostgreSQL, modular monolith, shared DB/schema, tenant_id/FK và quyền server; không bao gồm RLS/chính sách/chi phí. .2–.6 đã lập thiết kế vật lý, flow, quyền, sổ quỹ, route và reporting; .7 có 6 đề xuất D-099–D-104 chưa duyệt; .8 truy vết 72 mã/479 TC dự kiến, chưa chạy phần mềm. ASD-01 AWAITING_APPROVAL; xem [ARCHITECTURE](docs/ARCHITECTURE.md), [ASD-01](docs/reports/ASD-01.md). Còn xác nhận khả năng VPS/quy mô, pháp lý retention và tái kiểm sau phê duyệt; không mở UX/UI/code/production.

- D-099–D-104 APPROVED ngày 04/12/2026: RLS, xác minh, bảo mật, tải/file, backup, lưu giữ. Đồng bộ DECISIONS/ARCHITECTURE/SRS/ROADMAP/WORKFLOW và báo cáo; tái kiểm định tài liệu theo 72 FR/NFR và 479 TC dự kiến, làm rõ RLS/transaction và truy vết từng yêu cầu. E-ASD-01/E-ASD-02 chưa đủ bằng chứng; ASD-01 IN_PROGRESS, chưa trình nghiệm thu, không mở UX/UI/code. Xem [ASD-01](docs/reports/ASD-01.md), [ARCHITECTURE](docs/ARCHITECTURE.md). Không yêu cầu phê duyệt lại 6 quyết định; cần bằng chứng đúng phạm vi.

- Tiếp quản E-ASD-01/02 ngày 04/12/2026: thu hồi baseline lịch sử 24/11 (2 vCPU, 3,8 GiB RAM, 58 GiB root, 55 GiB free lúc chụp, swap 2 GiB sau thiết lập); nguy cơ không đủ 250 GiB quota nếu cấu hình không đổi. Bổ sung capacity gate, cách thu inventory chỉ đọc, ma trận nghĩa vụ pháp lý và chuyển tiếp Luật 07/2026/QH16 hiệu lực 01/01/2027. Cả hai PARTIAL, thiếu bằng chứng hiện hành/chủ thể, không tự đổi D-102/104 hoặc VPS/chi phí. ASD-01 IN_PROGRESS, chưa trình D-105; xem [ARCHITECTURE](docs/ARCHITECTURE.md) và [ASD-01](docs/reports/ASD-01.md).

- 04/12/2026 11:07 UTC+7: tiếp nhận ảnh terminal VPS do chủ dự án cung cấp; 2 vCPU, RAM 3,8 GiB/available 3,1 GiB, swap 2 GiB không dùng, disk 60 GiB/root ext4 58 GiB/available 52 GiB, psql client 16.15/cluster 16 online, 3 timer backup dev/prod/offsite 02:00/02:15/02:30 giờ VN. Inventory cơ bản đã xác nhận; chưa xác minh service backup thành công/offsite/region/plan/budget hoặc đủ capacity. Nếu lưu cùng root, thiếu tối thiểu 198 GiB so với quota cực đại 250 GiB chưa kể overhead. E-ASD-01/02 PARTIAL, ASD-01 IN_PROGRESS, chưa trình D-105; xem [ARCHITECTURE](docs/ARCHITECTURE.md) và [ASD-01](docs/reports/ASD-01.md). Không thay VPS/chi phí/decisions.

- 04/12/2026: ảnh systemctl show xác nhận dev/prod/offsite Result=success, ExecMainCode=1, ExecMainStatus=0, timestamp khớp timer; offsite chạy 23 giây. Chỉ PASS kết quả tiến trình, chưa chứng minh snapshot/restore/RPO/RTO. E-ASD-01/02 PARTIAL, ASD-01 IN_PROGRESS, chưa trình D-105; chi tiết [ARCHITECTURE](docs/ARCHITECTURE.md) và [ASD-01](docs/reports/ASD-01.md). Không thay VPS/chi phí/decisions.
