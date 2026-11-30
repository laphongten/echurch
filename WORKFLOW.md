# ECHURCH.SPACE — Điều hướng và bàn giao công việc

Quy định làm việc, quyền hạn, kiểm soát chất lượng và Definition of Done áp dụng theo [AGENTS.md](AGENTS.md) hiện hành. File này chỉ lưu điều hướng, phạm vi thực thi, mốc công việc và checkpoint; không định nghĩa lại các quy định của AGENTS.md.

## 1. Điều hướng hiện tại

| Trường | Giá trị |
|---|---|
| Nhánh nguồn chính thức | `main` |
| Giai đoạn ROADMAP | Business Analysis |
| Active Task | Không có nhiệm vụ thực thi đang mở sau khi hoàn tất đồng bộ AGENTS và WORKFLOW theo yêu cầu ngày 01/12/2026 |
| Roadmap Task | BA-01 — Cơ cấu tổ chức Hội Thánh |
| Trạng thái Roadmap Task | IN_PROGRESS — chưa nghiệm thu |
| Resume Task | BA-01 — tiếp tục khi có yêu cầu thực thi phù hợp |
| Phạm vi BA-01 | Cơ cấu Hội Thánh, Chi Phái, Ban Ngành, Ban Chuyên Trách và quan hệ tổ chức |
| Ngoài phạm vi BA-01 | Thiết kế database, giao diện, lập trình, triển khai production |
| Task kế tiếp dự kiến | BA-02 — Quản lý tín hữu |
| Mốc kiểm định/nghiệm thu kế tiếp của ROADMAP | Hoàn thành BA-01 theo tiêu chí bên dưới |

## 2. Phạm vi được giao và tiếp quản

- Lệnh thực thi gần nhất: chủ dự án ngày 01/12/2026 duyệt đồng bộ nguyên tắc kiểm định tập trung vào AGENTS.md và loại bỏ quy định tương ứng khỏi WORKFLOW.md; xem [D-011](docs/DECISIONS.md), kế thừa D-010.
- Phạm vi lệnh này: chỉnh sửa AGENTS, WORKFLOW và ghi nhận quyết định liên quan; không mở thêm task nghiệp vụ. Chưa ghi nhận quyền thực thi liên tục BA-01 đến BA-10 hoặc toàn bộ ROADMAP.
- Khi giao hoặc thay đổi phạm vi, ghi căn cứ yêu cầu/phê duyệt, task hoặc nhóm task được giao, giới hạn, điều kiện và tình trạng hiệu lực. Quyền đã cấp hợp lệ được tiếp quản giữa các phiên cho đến khi hoàn thành, hết hạn theo điều kiện đã cấp, bị thu hồi hoặc thay đổi; kiểm tra lại khi căn cứ, quyền hạn hoặc điều kiện an toàn thay đổi theo AGENTS.md. Không xin lại chỉ vì đổi phiên, AI hoặc công cụ.
- Khi có việc phát sinh, cập nhật Active Task và giữ Roadmap Task/Resume Task nếu công việc nghiệp vụ đang dang dở. Nếu chủ dự án tạm dừng, giữ trạng thái thực tế của task (IN_PROGRESS nếu còn dang dở và không có blocker/chờ duyệt) và ghi rõ lý do, điểm tiếp tục trong checkpoint; không cần trạng thái PAUSED riêng.

## 3. Đầu vào và mốc hoàn thành BA-01

Nguồn liên quan: [PRODUCT](docs/PRODUCT.md), [BRD](docs/BRD.md), [DECISIONS](docs/DECISIONS.md), [ROADMAP](docs/ROADMAP.md), [PROGRESS](docs/PROGRESS.md). Báo cáo: `docs/reports/BA-01.md` (chưa tồn tại; đọc khi được tạo hợp lệ).

Phụ thuộc: xem ROADMAP và yêu cầu nghiệp vụ liên quan. ROADMAP hiện chưa có trường phụ thuộc chi tiết theo task; ghi nhận phần cần xác minh, không suy đoán thứ tự hoặc điều kiện còn thiếu. Không coi việc thiếu trường này là blocker chung nếu có thể xác định điều kiện từ nguồn chính thức khác. Khi hoàn thiện ROADMAP, bổ sung phụ thuộc và mốc hoàn thành ở chính ROADMAP, không nhân bản danh sách trong WORKFLOW.

