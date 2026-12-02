# ECHURCH.SPACE — Điều hướng và bàn giao công việc

Quy định làm việc, quyền hạn, kiểm soát chất lượng và Definition of Done áp dụng theo [AGENTS.md](AGENTS.md) hiện hành. File này chỉ lưu điều hướng, phạm vi thực thi, mốc công việc và checkpoint; không định nghĩa lại các quy định của AGENTS.md.

## 1. Điều hướng hiện tại

| Trường | Giá trị |
|---|---|
| Nhánh nguồn chính thức | `main` |
| Giai đoạn ROADMAP | Business Analysis |
| Active Task | BA-03 — phân tích nghiệp vụ quản lý Chi Phái |
| Roadmap Task | BA-03 — Quản lý Chi Phái |
| Trạng thái Roadmap Task | AWAITING_APPROVAL — chờ nghiệm thu BA-03 |
| Resume Task | BA-03 — chờ chủ dự án nghiệm thu, sau đó đóng task; BA-04 chỉ mở khi được giao |
| Phạm vi BA-03 | Hồ sơ Chi Phái chỉ nhập tên (D-040), phân bổ/chuyển Tín Hữu, danh sách và Ngoài Chi Phái, thay đổi/ngừng hoạt động và lịch sử, Ban Điều Hành ở mức Chi Phái, phạm vi tài chính độc lập và thống kê; xem BRD/ROADMAP và bàn giao BA-02 |
| Ngoài phạm vi BA-03 | Nghiệp vụ Ban Ngành BA-04, chi tiết điều hành BA-06, quy trình tài chính BA-07, ma trận quyền BA-09, chỉ số báo cáo BA-10, phân hệ sau MVP, đặc tả kỹ thuật, thiết kế, lập trình và production |
| Task kế tiếp dự kiến | BA-04 — Quản lý Ban Ngành (sau BA-03, khi đủ điều kiện và được giao) |
| Mốc kiểm định/nghiệm thu kế tiếp của ROADMAP | Hoàn thành BA-03 theo [ROADMAP](docs/ROADMAP.md#mốc-hoàn-thành) |

## 2. Phạm vi được giao và tiếp quản

- Lệnh thực thi gần nhất: chủ dự án ngày 02/12/2026 phê duyệt đề xuất quản lý nhân sự cơ bản Ban Điều Hành (D-046); cập nhật nguồn, tái kiểm và trình nghiệm thu theo phạm vi D-039. D-040–D-046 đã duyệt; chưa nghiệm thu BA-03 hoặc giao BA-04.
- Phạm vi lệnh này: đóng BA-02 theo nghiệm thu, mở BA-03 và phân tích nghiệp vụ theo BRD/ROADMAP; cập nhật nguồn theo quyết định được duyệt, không tự duyệt nghiệp vụ mới, không tự nghiệm thu BA-03 hoặc mở BA-04 trở đi; chưa đặc tả/thiết kế/lập trình, không thay đổi database, hạ tầng hoặc production. Không cấp quyền thực thi toàn bộ ROADMAP.
- Khi giao hoặc thay đổi phạm vi, ghi căn cứ yêu cầu/phê duyệt, task hoặc nhóm task được giao, giới hạn, điều kiện và tình trạng hiệu lực. Quyền đã cấp hợp lệ được tiếp quản giữa các phiên cho đến khi hoàn thành, hết hạn theo điều kiện đã cấp, bị thu hồi hoặc thay đổi; kiểm tra lại khi căn cứ, quyền hạn hoặc điều kiện an toàn thay đổi theo AGENTS.md. Không xin lại chỉ vì đổi phiên, AI hoặc công cụ.
- Khi có việc phát sinh, cập nhật Active Task và giữ Roadmap Task/Resume Task nếu công việc nghiệp vụ đang dang dở. Nếu chủ dự án tạm dừng, giữ trạng thái thực tế của task (IN_PROGRESS nếu còn dang dở và không có blocker/chờ duyệt) và ghi rõ lý do, điểm tiếp tục trong checkpoint; không cần trạng thái PAUSED riêng.

## 3. Đầu vào và mốc hoàn thành BA-03

Nguồn liên quan: [BRD BA-03](docs/BRD.md#ba-03--chi-phái), [BRD BA-02](docs/BRD.md#ba-02--tín-hữu), [DECISIONS](docs/DECISIONS.md), [ROADMAP](docs/ROADMAP.md), [bàn giao BA-01](docs/reports/BA-01.md#4-nội-dung-còn-mở-và-bàn-giao), [bàn giao BA-02](docs/reports/BA-02.md#3-bàn-giao-nội-dung-open). Báo cáo BA-03: [docs/reports/BA-03.md](docs/reports/BA-03.md) (đã kiểm định, trình nghiệm thu).

Phụ thuộc và tiêu chí hoàn thành BA-03: xem [ROADMAP — thứ tự ưu tiên và phụ thuộc](docs/ROADMAP.md#thứ-tự-ưu-tiên-và-phụ-thuộc-mvp) và [mốc hoàn thành](docs/ROADMAP.md#mốc-hoàn-thành). Nghiệp vụ và trạng thái phê duyệt xem BRD/DECISIONS. Không coi phân hệ tạm hoãn là điều kiện hoàn thành BA-01 hoặc MVP.

## 4. Điều hướng mốc kiểm định

Mốc hiện tại: BA-03 — hoàn thiện nghiệp vụ và kiểm định tập trung, trình nghiệm thu theo tiêu chí ROADMAP; BA-01 đã hoàn thành theo D-028, BA-02 theo D-039. Nguyên tắc phân cấp task/subtask, thời điểm kiểm thử, kiểm định tập trung và Definition of Done áp dụng duy nhất theo AGENTS.md mục 7, 7.1, 8 và 9.

Phê duyệt quyết định nghiệp vụ còn mở: áp dụng AGENTS.md mục 4.1.

## 5. Checkpoint và bàn giao

Lưu checkpoint khi có thay đổi điều hướng/phạm vi, tại mốc tiến độ có ý nghĩa của task lớn, trước thao tác quan trọng hoặc khó khôi phục, và khi tạm dừng/bàn giao. Áp dụng quy định checkpoint và kiểm định tại AGENTS.md mục 7 và 8. Ưu tiên lưu chi tiết vào báo cáo task hiện hành và tham chiếu tại đây.

Đối với task kỹ thuật đang dang dở, checkpoint hoặc báo cáo tham chiếu ghi khi phù hợp: nhánh làm việc, commit gốc, commit gần nhất đã xác minh, file/phần đã thay đổi, thay đổi chưa commit/chưa lưu, kết quả kiểm tra đã có, kiểm tra còn lại, thao tác chưa xác định kết quả, việc còn lại và bước tiếp tục cụ thể. Phân biệt nội dung đã lưu có thể khôi phục với thay đổi cục bộ chưa chắc truy cập được ở phiên mới. Ghi blocker/phê duyệt đang chờ và điều kiện tiếp tục nếu có. Các quy định Git, bảo mật và xử lý lỗi áp dụng AGENTS.md.

### Checkpoint hiện tại — 02/12/2026

- Đã hoàn thành trước đó: SETUP-01 (xem [báo cáo SETUP-01](docs/reports/SETUP-01.md)), đồng bộ quy định kiểm định D-011/D-013 và tinh giản nguồn D-012. Cập nhật phạm vi MVP và tài liệu theo D-014/D-015; đồng bộ cơ cấu điều hành cấp Hội Thánh theo D-003/D-016, không thay đổi tiến độ BA.
- BA-01 COMPLETED theo D-028, kết quả kiểm định và nghiệm thu xem [báo cáo BA-01](docs/reports/BA-01.md). Bằng chứng rà soát tại commit `44bbaee88027db217391ffa37ffba4c0d6bad0aa`; không thay đổi nghiệp vụ đã chốt.
- BA-02 COMPLETED theo D-039; sáu nhóm nghiệp vụ đã duyệt D-029–D-038, kiểm định tại commit `e0a79b3b70d29e44a2711eef5aa67e4efe72732a`. Xem [báo cáo BA-02](docs/reports/BA-02.md) và nội dung bàn giao. Giữ ba trạng thái D-037, ghi chú ngưng sinh hoạt, hồ sơ dùng chung, CP tối đa một, Ngoài Chi Phái là nhóm phân loại, Ban chính theo tuổi, bảo toàn lịch sử và cách ly Hội Thánh.
- BA-03 AWAITING_APPROVAL theo phạm vi D-039. Sáu nhóm nghiệp vụ đã chốt D-040–D-046; quản lý nhân sự cơ bản Ban Điều Hành theo D-046 (nguồn Tín Hữu đang sinh hoạt của CP, chức vụ/thời gian đảm nhiệm, bổ sung/thay thế/kết thúc, hiện hành/lịch sử). Giữ các ràng buộc D-025/D-026/D-032/D-033/D-034/D-038 và D-040–D-045. Xem [báo cáo BA-03](docs/reports/BA-03.md) về kiểm định và bàn giao BA-06/07/09/10, SRS/ARCHITECTURE; các điểm phụ thuộc vẫn OPEN, không tự duyệt.
- Blocker kỹ thuật: không có; đủ điều kiện trình nghiệm thu cấp nghiệp vụ, chưa nghiệm thu task.
- Phê duyệt đang chờ: nghiệm thu BA-03. Không cần duyệt lại D-040–D-046.
- Tiếp theo: sau khi chủ dự án nghiệm thu BA-03, ghi quyết định nghiệm thu và cập nhật COMPLETED theo AGENTS.md; chỉ mở BA-04 nếu được giao. ROADMAP chưa được duyệt như lộ trình phát triển mã nguồn hoàn chỉnh.
