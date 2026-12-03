# ECHURCH.SPACE — Điều hướng và bàn giao công việc

Quy định làm việc, quyền hạn, kiểm soát chất lượng và Definition of Done áp dụng theo [AGENTS.md](AGENTS.md) hiện hành. File này chỉ lưu điều hướng, phạm vi thực thi, mốc công việc và checkpoint; không định nghĩa lại các quy định của AGENTS.md.

## 1. Điều hướng hiện tại

| Trường | Giá trị |
|---|---|
| Nhánh nguồn chính thức | `main` |
| Giai đoạn ROADMAP | Business Analysis |
| Active Task | BA-09 — phân tích nghiệp vụ Người dùng và quyền hạn |
| Roadmap Task | BA-09 — Người dùng và quyền hạn |
| Trạng thái Roadmap Task | AWAITING_APPROVAL — đã kiểm định, chờ nghiệm thu BA-09 |
| Resume Task | Nghiệm thu BA-09 — chờ chủ dự án phê duyệt |
| Phạm vi BA-09 | Tài khoản cá nhân, vòng đời, quản trị nền tảng/HT, vai trò và phạm vi quyền, hồ sơ TH/người ngoài, cơ cấu/điều hành, tài chính và giám sát, cấp/thu hồi/chuyển giao, bảo mật/lịch sử; tiếp nhận BA-01/02/03/04/06/07, phối hợp BA-10 |
| Ngoài phạm vi BA-09 | Thay đổi nghiệp vụ đã nghiệm thu khi chưa có quyết định mới, thống kê chi tiết BA-10, BA-05/08 sau MVP, đặc tả/thiết kế/lập trình/production |
| Task kế tiếp dự kiến | BA-10 — Thống kê và báo cáo (chưa giao) |
| Mốc kiểm định/nghiệm thu kế tiếp của ROADMAP | Hoàn thành BA-09 theo [ROADMAP](docs/ROADMAP.md#mốc-hoàn-thành) |

## 2. Phạm vi được giao và tiếp quản

- Lệnh thực thi gần nhất: chủ dự án ngày 04/12/2026 phê duyệt BA-09.8, yêu cầu lưu D-080, đồng bộ nguồn, kiểm định tổng thể và lập báo cáo trình nghiệm thu BA-09.
- Phạm vi: đóng BA-07, mở BA-09 và phân tích nghiệp vụ theo BRD/ROADMAP; cập nhật nguồn theo quyết định được duyệt, không tự duyệt nghiệp vụ mới, không tự nghiệm thu BA-09 hoặc mở các BA khác; chưa đặc tả/thiết kế/lập trình, không thay đổi database, hạ tầng hoặc production. Không cấp quyền thực thi toàn bộ ROADMAP.
- Khi giao hoặc thay đổi phạm vi, ghi căn cứ yêu cầu/phê duyệt, task hoặc nhóm task được giao, giới hạn, điều kiện và tình trạng hiệu lực. Quyền đã cấp hợp lệ được tiếp quản giữa các phiên cho đến khi hoàn thành, hết hạn theo điều kiện đã cấp, bị thu hồi hoặc thay đổi; kiểm tra lại khi căn cứ, quyền hạn hoặc điều kiện an toàn thay đổi theo AGENTS.md. Không xin lại chỉ vì đổi phiên, AI hoặc công cụ.
- Khi có việc phát sinh, cập nhật Active Task và giữ Roadmap Task/Resume Task nếu công việc nghiệp vụ đang dang dở. Nếu chủ dự án tạm dừng, giữ trạng thái thực tế của task (IN_PROGRESS nếu còn dang dở và không có blocker/chờ duyệt) và ghi rõ lý do, điểm tiếp tục trong checkpoint; không cần trạng thái PAUSED riêng.

## 3. Đầu vào và mốc hoàn thành BA-09

Nguồn liên quan: [BRD BA-09](docs/BRD.md#ba-09--người-dùng-và-quyền-hạn), [DECISIONS](docs/DECISIONS.md), [SRS](docs/SRS.md), [ARCHITECTURE](docs/ARCHITECTURE.md), [ROADMAP](docs/ROADMAP.md), [bàn giao BA-01](docs/reports/BA-01.md#4-nội-dung-còn-mở-và-bàn-giao), [bàn giao BA-02](docs/reports/BA-02.md#3-bàn-giao-nội-dung-open), [bàn giao BA-03](docs/reports/BA-03.md#3-nội-dung-cần-chốt-và-bàn-giao), [bàn giao BA-04](docs/reports/BA-04.md#3-bàn-giao-nội-dung-open), [bàn giao BA-06](docs/reports/BA-06.md#4-bàn-giao-nội-dung-open), [bàn giao BA-07](docs/reports/BA-07.md#4-bàn-giao-nội-dung-open). Báo cáo BA-09: [docs/reports/BA-09.md](docs/reports/BA-09.md) — kết quả kiểm định và đề nghị nghiệm thu.

Tiêu chí hoàn thành: [ROADMAP — mốc hoàn thành](docs/ROADMAP.md#mốc-hoàn-thành). Giữ D-019/D-020/D-023/D-024/D-053/D-062/D-064–D-071; không tự cấp quyền theo chức vụ, không mặc định quyền truy cập toàn bộ dữ liệu. Tám nhóm D-073–D-080 đã duyệt, không đồng nghĩa nghiệm thu task hoặc triển khai.

## 4. Điều hướng mốc kiểm định

Mốc hiện tại: BA-09 — đã kiểm định tập trung và trình nghiệm thu theo ROADMAP, chờ chủ dự án. BA-01 COMPLETED D-028, BA-02 D-039, BA-03 D-047, BA-04 D-056, BA-06 D-063, BA-07 D-072. Nguyên tắc phân cấp task/subtask, thời điểm kiểm thử, kiểm định tập trung và Definition of Done áp dụng duy nhất theo AGENTS.md mục 7, 7.1, 8 và 9.

Phê duyệt quyết định nghiệp vụ còn mở: áp dụng AGENTS.md mục 4.1.

## 5. Checkpoint và bàn giao

Lưu checkpoint khi có thay đổi điều hướng/phạm vi, tại mốc tiến độ có ý nghĩa của task lớn, trước thao tác quan trọng hoặc khó khôi phục, và khi tạm dừng/bàn giao. Áp dụng quy định checkpoint và kiểm định tại AGENTS.md mục 7 và 8. Ưu tiên lưu chi tiết vào báo cáo task hiện hành và tham chiếu tại đây.

Đối với task kỹ thuật đang dang dở, checkpoint hoặc báo cáo tham chiếu ghi khi phù hợp: nhánh làm việc, commit gốc, commit gần nhất đã xác minh, file/phần đã thay đổi, thay đổi chưa commit/chưa lưu, kết quả kiểm tra đã có, kiểm tra còn lại, thao tác chưa xác định kết quả, việc còn lại và bước tiếp tục cụ thể. Phân biệt nội dung đã lưu có thể khôi phục với thay đổi cục bộ chưa chắc truy cập được ở phiên mới. Ghi blocker/phê duyệt đang chờ và điều kiện tiếp tục nếu có. Các quy định Git, bảo mật và xử lý lỗi áp dụng AGENTS.md.

### Checkpoint hiện tại — 04/12/2026

- Đã hoàn thành trước đó: SETUP-01 (xem [báo cáo SETUP-01](docs/reports/SETUP-01.md)), đồng bộ quy định kiểm định D-011/D-013 và tinh giản nguồn D-012. Cập nhật phạm vi MVP và tài liệu theo D-014/D-015; đồng bộ cơ cấu điều hành cấp Hội Thánh theo D-003/D-016, không thay đổi tiến độ BA.
- BA-01 COMPLETED theo D-028, kết quả kiểm định và nghiệm thu xem [báo cáo BA-01](docs/reports/BA-01.md). Bằng chứng rà soát tại commit `44bbaee88027db217391ffa37ffba4c0d6bad0aa`; không thay đổi nghiệp vụ đã chốt.
- BA-02 COMPLETED theo D-039; sáu nhóm nghiệp vụ đã duyệt D-029–D-038, kiểm định tại commit `e0a79b3b70d29e44a2711eef5aa67e4efe72732a`. Xem [báo cáo BA-02](docs/reports/BA-02.md) và nội dung bàn giao. Giữ ba trạng thái D-037, ghi chú ngưng sinh hoạt, hồ sơ dùng chung, CP tối đa một, Ngoài Chi Phái là nhóm phân loại, Ban chính theo tuổi, bảo toàn lịch sử và cách ly Hội Thánh.
- BA-03 COMPLETED theo D-047; sáu nhóm nghiệp vụ D-040–D-046 đã duyệt, kiểm định tại commit `ba49ff46cd6bb63d0a88aa360183ac297cc9179c`. Xem [báo cáo BA-03](docs/reports/BA-03.md) và bàn giao BA-06/07/09/10/SRS/ARCHITECTURE. Không tự áp cơ cấu chức danh, hồ sơ hoặc điều kiện xóa CP sang BN. Giữ chuyển CP độc lập BN.
- BA-04 COMPLETED theo D-056; 8/8 nhóm D-048–D-055 đã duyệt, kiểm định tại commit `cfcef47b423a446b047d186c6398f132210f2173`, xem [báo cáo BA-04](docs/reports/BA-04.md). Giữ quy tắc tuổi/Tiễn–Đón, ngoại lệ Phụ Nữ, tài chính độc lập, nhân sự ngoài Ban và bảo toàn lịch sử; nội dung OPEN bàn giao BA-06/07/09/10/SRS/ARCHITECTURE.
- BA-06 COMPLETED theo D-063; 6/6 nhóm D-057–D-062 đã duyệt, kiểm định tại commit `84e4b8bd2afbc28239652cc2c5a2f3b600fc6354`, xem [báo cáo BA-06](docs/reports/BA-06.md). Giữ đính chính D-062, giới hạn kiêm nhiệm D-060, chức vụ khác quyền, tài chính độc lập và D-019; các điểm OPEN bàn giao BA-07/09/10/SRS/ARCHITECTURE.
- BA-07 COMPLETED theo D-072; 8/8 nhóm D-064–D-071 đã duyệt, kiểm định tại commit `00477622d484acb140594704dbc837ae3ddb60d4`, xem [báo cáo BA-07](docs/reports/BA-07.md). Giữ quỹ HT độc lập với CP/BN/HN/DN, Tự Trị/Xây Dựng cố định và quỹ phát sinh khi cần, Ban con dùng chung, Ngoài CP không quỹ; nhập/sửa/hủy theo quyền, khóa sổ, quyết toán, báo cáo và giám sát theo D-064–D-071. Bàn giao BA-09/10/SRS/ARCHITECTURE, giữ D-019.
- BA-09 AWAITING_APPROVAL sau D-080 và kiểm định tập trung; tiếp nhận BA-01/02/03/04/06/07. Giữ tài khoản cá nhân D-053, quản trị đầu tiên D-024, ngoại lệ đăng ký D-023, chức vụ khác quyền D-062, cách ly dữ liệu D-020 và quyền tài chính D-019/D-071.
- D-073 chốt tài khoản cá nhân tách hồ sơ/chức vụ/quyền; email/mật khẩu, xác minh email và lời mời, ba trạng thái, nhiều nhiệm vụ/đơn vị cùng HT, một HT tại một thời điểm, giữ lịch sử, không tự cấp quyền. 
- D-074 chốt nhóm quyền mẫu tùy chỉnh, quyền thao tác gắn phạm vi, kết hợp quyền hợp lệ đúng từng phạm vi, mặc định từ chối, giới hạn bắt buộc ưu tiên, quản lý nhóm có cảnh báo/thu hồi/lịch sử, không tự cấp hoặc cấp vượt thẩm quyền. 
- D-075 chốt hai cấp quản trị, tách quyền nghiệp vụ, quản trị đầu tiên, bảo vệ quản trị cuối cùng, chuyển giao và khôi phục có xác minh/lịch sử, không mạo danh hoặc mặc nhiên truy cập dữ liệu nội bộ HT ở cấp nền tảng. 
- D-076 chốt quyền hồ sơ gốc theo trường/thao tác/phạm vi, cấp HT quản lý hồ sơ chính thức, đơn vị cập nhật liên hệ theo quyền, quan hệ và hồ sơ bổ sung theo nghiệp vụ nguồn, chống trùng không lộ ngoài quyền, hợp nhất/xóa cấp HT, xuất và lịch sử giới hạn. 
- D-077 chốt quyền cơ cấu cấp HT và nội bộ đơn vị, nhân sự theo phạm vi, chức vụ khác quyền, Tiễn–Đón đúng quy tắc, xác nhận ngừng cấp HT đủ điều kiện, không mở quyền thao tác phụ thuộc, bảo toàn lịch sử. 
- D-078 chốt quyền tài chính theo quỹ/thao tác, giới hạn Quản nhiệm chỉ xem/giám sát tài chính chính HT theo quyền, quyền đặc biệt và bảo mật người dâng, kiểm tra chuyển/quyết toán cả hai phía, giữ D-067. 
- D-079 chốt cấp/sửa/thu hồi theo thẩm quyền, thời hạn tùy chọn, mất hiệu lực ngay, vòng đời lời mời/tài khoản, chuyển giao/chuyển HT, bảo vệ quản trị cuối cùng và lịch sử. 
- D-080 chốt 2FA bắt buộc hai cấp quản trị, bảo mật tài khoản/phiên/lời mời, cách ly toàn bộ đường truy cập, ba nhóm lịch sử và quyền xem, không ghi bí mật hoặc sửa/xóa thường. 8/8 nhóm đã chốt (100% nhóm nghiệp vụ), kiểm định tập trung xem [báo cáo BA-09](docs/reports/BA-09.md), chưa nghiệm thu task.
- Còn lại: chủ dự án nghiệm thu BA-09; sau phê duyệt mới cập nhật COMPLETED và mở BA-10 nếu được giao.
- Blocker: không có blocker nghiệp vụ trong phạm vi BA-09; thông số, thời hạn lưu nhật ký/chính sách dữ liệu và đặc tả/thiết kế còn OPEN tại SRS/ARCHITECTURE trước production; quyền thống kê chi tiết BA-10.
- Phê duyệt đang chờ: nghiệm thu task lớn BA-09.
- Tiếp theo: nghiệm thu BA-09; BA-10 chỉ mở theo lệnh chủ dự án. ROADMAP chưa được duyệt như lộ trình phát triển mã nguồn hoàn chỉnh.
