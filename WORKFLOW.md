# ECHURCH.SPACE — Điều hướng và bàn giao công việc

Quy định làm việc, quyền hạn, kiểm soát chất lượng và Definition of Done áp dụng theo [AGENTS.md](AGENTS.md) hiện hành. File này chỉ lưu điều hướng, phạm vi thực thi, mốc công việc và checkpoint; không định nghĩa lại các quy định của AGENTS.md.

## 1. Điều hướng hiện tại

| Trường | Giá trị |
|---|---|
| Nhánh nguồn chính thức | `main` |
| Giai đoạn ROADMAP | Business Analysis |
| Active Task | BA-10 — phân tích nghiệp vụ Thống kê và báo cáo |
| Roadmap Task | BA-10 — Thống kê và báo cáo |
| Trạng thái Roadmap Task | IN_PROGRESS |
| Resume Task | BA-10.6 — Chờ quyết định D-087 về thống kê nhân sự điều hành |
| Phạm vi BA-10 | Thống kê/báo cáo cơ bản MVP: Tín Hữu, CP, BN, HN/DN, điều hành, tài chính, tổng hợp và quyền xem/xuất; tiếp nhận BA-01/02/03/04/06/07/09 |
| Ngoài phạm vi BA-10 | Báo cáo nâng cao, BA-05/08 sau MVP, thay đổi nghiệp vụ đã nghiệm thu khi chưa có quyết định mới, đặc tả/thiết kế/lập trình/production |
| Task kế tiếp dự kiến | Hoàn thiện giai đoạn BA; task tiếp theo xác định theo ROADMAP và lệnh chủ dự án, chưa giao |
| Mốc kiểm định/nghiệm thu kế tiếp của ROADMAP | Hoàn thành BA-10 theo [ROADMAP](docs/ROADMAP.md#mốc-hoàn-thành) |

## 2. Phạm vi được giao và tiếp quản

- Lệnh thực thi gần nhất: chủ dự án ngày 04/12/2026 phê duyệt BA-10.5, yêu cầu lưu D-086 và tiếp tục BA-10.6 — Thống kê nhân sự điều hành.
- Phạm vi: đóng BA-09 và mở BA-10 theo BRD/ROADMAP; cập nhật nguồn theo quyết định được duyệt, áp dụng Auto-Approval cho bước trong phạm vi đã chốt, không tự duyệt nghiệp vụ mới, tự nghiệm thu BA-10 hoặc mở task khác. Chưa đặc tả/thiết kế/lập trình, không thay đổi database, hạ tầng hoặc production. Không cấp quyền thực thi toàn bộ ROADMAP.
- Khi giao hoặc thay đổi phạm vi, ghi căn cứ yêu cầu/phê duyệt, task hoặc nhóm task được giao, giới hạn, điều kiện và tình trạng hiệu lực. Quyền đã cấp hợp lệ được tiếp quản giữa các phiên cho đến khi hoàn thành, hết hạn theo điều kiện đã cấp, bị thu hồi hoặc thay đổi; kiểm tra lại khi căn cứ, quyền hạn hoặc điều kiện an toàn thay đổi theo AGENTS.md. Không xin lại chỉ vì đổi phiên, AI hoặc công cụ.
- Khi có việc phát sinh, cập nhật Active Task và giữ Roadmap Task/Resume Task nếu công việc nghiệp vụ đang dang dở. Nếu chủ dự án tạm dừng, giữ trạng thái thực tế của task (IN_PROGRESS nếu còn dang dở và không có blocker/chờ duyệt) và ghi rõ lý do, điểm tiếp tục trong checkpoint; không cần trạng thái PAUSED riêng.

## 3. Đầu vào và mốc hoàn thành BA-10

Nguồn: [BRD BA-10](docs/BRD.md#ba-10--thống-kê-và-báo-cáo), [DECISIONS](docs/DECISIONS.md), [SRS](docs/SRS.md), [ARCHITECTURE](docs/ARCHITECTURE.md), [ROADMAP](docs/ROADMAP.md), báo cáo BA-01/02/03/04/06/07 và [BA-09](docs/reports/BA-09.md#4-đồng-bộ-nguồn-và-bàn-giao-open). Tiêu chí hoàn thành theo [ROADMAP — mốc hoàn thành](docs/ROADMAP.md#mốc-hoàn-thành). Giữ D-020/D-035–D-038/D-042/D-044/D-054/D-062/D-064–D-080; không mở rộng quyền hoặc gộp tài chính độc lập.

Nhóm phân tích dự kiến (checkpoint, không phải nghiệp vụ đã duyệt): BA-10.1 phạm vi, nguồn và nguyên tắc tính; BA-10.2 thống kê Tín Hữu cấp HT; BA-10.3 CP và Ngoài CP; BA-10.4 BN/Ban con/Tiễn–Đón; BA-10.5 HN/DN; BA-10.6 điều hành; BA-10.7 tài chính/tổng hợp; BA-10.8 báo cáo tổng quan, xem/xuất theo quyền và bàn giao. Có thể điều chỉnh trình tự trong phạm vi; quyết định nghiệp vụ mới cần chủ dự án duyệt.

## 4. Điều hướng mốc kiểm định

Mốc hiện tại: BA-10 IN_PROGRESS; BA-01 COMPLETED D-028, BA-02 D-039, BA-03 D-047, BA-04 D-056, BA-06 D-063, BA-07 D-072, BA-09 D-081. Kiểm định tập trung khi hoàn thành task lớn; áp dụng AGENTS.md mục 4.1, 7, 7.1, 8 và 9.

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
- BA-09 COMPLETED theo D-081 ngày 04/12/2026 sau D-080, kiểm định tập trung và nghiệm thu; bằng chứng tại commit `5f5355c90c163e6ccf747aa3cfc5d6039d523f80`, tiếp nhận BA-01/02/03/04/06/07. Giữ tài khoản cá nhân D-053, quản trị đầu tiên D-024, ngoại lệ đăng ký D-023, chức vụ khác quyền D-062, cách ly dữ liệu D-020 và quyền tài chính D-019/D-071.
- D-073 chốt tài khoản cá nhân tách hồ sơ/chức vụ/quyền; email/mật khẩu, xác minh email và lời mời, ba trạng thái, nhiều nhiệm vụ/đơn vị cùng HT, một HT tại một thời điểm, giữ lịch sử, không tự cấp quyền. 
- D-074 chốt nhóm quyền mẫu tùy chỉnh, quyền thao tác gắn phạm vi, kết hợp quyền hợp lệ đúng từng phạm vi, mặc định từ chối, giới hạn bắt buộc ưu tiên, quản lý nhóm có cảnh báo/thu hồi/lịch sử, không tự cấp hoặc cấp vượt thẩm quyền. 
- D-075 chốt hai cấp quản trị, tách quyền nghiệp vụ, quản trị đầu tiên, bảo vệ quản trị cuối cùng, chuyển giao và khôi phục có xác minh/lịch sử, không mạo danh hoặc mặc nhiên truy cập dữ liệu nội bộ HT ở cấp nền tảng. 
- D-076 chốt quyền hồ sơ gốc theo trường/thao tác/phạm vi, cấp HT quản lý hồ sơ chính thức, đơn vị cập nhật liên hệ theo quyền, quan hệ và hồ sơ bổ sung theo nghiệp vụ nguồn, chống trùng không lộ ngoài quyền, hợp nhất/xóa cấp HT, xuất và lịch sử giới hạn. 
- D-077 chốt quyền cơ cấu cấp HT và nội bộ đơn vị, nhân sự theo phạm vi, chức vụ khác quyền, Tiễn–Đón đúng quy tắc, xác nhận ngừng cấp HT đủ điều kiện, không mở quyền thao tác phụ thuộc, bảo toàn lịch sử. 
- D-078 chốt quyền tài chính theo quỹ/thao tác, giới hạn Quản nhiệm chỉ xem/giám sát tài chính chính HT theo quyền, quyền đặc biệt và bảo mật người dâng, kiểm tra chuyển/quyết toán cả hai phía, giữ D-067. 
- D-079 chốt cấp/sửa/thu hồi theo thẩm quyền, thời hạn tùy chọn, mất hiệu lực ngay, vòng đời lời mời/tài khoản, chuyển giao/chuyển HT, bảo vệ quản trị cuối cùng và lịch sử. 
- D-080 chốt 2FA bắt buộc hai cấp quản trị, bảo mật tài khoản/phiên/lời mời, cách ly toàn bộ đường truy cập, ba nhóm lịch sử và quyền xem, không ghi bí mật hoặc sửa/xóa thường. 8/8 nhóm đã chốt (100% nhóm nghiệp vụ), kiểm định và nghiệm thu D-081 xem [báo cáo BA-09](docs/reports/BA-09.md).
- BA-10 IN_PROGRESS theo D-081; D-082 đã duyệt BA-10.1: nguồn, thời điểm/kỳ, người duy nhất/lượt, chống trùng, dữ liệu thiếu/chưa có/ngoài quyền khác 0, quyền xem/xuất và tài chính độc lập; xem [BRD](docs/BRD.md#nguyên-tắc-thống-kê-chung-d-082). D-083 đã duyệt BA-10.2: tổng chính thức theo tư cách/ba trạng thái, giới tính/tuổi đang sinh hoạt, mới tin Chúa hiện tại và cầu nguyện trong kỳ; xem [BRD](docs/BRD.md#thống-kê-tín-hữu-cấp-hội-thánh-d-083). D-084 đã duyệt BA-10.3: CP/Ngoài CP, quan hệ hiệu lực, tổng đang sinh hoạt đối chiếu cấp HT, không đếm trùng, lịch sử và quyền; xem [BRD](docs/BRD.md#thống-kê-chi-phái-và-ngoài-chi-phái-d-084). D-085 đã duyệt BA-10.4: BN/Ban con, đối chiếu Ban chính và ngoại lệ, Phụ Nữ không cộng trùng, dự kiến/thực tế Tiễn–Đón và lịch sử; xem [BRD](docs/BRD.md#thống-kê-ban-ngành-ban-con-và-tiễnđón-d-085). D-086 đã duyệt BA-10.5: HN/DN, tư cách chính thức/ngoài, trạng thái cơ sở độc lập, lượt quan hệ và người duy nhất; xem [BRD](docs/BRD.md#thống-kê-hội-nhánh-và-điểm-nhóm-d-086). 5/8 nhóm đã duyệt; chưa nghiệm thu BA-10.
- Blocker: không có blocker mở BA-10; thông số bảo mật, thời hạn lưu nhật ký/chính sách dữ liệu và đặc tả/thiết kế còn OPEN tại SRS/ARCHITECTURE trước production.
- Phê duyệt đang chờ: đề xuất D-087 (BA-10.6), chưa có hiệu lực. Thống kê Mục vụ (Quản nhiệm/Phụ tá/Nhân sự, hình thức phục vụ nếu có), BCS, BTS, BDH CP/BN, người phụ trách Ban con, HN/DN (Người phụ trách/Thủ quỹ/hỗ trợ) từ hồ sơ và thời gian đảm nhiệm/phục vụ nguồn; hiện hành theo hiệu lực thực tế, lịch sử theo thời điểm/kỳ và quyền. Tách số người duy nhất, số lượt đảm nhiệm chức vụ/phân công, số người kiêm nhiệm (từ hai phân công đồng thời khác nhau; tư cách Chấp sự nền của BTS không tự coi là chức danh bổ sung để tính kiêm nhiệm), BCS bao gồm BTS, không cộng BCS và BTS thành số người; tổng người điều hành/phục vụ cấp HT khử trùng trên hồ sơ dùng chung. Mục vụ ngoài danh sách TH chính thức vẫn tính nhân sự phục vụ nếu đủ điều kiện, không tăng tổng TH; chức vụ không tự tạo Ban viên/quan hệ cơ sở/tài khoản/quyền. Vị trí cố định có thể trống theo D-027/D-058/D-060/D-061, chức danh BN tùy chọn theo D-062, chỉ báo trống chức danh đã thiết lập hoặc cố định theo nghiệp vụ, không ép đủ số người/danh mục; chức danh linh hoạt nhiều người thống kê theo thực tế, không suy số thiếu. Phân biệt phân công đang hiệu lực và cảnh báo chưa xử lý (sắp/đến hạn dự kiến, Ngưng sinh hoạt/Qua đời, chuyển CP/BN, kết thúc phục vụ hoặc không đủ điều kiện); chưa xác nhận kết thúc không tự coi đã thôi, không trình bày người bị cảnh báo là đủ điều kiện không vấn đề, tách số trường hợp và số người, quyền người có thẩm quyền xử lý; lịch sử bắt đầu/kết thúc/thay đổi theo nguồn, không đếm trùng do tái đắc cử hoặc ghi lịch sử khi tính tại thời điểm. Không tự thay chức vụ, quyền, trạng thái, quỹ hoặc tổ chức; phạm vi một phần/dữ liệu thiếu không là 0, không lộ hồ sơ trái quyền; giữ D-019/D-027/D-038/D-046/D-052/D-057–D-062/D-082/D-083/D-086 và BA-09; không mở quản lý nhân sự chuyên sâu, lương, bầu cử hoặc chấm công.
- Tiếp theo: chốt BA-10.6, chỉ ghi D-087 khi chủ dự án duyệt; sau đó BA-10.7 — Thống kê tài chính và tổng hợp. ROADMAP chưa được duyệt như lộ trình phát triển mã nguồn hoàn chỉnh.
