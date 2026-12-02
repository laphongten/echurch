# Roadmap — Kế hoạch và tiến độ thực tế

## Kế hoạch công việc

Khung kế hoạch: Product Discovery → Business Analysis → Requirements Specification → System Design → UX/UI → Development Planning → Implementation → Testing & Acceptance → Deployment → Continuous Improvement. Có thể lặp theo nhóm chức năng; không bỏ qua điều kiện đầu vào.

| Task | Nội dung | Ưu tiên/phạm vi triển khai | Trạng thái thực tế |
|---|---|---|---|---|
| SETUP-01 | Khởi tạo bộ tài liệu nguồn | Nền tảng quản trị đã thực hiện | COMPLETED |
| BA-01 | Cơ cấu tổ chức Hội Thánh | Giai đoạn 1 (MVP): HT/Mục vụ/CP/BN/Hội Nhánh/Điểm Nhóm (cơ sở không có CP/BN nội bộ theo D-034), vị trí BCS/BTS (BA-06); Ban Chuyên Trách chuyển BA-05 | COMPLETED |
| BA-02 | Quản lý tín hữu | MVP, gồm danh sách người sinh hoạt Hội Nhánh/Điểm Nhóm theo D-020/D-034 | COMPLETED |
| BA-03 | Quản lý Chi Phái | MVP | COMPLETED |
| BA-04 | Quản lý Ban Ngành | MVP, gồm quản trị và tài chính độc lập (phối hợp BA-07/09) | COMPLETED |
| BA-05 | Quản lý Ban Chuyên Trách | Giai đoạn 2 — sau MVP | NOT_STARTED |
| BA-06 | Ban Chấp Sự, Ban Trị Sự — điều hành cấp Hội Thánh | MVP nền tảng, ở mức cần thiết | IN_PROGRESS |
| BA-07 | Tài chính | MVP: HT/CP/BN/Hội Nhánh/Điểm Nhóm; cơ sở dùng chung khuôn khổ tài chính HT, dữ liệu riêng (D-034); tài chính Ban Chuyên Trách giai đoạn 2 | PARTIAL |
| BA-08 | Cơ Đốc Giáo Dục | Giai đoạn 2 — sau MVP | PARTIAL |
| BA-09 | Người dùng và quyền hạn | MVP nền tảng | NOT_STARTED |
| BA-10 | Thống kê và báo cáo | MVP cơ bản, gồm cơ sở; nâng cao giai đoạn 2 | NOT_STARTED |

AWAITING_APPROVAL: đã rà soát và trình nghiệm thu, chưa được chủ dự án nghiệm thu task. PARTIAL: đã có một số quy tắc, chưa nghiệm thu task. NOT_STARTED: chưa mở task chính thức, có thể đã thảo luận. Product Discovery đã có định hướng, chưa đánh dấu nghiệm thu riêng. Các task SRS/thiết kế/lập trình chi tiết chưa lập khi BRD chưa chốt. SETUP-01 là mã khởi tạo quản trị tài liệu, không thay đổi thứ tự BA.

## Thứ tự ưu tiên và phụ thuộc MVP

