# ECHURCH.SPACE — Điều hướng và bàn giao công việc

Quy định làm việc, quyền hạn, kiểm soát chất lượng và Definition of Done áp dụng theo [AGENTS.md](AGENTS.md) hiện hành. File này chỉ lưu điều hướng, phạm vi thực thi, mốc công việc và checkpoint; không định nghĩa lại các quy định của AGENTS.md.

## 1. Điều hướng hiện tại

| Trường | Giá trị |
|---|---|
| Nhánh nguồn chính thức | `main` |
| Giai đoạn ROADMAP | Business Analysis |
| Active Task | BA-06 — phân tích nghiệp vụ Điều hành |
| Roadmap Task | BA-06 — Ban Chấp Sự, Ban Trị Sự — điều hành cấp Hội Thánh |
| Trạng thái Roadmap Task | IN_PROGRESS — chưa nghiệm thu BA-06 |
| Resume Task | BA-06.6 — phân tích trách nhiệm điều hành và phạm vi nghiệp vụ |
| Phạm vi BA-06 | BCS/BTS cấp Hội Thánh, nguồn và điều kiện nhân sự, chức danh/số lượng, nhiệm kỳ, bầu/chọn, kiêm nhiệm, trách nhiệm nghiệp vụ, xử lý chức vụ và cảnh báo CP/BN, nhân sự phụ trách HN/DN; tiếp nhận BA-01/02/03/04, phối hợp BA-07/09/10 |
| Ngoài phạm vi BA-06 | Thay đổi nghiệp vụ đã nghiệm thu BA-01/02/03/04 khi chưa có quyết định mới, quy trình tài chính BA-07, ma trận quyền BA-09, chỉ số BA-10, BA-05/08 sau MVP, đặc tả/thiết kế/lập trình/production |
| Task kế tiếp dự kiến | BA-07 — Tài chính (đề xuất thứ tự tiếp tục MVP, chưa giao) |
| Mốc kiểm định/nghiệm thu kế tiếp của ROADMAP | Hoàn thành BA-06 theo [ROADMAP](docs/ROADMAP.md#mốc-hoàn-thành) |

## 2. Phạm vi được giao và tiếp quản

- Lệnh thực thi gần nhất: chủ dự án ngày 02/12/2026 phê duyệt BA-06.5, yêu cầu lưu D-061 và tiếp tục BA-06.6.
- Phạm vi: đóng BA-04, mở BA-06 và phân tích nghiệp vụ theo BRD/ROADMAP; cập nhật nguồn theo quyết định được duyệt, không tự duyệt nghiệp vụ mới, không tự nghiệm thu BA-06 hoặc mở các BA khác; chưa đặc tả/thiết kế/lập trình, không thay đổi database, hạ tầng hoặc production. Không cấp quyền thực thi toàn bộ ROADMAP.
- Khi giao hoặc thay đổi phạm vi, ghi căn cứ yêu cầu/phê duyệt, task hoặc nhóm task được giao, giới hạn, điều kiện và tình trạng hiệu lực. Quyền đã cấp hợp lệ được tiếp quản giữa các phiên cho đến khi hoàn thành, hết hạn theo điều kiện đã cấp, bị thu hồi hoặc thay đổi; kiểm tra lại khi căn cứ, quyền hạn hoặc điều kiện an toàn thay đổi theo AGENTS.md. Không xin lại chỉ vì đổi phiên, AI hoặc công cụ.
- Khi có việc phát sinh, cập nhật Active Task và giữ Roadmap Task/Resume Task nếu công việc nghiệp vụ đang dang dở. Nếu chủ dự án tạm dừng, giữ trạng thái thực tế của task (IN_PROGRESS nếu còn dang dở và không có blocker/chờ duyệt) và ghi rõ lý do, điểm tiếp tục trong checkpoint; không cần trạng thái PAUSED riêng.

## 3. Đầu vào và mốc hoàn thành BA-06

Nguồn liên quan: [BRD BA-06](docs/BRD.md#ba-06--điều-hành), [BRD BA-01](docs/BRD.md#ba-01--cơ-cấu-tổ-chức), [DECISIONS](docs/DECISIONS.md), [ROADMAP](docs/ROADMAP.md), [bàn giao BA-01](docs/reports/BA-01.md#4-nội-dung-còn-mở-và-bàn-giao), [bàn giao BA-02](docs/reports/BA-02.md#3-bàn-giao-nội-dung-open), [bàn giao BA-03](docs/reports/BA-03.md#3-nội-dung-cần-chốt-và-bàn-giao), [bàn giao BA-04](docs/reports/BA-04.md#3-bàn-giao-nội-dung-open). Báo cáo BA-06: `docs/reports/BA-06.md` (chưa tạo, cập nhật tại mốc phù hợp).

Tiêu chí hoàn thành: xem [ROADMAP — mốc hoàn thành](docs/ROADMAP.md#mốc-hoàn-thành). Giữ nguyên quyết định đã duyệt, làm rõ các điểm OPEN thuộc BA-06; các nhóm phân tích và thứ tự là điều hướng dự kiến, không tự trở thành yêu cầu chính thức.

## 4. Điều hướng mốc kiểm định

Mốc hiện tại: BA-06 — hoàn thiện nghiệp vụ và kiểm định tập trung, trình nghiệm thu theo ROADMAP. BA-01 COMPLETED D-028, BA-02 D-039, BA-03 D-047, BA-04 D-056. Nguyên tắc phân cấp task/subtask, thời điểm kiểm thử, kiểm định tập trung và Definition of Done áp dụng duy nhất theo AGENTS.md mục 7, 7.1, 8 và 9.

Phê duyệt quyết định nghiệp vụ còn mở: áp dụng AGENTS.md mục 4.1.

## 5. Checkpoint và bàn giao

Lưu checkpoint khi có thay đổi điều hướng/phạm vi, tại mốc tiến độ có ý nghĩa của task lớn, trước thao tác quan trọng hoặc khó khôi phục, và khi tạm dừng/bàn giao. Áp dụng quy định checkpoint và kiểm định tại AGENTS.md mục 7 và 8. Ưu tiên lưu chi tiết vào báo cáo task hiện hành và tham chiếu tại đây.

Đối với task kỹ thuật đang dang dở, checkpoint hoặc báo cáo tham chiếu ghi khi phù hợp: nhánh làm việc, commit gốc, commit gần nhất đã xác minh, file/phần đã thay đổi, thay đổi chưa commit/chưa lưu, kết quả kiểm tra đã có, kiểm tra còn lại, thao tác chưa xác định kết quả, việc còn lại và bước tiếp tục cụ thể. Phân biệt nội dung đã lưu có thể khôi phục với thay đổi cục bộ chưa chắc truy cập được ở phiên mới. Ghi blocker/phê duyệt đang chờ và điều kiện tiếp tục nếu có. Các quy định Git, bảo mật và xử lý lỗi áp dụng AGENTS.md.

### Checkpoint hiện tại — 02/12/2026

- Đã hoàn thành trước đó: SETUP-01 (xem [báo cáo SETUP-01](docs/reports/SETUP-01.md)), đồng bộ quy định kiểm định D-011/D-013 và tinh giản nguồn D-012. Cập nhật phạm vi MVP và tài liệu theo D-014/D-015; đồng bộ cơ cấu điều hành cấp Hội Thánh theo D-003/D-016, không thay đổi tiến độ BA.
- BA-01 COMPLETED theo D-028, kết quả kiểm định và nghiệm thu xem [báo cáo BA-01](docs/reports/BA-01.md). Bằng chứng rà soát tại commit `44bbaee88027db217391ffa37ffba4c0d6bad0aa`; không thay đổi nghiệp vụ đã chốt.
- BA-02 COMPLETED theo D-039; sáu nhóm nghiệp vụ đã duyệt D-029–D-038, kiểm định tại commit `e0a79b3b70d29e44a2711eef5aa67e4efe72732a`. Xem [báo cáo BA-02](docs/reports/BA-02.md) và nội dung bàn giao. Giữ ba trạng thái D-037, ghi chú ngưng sinh hoạt, hồ sơ dùng chung, CP tối đa một, Ngoài Chi Phái là nhóm phân loại, Ban chính theo tuổi, bảo toàn lịch sử và cách ly Hội Thánh.
- BA-03 COMPLETED theo D-047; sáu nhóm nghiệp vụ D-040–D-046 đã duyệt, kiểm định tại commit `ba49ff46cd6bb63d0a88aa360183ac297cc9179c`. Xem [báo cáo BA-03](docs/reports/BA-03.md) và bàn giao BA-06/07/09/10/SRS/ARCHITECTURE. Không tự áp cơ cấu chức danh, hồ sơ hoặc điều kiện xóa CP sang BN. Giữ chuyển CP độc lập BN.
- BA-04 COMPLETED theo D-056; 8/8 nhóm D-048–D-055 đã duyệt, kiểm định tại commit `cfcef47b423a446b047d186c6398f132210f2173`, xem [báo cáo BA-04](docs/reports/BA-04.md). Giữ quy tắc tuổi/Tiễn–Đón, ngoại lệ Phụ Nữ, tài chính độc lập, nhân sự ngoài Ban và bảo toàn lịch sử; nội dung OPEN bàn giao BA-06/07/09/10/SRS/ARCHITECTURE.
- BA-06 IN_PROGRESS theo D-056; giữ BCS do Hội Thánh bầu, BTS từ BCS, số lượng BTS linh hoạt, hiển thị Chấp sự — chức danh; tiếp nhận điều hành CP/BN và nhân sự phụ trách HN/DN theo bàn giao. Không tự cấp quyền theo chức vụ. D-057 chốt một BCS mỗi Hội Thánh, số lượng linh hoạt, nguồn Tín Hữu chính thức Đang sinh hoạt đã được bầu, không hardcode điều kiện thuộc linh, ghi thời gian đảm nhiệm từ hồ sơ nguồn và giữ lịch sử. D-058 chốt BTS từ Chấp sự đang đảm nhiệm và Đang sinh hoạt, Thư ký/Thủ quỹ Hội Thánh cố định tối đa một người/chức danh đồng thời, có thể trống, chức danh bổ sung linh hoạt, ghi thời gian/lịch sử, giữ quan hệ BTS thuộc BCS và không tự cấp quyền. D-059 chốt nhiệm kỳ linh hoạt, ghi kết quả bầu ngoài hệ thống, xác nhận danh sách/ngày hiệu lực, thay đổi/tái đắc cử bảo toàn lịch sử, kết thúc BCS xác nhận đồng thời chức danh BTS liên quan; cảnh báo trước hạn dự kiến không tự kết thúc chức vụ/quyền, CP/BN giữ thời gian đảm nhiệm cơ bản. D-060 chốt kiêm nhiệm liên tổ chức, tối đa một người/chức danh cố định BTS/CP/BN, không kiêm cả hai chức danh cố định cùng tổ chức, cảnh báo và xác nhận xử lý chức vụ khi chuyển CP/BN, đổi trạng thái/ngừng đơn vị, giữ lịch sử và không tự cấp/thu hồi quyền. D-061 chốt Người phụ trách/Thủ quỹ HN/DN tối đa một người/chức vụ, không kiêm cả hai cùng cơ sở, hỗ trợ linh hoạt; nguồn Mục vụ/Chấp sự/Tín Hữu chính thức, kiêm nhiệm hợp lệ, trách nhiệm danh sách/thống kê/tài chính theo quyền, giữ lịch sử và số dư, không tự đổi quyền hoặc quan hệ sinh hoạt. Tiến độ BA-06: 5/6 nhóm đã chốt (83,3%), chưa nghiệm thu.
- Còn lại: trách nhiệm điều hành và phạm vi nghiệp vụ; tổng hợp quyết định, cập nhật nguồn, kiểm định và trình nghiệm thu task lớn.
- Blocker: không có blocker mở BA-06 ở cấp BA; quyền chi tiết BA-09, tài chính BA-07.
- Phê duyệt đang chờ: các quyết định nghiệp vụ mới BA-06 và nghiệm thu task lớn.
- Tiếp theo: BA-06.6 — phân tích trách nhiệm điều hành và phạm vi nghiệp vụ; sau khi chốt nhóm cuối, kiểm định tập trung và trình nghiệm thu BA-06. ROADMAP chưa được duyệt như lộ trình phát triển mã nguồn hoàn chỉnh.
