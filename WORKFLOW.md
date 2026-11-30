# ECHURCH.SPACE — Điều hướng và bàn giao công việc

Quy định làm việc, quyền hạn, kiểm soát chất lượng và Definition of Done áp dụng theo [AGENTS.md](AGENTS.md) hiện hành. File này chỉ lưu điều hướng, phạm vi thực thi, mốc công việc và checkpoint; không định nghĩa lại các quy định của AGENTS.md.

## 1. Điều hướng hiện tại

| Trường | Giá trị |
|---|---|
| Nhánh nguồn chính thức | `main` |
| Giai đoạn ROADMAP | Business Analysis |
| Active Task | Không có nhiệm vụ thực thi đang mở sau khi hoàn tất chỉnh sửa WORKFLOW theo yêu cầu ngày 01/12/2026 |
| Roadmap Task | BA-01 — Cơ cấu tổ chức Hội Thánh |
| Trạng thái Roadmap Task | IN_PROGRESS — chưa nghiệm thu |
| Resume Task | BA-01 — tiếp tục khi có yêu cầu thực thi phù hợp |
| Phạm vi BA-01 | Cơ cấu Hội Thánh, Chi Phái, Ban Ngành, Ban Chuyên Trách và quan hệ tổ chức |
| Ngoài phạm vi BA-01 | Thiết kế database, giao diện, lập trình, triển khai production |
| Task kế tiếp dự kiến | BA-02 — Quản lý tín hữu |
| Mốc kiểm định/nghiệm thu kế tiếp của ROADMAP | Hoàn thành BA-01 theo tiêu chí bên dưới |

## 2. Phạm vi được giao và tiếp quản

- Lệnh thực thi gần nhất: chủ dự án ngày 01/12/2026 duyệt các đề xuất review WORKFLOW, yêu cầu loại bỏ quy định trùng AGENTS.md và tổ chức kiểm định/nghiệm thu theo task lớn; xem [D-010](docs/DECISIONS.md).
- Phạm vi lệnh này: chỉnh sửa WORKFLOW và ghi nhận quyết định liên quan; không mở thêm task nghiệp vụ. Chưa ghi nhận quyền thực thi liên tục BA-01 đến BA-10 hoặc toàn bộ ROADMAP.
- Khi giao hoặc thay đổi phạm vi, ghi căn cứ yêu cầu/phê duyệt, task hoặc nhóm task được giao, giới hạn, điều kiện và tình trạng hiệu lực. Quyền đã cấp hợp lệ được tiếp quản giữa các phiên cho đến khi hoàn thành, hết hạn theo điều kiện đã cấp, bị thu hồi hoặc thay đổi; kiểm tra lại khi căn cứ, quyền hạn hoặc điều kiện an toàn thay đổi theo AGENTS.md. Không xin lại chỉ vì đổi phiên, AI hoặc công cụ.
- Khi có việc phát sinh, cập nhật Active Task và giữ Roadmap Task/Resume Task nếu công việc nghiệp vụ đang dang dở. Nếu chủ dự án tạm dừng, giữ trạng thái thực tế của task (IN_PROGRESS nếu còn dang dở và không có blocker/chờ duyệt) và ghi rõ lý do, điểm tiếp tục trong checkpoint; không cần trạng thái PAUSED riêng.

## 3. Đầu vào và mốc hoàn thành BA-01

Nguồn liên quan: [PRODUCT](docs/PRODUCT.md), [BRD](docs/BRD.md), [DECISIONS](docs/DECISIONS.md), [ROADMAP](docs/ROADMAP.md), [PROGRESS](docs/PROGRESS.md). Báo cáo: `docs/reports/BA-01.md` (chưa tồn tại; đọc khi được tạo hợp lệ).

Phụ thuộc: xem ROADMAP và yêu cầu nghiệp vụ liên quan. ROADMAP hiện chưa có trường phụ thuộc chi tiết theo task; ghi nhận phần cần xác minh, không suy đoán thứ tự hoặc điều kiện còn thiếu. Không coi việc thiếu trường này là blocker chung nếu có thể xác định điều kiện từ nguồn chính thức khác. Khi hoàn thiện ROADMAP, bổ sung phụ thuộc và mốc hoàn thành ở chính ROADMAP, không nhân bản danh sách trong WORKFLOW.

Tiêu chí nghiệp vụ của mốc BA-01:

- Cơ cấu và quan hệ tổ chức trong phạm vi BA-01 đầy đủ, nhất quán, phù hợp BRD và DECISIONS.
- Rà soát các điểm OPEN về thay đổi cơ cấu và Ban Chuyên Trách; phân định nội dung cần giải quyết ở BA-01 với chi tiết thuộc BA-05 hoặc task khác.
- Chủ dự án phê duyệt kết quả nghiệp vụ BA-01. Báo cáo BA-01 và các nguồn liên quan phản ánh kết quả thực tế theo AGENTS.md.

