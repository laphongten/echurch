# ECHURCH.SPACE — Điều hướng và bàn giao công việc

Quy định làm việc, quyền hạn, kiểm soát chất lượng và Definition of Done áp dụng theo [AGENTS.md](AGENTS.md) hiện hành. File này chỉ lưu điều hướng, phạm vi thực thi, mốc công việc và checkpoint; không định nghĩa lại các quy định của AGENTS.md.

## 1. Điều hướng hiện tại

| Trường | Giá trị |
|---|---|
| Nhánh nguồn chính thức | `main` |
| Giai đoạn ROADMAP | Business Analysis |
| Active Task | BA-01 — đã rà soát, trình nghiệm thu ngày 01/12/2026 |
| Roadmap Task | BA-01 — Cơ cấu tổ chức Hội Thánh |
| Trạng thái Roadmap Task | AWAITING_APPROVAL — chờ chủ dự án nghiệm thu |
| Resume Task | BA-01 — xử lý phản hồi hoặc ghi nhận nghiệm thu của chủ dự án |
| Phạm vi BA-01 | Cơ cấu Hội Thánh, Mục vụ, Chi Phái, Ban Ngành, Hội Nhánh/Điểm Nhóm, nguồn thành viên, khởi tạo và vị trí Ban Chấp Sự/Ban Trị Sự trong giai đoạn 1 theo D-022; xem BRD/ROADMAP |
| Ngoài phạm vi BA-01 | Chi tiết nghiệp vụ điều hành BCS/BTS (BA-06), Ban Chuyên Trách (BA-05 giai đoạn 2), thiết kế database, giao diện, lập trình, triển khai production |
| Task kế tiếp dự kiến | BA-02 — Quản lý tín hữu |
| Mốc kiểm định/nghiệm thu kế tiếp của ROADMAP | Hoàn thành BA-01 theo [ROADMAP](docs/ROADMAP.md#mốc-hoàn-thành) |

## 2. Phạm vi được giao và tiếp quản

- Lệnh thực thi gần nhất: chủ dự án ngày 01/12/2026 giao rà soát tổng thể BA-01, đối chiếu quyết định, xử lý lệch tài liệu trong phạm vi đã duyệt, lập báo cáo và trình nghiệm thu.
- Phạm vi lệnh này: kiểm định tài liệu BA-01, đồng bộ nội dung đã được duyệt, lập báo cáo và trình nghiệm thu; không tự phê duyệt nghiệp vụ mới; chưa đặc tả luồng chức năng chi tiết hoặc thiết kế kỹ thuật; không tự phê duyệt lộ trình phát triển chi tiết; không nghiệm thu toàn bộ BA-01/BA-06, không mở BA-02, không lập trình, database, hạ tầng hoặc production. Chưa ghi nhận quyền thực thi liên tục BA-01 đến BA-10 hoặc toàn bộ ROADMAP.
- Khi giao hoặc thay đổi phạm vi, ghi căn cứ yêu cầu/phê duyệt, task hoặc nhóm task được giao, giới hạn, điều kiện và tình trạng hiệu lực. Quyền đã cấp hợp lệ được tiếp quản giữa các phiên cho đến khi hoàn thành, hết hạn theo điều kiện đã cấp, bị thu hồi hoặc thay đổi; kiểm tra lại khi căn cứ, quyền hạn hoặc điều kiện an toàn thay đổi theo AGENTS.md. Không xin lại chỉ vì đổi phiên, AI hoặc công cụ.
- Khi có việc phát sinh, cập nhật Active Task và giữ Roadmap Task/Resume Task nếu công việc nghiệp vụ đang dang dở. Nếu chủ dự án tạm dừng, giữ trạng thái thực tế của task (IN_PROGRESS nếu còn dang dở và không có blocker/chờ duyệt) và ghi rõ lý do, điểm tiếp tục trong checkpoint; không cần trạng thái PAUSED riêng.

## 3. Đầu vào và mốc hoàn thành BA-01

Nguồn liên quan: [BRD](docs/BRD.md), [DECISIONS](docs/DECISIONS.md), [ROADMAP](docs/ROADMAP.md). Báo cáo: [BA-01](docs/reports/BA-01.md).

Phụ thuộc và tiêu chí hoàn thành BA-01: xem [ROADMAP — thứ tự ưu tiên và phụ thuộc](docs/ROADMAP.md#thứ-tự-ưu-tiên-và-phụ-thuộc-mvp) và [mốc hoàn thành](docs/ROADMAP.md#mốc-hoàn-thành). Nghiệp vụ và trạng thái phê duyệt xem BRD/DECISIONS. Không coi phân hệ tạm hoãn là điều kiện hoàn thành BA-01 hoặc MVP.

## 4. Điều hướng mốc kiểm định

Mốc hiện tại: BA-01 — đã thực hiện rà soát và kiểm định tài liệu theo tiêu chí ROADMAP; kết quả và bàn giao xem [báo cáo BA-01](docs/reports/BA-01.md). Chờ chủ dự án nghiệm thu. Nguyên tắc phân cấp task/subtask, thời điểm kiểm thử, kiểm định tập trung và Definition of Done áp dụng duy nhất theo AGENTS.md mục 7, 7.1, 8 và 9.

Phê duyệt quyết định nghiệp vụ còn mở: áp dụng AGENTS.md mục 4.1.

## 5. Checkpoint và bàn giao

Lưu checkpoint khi có thay đổi điều hướng/phạm vi, tại mốc tiến độ có ý nghĩa của task lớn, trước thao tác quan trọng hoặc khó khôi phục, và khi tạm dừng/bàn giao. Áp dụng quy định checkpoint và kiểm định tại AGENTS.md mục 7 và 8. Ưu tiên lưu chi tiết vào báo cáo task hiện hành và tham chiếu tại đây.

Đối với task kỹ thuật đang dang dở, checkpoint hoặc báo cáo tham chiếu ghi khi phù hợp: nhánh làm việc, commit gốc, commit gần nhất đã xác minh, file/phần đã thay đổi, thay đổi chưa commit/chưa lưu, kết quả kiểm tra đã có, kiểm tra còn lại, thao tác chưa xác định kết quả, việc còn lại và bước tiếp tục cụ thể. Phân biệt nội dung đã lưu có thể khôi phục với thay đổi cục bộ chưa chắc truy cập được ở phiên mới. Ghi blocker/phê duyệt đang chờ và điều kiện tiếp tục nếu có. Các quy định Git, bảo mật và xử lý lỗi áp dụng AGENTS.md.

### Checkpoint hiện tại — 01/12/2026

- Đã hoàn thành trước đó: SETUP-01 (xem [báo cáo SETUP-01](docs/reports/SETUP-01.md)), đồng bộ quy định kiểm định D-011/D-013 và tinh giản nguồn D-012. Cập nhật phạm vi MVP và tài liệu theo D-014/D-015; đồng bộ cơ cấu điều hành cấp Hội Thánh theo D-003/D-016, không thay đổi tiến độ BA.
- BA-01: đã rà soát D-001–D-027, trọng tâm D-017–D-027, đồng bộ sơ đồ nguồn Mục vụ và các tham chiếu/trạng thái còn lệch; kết quả, các nội dung bàn giao sang BA/SRS và giới hạn kiểm chứng xem [báo cáo BA-01](docs/reports/BA-01.md).
- Còn lại: chủ dự án nghiệm thu kết quả BA-01 hoặc yêu cầu điều chỉnh. Các điểm OPEN thuộc nghiệp vụ chi tiết đã được phân luồng trong báo cáo, không tự coi là đã phê duyệt.
- Blocker: không phát hiện mâu thuẫn nghiệp vụ đã duyệt làm chặn việc trình nghiệm thu BA-01; phê duyệt nghiệm thu còn chờ.
- Phê duyệt đang chờ: nghiệm thu BA-01 theo ROADMAP/AGENTS.md, không phải phê duyệt toàn bộ BRD, SRS hoặc lộ trình phát triển.
- Tiếp theo: khi chủ dự án nghiệm thu, cập nhật trạng thái BA-01 và báo cáo; chỉ mở BA-02 khi được giao. ROADMAP chưa được chủ dự án review như lộ trình phát triển mã nguồn hoàn chỉnh.