Căn cứ [BRD](BRD.md#phạm-vi-sản-phẩm-và-mvp), D-014/D-015/D-016/D-022/D-034. Giai đoạn 1 tập trung Tín Hữu và tài chính, giai đoạn 2 mở rộng theo BRD. Thứ tự dưới đây là ưu tiên phát triển tổng thể, không tự đổi trạng thái hoặc thứ tự tiếp quản task BA đang mở.

| Ưu tiên | Nhóm công việc | Điều kiện/phụ thuộc chính |
|---|---|---|
| 1 | Nền tảng Hội Thánh, Mục vụ, cơ cấu Hội Nhánh/Điểm Nhóm, người dùng, phân quyền (BA-01/09, BA-06 ở mức cần thiết) | Chốt cơ cấu và phạm vi quyền tương ứng trước đặc tả/thiết kế/lập trình nền tảng. |
| 2 | Tín Hữu và quan hệ sinh hoạt cơ sở (BA-02) | Cơ cấu và hồ sơ dùng chung, ràng buộc quyền/cách ly; phối hợp BA-03/04 về CP/BN cấp Hội Thánh, không tổ chức CP/BN tại cơ sở (D-034). |
| 3 | Chi Phái (BA-03) | Cơ cấu, hồ sơ Tín Hữu, quyền theo đơn vị; phối hợp BA-07 về tài chính. |
| 4 | Ban Ngành (BA-04) | Cơ cấu, hồ sơ Tín Hữu, quyền theo Ban, quy tắc tuổi/Tiễn–Đón; phối hợp BA-07/09. |
| 5 | Tài chính (BA-07 phần MVP) | Xác định đơn vị và quyền phù hợp; chốt nghiệp vụ tài chính tương ứng trước triển khai. |
| 6 | Thống kê/báo cáo cơ bản (BA-10 phần MVP) | Dữ liệu và quyền từ các nhóm MVP liên quan. |
| 7 | Kiểm định tích hợp và nghiệm thu MVP | Các nhóm MVP đạt yêu cầu được duyệt; kiểm chứng tích hợp, cách ly và phân quyền. |

BA có thể phân tích phối hợp giữa các nhóm để giải quyết phụ thuộc, không mặc định hoàn thành toàn bộ một nhóm triển khai rồi mới được phân tích nhóm khác. BA-01 đã nghiệm thu theo D-028; BA-02 đã nghiệm thu theo D-039, xem [báo cáo BA-02](reports/BA-02.md); BA-03 đã nghiệm thu theo D-047, xem [báo cáo BA-03](reports/BA-03.md); BA-04 đã nghiệm thu theo D-056, xem [báo cáo BA-04](reports/BA-04.md); BA-06 được chủ dự án giao phân tích nghiệp vụ điều hành theo nội dung bàn giao. Các quyền chi tiết phối hợp BA-09; không coi là đã đủ điều kiện triển khai kỹ thuật. Phụ thuộc chi tiết của từng task kỹ thuật sẽ xác lập sau khi đủ BRD/SRS; không tạo task triển khai giả định.

### Mốc hoàn thành

- BA-01: cơ cấu và quan hệ HT/Mục vụ/CP/BN/Hội Nhánh/Điểm Nhóm, nguyên tắc và nghiệp vụ khởi tạo, vị trí BCS/BTS cấp Hội Thánh theo [BRD BA-06](BRD.md#ba-06--điều-hành), cần thiết cho MVP đầy đủ, nhất quán với BRD/DECISIONS; đối chiếu mô hình tổ chức, nguồn thành viên và các nghiệp vụ D-017–D-027 tại [BRD BA-01](BRD.md#ba-01--cơ-cấu-tổ-chức); rà soát điểm OPEN thuộc phạm vi, chuyển chi tiết Ban Chuyên Trách sang BA-05; có phê duyệt kết quả nghiệp vụ BA-01 và báo cáo theo AGENTS.md. Chi tiết nghiệp vụ điều hành BCS/BTS thuộc BA-06, phối hợp BA-09 về quyền hệ thống; không yêu cầu nghiệm thu BA-06 trước khi hoàn thành BA-01.
- BA-02: chốt mô hình hồ sơ Tín Hữu, thông tin và vòng đời/trạng thái hồ sơ, phân loại Tín Hữu mới tin Chúa và ngày cầu nguyện tin Chúa theo D-036, quản lý quan hệ Chi Phái/Ban Ngành và ngoại lệ, quan hệ sinh hoạt tại Hội Nhánh/Điểm Nhóm và người sinh hoạt bên ngoài, nguyên tắc nhập/cập nhật/chống trùng và bảo toàn lịch sử ở cấp nghiệp vụ; giữ nguồn hồ sơ D-017/D-020/D-027 và cách ly Hội Thánh, phối hợp BA-03/04/09/10 về các điểm phụ thuộc. Căn cứ [BRD BA-02](BRD.md#ba-02--tín-hữu) và [bàn giao BA-01](reports/BA-01.md#4-nội-dung-còn-mở-và-bàn-giao). Rà soát OPEN thuộc phạm vi, có phê duyệt kết quả và báo cáo theo AGENTS.md; chi tiết chức năng thuộc SRS, thuật toán/thiết kế thuộc ARCHITECTURE.
- BA-03: hoàn thiện nghiệp vụ Chi Phái cấp Hội Thánh: hồ sơ chỉ nhập tên theo D-040, phân bổ/chuyển Tín Hữu thủ công, từng người/hàng loạt và nhập Chi Phái từ Excel theo D-041, quản lý danh sách và nhóm Ngoài Chi Phái theo D-042 (dùng chung chức năng, lọc và xuất Excel theo quyền), thay đổi/ngừng hoạt động và bảo toàn lịch sử theo D-045 (chuyển hết thành viên, xử lý chức vụ/số dư theo BA tương ứng, điều kiện xóa CP), Ban Điều Hành ở mức nghiệp vụ Chi Phái (cơ cấu chức danh D-043, quản lý nhân sự cơ bản D-046; chi tiết BA-06/09), phạm vi quản lý tài chính độc lập và thống kê theo D-044 (chức năng chung, báo cáo từ nguồn, trách nhiệm nghiệp vụ; chi tiết BA-07/09/10). Giữ D-025/D-026/D-032/D-033/D-034/D-038, không tự phân CP theo địa chỉ hoặc tổ chức CP trong HN/DN. Căn cứ [BRD BA-03](BRD.md#ba-03--chi-phái) và [bàn giao BA-02](reports/BA-02.md#3-bàn-giao-nội-dung-open); phối hợp BA-06/07/09/10 về điều hành, tài chính, quyền, thống kê. Rà soát OPEN thuộc phạm vi, lập báo cáo và trình nghiệm thu theo AGENTS.md; không tự mở rộng nghiệp vụ hoặc coi các chi tiết phụ thuộc là đã duyệt.
- BA-04: hoàn thiện nghiệp vụ Ban Ngành cấp Hội Thánh theo [BRD BA-04](BRD.md#ba-04--ban-ngành), D-015/D-025/D-026/D-032/D-033/D-034/D-036/D-038 và quy tắc tuổi/Tiễn–Đón đã duyệt; tiếp nhận [bàn giao BA-02](reports/BA-02.md#3-bàn-giao-nội-dung-open) và [BA-03](reports/BA-03.md#3-nội-dung-cần-chốt-và-bàn-giao). Hồ sơ/cơ cấu Ban và tư cách nhóm/Ban con theo D-048 (hồ sơ tối giản, một tầng nhóm, điều hành/tài chính chung); cấu hình tuổi, phân bổ Ban chính/Ban con và ngoại lệ Phụ Nữ theo D-049 (kiểm tra cấu hình, danh sách cần xử lý, xem trước tác động); Tiễn–Đón tự động theo D-050 (lịch chung, thông báo, xét tuổi tại ngày giới hạn, chuyển sau ngày giới hạn, cấu hình mới kỳ tiếp theo, ngoại lệ và chống chuyển trùng); danh sách Ban viên và bộ lọc phục vụ chăm sóc theo D-051 (hồ sơ nguồn, tìm/lọc/xuất theo quyền, trạng thái và lịch sử, không có phân hệ chăm sóc riêng); Ban Điều Hành theo D-052 (chức danh, nhân sự, ngoại lệ ngoài Ban và lịch sử), quản trị Ban theo D-053 (tài khoản cá nhân, phạm vi quyền, giới hạn sửa hồ sơ và chuyển giao); tài chính và thống kê theo D-054 (chức năng chung, tài chính riêng, báo cáo theo kỳ, trách nhiệm và thống kê từ nguồn chống trùng); thay đổi/ngừng hoạt động và lịch sử theo D-055 (cấu hình tuổi hợp lệ, phối hợp Tiễn–Đón, xử lý quan hệ, điều kiện xóa và lưu lịch sử); phối hợp BA-06/07/09/10. Không tự áp cơ cấu chức danh Chi Phái hoặc điều kiện xóa CP sang Ban Ngành; không tổ chức Ban tại HN/DN, không mở phân hệ thăm viếng/chăm sóc hay CDGD trong MVP. Chốt các điểm OPEN thuộc phạm vi, bàn giao phụ thuộc, kiểm định tập trung, báo cáo và nghiệm thu theo AGENTS.md.
- BA-06: hoàn thiện nghiệp vụ điều hành MVP theo [BRD BA-06](BRD.md#ba-06--điều-hành), giữ D-003/D-016/D-021 về BCS/BTS, D-017/D-019/D-027 về nguồn hồ sơ và Mục vụ, D-034 về cơ sở, D-038/D-043/D-046/D-052/D-053/D-055 về chức vụ, lịch sử, cảnh báo và ranh giới quyền. Tiếp nhận các báo cáo BA-01/02/03/04; chốt điểm OPEN về cơ cấu/chức danh, nguồn và điều kiện nhân sự, số lượng, nhiệm kỳ, cách ghi nhận bầu/chọn, kiêm nhiệm, trách nhiệm, xử lý chức vụ và nhân sự phụ trách cơ sở. Phối hợp BA-07/09/10 về tài chính, quyền và thống kê; không tự mở rộng phạm vi, không tổ chức CP/BN nội bộ HN/DN; kiểm định tập trung và trình nghiệm thu theo AGENTS.md. Các nhóm phân tích là đề xuất điều hướng, không phải quyết định nghiệp vụ.
- Các task BA còn lại: chốt yêu cầu và xử lý điểm OPEN cần thiết trong phạm vi MVP của task, bảo lưu phần tạm hoãn; nghiệm thu theo phạm vi được giao và AGENTS.md. BA-04 phải bao gồm quản trị Ban Ngành, BA-07 tài chính độc lập, BA-09 phạm vi quyền tương ứng.
- Định hướng sau MVP (D-036): tích hợp phân hệ Thăm viếng và Chăm sóc dựa trên hồ sơ Tín Hữu, phân loại mới tin Chúa, ngày cầu nguyện tin Chúa và địa chỉ; chưa xác định giai đoạn/task cụ thể hoặc đặc tả, không là điều kiện nghiệm thu MVP.
- MVP: các nghiệp vụ trọng tâm và nền tảng/hỗ trợ cần thiết theo BRD đạt yêu cầu SRS tương ứng; kiểm định tích hợp và nghiệm thu phạm vi MVP, bao gồm quản trị Ban, cách ly Hội Thánh và tài chính từng đơn vị. Không phụ thuộc BA-05, BA-08, tài chính Ban Chuyên Trách hoặc báo cáo nâng cao. Không xác định thời hạn triển khai sau MVP.

## Hiện trạng và tiến độ thực tế

- Repository: laphongten/echurch (public), main.
- Nền tảng trước khi khởi tạo tài liệu: commit c1aef413bebf6220c644b6b1052862e05cb89277 có Django, accounts, config và CI. Không xác nhận kết quả test hay trạng thái VPS từ việc đọc mã.
- SETUP-01: tại mốc khởi tạo đã ghi và đọc lại 9 tài liệu gốc + 1 báo cáo trên main; commit khởi tạo 743d3f70f9d8c23d3435826b1ebf1be384e6102b chỉ chứa 10 file tài liệu. Không kiểm thử ứng dụng vì không sửa mã; CI/VPS chưa xác minh. Cơ cấu nguồn hiện hành là 7 file theo D-012; xem bảng trạng thái và báo cáo SETUP-01.
- Business Analysis: trạng thái từng task lấy từ bảng kế hoạch trên; các yêu cầu đã trao đổi hoặc chốt một phần xem BRD và DECISIONS. D-019–D-021 ghi nhận nghiệp vụ; D-022 chốt phạm vi hai giai đoạn; D-023–D-027 hoàn thiện nghiệp vụ nền tảng BA-01. BA-01 đã được chủ dự án nghiệm thu ngày 01/12/2026 theo D-028, xem [báo cáo BA-01](reports/BA-01.md); D-034 điều chỉnh phạm vi cơ sở sau nghiệm thu, không mở lại BA-01; BA-02 COMPLETED theo D-039, xem [báo cáo BA-02](reports/BA-02.md); BA-03 COMPLETED theo D-047, xem [báo cáo BA-03](reports/BA-03.md); BA-04 COMPLETED theo D-056, tám nhóm D-048–D-055 đã duyệt và kiểm định, xem [báo cáo BA-04](reports/BA-04.md); BA-06 IN_PROGRESS theo lệnh chuyển task D-056, tiếp nhận bàn giao BA-01/02/03/04. Các task BA khác giữ nguyên trạng thái. Chưa nghiệm thu toàn bộ các task BA. ROADMAP chưa được chủ dự án review và phê duyệt như lộ trình phát triển mã nguồn hoàn chỉnh.
- SRS: đã ghi baseline yêu cầu có căn cứ cho quản trị/tài chính Ban Ngành và cách ly theo D-014/D-015; chưa mở/ nghiệm thu task SRS. Thiết kế chi tiết và triển khai các phân hệ: chưa xác nhận hoàn thành.
- Điều hướng công việc: xem WORKFLOW.md. Báo cáo chi tiết: [SETUP-01](reports/SETUP-01.md).
