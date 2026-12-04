# ECHURCH.SPACE — Điều hướng và bàn giao công việc

Quy định làm việc, quyền hạn, kiểm soát chất lượng và Definition of Done áp dụng theo [AGENTS.md](AGENTS.md). WORKFLOW chỉ lưu điều hướng, phạm vi và checkpoint.

## 1. Điều hướng hiện tại

| Trường | Giá trị |
|---|---|
| Nhánh nguồn chính thức | `main` |
| Giai đoạn ROADMAP | Requirements Specification — SRS |
| Active Task | SRS-11 — Chờ quyết định OPEN trước nghiệm thu |
| Roadmap Task | SRS-11 |
| Trạng thái Roadmap Task | AWAITING_APPROVAL |
| Resume Task | SRS-04/10 — xử lý quyết định OPEN, bổ sung và tái kiểm SRS-11 |
| Phạm vi được giao | SRS-01–11 theo D-093; đặc tả MVP đã duyệt, kiểm định và báo cáo |
| Ngoài phạm vi | Nghiệp vụ mới chưa duyệt, BA-05/08, thiết kế, code, production, toàn ROADMAP |
| Task kế tiếp dự kiến | Xử lý OPEN bắt buộc, tái kiểm SRS-11; chưa chuyển thiết kế |
| Mốc kiểm định | Theo [ROADMAP SRS](docs/ROADMAP.md#kế-hoạch-srs-đã-duyệt-d-093) và AGENTS.md |

## 2. Phạm vi và căn cứ

- Chủ dự án 04/12/2026 phê duyệt nghiệm thu BA MVP, kế hoạch SRS-01–11, giao thực thi liên tục trong phạm vi đã duyệt theo Auto-Approval. Lưu D-093 vì D-091/D-092 đã dùng cho gia đình; không ghi đè.
- Đầu vào: [BRD](docs/BRD.md), [DECISIONS](docs/DECISIONS.md), [SRS](docs/SRS.md), [ARCHITECTURE](docs/ARCHITECTURE.md), [ROADMAP](docs/ROADMAP.md), [báo cáo BA MVP](docs/reports/BA-MVP.md) và báo cáo BA liên quan. Giữ 8/8 BA COMPLETED, D-091/D-092 gia đình. 70 mã baseline, FR-TH-03 ngừng hiệu lực.
- Áp dụng Auto-Approval theo AGENTS.md mục 4.1/7/8/9. Không xin duyệt từng thao tác; chỉ trình quyết định nghiệp vụ/chính sách mới hoặc nghiệm thu bắt buộc; phần bị chặn ghi OPEN, thực hiện phần độc lập đủ điều kiện, không bỏ qua phụ thuộc. Không thiết kế/lập trình hay thay đổi dữ liệu/hạ tầng.

## 3. Checkpoint — 04/12/2026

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
