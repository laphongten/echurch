# ECHURCH.SPACE — Điều hướng và bàn giao công việc

Quy định làm việc, quyền hạn, kiểm soát chất lượng và Definition of Done áp dụng theo [AGENTS.md](AGENTS.md) hiện hành. File này chỉ lưu điều hướng, phạm vi thực thi, mốc công việc và checkpoint; không định nghĩa lại các quy định của AGENTS.md.

## 1. Điều hướng hiện tại

| Trường | Giá trị |
|---|---|
| Nhánh nguồn chính thức | `main` |
| Giai đoạn ROADMAP | Business Analysis |
| Active Task | Không có nhiệm vụ thực thi đang mở sau khi đồng bộ D-027 ngày 01/12/2026 |
| Roadmap Task | BA-01 — Cơ cấu tổ chức Hội Thánh |
| Trạng thái Roadmap Task | IN_PROGRESS — chưa nghiệm thu |
| Resume Task | BA-01 — tiếp tục khi có yêu cầu thực thi phù hợp |
| Phạm vi BA-01 | Cơ cấu Hội Thánh, Mục vụ, Chi Phái, Ban Ngành, Hội Nhánh/Điểm Nhóm, nguồn thành viên, khởi tạo và vị trí Ban Chấp Sự/Ban Trị Sự trong giai đoạn 1 theo D-022; xem BRD/ROADMAP |
| Ngoài phạm vi BA-01 | Chi tiết nghiệp vụ điều hành BCS/BTS (BA-06), Ban Chuyên Trách (BA-05 giai đoạn 2), thiết kế database, giao diện, lập trình, triển khai production |
| Task kế tiếp dự kiến | BA-02 — Quản lý tín hữu |
| Mốc kiểm định/nghiệm thu kế tiếp của ROADMAP | Hoàn thành BA-01 theo [ROADMAP](docs/ROADMAP.md#mốc-hoàn-thành) |

## 2. Phạm vi được giao và tiếp quản

- Lệnh thực thi gần nhất: chủ dự án ngày 01/12/2026 chốt và giao cập nhật nghiệp vụ quản lý nhân sự Mục vụ theo [D-027](docs/DECISIONS.md).
- Phạm vi lệnh này: chỉ cập nhật tài liệu nguồn theo nghiệp vụ Mục vụ đã duyệt; chưa đặc tả luồng chức năng chi tiết hoặc thiết kế kỹ thuật; không tự phê duyệt lộ trình phát triển chi tiết; không nghiệm thu toàn bộ BA-01/BA-06, không mở BA-02, không lập trình, database, hạ tầng hoặc production. Chưa ghi nhận quyền thực thi liên tục BA-01 đến BA-10 hoặc toàn bộ ROADMAP.
- Khi giao hoặc thay đổi phạm vi, ghi căn cứ yêu cầu/phê duyệt, task hoặc nhóm task được giao, giới hạn, điều kiện và tình trạng hiệu lực. Quyền đã cấp hợp lệ được tiếp quản giữa các phiên cho đến khi hoàn thành, hết hạn theo điều kiện đã cấp, bị thu hồi hoặc thay đổi; kiểm tra lại khi căn cứ, quyền hạn hoặc điều kiện an toàn thay đổi theo AGENTS.md. Không xin lại chỉ vì đổi phiên, AI hoặc công cụ.
- Khi có việc phát sinh, cập nhật Active Task và giữ Roadmap Task/Resume Task nếu công việc nghiệp vụ đang dang dở. Nếu chủ dự án tạm dừng, giữ trạng thái thực tế của task (IN_PROGRESS nếu còn dang dở và không có blocker/chờ duyệt) và ghi rõ lý do, điểm tiếp tục trong checkpoint; không cần trạng thái PAUSED riêng.

## 3. Đầu vào và mốc hoàn thành BA-01

Nguồn liên quan: [BRD](docs/BRD.md), [DECISIONS](docs/DECISIONS.md), [ROADMAP](docs/ROADMAP.md). Báo cáo: `docs/reports/BA-01.md` (chưa tồn tại; đọc khi được tạo hợp lệ).

Phụ thuộc và tiêu chí hoàn thành BA-01: xem [ROADMAP — thứ tự ưu tiên và phụ thuộc](docs/ROADMAP.md#thứ-tự-ưu-tiên-và-phụ-thuộc-mvp) và [mốc hoàn thành](docs/ROADMAP.md#mốc-hoàn-thành). Nghiệp vụ và trạng thái phê duyệt xem BRD/DECISIONS. Không coi phân hệ tạm hoãn là điều kiện hoàn thành BA-01 hoặc MVP.

## 4. Điều hướng mốc kiểm định

Mốc hiện tại: BA-01 — kiểm định kết quả và nghiệm thu nghiệp vụ theo tiêu chí ROADMAP được tham chiếu tại mục 3, báo cáo `docs/reports/BA-01.md`. Nguyên tắc phân cấp task/subtask, thời điểm kiểm thử, kiểm định tập trung và Definition of Done áp dụng duy nhất theo AGENTS.md mục 7, 7.1, 8 và 9.

Phê duyệt quyết định nghiệp vụ còn mở: áp dụng AGENTS.md mục 4.1.

## 5. Checkpoint và bàn giao

Lưu checkpoint khi có thay đổi điều hướng/phạm vi, tại mốc tiến độ có ý nghĩa của task lớn, trước thao tác quan trọng hoặc khó khôi phục, và khi tạm dừng/bàn giao. Áp dụng quy định checkpoint và kiểm định tại AGENTS.md mục 7 và 8. Ưu tiên lưu chi tiết vào báo cáo task hiện hành và tham chiếu tại đây.

Đối với task kỹ thuật đang dang dở, checkpoint hoặc báo cáo tham chiếu ghi khi phù hợp: nhánh làm việc, commit gốc, commit gần nhất đã xác minh, file/phần đã thay đổi, thay đổi chưa commit/chưa lưu, kết quả kiểm tra đã có, kiểm tra còn lại, thao tác chưa xác định kết quả, việc còn lại và bước tiếp tục cụ thể. Phân biệt nội dung đã lưu có thể khôi phục với thay đổi cục bộ chưa chắc truy cập được ở phiên mới. Ghi blocker/phê duyệt đang chờ và điều kiện tiếp tục nếu có. Các quy định Git, bảo mật và xử lý lỗi áp dụng AGENTS.md.

### Checkpoint hiện tại — 01/12/2026

- Đã hoàn thành trước đó: SETUP-01 (xem [báo cáo SETUP-01](docs/reports/SETUP-01.md)), đồng bộ quy định kiểm định D-011/D-013 và tinh giản nguồn D-012. Cập nhật phạm vi MVP và tài liệu theo D-014/D-015; đồng bộ cơ cấu điều hành cấp Hội Thánh theo D-003/D-016, không thay đổi tiến độ BA.
- BA-01: đã chốt mô hình nguồn thành viên D-017 và thông tin quản lý Hội Thánh D-018; đã đồng bộ nghiệp vụ D-019–D-021 và phạm vi hai giai đoạn, nguyên tắc khởi tạo D-022, đăng ký tự động và xử lý ngoại lệ D-023, khởi tạo và thiết lập ban đầu D-024, thành lập đơn vị trực thuộc D-025, thay đổi cơ cấu D-026, quản lý nhân sự Mục vụ D-027 tại BRD và tài liệu liên quan; chưa nghiệm thu toàn bộ BA-01 hoặc BA-06.
- Còn lại: rà soát tổng thể BA-01 theo tiêu chí ROADMAP, xử lý các điểm OPEN thực sự thuộc phạm vi BA-01, chuẩn bị báo cáo và nghiệm thu; chi tiết Mục vụ về trường dữ liệu/trình tự thuộc SRS, quyền thuộc BA-09; xử lý số dư quỹ khi thay đổi cơ cấu/ngừng hoạt động chuyển BA-07; chuyển chi tiết quản lý địa bàn Chi Phái và nhóm/Ban con sang BA-03/04, phối hợp BA-02/07/09; chuyển chi tiết quan hệ sinh hoạt/người bên ngoài sang BA-02/09, điều hành sang BA-06, tài chính sang BA-07/09, thống kê sang BA-10 theo BRD. Bảo lưu phần Ban Chuyên Trách cho BA-05; không mở task khác khi chưa được giao.
- Blocker: chưa ghi nhận trở ngại truy cập tài liệu BA-01. Báo cáo BA-01 chưa tồn tại; phụ thuộc tổng thể và tiêu chí mốc đã ghi ở ROADMAP, chi tiết kỹ thuật chờ BA/SRS.
- Phê duyệt đang chờ: chưa có nghiệm thu BA-01; chưa xác định danh sách quyết định cụ thể cần trình sau khi rà soát.
- Tiếp theo: khi được giao BA-01, rà soát tổng thể BA-01, đối chiếu quyết định D-017–D-027 và các quy tắc liên quan; chuyển chi tiết tài khoản và quyền khởi tạo sang BA-09, trình tự chức năng khởi tạo sang SRS; chuyển tiêu chí đối chiếu và luồng xác minh trùng lặp sang SRS, phương pháp kỹ thuật sang ARCHITECTURE ở giai đoạn phù hợp; rà soát các điểm OPEN thuộc BA-01, đối chiếu sơ đồ tổ chức và nguồn thành viên tại BRD, chuẩn bị quyết định cần chốt và báo cáo khi đủ điều kiện nghiệm thu; không tự mở BA-02. ROADMAP chưa được chủ dự án review; không coi thứ tự task hiện hành là lộ trình phát triển mã nguồn đã được phê duyệt.
