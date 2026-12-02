# ECHURCH.SPACE — Điều hướng và bàn giao công việc

Quy định làm việc, quyền hạn, kiểm soát chất lượng và Definition of Done áp dụng theo [AGENTS.md](AGENTS.md) hiện hành. File này chỉ lưu điều hướng, phạm vi thực thi, mốc công việc và checkpoint; không định nghĩa lại các quy định của AGENTS.md.

## 1. Điều hướng hiện tại

| Trường | Giá trị |
|---|---|
| Nhánh nguồn chính thức | `main` |
| Giai đoạn ROADMAP | Business Analysis |
| Active Task | BA-04 — phân tích nghiệp vụ quản lý Ban Ngành |
| Roadmap Task | BA-04 — Quản lý Ban Ngành |
| Trạng thái Roadmap Task | IN_PROGRESS — chưa nghiệm thu BA-04 |
| Resume Task | BA-04.8 — phân tích thay đổi, ngừng hoạt động và lịch sử Ban Ngành |
| Phạm vi BA-04 | Hồ sơ/cơ cấu Ban và nhóm/Ban con, phân loại Ban theo tuổi/không theo tuổi, quy tắc tuổi/ngoại lệ/Phụ Nữ, phân bổ/chuyển Ban và Tiễn–Đón, danh sách/chăm sóc trong phạm vi quyền, Ban Điều Hành, thay đổi/ngừng hoạt động và lịch sử, quản trị Ban, tài chính độc lập và thống kê; xem BRD/ROADMAP và bàn giao BA-02/03 |
| Ngoài phạm vi BA-04 | Thay đổi nghiệp vụ BA-01/02/03 đã nghiệm thu khi chưa có quyết định mới, chi tiết điều hành BA-06, quy trình tài chính BA-07, ma trận quyền BA-09, chỉ số báo cáo BA-10, BA-05/08 và phân hệ thăm viếng/chăm sóc sau MVP, đặc tả kỹ thuật, thiết kế, lập trình và production |
| Task kế tiếp dự kiến | BA-06 — Điều hành (đề xuất thứ tự tiếp tục MVP sau BA-04; chưa giao, BA-05 sau MVP) |
| Mốc kiểm định/nghiệm thu kế tiếp của ROADMAP | Hoàn thành BA-04 theo [ROADMAP](docs/ROADMAP.md#mốc-hoàn-thành) |

## 2. Phạm vi được giao và tiếp quản

- Lệnh thực thi gần nhất: chủ dự án ngày 02/12/2026 phê duyệt BA-04.7, yêu cầu lưu D-054 và tiếp tục BA-04.8; phạm vi BA-04 theo D-047 giữ nguyên.
- Phạm vi lệnh này: đóng BA-03 theo nghiệm thu, mở BA-04 và phân tích nghiệp vụ theo BRD/ROADMAP; cập nhật nguồn theo quyết định được duyệt, không tự duyệt nghiệp vụ mới, không tự nghiệm thu BA-04 hoặc mở các BA khác; chưa đặc tả/thiết kế/lập trình, không thay đổi database, hạ tầng hoặc production. Không cấp quyền thực thi toàn bộ ROADMAP.
- Khi giao hoặc thay đổi phạm vi, ghi căn cứ yêu cầu/phê duyệt, task hoặc nhóm task được giao, giới hạn, điều kiện và tình trạng hiệu lực. Quyền đã cấp hợp lệ được tiếp quản giữa các phiên cho đến khi hoàn thành, hết hạn theo điều kiện đã cấp, bị thu hồi hoặc thay đổi; kiểm tra lại khi căn cứ, quyền hạn hoặc điều kiện an toàn thay đổi theo AGENTS.md. Không xin lại chỉ vì đổi phiên, AI hoặc công cụ.
- Khi có việc phát sinh, cập nhật Active Task và giữ Roadmap Task/Resume Task nếu công việc nghiệp vụ đang dang dở. Nếu chủ dự án tạm dừng, giữ trạng thái thực tế của task (IN_PROGRESS nếu còn dang dở và không có blocker/chờ duyệt) và ghi rõ lý do, điểm tiếp tục trong checkpoint; không cần trạng thái PAUSED riêng.

## 3. Đầu vào và mốc hoàn thành BA-04

Nguồn liên quan: [BRD BA-04](docs/BRD.md#ba-04--ban-ngành), [BRD BA-02](docs/BRD.md#ba-02--tín-hữu), [DECISIONS](docs/DECISIONS.md), [ROADMAP](docs/ROADMAP.md), [bàn giao BA-01](docs/reports/BA-01.md#4-nội-dung-còn-mở-và-bàn-giao), [bàn giao BA-02](docs/reports/BA-02.md#3-bàn-giao-nội-dung-open), [bàn giao BA-03](docs/reports/BA-03.md#3-nội-dung-cần-chốt-và-bàn-giao). Báo cáo BA-04: `docs/reports/BA-04.md` (chưa tạo, cập nhật tại mốc phù hợp).

Phụ thuộc và tiêu chí hoàn thành BA-04: xem [ROADMAP — thứ tự ưu tiên và phụ thuộc](docs/ROADMAP.md#thứ-tự-ưu-tiên-và-phụ-thuộc-mvp) và [mốc hoàn thành](docs/ROADMAP.md#mốc-hoàn-thành). Nghiệp vụ và trạng thái phê duyệt xem BRD/DECISIONS. Không coi BA-05/08 hoặc phân hệ tạm hoãn là điều kiện hoàn thành BA-04/MVP.

## 4. Điều hướng mốc kiểm định

Mốc hiện tại: BA-04 — hoàn thiện nghiệp vụ và kiểm định tập trung, trình nghiệm thu theo tiêu chí ROADMAP; BA-01 đã hoàn thành theo D-028, BA-02 theo D-039, BA-03 theo D-047. Nguyên tắc phân cấp task/subtask, thời điểm kiểm thử, kiểm định tập trung và Definition of Done áp dụng duy nhất theo AGENTS.md mục 7, 7.1, 8 và 9.

Phê duyệt quyết định nghiệp vụ còn mở: áp dụng AGENTS.md mục 4.1.

## 5. Checkpoint và bàn giao

Lưu checkpoint khi có thay đổi điều hướng/phạm vi, tại mốc tiến độ có ý nghĩa của task lớn, trước thao tác quan trọng hoặc khó khôi phục, và khi tạm dừng/bàn giao. Áp dụng quy định checkpoint và kiểm định tại AGENTS.md mục 7 và 8. Ưu tiên lưu chi tiết vào báo cáo task hiện hành và tham chiếu tại đây.

Đối với task kỹ thuật đang dang dở, checkpoint hoặc báo cáo tham chiếu ghi khi phù hợp: nhánh làm việc, commit gốc, commit gần nhất đã xác minh, file/phần đã thay đổi, thay đổi chưa commit/chưa lưu, kết quả kiểm tra đã có, kiểm tra còn lại, thao tác chưa xác định kết quả, việc còn lại và bước tiếp tục cụ thể. Phân biệt nội dung đã lưu có thể khôi phục với thay đổi cục bộ chưa chắc truy cập được ở phiên mới. Ghi blocker/phê duyệt đang chờ và điều kiện tiếp tục nếu có. Các quy định Git, bảo mật và xử lý lỗi áp dụng AGENTS.md.

### Checkpoint hiện tại — 02/12/2026

- Đã hoàn thành trước đó: SETUP-01 (xem [báo cáo SETUP-01](docs/reports/SETUP-01.md)), đồng bộ quy định kiểm định D-011/D-013 và tinh giản nguồn D-012. Cập nhật phạm vi MVP và tài liệu theo D-014/D-015; đồng bộ cơ cấu điều hành cấp Hội Thánh theo D-003/D-016, không thay đổi tiến độ BA.
- BA-01 COMPLETED theo D-028, kết quả kiểm định và nghiệm thu xem [báo cáo BA-01](docs/reports/BA-01.md). Bằng chứng rà soát tại commit `44bbaee88027db217391ffa37ffba4c0d6bad0aa`; không thay đổi nghiệp vụ đã chốt.
- BA-02 COMPLETED theo D-039; sáu nhóm nghiệp vụ đã duyệt D-029–D-038, kiểm định tại commit `e0a79b3b70d29e44a2711eef5aa67e4efe72732a`. Xem [báo cáo BA-02](docs/reports/BA-02.md) và nội dung bàn giao. Giữ ba trạng thái D-037, ghi chú ngưng sinh hoạt, hồ sơ dùng chung, CP tối đa một, Ngoài Chi Phái là nhóm phân loại, Ban chính theo tuổi, bảo toàn lịch sử và cách ly Hội Thánh.
- BA-03 COMPLETED theo D-047; sáu nhóm nghiệp vụ D-040–D-046 đã duyệt, kiểm định tại commit `ba49ff46cd6bb63d0a88aa360183ac297cc9179c`. Xem [báo cáo BA-03](docs/reports/BA-03.md) và bàn giao BA-06/07/09/10/SRS/ARCHITECTURE. Không tự áp cơ cấu chức danh, hồ sơ hoặc điều kiện xóa CP sang BN. Giữ chuyển CP độc lập BN.
- BA-04 IN_PROGRESS theo D-047. Tiếp nhận D-015 về quản trị/tài chính riêng, D-025/D-026 về cơ cấu linh hoạt và lịch sử, D-032/D-033 về Ban chính theo tuổi, ngoại lệ tạm có cảnh báo và Phụ Nữ bổ sung, D-034 về không có BN nội bộ cơ sở, D-036/D-038 về hồ sơ nguồn và lịch sử, cơ chế cấu hình tuổi/Tiễn–Đón đã duyệt tại BRD. Giữ cách ly Hội Thánh và không mở phân hệ thăm viếng/chăm sóc riêng trong MVP. D-048 chốt hồ sơ Ban gồm tên, phân loại và khoảng tuổi khi áp dụng; bỏ ngày thành lập/giới thiệu/hình ảnh; Ban con tùy chọn một tầng, dùng chung điều hành và tài chính Ban chính, có danh sách/thống kê và có thể có người phụ trách/phân theo tuổi; không đếm trùng thành viên. D-049 chốt kiểm tra cấu hình tuổi trước khi dùng, tự phân Ban chính khi tiếp nhận (thủ công/Excel) hoặc trở lại; tối đa một Ban con trong cùng Ban, tự phân theo tuổi/thủ công khi nhóm không cấu hình tuổi, giữ Ban chính khi chưa có nhóm; Phụ Nữ bổ sung thủ công, không bắt buộc; cảnh báo và danh sách chưa phân Ban cần xử lý, kiểm tra khi sửa ngày sinh, xem trước tác động đổi cấu hình, không tự chuyển ngay/tùy ý trái tuổi. D-050 chốt lịch Tiễn–Đón chung cho Ban/nhóm theo tuổi, thông báo trước và tự cập nhật dự kiến, xét tuổi tại ngày giới hạn, kiểm tra lại và tự chuyển từ ngày kế tiếp, tùy chọn lặp năm; áp dụng cấu hình mới kỳ tiếp theo, xử lý nhóm khi đổi Ban, cảnh báo ngoại lệ/chức vụ, thực hiện lại phần lỗi chưa hoàn thành không chuyển trùng, bảo toàn dữ liệu khác. D-051 chốt danh sách Ban viên dùng hồ sơ nguồn, trường hiển thị, tìm kiếm/lọc, Excel và lịch sử theo quyền, quản lý nhóm/Phụ Nữ theo D-049; mặc định Đang sinh hoạt, tra cứu Ngưng sinh hoạt/Qua đời và không tính vào số đang sinh hoạt; bộ lọc người mới tin Chúa/Ngưng sinh hoạt phục vụ chăm sóc theo quyền, không tạo phân hệ riêng. D-052 chốt Ban Điều Hành gồm Trưởng Ban/Thủ quỹ cố định, chức danh bổ sung linh hoạt, nguồn nhân sự đang sinh hoạt, ngoại lệ ngoài Ban cùng Hội Thánh khi cần, người phụ trách Ban con, lịch sử chức vụ và cảnh báo, không tự đổi quyền/quan hệ Ban viên. D-053 chốt tài khoản cá nhân, quyền theo một/nhiều Ban, phân định nghiệp vụ Ban và cấp Hội Thánh, giới hạn trường hồ sơ, cấp/thu hồi quyền khi đổi nhân sự và bảo toàn dữ liệu; quyền chi tiết BA-09. D-054 chốt tài chính Ban dùng chung chức năng, sổ/số dư/báo cáo riêng, Ban con dùng chung quỹ, trách nhiệm và báo cáo theo kỳ, giữ tài chính khi đổi nhân sự/Tiễn–Đón; thống kê từ nguồn theo trạng thái, giới tính, mới tin Chúa, Tiễn–Đón và Ban con, không đếm trùng hoặc cộng trực tiếp lượt Ban viên thành số Tín Hữu; chi tiết BA-07/09/10. Tiến độ nghiệp vụ BA-04: 7/8 nhóm đã chốt (87,5%), chưa nghiệm thu.
- Còn lại: phân tích các nhóm nghiệp vụ BA-04 còn lại theo ROADMAP: thay đổi/ngừng hoạt động/lịch sử; bàn giao chi tiết BA-06/07/09/10, SRS/ARCHITECTURE. Không coi các nội dung phụ thuộc là đã duyệt.
- Blocker: không có blocker mở BA-04 ở cấp phân tích nghiệp vụ; quyền chi tiết thuộc BA-09.
- Phê duyệt đang chờ: các quyết định mới BA-04 và nghiệm thu BA-04; chưa có nghiệm thu task này.
- Tiếp theo: phân tích thay đổi, ngừng hoạt động và lịch sử Ban Ngành (BA-04.8); sau khi chốt nhóm cuối, rà soát bàn giao, kiểm định tập trung và trình nghiệm thu BA-04. ROADMAP chưa được duyệt như lộ trình phát triển mã nguồn hoàn chỉnh; không tự mở BA khác sau BA-04.
