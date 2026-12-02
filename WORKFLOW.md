# ECHURCH.SPACE — Điều hướng và bàn giao công việc

Quy định làm việc, quyền hạn, kiểm soát chất lượng và Definition of Done áp dụng theo [AGENTS.md](AGENTS.md) hiện hành. File này chỉ lưu điều hướng, phạm vi thực thi, mốc công việc và checkpoint; không định nghĩa lại các quy định của AGENTS.md.

## 1. Điều hướng hiện tại

| Trường | Giá trị |
|---|---|
| Nhánh nguồn chính thức | `main` |
| Giai đoạn ROADMAP | Business Analysis |
| Active Task | BA-07 — phân tích nghiệp vụ Tài chính |
| Roadmap Task | BA-07 — Tài chính |
| Trạng thái Roadmap Task | AWAITING_APPROVAL — đã kiểm định, chờ nghiệm thu BA-07 |
| Resume Task | Nghiệm thu BA-07 — chờ chủ dự án phê duyệt |
| Phạm vi BA-07 | Tài chính độc lập HT/CP/BN/HN/DN, chức năng chung, sổ/quỹ, số dư đầu kỳ, danh mục và trường thu chi, chứng từ, ghi nhận/duyệt/sửa/hủy, lịch sử, chuyển quỹ, số dư khi ngừng đơn vị, báo cáo theo kỳ/tổng hợp và giám sát; tiếp nhận BA-01/02/03/04/06, phối hợp BA-09/10 |
| Ngoài phạm vi BA-07 | Thay đổi nghiệp vụ đã nghiệm thu khi chưa có quyết định mới, ma trận quyền chi tiết BA-09, chỉ số thống kê BA-10 ngoài phạm vi tài chính, BA-05/08 sau MVP, đặc tả/thiết kế/lập trình/production |
| Task kế tiếp dự kiến | BA-09 — Người dùng và quyền hạn (đề xuất thứ tự tiếp tục MVP, chưa giao) |
| Mốc kiểm định/nghiệm thu kế tiếp của ROADMAP | Hoàn thành BA-07 theo [ROADMAP](docs/ROADMAP.md#mốc-hoàn-thành) |

## 2. Phạm vi được giao và tiếp quản

- Lệnh thực thi gần nhất: chủ dự án ngày 03/12/2026 phê duyệt BA-07.8, yêu cầu lưu D-071, đồng bộ nguồn, kiểm định tổng thể và lập báo cáo trình nghiệm thu BA-07.
- Phạm vi: đóng BA-06, mở BA-07 và phân tích nghiệp vụ theo BRD/ROADMAP; cập nhật nguồn theo quyết định được duyệt, không tự duyệt nghiệp vụ mới, không tự nghiệm thu BA-07 hoặc mở các BA khác; chưa đặc tả/thiết kế/lập trình, không thay đổi database, hạ tầng hoặc production. Không cấp quyền thực thi toàn bộ ROADMAP.
- Khi giao hoặc thay đổi phạm vi, ghi căn cứ yêu cầu/phê duyệt, task hoặc nhóm task được giao, giới hạn, điều kiện và tình trạng hiệu lực. Quyền đã cấp hợp lệ được tiếp quản giữa các phiên cho đến khi hoàn thành, hết hạn theo điều kiện đã cấp, bị thu hồi hoặc thay đổi; kiểm tra lại khi căn cứ, quyền hạn hoặc điều kiện an toàn thay đổi theo AGENTS.md. Không xin lại chỉ vì đổi phiên, AI hoặc công cụ.
- Khi có việc phát sinh, cập nhật Active Task và giữ Roadmap Task/Resume Task nếu công việc nghiệp vụ đang dang dở. Nếu chủ dự án tạm dừng, giữ trạng thái thực tế của task (IN_PROGRESS nếu còn dang dở và không có blocker/chờ duyệt) và ghi rõ lý do, điểm tiếp tục trong checkpoint; không cần trạng thái PAUSED riêng.

## 3. Đầu vào và mốc hoàn thành BA-07

Nguồn liên quan: [BRD BA-07](docs/BRD.md#ba-07--tài-chính), [BRD BA-09](docs/BRD.md#ba-09--người-dùng-và-quyền-hạn), [DECISIONS](docs/DECISIONS.md), [SRS](docs/SRS.md), [ARCHITECTURE](docs/ARCHITECTURE.md), [ROADMAP](docs/ROADMAP.md), [bàn giao BA-01](docs/reports/BA-01.md#4-nội-dung-còn-mở-và-bàn-giao), [bàn giao BA-02](docs/reports/BA-02.md#3-bàn-giao-nội-dung-open), [bàn giao BA-03](docs/reports/BA-03.md#3-nội-dung-cần-chốt-và-bàn-giao), [bàn giao BA-04](docs/reports/BA-04.md#3-bàn-giao-nội-dung-open), [bàn giao BA-06](docs/reports/BA-06.md#4-bàn-giao-nội-dung-open). Báo cáo BA-07: [docs/reports/BA-07.md](docs/reports/BA-07.md) — kết quả kiểm định và đề nghị nghiệm thu.

Tiêu chí hoàn thành: xem [ROADMAP — mốc hoàn thành](docs/ROADMAP.md#mốc-hoàn-thành). Giữ quyết định tài chính độc lập, D-019 và chức vụ khác quyền; làm rõ các điểm PROPOSED/OPEN thuộc BA-07, không tự duyệt quyền chi tiết BA-09. Tám nhóm D-064–D-071 đã duyệt, không đồng nghĩa nghiệm thu task hoặc đặc tả/thiết kế.

## 4. Điều hướng mốc kiểm định

Mốc hiện tại: BA-07 — đã kiểm định tập trung và trình nghiệm thu theo ROADMAP, chờ chủ dự án. BA-01 COMPLETED D-028, BA-02 D-039, BA-03 D-047, BA-04 D-056, BA-06 D-063. Nguyên tắc phân cấp task/subtask, thời điểm kiểm thử, kiểm định tập trung và Definition of Done áp dụng duy nhất theo AGENTS.md mục 7, 7.1, 8 và 9.

Phê duyệt quyết định nghiệp vụ còn mở: áp dụng AGENTS.md mục 4.1.

## 5. Checkpoint và bàn giao

Lưu checkpoint khi có thay đổi điều hướng/phạm vi, tại mốc tiến độ có ý nghĩa của task lớn, trước thao tác quan trọng hoặc khó khôi phục, và khi tạm dừng/bàn giao. Áp dụng quy định checkpoint và kiểm định tại AGENTS.md mục 7 và 8. Ưu tiên lưu chi tiết vào báo cáo task hiện hành và tham chiếu tại đây.

Đối với task kỹ thuật đang dang dở, checkpoint hoặc báo cáo tham chiếu ghi khi phù hợp: nhánh làm việc, commit gốc, commit gần nhất đã xác minh, file/phần đã thay đổi, thay đổi chưa commit/chưa lưu, kết quả kiểm tra đã có, kiểm tra còn lại, thao tác chưa xác định kết quả, việc còn lại và bước tiếp tục cụ thể. Phân biệt nội dung đã lưu có thể khôi phục với thay đổi cục bộ chưa chắc truy cập được ở phiên mới. Ghi blocker/phê duyệt đang chờ và điều kiện tiếp tục nếu có. Các quy định Git, bảo mật và xử lý lỗi áp dụng AGENTS.md.

### Checkpoint hiện tại — 03/12/2026

- Đã hoàn thành trước đó: SETUP-01 (xem [báo cáo SETUP-01](docs/reports/SETUP-01.md)), đồng bộ quy định kiểm định D-011/D-013 và tinh giản nguồn D-012. Cập nhật phạm vi MVP và tài liệu theo D-014/D-015; đồng bộ cơ cấu điều hành cấp Hội Thánh theo D-003/D-016, không thay đổi tiến độ BA.
- BA-01 COMPLETED theo D-028, kết quả kiểm định và nghiệm thu xem [báo cáo BA-01](docs/reports/BA-01.md). Bằng chứng rà soát tại commit `44bbaee88027db217391ffa37ffba4c0d6bad0aa`; không thay đổi nghiệp vụ đã chốt.
- BA-02 COMPLETED theo D-039; sáu nhóm nghiệp vụ đã duyệt D-029–D-038, kiểm định tại commit `e0a79b3b70d29e44a2711eef5aa67e4efe72732a`. Xem [báo cáo BA-02](docs/reports/BA-02.md) và nội dung bàn giao. Giữ ba trạng thái D-037, ghi chú ngưng sinh hoạt, hồ sơ dùng chung, CP tối đa một, Ngoài Chi Phái là nhóm phân loại, Ban chính theo tuổi, bảo toàn lịch sử và cách ly Hội Thánh.
- BA-03 COMPLETED theo D-047; sáu nhóm nghiệp vụ D-040–D-046 đã duyệt, kiểm định tại commit `ba49ff46cd6bb63d0a88aa360183ac297cc9179c`. Xem [báo cáo BA-03](docs/reports/BA-03.md) và bàn giao BA-06/07/09/10/SRS/ARCHITECTURE. Không tự áp cơ cấu chức danh, hồ sơ hoặc điều kiện xóa CP sang BN. Giữ chuyển CP độc lập BN.
- BA-04 COMPLETED theo D-056; 8/8 nhóm D-048–D-055 đã duyệt, kiểm định tại commit `cfcef47b423a446b047d186c6398f132210f2173`, xem [báo cáo BA-04](docs/reports/BA-04.md). Giữ quy tắc tuổi/Tiễn–Đón, ngoại lệ Phụ Nữ, tài chính độc lập, nhân sự ngoài Ban và bảo toàn lịch sử; nội dung OPEN bàn giao BA-06/07/09/10/SRS/ARCHITECTURE.
- BA-06 COMPLETED theo D-063; 6/6 nhóm D-057–D-062 đã duyệt, kiểm định tại commit `84e4b8bd2afbc28239652cc2c5a2f3b600fc6354`, xem [báo cáo BA-06](docs/reports/BA-06.md). Giữ đính chính D-062, giới hạn kiêm nhiệm D-060, chức vụ khác quyền, tài chính độc lập và D-019; các điểm OPEN bàn giao BA-07/09/10/SRS/ARCHITECTURE.
- BA-07 AWAITING_APPROVAL sau D-071 và kiểm định tập trung; giữ chức năng tài chính chung và sổ/số dư độc lập từng HT/CP/BN/HN/DN, Ban con dùng chung, Ngoài Chi Phái không quỹ; không tự chuyển/hợp nhất quỹ, không tự cấp quyền theo chức vụ. Tiếp nhận BA-01/02/03/04/06.
- D-064 chốt HT khởi tạo đúng Tự Trị/Xây Dựng, quỹ phát sinh tạo theo nhu cầu, mỗi CP/BN/HN/DN một quỹ riêng, số dư khởi tạo từng quỹ, Tháng X mang sang, quỹ phát sinh được âm, quyết toán kết chuyển dư/bù thiếu có xác nhận và đóng khi về 0, giữ lịch sử, không đếm trùng thu chi nội bộ. 
- D-065 chốt danh mục thu/chi riêng từng quỹ, một cấp, linh hoạt, không có số dư riêng, không bắt buộc danh mục mẫu, không tự tạo theo mùa; tạo/đổi tên/sắp xếp/ngừng/xóa chưa sử dụng theo quyền, giữ lịch sử; không tính trùng khoản mang sang, tồn khởi tạo, kết chuyển/bù thiếu. 
- D-066 chốt nhập liệu thu chi chung, trường bắt buộc/tùy chọn, tiền mặt/chuyển khoản, ngày phát sinh tách ngày nhập, người dâng từ hồ sơ nguồn/người ngoài/ẩn danh/dâng chung, chứng từ nhiều tệp tùy chọn, bảo mật, kiểm tra trường/phạm vi/quỹ/danh mục, cảnh báo trùng, kiểm soát âm D-064; chỉ giao dịch hiệu lực đổi số dư. 
- D-067 chốt ghi nhận trực tiếp theo quyền, hai trạng thái Có hiệu lực/Đã hủy, sửa/hủy có lý do và lịch sử, không xóa vĩnh viễn; khóa sổ tháng từng quỹ, mở lại có quyền/lý do và đối chiếu kỳ bị ảnh hưởng, điều chỉnh tồn khởi tạo riêng sau giao dịch, giữ D-064/D-019/D-066. 
- D-068 chốt chuyển quỹ nội bộ HT ghi một lần cập nhật đồng thời hai quỹ, quyết toán theo số dư hiện tại, thiếu nguồn chọn quỹ khác đủ tiền hoặc chưa quyết toán, không tự bù, sửa/hủy hai phía có lịch sử và kiểm tra kỳ khóa; khoản hỗ trợ/đóng góp giữa đơn vị độc lập mỗi bên tự ghi theo giao nhận thực tế, không tự đổi sổ bên kia. 
- D-069 chốt xử lý số dư trước ngừng đơn vị có quỹ riêng: HT quyết định phương án, giao nhận độc lập D-068, đối chiếu, quyết toán về 0 và khóa sổ trước xác nhận đủ điều kiện; giữ lịch sử, không nhập/sửa thường sau ngừng, xử lý lại quyết toán theo quyền nếu sai sót, không tự khôi phục đơn vị; Ban con không quyết toán riêng. 
- D-070 chốt báo cáo tháng/quý/năm/khoảng tùy chọn và theo chương trình từ sổ nguồn, tách tồn khởi tạo/mang sang/thu chi/kết chuyển/điều chỉnh, không tính trùng hoặc cộng tồn cuối các tháng; tổng hợp danh mục, chi tiết, quyết toán, so sánh tháng, lọc đúng phạm vi; web/Excel/PDF/in theo quyền, giữ số đã đối chiếu/lịch sử, không tự khóa khi xuất, bảo mật người dâng/chứng từ. 
- D-071 chốt tổng hợp các quỹ của chính HT, bảng theo dõi từng đơn vị độc lập, tách quyền giám sát/chi tiết/chỉnh sửa và sáu cảnh báo cơ bản không tự thao tác. 8/8 nhóm đã chốt (100% nhóm nghiệp vụ), kiểm định tập trung xem [báo cáo BA-07](docs/reports/BA-07.md), chưa nghiệm thu task.
- Còn lại: chủ dự án nghiệm thu BA-07; sau phê duyệt mới cập nhật COMPLETED và mở BA-09 nếu được giao.
- Blocker: không có blocker mở BA-07 ở cấp BA; quyền chi tiết phối hợp BA-09, thống kê BA-10, đặc tả/thiết kế SRS/ARCHITECTURE.
- Phê duyệt đang chờ: nghiệm thu task lớn BA-07.
- Tiếp theo: nghiệm thu BA-07; BA-09 chỉ mở theo lệnh chủ dự án. ROADMAP chưa được duyệt như lộ trình phát triển mã nguồn hoàn chỉnh.