## 4. Nhịp thực thi và mốc kiểm định

- Đơn vị điều hướng, đóng task và kiểm định/nghiệm thu chính thức là task lớn trong ROADMAP hoặc mốc công việc có đầu ra hoàn chỉnh được xác định trong phạm vi đã giao. Mốc kiểm định và tiêu chí cụ thể lấy từ ROADMAP hoặc nguồn chuyên trách; nếu chưa có, xác định và ghi ở đầu mối task/báo cáo trước khi thực thi.
- Các bước nhỏ, chỉnh sửa file, thao tác kỹ thuật và subtask nội bộ được thực hiện liên tục trong task lớn; không tách thành các vòng kiểm nghiệm, kiểm định, nghiệm thu, báo cáo hoặc xin duyệt riêng. Gom kiểm thử tích hợp, hồi quy, tổng kiểm định, kết luận và nghiệm thu (nếu cần) tại mốc phù hợp của task lớn. Không tự chia vụn task để tạo thêm điểm dừng.
- Trong quá trình thực thi, chỉ chạy các kiểm tra kỹ thuật cần thiết đúng thời điểm để phát hiện lỗi, bảo đảm đầu vào/phụ thuộc, an toàn và tiến triển; có thể gom các kiểm tra không cần chạy ngay. Sửa lỗi và tái kiểm theo AGENTS.md. Không trì hoãn kiểm tra bắt buộc về an toàn, dữ liệu, quyền, tenant, migration, CI hoặc kiểm tra cần thiết trước thao tác phụ thuộc; không bỏ kiểm thử bắt buộc hay hạ tiêu chí.
- Với yêu cầu chỉnh sửa nhỏ độc lập ngoài ROADMAP, xác minh kết quả phù hợp phạm vi một lần ở cuối khi có thể; không dựng quy trình nghiệm thu, báo cáo task lớn hoặc mở mã task riêng. Các điều kiện đóng và chuyển task áp dụng AGENTS.md.
- Với nhiều quyết định nghiệp vụ còn mở, tổng hợp theo nhóm liên quan tại mốc phù hợp; xử lý các phần đủ điều kiện trước, chỉ trình sớm quyết định thực sự chặn công việc hoặc bắt buộc phải có trước khi thực thi. Không hỏi tuần tự từng điểm nếu có thể trình gộp.

## 5. Checkpoint và bàn giao

Lưu checkpoint khi có thay đổi điều hướng/phạm vi, tại mốc tiến độ có ý nghĩa của task lớn, trước thao tác quan trọng hoặc khó khôi phục, và khi tạm dừng/bàn giao. Checkpoint là bản ghi trạng thái để khôi phục, không phải một vòng nghiệm thu; không cập nhật sau từng lệnh, file hoặc subtask. Ưu tiên lưu chi tiết vào báo cáo task hiện hành và tham chiếu tại đây.

Đối với task kỹ thuật đang dang dở, checkpoint hoặc báo cáo tham chiếu ghi khi phù hợp: nhánh làm việc, commit gốc, commit gần nhất đã xác minh, file/phần đã thay đổi, thay đổi chưa commit/chưa lưu, kết quả kiểm tra đã có, kiểm tra còn lại, thao tác chưa xác định kết quả, việc còn lại và bước tiếp tục cụ thể. Phân biệt nội dung đã lưu có thể khôi phục với thay đổi cục bộ chưa chắc truy cập được ở phiên mới. Ghi blocker/phê duyệt đang chờ và điều kiện tiếp tục nếu có. Các quy định Git, bảo mật và xử lý lỗi áp dụng AGENTS.md.

### Checkpoint hiện tại — 01/12/2026

- Đã hoàn thành: SETUP-01 (xem [báo cáo SETUP-01](docs/reports/SETUP-01.md)); hoàn thiện điều hướng WORKFLOW theo yêu cầu mới, không đổi tiến độ BA.
- BA-01: BRD/DECISIONS đã ghi nhận yêu cầu hiện có; chưa nghiệm thu. Tạm chưa tiếp tục thực thi trong yêu cầu chỉnh sửa tài liệu quản trị này.
- Còn lại: đối chiếu phạm vi BA-01, rà soát các điểm OPEN, tổng hợp quyết định cần chủ dự án chốt, hoàn thiện tài liệu và báo cáo tại mốc BA-01.
- Blocker: chưa ghi nhận trở ngại truy cập tài liệu BA-01. Báo cáo BA-01 chưa tồn tại; ROADMAP chưa mô tả phụ thuộc chi tiết.
- Phê duyệt đang chờ: chưa có nghiệm thu BA-01; chưa xác định danh sách quyết định cụ thể cần trình sau khi rà soát.
- Tiếp theo: khi được giao BA-01, tiếp tục từ các điểm còn mở trong BRD/DECISIONS; không tự mở BA-02.