Tiêu chí nghiệp vụ của mốc BA-01:

- Cơ cấu và quan hệ tổ chức trong phạm vi BA-01 đầy đủ, nhất quán, phù hợp BRD và DECISIONS.
- Rà soát các điểm OPEN về thay đổi cơ cấu và Ban Chuyên Trách; phân định nội dung cần giải quyết ở BA-01 với chi tiết thuộc BA-05 hoặc task khác.
- Chủ dự án phê duyệt kết quả nghiệp vụ BA-01. Báo cáo BA-01 và các nguồn liên quan phản ánh kết quả thực tế theo AGENTS.md.

## 4. Điều hướng mốc kiểm định

Mốc hiện tại: BA-01 — kiểm định kết quả và nghiệm thu nghiệp vụ theo tiêu chí mục 3, báo cáo `docs/reports/BA-01.md`. Nguyên tắc phân cấp task/subtask, thời điểm kiểm thử, kiểm định tập trung và Definition of Done áp dụng duy nhất theo AGENTS.md mục 7, 7.1, 8 và 9.

Với các quyết định nghiệp vụ còn mở trong task hiện tại, tổng hợp theo nhóm liên quan tại mốc phù hợp; chỉ trình sớm quyết định thực sự chặn công việc hoặc bắt buộc phải có trước khi thực thi.

## 5. Checkpoint và bàn giao

Lưu checkpoint khi có thay đổi điều hướng/phạm vi, tại mốc tiến độ có ý nghĩa của task lớn, trước thao tác quan trọng hoặc khó khôi phục, và khi tạm dừng/bàn giao. Checkpoint là bản ghi trạng thái để khôi phục, không phải một vòng nghiệm thu; không cập nhật sau từng lệnh, file hoặc subtask. Ưu tiên lưu chi tiết vào báo cáo task hiện hành và tham chiếu tại đây.

Đối với task kỹ thuật đang dang dở, checkpoint hoặc báo cáo tham chiếu ghi khi phù hợp: nhánh làm việc, commit gốc, commit gần nhất đã xác minh, file/phần đã thay đổi, thay đổi chưa commit/chưa lưu, kết quả kiểm tra đã có, kiểm tra còn lại, thao tác chưa xác định kết quả, việc còn lại và bước tiếp tục cụ thể. Phân biệt nội dung đã lưu có thể khôi phục với thay đổi cục bộ chưa chắc truy cập được ở phiên mới. Ghi blocker/phê duyệt đang chờ và điều kiện tiếp tục nếu có. Các quy định Git, bảo mật và xử lý lỗi áp dụng AGENTS.md.

### Checkpoint hiện tại — 01/12/2026

- Đã hoàn thành: SETUP-01 (xem [báo cáo SETUP-01](docs/reports/SETUP-01.md)); đồng bộ nguyên tắc kiểm định AGENTS/WORKFLOW theo D-011, không đổi tiến độ BA.
- BA-01: BRD/DECISIONS đã ghi nhận yêu cầu hiện có; chưa nghiệm thu. Tạm chưa tiếp tục thực thi trong yêu cầu chỉnh sửa tài liệu quản trị này.
- Còn lại: đối chiếu phạm vi BA-01, rà soát các điểm OPEN, tổng hợp quyết định cần chủ dự án chốt, hoàn thiện tài liệu và báo cáo tại mốc BA-01.
- Blocker: chưa ghi nhận trở ngại truy cập tài liệu BA-01. Báo cáo BA-01 chưa tồn tại; ROADMAP chưa mô tả phụ thuộc chi tiết.
- Phê duyệt đang chờ: chưa có nghiệm thu BA-01; chưa xác định danh sách quyết định cụ thể cần trình sau khi rà soát.
- Tiếp theo: khi được giao BA-01, tiếp tục từ các điểm còn mở trong BRD/DECISIONS; không tự mở BA-02.
