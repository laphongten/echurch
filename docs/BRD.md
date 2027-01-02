# Tầm nhìn, phạm vi sản phẩm và yêu cầu nghiệp vụ — baseline nghiệp vụ MVP đã nghiệm thu giai đoạn theo D-093


## Chuẩn giao diện xuyên module (D-132, 01/01/2027)
Site eChurch v145 (commit 02a3bf23e293f2d41c42fddd9ca0fa006622029a) là chuẩn hiện hành về UI và luồng đã được chủ dự án chốt, không thay quy định tenant/quyền/kế toán. Nội dung bổ sung v145 trong từng BA ưu tiên phần mâu thuẫn cũ; báo cáo nghiệm thu MVP trước đây là lịch sử.
- Shell trắng/teal, module/tab ngang, Tổ chức theo thứ tự BCS → Chi Phái → Ban Ngành → Hội Nhánh/Điểm Nhóm. Thẻ đơn vị chỉ tên 22px căn giữa, tối đa 7/hàng, tab nội bộ giữ cuộn; danh sách thống kê có đường phân cách giữa dòng/chỉ tiêu.
- Home chỉ toàn HT: desktop KPI 2/3 trái, thông tin HT 1/3 phải (tên, địa chỉ, Mục Sư, điện thoại chỉnh tại chỗ; email/địa điểm vẫn là thông tin HT nhưng chưa xác minh hiển thị trên Home v145). Không KPI tài chính/tăng trưởng. Dưới 3 block Sự kiện sắp tới (tối đa 5, loại kết thúc/hủy), Công việc cần xử lý (Tín hữu, Biến động, CP/BN, Mục vụ, chăm sóc, BCS, tài chính, HN/DN), Hoạt động gần đây (5). 10 shortcut 5×2 tùy thêm/bớt/sắp xếp theo tài khoản và HT, mobile một cột. Lấy từ nghiệp vụ nguồn, không sao chép bản ghi.
- Tên Quản nhiệm luôn “Mục Sư + tên”, formatter chung, không thêm vào DB. Right Sidebar thống nhất bề ngang theo Ghi nhận thay đổi, cuộn nội dung, Quay lại/Ghi nhận căn giữa, đóng khi click ngoài; bảo vệ dữ liệu chưa lưu, focus/bàn phím/mobile. Kiểu input lựa chọn mới, ngoại lệ danh sách dài và bộ lọc/địa lý dùng dropdown, không nhãn Chưa chọn. Thiết lập danh mục dùng mã ổn định, ẩn không xóa lịch sử, truyền form/lọc/thống kê.
- Hội Nhánh/Điểm Nhóm chi tiết theo [HOI_NHANH_DIEM_NHOM](HOI_NHANH_DIEM_NHOM.md). Các màn Mục vụ, Báo cáo, Tài chính HT và quyền giữ nghiệp vụ server đã duyệt; Site chưa đủ chi tiết để thay workflow hoặc hạ quyền.

## Tổng quan sản phẩm

ECHURCH.SPACE là website quản lý Hội Thánh Tin Lành, phục vụ nhiều Hội Thánh độc lập. Mỗi Hội Thánh đăng ký và quản lý dữ liệu của mình; người dùng truy cập theo quyền được cấp. Mục tiêu: đơn giản, linh hoạt, dễ dùng, dễ bảo trì; phần mềm thích ứng với Hội Thánh, không ép Hội Thánh theo mô hình cố định.

## Phạm vi sản phẩm và MVP

**APPROVED — hai giai đoạn phát triển (D-022, ngày 01/12/2026; cập nhật phạm vi D-014/D-015).** Giai đoạn 1 (MVP) tập trung quản lý Tín Hữu và tài chính, cùng các chức năng nền tảng/hỗ trợ cần thiết. Giai đoạn 2 mở rộng chức năng. Ưu tiên đơn giản, ổn định, dễ dùng, dễ bảo trì và vận hành thực tế.

| Phạm vi | Nghiệp vụ |
|---|---|
| MVP — trọng tâm | Tín Hữu: hồ sơ, gia đình Tín Hữu (D-091/D-092), sinh hoạt, quan hệ Chi Phái/Ban Ngành (BA-02); Chi Phái: cơ cấu, danh sách Tín Hữu, Ban Điều Hành, tài chính độc lập (BA-03); Ban Ngành: cơ cấu linh hoạt, Ban viên, Ban Điều Hành, phân bổ theo tuổi và Tiễn–Đón, quản trị và tài chính độc lập (BA-04); tài chính Hội Thánh/Chi Phái/Ban Ngành/Hội Nhánh/Điểm Nhóm: thu, chi, số dư, báo cáo cơ bản theo từng đơn vị (BA-07). |
| MVP — nền tảng/hỗ trợ | Quản lý Hội Thánh, cơ cấu tổ chức, Mục vụ (Quản nhiệm, Phụ tá, Nhân sự), Hội Nhánh và Điểm Nhóm là đơn vị sinh hoạt trực thuộc, không tổ chức CP/BN nội bộ (BA-01/D-034), quản lý người sinh hoạt tại cơ sở (BA-02), điều hành cấp Hội Thánh — Ban Chấp Sự/Ban Trị Sự (BA-06, D-003/D-016/D-021), người dùng, xác thực, phân quyền và cách ly dữ liệu (BA-09), thống kê và báo cáo cơ bản, gồm gia đình và người chưa tin Chúa cấp HT/BN (BA-10, D-091/D-092); chỉ ở mức cần thiết phục vụ nghiệp vụ trọng tâm. |
| Giai đoạn 2 — sau MVP | Ban Chuyên Trách (BA-05), tài chính Ban Chuyên Trách (phần BA-07), Cơ Đốc Giáo Dục gồm Trường Chúa Nhật, Thánh Kinh Hè, Chứng Đạo (BA-08), thống kê và báo cáo nâng cao (phần BA-10). |

D-022 đưa Mục vụ, Hội Nhánh, Điểm Nhóm cùng quản lý sinh hoạt, tài chính và thống kê cơ bản liên quan vào giai đoạn 1. Phạm vi chức năng đã chốt không đồng nghĩa với việc các quy trình, trường dữ liệu và quyền chi tiết đã được duyệt. Các điểm OPEN tiếp tục phân tích tại BA tương ứng. Ràng buộc phân quyền D-019 và quy tắc Ban Trị Sự D-021 giữ nguyên.

Tạm hoãn không hủy bỏ các yêu cầu và quyết định trước đây; bảo lưu nội dung tại các mục nghiệp vụ tương ứng. Không tiếp tục đặc tả hoặc thiết kế chi tiết phần tạm hoãn khi chưa có yêu cầu riêng. Không coi phần tạm hoãn là điều kiện nghiệm thu MVP. Không xác nhận triển khai hay nghiệm thu chỉ vì phạm vi đã được duyệt. Lộ trình và phụ thuộc xem [ROADMAP](ROADMAP.md).

## Quy ước nghiệp vụ

Quy ước trạng thái nghiệp vụ: APPROVED — yêu cầu/ quyết định được chủ dự án xác nhận rõ (bao gồm yêu cầu trực tiếp đã ghi nhận); RECORDED — nội dung đã trao đổi, chưa xác nhận đầy đủ; PROPOSED — đề xuất chưa duyệt; OPEN — vấn đề chưa chốt. RECORDED, PROPOSED và OPEN không phải phê duyệt. Mức ưu tiên MVP/nền tảng/sau MVP là trục độc lập với trạng thái phê duyệt và tiến độ task. Không dùng ví dụ minh họa làm cấu hình mặc định.

## BA-01 — Cơ cấu tổ chức
- APPROVED (D-001/D-017/D-020/D-025): mỗi Hội Thánh độc lập, chủ động tổ chức Chi Phái, Ban Ngành, Hội Nhánh, Điểm Nhóm; Ban Điều Hành gắn với Chi Phái hoặc Ban Ngành tương ứng. Ban Chuyên Trách bảo lưu sau MVP; chi tiết điều hành xem BA-06.
- APPROVED (D-014, D-016, D-022): BA-01 trong MVP phân tích cơ cấu Hội Thánh, Mục vụ, Chi Phái, Ban Ngành, Hội Nhánh, Điểm Nhóm và quan hệ tổ chức cần thiết, bao gồm vị trí Ban Chấp Sự và Ban Trị Sự cấp Hội Thánh theo [BA-06](#ba-06--điều-hành). Cơ cấu Ban Chuyên Trách được bảo lưu nhưng chuyển sang BA-05 sau MVP.
- APPROVED (yêu cầu trực tiếp): tên, số lượng và thành phần Ban Ngành do từng Hội Thánh tạo theo quy mô; không có danh mục Ban cố định. Ban Thiếu Nhi có thể không chia lớp hoặc có số lượng/tên lớp tùy chỉnh. Quan hệ với lớp Trường Chúa Nhật (TCN) xem [BA-08](#ba-08--cơ-đốc-giáo-dục-sau-mvp--tạm-hoãn), chỉ áp dụng sau MVP.
- APPROVED (D-026): thay đổi cơ cấu đơn vị trực thuộc trong MVP theo nguyên tắc đơn giản hóa tại mục dưới. Tổ chức Ban Chuyên Trách chi tiết vẫn OPEN tại BA-05 (sau MVP).

### Nguyên tắc khởi tạo Hội Thánh (D-022)

**APPROVED:** khi Hội Thánh đăng ký sử dụng, hệ thống chỉ khởi tạo các thành phần nền tảng cần thiết. Hội Thánh tự thiết lập Mục vụ, Chi Phái, Ban Ngành, Hội Nhánh, Điểm Nhóm và cơ cấu điều hành phù hợp nhu cầu; không áp đặt cơ cấu tổ chức mẫu.

**APPROVED (D-023) — Đăng ký Hội Thánh:**

- Hội Thánh được đăng ký và kích hoạt tự động trong điều kiện bình thường, không yêu cầu phê duyệt thủ công đối với mọi đăng ký.
- Hệ thống phải có cơ chế phát hiện, xác minh và xử lý các trường hợp đăng ký trùng lặp hoặc bất thường; quản trị viên ECHURCH.SPACE chịu trách nhiệm xử lý ngoại lệ.
- Mỗi Hội Thánh có không gian dữ liệu độc lập. Không tự động hợp nhất dữ liệu hoặc cấp quyền truy cập vào Hội Thánh đã tồn tại vì đăng ký trùng lặp.

BRD chỉ quy định nguyên tắc nghiệp vụ. Trường thông tin đối chiếu, điều kiện phát hiện, trạng thái đăng ký, luồng xác minh và tiêu chí kiểm chứng sẽ đặc tả tại SRS; phương pháp so sánh, chuẩn hóa dữ liệu và giải pháp kỹ thuật chống trùng lặp sẽ thiết kế tại ARCHITECTURE sau khi đủ yêu cầu.

**APPROVED (D-024) — Khởi tạo và thiết lập ban đầu:**

- Đăng ký với thông tin tối thiểu: tên và địa chỉ Hội Thánh theo D-018, thông tin tài khoản người đăng ký; các thông tin Hội Thánh còn lại được bổ sung sau. Chi tiết tài khoản xem BA-09.
- Sau khi kích hoạt, hệ thống khởi tạo hồ sơ Hội Thánh, không gian quản lý độc lập và tài khoản quản trị đầu tiên. Các chức năng thuộc giai đoạn 1 sẵn sàng sử dụng theo quyền được cấp.
- Danh sách Tín Hữu, Mục vụ, Ban Chấp Sự và Ban Trị Sự ban đầu trống; chưa có Chi Phái, Ban Ngành, Hội Nhánh, Điểm Nhóm hoặc giao dịch tài chính. Không tự tạo cơ cấu tổ chức hay dữ liệu mẫu.
- Hội Thánh tự thiết lập và bổ sung cơ cấu, nhập danh sách Tín Hữu, thiết lập tài chính trong quá trình sử dụng; không bắt buộc hoàn thành toàn bộ cơ cấu trước khi sử dụng hệ thống. Tuân thủ các quan hệ nghiệp vụ đã duyệt, bao gồm nguồn thành viên D-017/D-020 và Ban Trị Sự gồm Quản nhiệm và Chấp sự được giao chức danh theo BA-06/D-129.

Quyền khởi tạo, quản trị và chi tiết tài khoản xem BA-09; trình tự chức năng và tiêu chí kiểm chứng chi tiết thuộc SRS.

### Thành lập đơn vị trực thuộc (D-025)

**APPROVED:** Hội Thánh chủ động thành lập Chi Phái, Ban Ngành, Hội Nhánh và Điểm Nhóm theo nhu cầu; không giới hạn số lượng, không áp đặt tên hoặc cơ cấu mẫu. Người có quyền có thể thành lập đơn vị trước khi bổ sung thành viên và nhân sự điều hành; quyền cụ thể xem BA-09.

- Chi Phái là đơn vị quản lý Tín Hữu theo vị trí địa lý; Hội Thánh tổ chức các Chi Phái theo địa bàn thực tế. Chi tiết phân bổ và chuyển Chi Phái xem BA-02/03.
- Ban Ngành bao gồm nhiều Ban được tổ chức chủ yếu theo độ tuổi Tín Hữu, với tên, số lượng, khoảng tuổi do Hội Thánh xác định. Có thể chia Ban thành các nhóm/Ban con theo độ tuổi và nhu cầu (như Ban Thiếu Nhi); giữ nguyên cơ chế Ban không phân theo tuổi, Tiễn–Đón và các ngoại lệ đã ghi nhận tại BA-04/02. Không mặc định thêm một cấp quản trị bắt buộc chỉ vì gọi chung là Ban Ngành.
- Thông tin quản lý đơn vị gồm tên (bắt buộc), ngày thành lập, giới thiệu; riêng Chi Phái chỉ nhập tên theo D-040; Ban Ngành áp dụng hồ sơ tối giản theo D-048 (thay thế phần thông tin của các đơn vị tương ứng tại D-025). Hội Nhánh/Điểm Nhóm có thêm địa chỉ sinh hoạt và thông tin liên hệ. Quản lý thành viên, nhân sự điều hành, tài chính độc lập và thống kê theo các nghiệp vụ tương ứng. Trường dữ liệu và điều kiện nhập liệu chi tiết thuộc SRS.
- Áp dụng nguồn thành viên D-017/D-020, phạm vi Hội Nhánh/Điểm Nhóm theo D-020/D-034 (không tổ chức Chi Phái/Ban Ngành nội bộ), tài chính độc lập BA-07, phân quyền theo phạm vi BA-09; không tạo tenant riêng cho đơn vị trực thuộc.

**APPROVED (D-040/D-041):** Chi Phái chỉ nhập tên, phân bổ thủ công theo nhu cầu thực tế, không tự phân theo địa chỉ; xem [BA-03](#ba-03--chi-phái). **APPROVED (D-048):** Ban con là nhóm quản lý thành viên trong Ban chính, không có Ban Điều Hành hoặc tài chính độc lập, xem [BA-04](#hồ-sơ-cơ-cấu-ban-ngành-và-ban-con-d-048). Cơ chế phân bổ Ban con theo D-049. Tiễn–Đón theo D-050. **APPROVED (D-073–D-080):** nguyên tắc và phạm vi quyền theo BA-09; đặc tả chi tiết thuộc SRS. Không tự suy diễn quyền quản trị riêng cho Ban con hoặc tự phân Chi Phái theo địa chỉ.

### Thay đổi cơ cấu đơn vị trực thuộc (D-026)

**APPROVED:** trong giai đoạn 1, Hội Thánh quản lý thay đổi Chi Phái, Ban Ngành, Hội Nhánh và Điểm Nhóm bằng các nghiệp vụ cơ bản:

- Đổi tên và cập nhật thông tin đơn vị.
- Thành lập đơn vị mới theo D-025.
- Chuyển thành viên giữa các đơn vị, tuân thủ quy tắc nguồn hồ sơ và quan hệ thành viên/sinh hoạt tại BA-02/03/04; không nhân bản hồ sơ Tín Hữu.
- Ngừng hoạt động đơn vị nhưng vẫn lưu giữ dữ liệu lịch sử, bao gồm lịch sử thành viên, sinh hoạt, nhân sự điều hành và tài chính; không xóa dữ liệu lịch sử vì thay đổi cơ cấu.

Không xây dựng chức năng chia tách hoặc sáp nhập chuyên biệt trong MVP; sử dụng các nghiệp vụ cơ bản trên khi cần thay đổi tổ chức. Chi Phái áp dụng trình tự ngừng hoạt động và điều kiện xóa theo [D-045](#thay-đổi-ngừng-hoạt-động-và-bảo-toàn-lịch-sử-chi-phái-d-045); Ban Ngành áp dụng quy định riêng theo [D-055](#thay-đổi-ngừng-hoạt-động-và-bảo-toàn-lịch-sử-ban-ngành-d-055). Bảo toàn tài chính độc lập của từng đơn vị; cách xử lý số dư quỹ khi thay đổi hoặc ngừng hoạt động theo [D-069](#xử-lý-số-dư-khi-thay-đổi-hoặc-ngừng-hoạt-động-đơn-vị-d-069), không tự động chuyển hoặc hợp nhất quỹ vì thay đổi cơ cấu. Quyền thực hiện xem BA-09; điều kiện, trình tự và tiêu chí kiểm chứng chi tiết thuộc SRS. Quy tắc điều hành và ngoại lệ thành viên theo D-049/D-050/D-057–D-062; không mở rộng ngoài quyết định đã duyệt.

### Mục vụ (D-019)

**APPROVED:** Mục vụ là một thành phần trong cơ cấu Hội Thánh, gồm Quản nhiệm, Phụ tá và Nhân sự. Sử dụng tên chung Mục vụ, không chia Nhân sự Hội Thánh thành các phân hệ độc lập.

- Quản nhiệm: người đảm nhiệm chức vụ quản nhiệm Hội Thánh.
- Phụ tá: người hỗ trợ Quản nhiệm trong công tác Mục vụ, có thể mang chức danh Mục sư, Mục sư nhiệm chức, Thầy truyền đạo hoặc chức danh khác tùy tình hình Hội Thánh; không gắn cố định chức vụ Phụ tá với một chức danh.
- Nhân sự: người được phân công phục vụ công việc Hội Thánh, bao gồm nhân sự phục vụ toàn thời gian.

Phân biệt chức danh, chức vụ, công việc và hình thức phục vụ; không hardcode danh mục chức danh hoặc số lượng Phụ tá, Nhân sự. Ràng buộc quyền tài chính của Mục sư quản nhiệm xem BA-09.

**APPROVED (D-027) — Quản lý nhân sự Mục vụ:**

- Mỗi Hội Thánh có tối đa một Quản nhiệm tại một thời điểm; cho phép để trống vị trí khi chưa có người đảm nhiệm. Không giới hạn số lượng Phụ tá và Nhân sự.
- Người phục vụ Mục vụ đã có hồ sơ Tín Hữu trong Hội Thánh thì sử dụng hồ sơ hiện có; người không thuộc danh sách Tín Hữu chính thức được bổ sung hồ sơ phục vụ Mục vụ, không tự động đưa vào danh sách hoặc thống kê Tín Hữu chính thức. Giữ nguyên nguyên tắc cách ly dữ liệu Hội Thánh; không suy diễn quyền truy cập hồ sơ Hội Thánh khác.
- Quản lý thông tin họ tên, hình ảnh, chức danh, chức vụ, công việc phụ trách, hình thức phục vụ (toàn thời gian, bán thời gian, tình nguyện), thông tin liên hệ, ngày bắt đầu và ngày kết thúc phục vụ nếu có. Không áp đặt danh mục chức danh hoặc công việc phụ trách cố định; chi tiết trường dữ liệu và điều kiện nhập liệu thuộc SRS.
- Cho phép bổ sung nhân sự, thay đổi chức danh, chức vụ, công việc phụ trách và kết thúc thời gian phục vụ; bảo toàn lịch sử đảm nhiệm chức vụ và phục vụ, kể cả khi thay đổi Quản nhiệm. Ghi nhận nhân sự theo tình hình thực tế, không xây dựng quy trình bổ nhiệm hoặc xét duyệt phức tạp trong MVP.
- Giữ nguyên hạn chế quyền tài chính của Mục sư quản nhiệm theo D-019/BA-09. Các quyền khác của Quản nhiệm, Phụ tá, Nhân sự và quyền quản lý Mục vụ chi tiết thuộc BA-09; không mặc nhiên cấp quyền hệ thống từ chức vụ Mục vụ.

Mục vụ trong giai đoạn 1 chỉ quản lý nhân sự phục vụ, chức vụ, công việc và lịch sử phục vụ; không mở rộng sang tiền lương, hợp đồng lao động, chấm công, nghỉ phép hoặc đánh giá nhân sự. Phạm vi triển khai theo D-022. Trình tự, điều kiện và tiêu chí kiểm chứng chi tiết thuộc SRS; D-034 giới hạn nghiệp vụ Hội Nhánh/Điểm Nhóm vào danh sách người sinh hoạt và tài chính, thống kê tương ứng; nhân sự phụ trách cơ sở theo D-061 tại BA-06, quyền chi tiết BA-09; không triển khai cơ cấu Mục vụ riêng tại cơ sở.

### Hội Nhánh và Điểm Nhóm (D-020)

**APPROVED (D-020/D-034):** Hội Nhánh và Điểm Nhóm là đơn vị sinh hoạt trực thuộc Hội Thánh, tập trung quản lý danh sách người sinh hoạt và tài chính của đơn vị. Một Hội Thánh có thể có nhiều hoặc không có đơn vị thuộc mỗi loại. D-034 thay thế mô hình Hội Thánh thu nhỏ có thể tổ chức các phân hệ nội bộ theo D-020.

- Không tổ chức Chi Phái hoặc Ban Ngành bên trong Hội Nhánh và Điểm Nhóm, kể cả dưới dạng tùy chọn. Chi Phái và Ban Ngành thuộc cơ cấu Hội Thánh chủ quản.
- Quản lý danh sách người sinh hoạt tại từng đơn vị từ hai nguồn theo D-017/D-020: Tín Hữu chính thức của Hội Thánh chủ quản (dùng hồ sơ hiện có) và người sinh hoạt bên ngoài. Tham gia cơ sở không làm thay đổi quan hệ Chi Phái, Ban Ngành hoặc tư cách Tín Hữu chính thức; không bắt buộc người ngoài trở thành Tín Hữu chính thức của Hội Thánh chủ quản. Thống kê danh sách theo BA-10.
- Sử dụng chung khuôn khổ và chức năng quản lý tài chính của Hội Thánh chủ quản: nhập thu/chi, số dư, thống kê và báo cáo tài chính theo quyền được cấp. Dữ liệu tài chính và số dư từng đơn vị độc lập; không xây dựng phân hệ tài chính riêng cho từng loại cơ sở, không tự cộng/chuyển quỹ.
- Giữ thông tin quản lý, thành lập/thay đổi đơn vị theo D-025/D-026. Tái sử dụng chức năng chung, không tạo tenant riêng hoặc thay đổi ranh giới cách ly dữ liệu Hội Thánh. Không triển khai mô hình Hội Thánh đầy đủ hoặc mặc định có cơ cấu Mục vụ, Ban Chấp Sự/Ban Trị Sự riêng tại cơ sở.

Nguồn thành viên xem mục dưới và BA-02; tài chính xem BA-07, quyền xem BA-09, thống kê xem BA-10. Phạm vi triển khai giai đoạn 1 theo D-022/D-034. Quan hệ sinh hoạt, hồ sơ người ngoài, sinh hoạt nhiều cơ sở và tác động trạng thái đã chốt theo [D-035 tại BA-02](#quan-hệ-sinh-hoạt-tại-hội-nhánh-và-điểm-nhóm-d-035). Bảo toàn lịch sử hồ sơ đã chốt tại D-038 (nhập/cập nhật, nhận diện/chống trùng theo D-036). **APPROVED (D-061):** cơ chế nhân sự phụ trách theo [BA-06](#nhân-sự-phụ-trách-hội-nhánh-và-điểm-nhóm-d-061). **APPROVED (D-064–D-071):** nghiệp vụ tài chính theo BA-07. **APPROVED (D-073–D-080):** quyền theo BA-09. **APPROVED (D-082–D-089):** thống kê BA-10. Không khôi phục Chi Phái/Ban Ngành nội bộ tại các cơ sở dưới dạng ngoại lệ chưa được duyệt.

### Mô hình nguồn thành viên (D-017)

**APPROVED — 01/12/2026.** Hội Thánh là đơn vị quản lý và sở hữu dữ liệu của mình. Danh sách Tín Hữu chính thức là nguồn thành viên trung tâm của Hội Thánh tương ứng; D-020 mở rộng mô hình đối với Hội Nhánh và Điểm Nhóm; D-027 làm rõ nguồn hồ sơ Mục vụ.

- **Danh sách Tín Hữu:** toàn bộ tập Tín Hữu của một Hội Thánh.
- **Hồ sơ Tín Hữu:** thông tin cá nhân của một Tín Hữu cụ thể. Mỗi người chỉ có một hồ sơ chính thức trong Hội Thánh.
- Chi Phái, Ban Ngành, Ban Chấp Sự và Ban Chuyên Trách (sau MVP) lấy thành viên từ danh sách Tín Hữu của chính Hội Thánh đó. Quan hệ thành viên, sinh hoạt và chức vụ sử dụng hồ sơ đã có, không tạo hồ sơ cá nhân riêng cho từng tổ chức hoặc vai trò.
- APPROVED (D-027): Mục vụ tái sử dụng hồ sơ Tín Hữu hiện có trong Hội Thánh và cho phép bổ sung hồ sơ người phục vụ không thuộc danh sách chính thức theo [mục Mục vụ](#mục-vụ-d-019); không tự thay đổi tư cách Tín Hữu hoặc thống kê chính thức.
- Ban Điều Hành gắn với Chi Phái hoặc Ban Ngành tương ứng; Ban Trị Sự gồm Quản nhiệm và Chấp sự được giao chức danh theo BA-06/D-129. Điều kiện thành viên, chức danh và quyền hạn chi tiết tiếp tục phân tích tại các mục nghiệp vụ tương ứng.
- APPROVED (D-020): Hội Nhánh và Điểm Nhóm lấy thành viên chủ yếu từ danh sách Tín Hữu chính thức của Hội Thánh chủ quản, ưu tiên hồ sơ đã có; cho phép bổ sung người sinh hoạt không thuộc danh sách này, không nhân bản hồ sơ chính thức vì tham gia nhiều cơ sở. Hồ sơ bổ sung dùng chung trong Hội Thánh chủ quản và quan hệ sinh hoạt theo D-035 tại BA-02; nhận diện/chống trùng theo D-036 tại BA-02, quyền truy cập xem BA-09; thống kê xem BA-10.

#### Sơ đồ quan hệ tổ chức

```mermaid
flowchart TD
    HT["Hội Thánh"] --> MV["Mục vụ"]
    MV --> QN["Quản nhiệm"]
    MV --> PT["Phụ tá"]
    MV --> NS["Nhân sự"]
    HT --> CP["Chi Phái (theo địa lý)"]
    CP --> BDHCP["Ban Điều Hành Chi Phái"]
    HT --> BN["Ban Ngành (chủ yếu theo độ tuổi)"]
    BN --> BDHBN["Ban Điều Hành Ban Ngành"]
    BN -.-> NHOM["Nhóm/Ban con (tùy nhu cầu)"]
    HT --> BCS["Ban Chấp Sự"]
    BCS --> BTS["Ban Trị Sự"]
    HT --> HN["Hội Nhánh"]
    HN --> HNDS["Danh sách người sinh hoạt"]
    HN --> HNTC["Tài chính Hội Nhánh"]
    HT --> DN["Điểm Nhóm"]
    DN --> DNDS["Danh sách người sinh hoạt"]
    DN --> DNTC["Tài chính Điểm Nhóm"]
    HT --> TC["Tài chính Hội Thánh"]
    HT -.-> BCT["Ban Chuyên Trách (sau MVP)"]
```

Sơ đồ biểu diễn quan hệ tổ chức nghiệp vụ, không phải sơ đồ cấp quyền hay thiết kế dữ liệu. Chi Phái/Ban Ngành biểu thị các đơn vị cùng cấp thuộc Hội Thánh, không tạo thêm cấp quản trị trung gian; nhóm/Ban con tùy nhu cầu theo D-025, tư cách Ban con đã chốt tại D-048; tài chính/điều hành và quản trị theo D-052/D-053/D-054, tài chính theo D-064–D-071, quyền theo D-073–D-080. Mục vụ, Hội Nhánh và Điểm Nhóm thuộc giai đoạn 1 theo D-022; D-034 giới hạn Hội Nhánh/Điểm Nhóm ở danh sách người sinh hoạt và tài chính, không có Chi Phái/Ban Ngành nội bộ; nhân sự phụ trách theo D-061, quyền chi tiết BA-09.

#### Sơ đồ nguồn thành viên

```mermaid
flowchart TD
    HT["Hội Thánh chủ quản"] --> TH["Danh sách Tín Hữu chính thức"]
    TH --> CP["Chi Phái"]
    TH --> BN["Ban Ngành"]
    TH --> BCS["Ban Chấp Sự"]
    TH -->|Tái sử dụng hồ sơ| MV["Mục vụ"]
    MVE["Người phục vụ ngoài danh sách Tín Hữu chính thức"] -.->|Hồ sơ phục vụ bổ sung| MV
    TH -.-> BCT["Ban Chuyên Trách (sau MVP)"]
    TH -->|Nguồn thành viên chính| HN["Hội Nhánh"]
    TH -->|Nguồn thành viên chính| DN["Điểm Nhóm"]
    EXT["Người sinh hoạt ngoài Hội Thánh chủ quản"] -.->|Sinh hoạt bổ sung| HN
    EXT -.->|Sinh hoạt bổ sung| DN
```

Nguồn hồ sơ ở Mục vụ và Hội Nhánh/Điểm Nhóm không đồng nhất về tư cách Tín Hữu chính thức; người phục vụ hoặc sinh hoạt bổ sung không tự động được đưa vào danh sách Tín Hữu Hội Thánh chủ quản (D-020/D-027). Sử dụng chung nguồn hồ sơ không mặc nhiên cấp quyền truy cập hoặc chỉnh sửa toàn bộ danh sách Tín Hữu; không cấp quyền xuyên Hội Thánh. Chi tiết xem BA-02/09/10. Ban Chuyên Trách vẫn tạm hoãn theo D-014.

### Thông tin quản lý Hội Thánh (D-018)

**APPROVED — 01/12/2026.** Mỗi Hội Thánh quản lý một bộ thông tin chính thức riêng, gồm ba nhóm:

#### Thông tin cơ bản do Hội Thánh nhập và quản lý

| STT | Trường thông tin | Yêu cầu |
|---:|---|---|
| 1 | Tên Hội Thánh | Bắt buộc |
| 2 | Tên viết tắt | Không bắt buộc |
| 3 | Hệ phái / Giáo hội trực thuộc | Không bắt buộc |
| 4 | Địa chỉ Hội Thánh | Bắt buộc |
| 5 | Số điện thoại liên hệ | Không bắt buộc |
| 6 | Email Hội Thánh | Không bắt buộc |
| 7 | Website | Không bắt buộc |
| 8 | Logo Hội Thánh | Không bắt buộc |
| 9 | Ngày thành lập | Không bắt buộc |
| 10 | Hình ảnh Hội Thánh | Không bắt buộc |
| 11 | Giới thiệu Hội Thánh | Không bắt buộc |

#### Thông tin nhân sự điều hành

- Ban Chấp Sự lấy từ danh sách Chấp sự; Ban Trị Sự và chức danh lấy từ nghiệp vụ quản lý Ban Trị Sự (BA-06, D-003/D-016/D-021). Không nhập lại tên hoặc chức danh trong bộ thông tin cơ bản Hội Thánh. Khi thay đổi nhân sự, thông tin liên quan cập nhật theo dữ liệu nguồn.
- APPROVED (D-019/D-027): thông tin nhân sự Mục vụ theo cơ cấu Quản nhiệm, Phụ tá, Nhân sự và nguồn hồ sơ tại mục Mục vụ; không nhập lại thông tin nhân sự trong 11 trường cơ bản. Chi tiết trường dữ liệu thuộc SRS, quyền hạn thuộc BA-09; phạm vi triển khai giai đoạn 1 theo D-022.

#### Thông tin thống kê tự động

- Tổng số Tín Hữu, số Tín Hữu nam và nữ: từ danh sách Tín Hữu chính thức của Hội Thánh; nguyên tắc thống kê cơ sở và loại trừ người sinh hoạt bên ngoài xem BA-10.
- Số lượng Chi Phái, Ban Ngành và Chấp sự: từ nghiệp vụ quản lý tương ứng.
- Không nhập thủ công các số liệu này. Tiêu chí tính, phạm vi dữ liệu và nội dung báo cáo chi tiết chốt tại BA-10.

#### Nguyên tắc quản lý

- Người được cấp quyền cập nhật thông tin Hội Thánh của mình; không truy cập hoặc chỉnh sửa trái phép thông tin Hội Thánh khác. Vai trò và quyền chi tiết xem BA-09.
- Đổi tên Hội Thánh không làm mất hoặc thay đổi các quan hệ dữ liệu hiện có.
- Thông tin tài khoản đăng nhập tách biệt với thông tin Hội Thánh.

## BA-02 — Tín hữu

### Chuẩn quản lý Tín hữu v145 (D-127/D-128/D-131)
- Danh bạ hiện hành và tổng quy mô chỉ gồm TH đang sinh hoạt; kho hồ sơ/lịch sử có Ngưng và Qua đời theo quyền. Chăm sóc theo đơn vị ngay trước lần ngưng còn hiệu lực, không đưa người ngưng trở lại tổng hiện hành. Tân TH trong kỳ gồm Cầu nguyện tin Chúa và Mới chuyển đến, người duy nhất từng nguồn, không dựa ngày nhập.
- Danh bạ Cá nhân/Gia đình, tìm họ tên realtime, KPI bấm lọc đúng nguồn, Xuất Excel cùng bộ lọc; chi tiết hộ có tổng thành viên kể cả người chưa tin, danh sách người chưa tin và link hồ sơ/Quay lại. Không mã hộ/số TH còn sống/số TH sinh hoạt riêng hay block thông tin chủ hộ lặp.
- Bộ lọc nâng cao: tuổi từ–đến, giới tính, tình trạng sinh hoạt, CP/HN/DN, đức tin gia đình (Cả nhà tin Chúa/Có người chưa tin Chúa/Tin Chúa một mình/Chưa cập nhật), hoàn cảnh đặc biệt, sinh nhật/ngày cưới ngày/tháng/quý, Tỉnh/TP → Phường/Xã → Tổ dân phố/Thôn, chức vụ BTS/BCS/BĐH/Trưởng ban/Phó ban/Thủ quỹ. Hôn nhân và Gia đình cùng nhóm; không ngày tiếp nhận/địa chỉ đường/bộ lọc đơn vị cư trú.
- Nút Tín hữu mới và Người thân chưa tin Chúa. Tạo hộ thủ công: người đầu tiên là Chủ hộ (người đại diện theo D-092), thêm thành viên ngay cùng form, mặc định địa chỉ/CP/điện thoại từ chủ hộ nếu thiếu, cho nhập riêng. Quan hệ theo chủ hộ; không tự gộp trùng qua Excel hay chuyển CP cả hộ khi không chọn. Tỉnh mặc định HT, địa lý danh mục phụ thuộc, mỗi cấp một Khác nhập tay; nghề nghiệp tùy chọn danh mục có Khác. HN/DN chỉ hiện nếu thiết lập, không Hội nhóm chính/Chưa có cơ sở; CP dropdown.
- Ngày tin Chúa/Báp-têm tùy chọn kể cả mới tin; ngày trống không đồng nghĩa chưa Báp-têm. Bỏ lựa chọn “Chưa khai độc thân”, không ép dữ liệu chưa biết thành độc thân. Ba nhãn chọn đồng thời: Người già neo đơn, Hoàn cảnh khó khăn, Bệnh tật lâu ngày.
- Người thân chưa tin: hồ sơ phụ trong hộ, họ tên, năm sinh, địa chỉ, quan hệ, điện thoại tùy chọn; không là TH chính thức hoặc người sinh hoạt ngoài chỉ vì quan hệ hộ. Quyền riêng và lịch sử, không cộng vào quy mô TH; khai báo số lượng cũ chưa rõ giữ nguyên, không giả danh tính. Thống kê hộ theo mã duy nhất; có người chưa tin và số lượng chưa biết không suy thành 0.
- Hiển thị “Chủ hộ” trong UI theo D-131 nhưng nghĩa vẫn là Người đại diện gia đình D-092. Khi ngưng/qua đời chủ hộ, giao diện gợi/chọn ứng viên và người có quyền xác nhận; không tự suy từ họ tên hoặc chọn người không đủ điều kiện. Không có ứng viên thì Chờ chọn theo D-094. Nếu qua đời, vợ/chồng còn sống có quan hệ đã xác minh được cập nhật Góa bụa cùng sự kiện; không suy diễn khi quan hệ chưa rõ.

### Sổ sự việc Biến động v145 (D-131)
- Danh sách/Tất cả biến động; không Mới tiếp nhận. Nhóm Cầu nguyện tin Chúa, Báp-têm, Dâng con, Thành hôn, Mới chuyển đến, Ngưng sinh hoạt (bao gồm Chuyển Hội Thánh), Về với Chúa. Lưu loại nguồn/lý do Chuyển HT để tra cứu, không đếm hai lần. Hồi phục sinh hoạt cập nhật hồ sơ cũ, không tạo người hoặc trạng thái mới.
- Cầu nguyện tin Chúa: nhập nhiều người, tên/địa lý, người thân một ô tìm realtime, quan hệ; không người hướng dẫn/CP/HN/DN. Ghi nhận chính thức từng người và sự việc, không chỉ lưu nháp.
- Báp-têm: một ô tìm TH theo tên realtime, hiện cha mẹ hoặc Chủ hộ nếu không có cha mẹ, ngày Báp-têm, ghi chú; không “Tín hữu liên quan”, nơi/người thực hiện. Dâng con: Tên con, ngày sinh, giới tính Nam/Nữ, chủ hộ tìm realtime, quan hệ Con/Cháu/Em, kế thừa địa chỉ/CP, ngày dâng con, ghi chú; không thêm trường cha mẹ/nơi dâng/tín hữu liên quan.
- Thành hôn: cô dâu/chú rể độc lập có thể TH trong HT/ngoài HT/người chưa tin; không lựa chọn chưa xác định, không năm sinh người ngoài. Ngày thành hôn, nơi tại HT/nhà thờ khác (search + nhập)/tư gia (lý do), ghi chú. Không tự tạo TH cho người ngoài; thay đổi hộ/hôn nhân chưa đủ căn cứ phải xác nhận, chưa chốt tự động hóa.
- Mới chuyển đến: một người/cả gia đình từ ngoài HT, HT cũ tìm hoặc nhập tay, ngày chung, từng người avatar/tên/quan hệ, xác định chủ hộ, kế thừa như Tín hữu mới, thêm người, một ghi chú cuối; không hình thức tiếp nhận/tín hữu liên quan. Ghi nhận batch hồ sơ + gia đình + sự việc, chống trùng.
- Ngưng sinh hoạt: chỉ chọn TH đang sinh hoạt, tìm realtime, cá nhân/nhiều người/cả hộ; thêm/bỏ đúng người; lý do 6 tháng không nhóm/Chuyển đi/Dứt phép thông công/Lý do khác theo UI (chỉ ghi lý do, không mở quy trình kỷ luật hay tự ngưng sau 6 tháng). Về với Chúa: ngày, người, ghi chú; cập nhật đại diện/vợ chồng như trên. Giữ lịch sử, chức vụ và cảnh báo theo D-038/060; không tự xóa.
- Danh sách theo kỳ, tìm mọi người tham gia, chi tiết sidebar và link hồ sơ, xuất theo quyền. Ghi nhận chính thức phải đồng bộ hồ sơ, danh bạ, thống kê và các đơn vị ngay; giao dịch nguyên tử, ghi ngày sự việc khác ngày ghi nhận, chống lặp.
- APPROVED (D-017): sử dụng hồ sơ Tín Hữu chính thức duy nhất theo [mô hình nguồn thành viên BA-01](#mô-hình-nguồn-thành-viên-d-017).
- APPROVED (D-032/D-033): mỗi Tín Hữu thuộc tối đa một Chi Phái; không thuộc Chi Phái nào thì được Hội Thánh trực tiếp quản lý trong nhóm Ngoài Chi Phái. Mỗi Tín Hữu đang sinh hoạt bắt buộc thuộc một Ban Ngành chính theo độ tuổi để chăm sóc/thăm viếng, nữ có thể tham gia tối đa một Ban Phụ Nữ bổ sung; chỉ tạm chưa phân Ban khi thiếu dữ liệu/cấu hình hoặc chưa xác định được Ban phù hợp, phải cảnh báo xử lý theo [quy tắc quan hệ Chi Phái/Ban Ngành](#quan-hệ-tín-hữu-với-chi-phái-và-ban-ngành-d-032).
- APPROVED (D-020): phân biệt quan hệ trực thuộc (tư cách Tín Hữu chính thức của Hội Thánh) và quan hệ sinh hoạt (tham gia Hội Nhánh hoặc Điểm Nhóm). Hai quan hệ độc lập; tham gia sinh hoạt không tự động thay đổi tư cách Tín Hữu chính thức. Nguồn thành viên chính và người sinh hoạt bổ sung thực hiện theo BA-01.
- APPROVED (D-020/D-035): một người có thể sinh hoạt đồng thời tại nhiều Hội Nhánh và nhiều Điểm Nhóm, không giới hạn số lượng; Hội Nhánh/Điểm Nhóm có thể có người sinh hoạt thuộc Hội Thánh khác do đặc thù địa lý. D-034: không tổ chức Chi Phái/Ban Ngành tại các cơ sở; quan hệ sinh hoạt tại cơ sở không làm thay đổi CP/BN tại Hội Thánh chủ quản; không mặc nhiên truy cập, tìm kiếm, đồng bộ hoặc chỉnh sửa hồ sơ cá nhân Hội Thánh khác (BA-09). Thống kê theo BA-10.
- APPROVED (D-036): nhập thủ công và Excel, trường bắt buộc (gồm địa chỉ), mã Tín Hữu duy nhất, nhận diện/chống trùng và xử lý hồ sơ dùng chung; bổ sung phân loại Tín Hữu mới tin Chúa và ngày cầu nguyện tin Chúa phục vụ chăm sóc. Xem [nguyên tắc nhập/cập nhật hồ sơ](#nhập-liệu-cập-nhật-và-chống-trùng-hồ-sơ-d-036). APPROVED (D-038): [bảo toàn lịch sử](#quản-lý-và-bảo-toàn-lịch-sử-tín-hữu-d-038), Hội Thánh xác nhận kết thúc phân loại mới tin Chúa, cảnh báo chức vụ bị ảnh hưởng. Ngoại lệ phân bổ Ban Ngành đã chốt tại D-049/D-050. APPROVED (D-060): xử lý chức vụ BCS/BTS/CP/BN. APPROVED (D-061): nhân sự phụ trách cơ sở. APPROVED (D-073–D-080): quyền theo BA-09. APPROVED (D-082–D-089): thống kê BA-10. OPEN — bàn giao: luồng chi tiết SRS. Phân bổ/chuyển Chi Phái đã chốt tại D-041/D-045. Nghiệp vụ cơ sở thuộc giai đoạn 1 theo D-022.

### Hồ sơ Tín Hữu (D-029)

**APPROVED:** mỗi Tín Hữu có một hồ sơ chính thức duy nhất trong Hội Thánh theo D-017; các đơn vị sử dụng chung hồ sơ, không nhập lặp thông tin cá nhân. Hồ sơ gồm ba nhóm thông tin gốc theo D-029 và nhóm Gia đình tùy chọn theo D-091:

| Nhóm | Thông tin quản lý |
|---|---|
| Thông tin cá nhân | Họ tên, ảnh, giới tính, ngày sinh, địa chỉ, điện thoại, email, nghề nghiệp tùy chọn, tình trạng hôn nhân, hoàn cảnh đặc biệt |
| Thông tin thuộc linh | Ngày tin Chúa (ngày cầu nguyện tin Chúa), ngày Báp-tem, nơi Báp-tem; phân loại Tín Hữu mới tin Chúa (D-036) |
| Thông tin sinh hoạt | Chi Phái, Ban Ngành, Hội Nhánh, Điểm Nhóm, chức vụ, trạng thái sinh hoạt |
| Thông tin gia đình (D-091/D-092) | Liên kết gia đình, người đại diện gia đình, quan hệ với người đại diện gia đình, khai báo tùy chọn gia đình có người chưa tin Chúa và số lượng dùng chung |

APPROVED (D-131 thay D-030): quản lý nghề nghiệp tùy chọn bằng danh mục theo D-131; các nội dung khác của D-029 giữ nguyên.

Thông tin sinh hoạt và chức vụ lấy từ nghiệp vụ quản lý tương ứng, không nhập lặp trong hồ sơ cá nhân. Giữ nguyên cách ly dữ liệu Hội Thánh, quyền theo phạm vi BA-09, phân biệt tư cách Tín Hữu và quan hệ sinh hoạt theo D-020/D-027. Trường bắt buộc/tùy chọn, mã Tín Hữu, phân loại mới tin Chúa và nguyên tắc nhập/cập nhật/chống trùng theo D-036; định dạng và điều kiện nhập liệu chi tiết thuộc SRS. Quy tắc trạng thái theo D-031/D-037, quan hệ sinh hoạt theo D-035; bảo toàn lịch sử theo D-038.

### Quản lý gia đình (D-091)

**Hiệu lực D-092 (04/12/2026):** thay thuật ngữ cũ “Chủ hộ” bằng **Người đại diện gia đình**; đây là người tin Chúa có hồ sơ Tín Hữu chính thức cùng Hội Thánh, được chọn làm người đại diện trong công tác quản lý gia đình Tín Hữu. Không phải chủ hộ thực tế, chủ hộ pháp lý/hộ khẩu; không bắt buộc là chồng, người lớn tuổi nhất hoặc người đứng tên hộ. Mỗi gia đình có đúng một người đại diện tại một thời điểm, là thành viên liên kết của gia đình, ngoại lệ tạm chờ chọn người đại diện theo D-094. Quan hệ của các thành viên xác định theo người đại diện. Không lập hồ sơ người chưa tin Chúa để làm đại diện; nếu người đứng đầu thực tế chưa tin Chúa thì chọn Tín Hữu trong gia đình. Giữ các phần còn lại của D-091.

**APPROVED — bổ sung BA-02 trong MVP theo D-091/D-092, không tạo phân hệ độc lập.** Mỗi gia đình dùng chung một hồ sơ trong phạm vi Hội Thánh, có mã ổn định, tên, địa chỉ, một người đại diện gia đình tại một thời điểm (ngoại lệ tạm theo D-094) và danh sách thành viên liên kết hồ sơ Tín Hữu hiện có; không giới hạn số thành viên. Khai báo gia đình không bắt buộc. Quan hệ mỗi thành viên với người đại diện gia đình: Người đại diện gia đình, Vợ, Chồng, Con, Cháu, Ông, Bà, Cha, Mẹ, Khác. Từ bất kỳ Tín Hữu nào đã liên kết, truy xuất ngược gia đình, người đại diện gia đình, quan hệ và những hồ sơ liên quan theo quyền, không phải tìm người đại diện gia đình trước. Không nhân bản hồ sơ cá nhân hoặc tự tạo tư cách Tín Hữu, tài khoản, chức vụ hay quan hệ sinh hoạt.

- Chỉ liên kết hồ sơ TH chính thức cùng HT vào danh sách TH của hộ; cho phép hồ sơ phụ người thân chưa tin Chúa theo D-131; không lập hồ sơ Tín Hữu chính thức chỉ vì quan hệ gia đình. Không thay đổi nghiệp vụ người sinh hoạt bên ngoài D-035. Không truy cập chéo Hội Thánh.
- Thông tin gia đình có người chưa tin Chúa là tùy chọn: Có, Không hoặc Chưa khai báo. Khi Có, có thể khai báo số nguyên dương (tùy chọn); Không tương ứng 0; Chưa khai báo hoặc Có nhưng thiếu số lượng không suy diễn số người bằng 0. Lưu một lần tại gia đình, hiển thị trong hồ sơ từng Tín Hữu liên kết theo quyền; cập nhật đồng bộ, không nhập lặp. Không cộng người chưa tin Chúa vào tổng Tín Hữu.
- Tra cứu/danh sách gia đình cấp HT, CP/Ngoài CP, BN, HN/DN dựa trên quan hệ sinh hoạt có hiệu lực của từng thành viên trong phạm vi và bộ lọc tương ứng D-032/D-033/D-035/D-082–D-086; gia đình có thể xuất hiện ở nhiều đơn vị, không phân CP/BN/HN/DN độc lập cho hộ, không tự chuyển các thành viên theo người đại diện gia đình, không tạo CP/BN nội bộ HN/DN. Chuyển CP/BN/Tiễn–Đón hoặc thay đổi quan hệ cơ sở không làm mất liên kết gia đình.
- Cho phép thay người đại diện gia đình, cập nhật quan hệ, tạo gia đình mới/chuyển thành viên khi kết hôn hoặc tách hộ; bảo toàn lịch sử khi thay đổi, ngưng sinh hoạt, qua đời, hợp nhất theo D-038. Không tự xóa hoặc tự đổi tư cách/chức vụ/quyền. **APPROVED D-094:** Mỗi Tín Hữu tối đa một liên kết gia đình hiện hành, có thể chưa liên kết; giữ lịch sử. Khi người đại diện qua đời hoặc mất tư cách TH chính thức cùng HT, ghi nhận sự kiện bình thường, chấm dứt hiệu lực đại diện, cảnh báo người có quyền chọn người thay đủ điều kiện; không tự chọn. Nếu chưa có người thay, giữ hồ sơ gia đình, hiển thị Chờ chọn Người đại diện, thống kê theo các thành viên chính thức liên kết hợp lệ và bộ lọc, không nhân bản, không bỏ cả gia đình chỉ vì thiếu đại diện. Nếu không còn thành viên chính thức liên kết, kết thúc quản lý gia đình hiện hành, giữ lịch sử, không xóa. Ngưng sinh hoạt/chuyển đi nhưng vẫn còn tư cách chính thức không tự mất liên kết hoặc chức danh đại diện chỉ vì trạng thái; việc đổi đại diện do người có quyền xác nhận. Excel nhập TH không tự tạo/gộp gia đình, liên kết thủ công sau nhập. Hợp nhất hồ sơ trùng phải xem trước và xác nhận quan hệ gia đình hợp lệ, xử lý xung đột trước khi lưu, không tự cộng số người chưa tin Chúa, tự chọn đại diện hoặc gộp gia đình. Giữ D-091/D-092, D-038, D-076, D-080/D-082/D-089; ngoại lệ chờ đại diện là ngoại lệ tạm của quy tắc đúng một người đại diện, không phải trạng thái TH mới.
- Phân quyền D-074/D-076/D-080: cấp HT quản lý nguồn theo quyền; đơn vị tra cứu gia đình và hồ sơ thành viên chỉ theo phạm vi/trường/thao tác được phép. Không mở quyền xem hồ sơ người thân ngoài phạm vi, không lộ thông tin qua tìm/chọn, số liệu, xuất hay lịch sử. Quyền xem, sửa, xuất và lịch sử tách theo BA-09; ma trận chi tiết thuộc SRS. Dữ liệu phục vụ chứng đạo/thăm viếng sau MVP, không mở phân hệ mới.

Ví dụ giả lập: gia đình có người chồng chưa tin Chúa, người vợ và hai con là Tín Hữu. Chọn vợ làm Người đại diện gia đình, hai con ghi quan hệ Con; có thể lưu hồ sơ phụ của chồng, không tạo hồ sơ Tín Hữu. Nếu đã khai báo số lượng, thống kê 1 gia đình, 3 Tín Hữu, 1 người chưa tin Chúa. Không phụ thuộc hộ khẩu.

Thống kê xem [BA-10 — Gia đình](#thống-kê-gia-đình-d-091).

### Trạng thái và quá trình sinh hoạt Tín Hữu (D-031)

**APPROVED (D-031/D-037):** chỉ quản lý ba trạng thái Tín Hữu: Đang sinh hoạt, Ngưng sinh hoạt và Qua đời. D-037 thay thế danh mục trạng thái và loại bỏ nghiệp vụ dứt phép thông công của D-031; không tạo trạng thái hoặc loại sự kiện riêng mang tên Sinh hoạt trở lại. Lưu thay đổi trạng thái theo giá trị trước/sau.

| Trạng thái | Ý nghĩa và phân loại |
|---|---|
| Đang sinh hoạt | Tín Hữu đang sinh hoạt tại Hội Thánh. |
| Ngưng sinh hoạt | Chuyển Hội Thánh khác, bỏ sinh hoạt hoặc lý do khác không thuộc Đang sinh hoạt hay Qua đời. |
| Qua đời | Tín Hữu đã qua đời. |

- Khi ngưng sinh hoạt, ghi nhận ngày bắt đầu ngưng sinh hoạt, nguyên nhân và trường Ghi chú (văn bản tự do, không bắt buộc) để mô tả thông tin cụ thể. Ghi nhận ngày hiệu lực khi thay đổi trạng thái hoặc nguyên nhân; bảo toàn lịch sử khi cập nhật, không tạo trạng thái mới chỉ vì đổi nguyên nhân.
- Không triển khai nghiệp vụ dứt phép thông công, khôi phục phép thông công hoặc cấu hình thời hạn/cảnh báo phục vụ xét dứt phép thông công. Khi ngưng sinh hoạt, vẫn ghi nhận ngày, nguyên nhân và ghi chú theo quy tắc trên. Không thay thế bằng quy trình kỷ luật mới.
- Cho phép ghi nhận việc tiếp nhận/chuyển đến; nếu Tín Hữu ngưng sinh hoạt tiếp tục sinh hoạt, cập nhật trực tiếp từ Ngưng sinh hoạt sang Đang sinh hoạt trên hồ sơ cũ, giữ lịch sử, không tạo hồ sơ chính thức trùng hoặc loại sự kiện riêng.
- Không xóa hồ sơ chỉ vì thay đổi trạng thái; bảo toàn lịch sử sinh hoạt, Chi Phái, Ban Ngành, chức vụ, nguyên nhân và ghi chú. Cho phép lọc danh sách Tín Hữu theo trạng thái. Không xây dựng quy trình xét duyệt chuyển đến/chuyển đi phức tạp trong MVP.
- Giữ phân biệt quan hệ trực thuộc và sinh hoạt cơ sở theo D-020; không tự suy diễn trạng thái sinh hoạt là cơ chế thay đổi tư cách Tín Hữu chính thức hoặc quyền truy cập. Tiêu chí thống kê từng trạng thái theo D-083/D-086. Quyền xem/sửa thông tin trạng thái, nguyên nhân và ghi chú thuộc BA-09, tuân thủ cách ly dữ liệu Hội Thánh.

**APPROVED (D-032/D-035):** tác động trạng thái đối với danh sách thành viên đang sinh hoạt của Chi Phái/Ban Ngành và quan hệ sinh hoạt Hội Nhánh/Điểm Nhóm theo các mục dưới. **APPROVED (D-038):** cảnh báo quản trị viên khi người đang đảm nhiệm chức vụ chuyển Ngưng sinh hoạt hoặc Qua đời. **APPROVED:** ngoại lệ phân bổ Ban Ngành theo D-049/D-050. **APPROVED (D-060):** xử lý chức vụ BCS/BTS/CP/BN. **APPROVED (D-061):** nhân sự phụ trách cơ sở; quyền chi tiết BA-09. Phân bổ/chuyển Chi Phái theo D-041/D-045; các điều kiện, luồng xử lý, thời điểm thông báo và tiêu chí kiểm chứng chi tiết thuộc SRS. Không tự động thay đổi quan hệ/chức vụ, quyền hay số liệu thống kê theo các quy tắc chưa duyệt.

### Quan hệ Tín Hữu với Chi Phái và Ban Ngành (D-032)

**APPROVED:** áp dụng đối với quan hệ Chi Phái/Ban Ngành của Tín Hữu chính thức tại Hội Thánh. Dùng hồ sơ chung theo D-017, không tạo hồ sơ cá nhân riêng cho từng đơn vị.

| Đơn vị | Số lượng tham gia | Phân bổ |
|---|---|---|
| Chi Phái | Không hoặc một (D-033) | Theo địa bàn sinh sống; không thuộc Chi Phái thì tự động thuộc nhóm phân loại Ngoài Chi Phái. |
| Ban Ngành chính | Bắt buộc một đối với Tín Hữu đang sinh hoạt (D-033); chỉ tạm chưa phân bổ khi có ngoại lệ cần xử lý | Tự động theo độ tuổi và cấu hình Ban phân theo tuổi đã duyệt tại BA-04. |
| Ban Phụ Nữ bổ sung | Tối đa một, không bắt buộc | Đối với Tín Hữu nữ; bổ sung/kết thúc quan hệ thành viên khi tham gia/ngưng tham gia. |

- APPROVED (D-033): Ban Ngành chính là đơn vị quản lý, thăm viếng và chăm sóc Tín Hữu theo độ tuổi; việc không thường xuyên tham gia các buổi sinh hoạt của Ban không phải lý do để không thuộc Ban. Các khoảng tuổi của Ban chính phải bao phủ mọi độ tuổi, không bỏ sót hoặc chồng lấn; tên Ban và mốc tuổi do Hội Thánh cấu hình, không hardcode. Khi thêm hồ sơ Tín Hữu đang sinh hoạt, tự xác định Ban phù hợp theo ngày sinh và cấu hình; giữ cơ chế Tiễn–Đón khi chuyển Ban. Thiếu ngày sinh, cấu hình chưa đầy đủ hoặc không xác định được Ban phù hợp (khoảng tuổi thiếu/chồng lấn) là ngoại lệ tạm thời: cảnh báo quản trị viên xử lý, không tự gán sai Ban, không chấp nhận chưa phân Ban như lựa chọn lâu dài. Không tạo đơn vị mẫu để ép phân bổ, không bắt buộc thành lập Ban Phụ Nữ.
- APPROVED (D-033): Ngoài Chi Phái là nhóm phân loại dữ liệu mặc định, tự động tập hợp Tín Hữu không thuộc Chi Phái nào, có danh sách và thống kê, do Hội Thánh quản lý trực tiếp. Không phải Chi Phái thực sự, không có Ban Điều Hành hoặc quỹ tài chính độc lập, không tạo thêm đơn vị tổ chức/tenant. Khi được phân vào Chi Phái thì tự ra khỏi nhóm; khi rời Chi Phái mà chưa thuộc Chi Phái khác thì tự trở về nhóm; bảo toàn lịch sử. Người Ngoài Chi Phái vẫn phải thuộc Ban chính theo quy tắc tuổi nói trên. Phân loại này không tạo cơ cấu mẫu, không thay đổi tư cách Tín Hữu hoặc trạng thái sinh hoạt.
- Khi thay đổi địa chỉ, cho phép người có quyền chuyển Chi Phái phù hợp; không tự động phân hoặc chuyển Chi Phái theo địa chỉ (D-041). Chuyển Ban theo tuổi tuân thủ cơ chế Tiễn–Đón đã duyệt, không chuyển ngay vào ngày sinh nhật. Chuyển Chi Phái không ảnh hưởng Ban Ngành và ngược lại; giữ quan hệ Ban Phụ Nữ bổ sung khi chuyển Ban chính. Bảo toàn lịch sử đơn vị cũ.
- Danh sách thành viên đang sinh hoạt của Chi Phái/Ban Ngành chỉ gồm Tín Hữu ở trạng thái Đang sinh hoạt có quan hệ thành viên tương ứng. Khi Ngưng sinh hoạt hoặc Qua đời, không hiển thị trong danh sách đang sinh hoạt; không xóa hồ sơ, quan hệ và lịch sử trước đó. Khi chuyển từ Ngưng sinh hoạt sang Đang sinh hoạt, sử dụng hồ sơ cũ và xác định Ban Ngành chính phù hợp tại thời điểm chuyển theo cấu hình; Chi Phái có thể không có, khi đó thuộc Ngoài Chi Phái theo D-033.
- Cảnh báo nếu chuyển Ban hoặc thay đổi trạng thái ảnh hưởng chức vụ đang đảm nhiệm; không tự quyết chấm dứt/khôi phục chức vụ hoặc quyền. Quy trình xử lý chức vụ và quyền thuộc BA-06/09. Phân biệt danh sách đang sinh hoạt với lịch sử, không suy diễn tiêu chí tổng số Tín Hữu chính thức (BA-10).

Phân bổ và chuyển Chi Phái theo [D-041 tại BA-03](#phân-bổ-và-chuyển-tín-hữu-giữa-các-chi-phái-d-041); cấu hình tuổi, phân bổ nhóm/Ban con và ngoại lệ theo [D-049 tại BA-04](#cấu-hình-độ-tuổi-và-phân-bổ-tín-hữu-d-049), Tiễn–Đón theo [D-050](#cơ-chế-tiễnđón-tự-động-d-050); quyền quản lý thuộc BA-09. Hội Nhánh/Điểm Nhóm không có Chi Phái/Ban Ngành nội bộ theo D-034; giữ quan hệ CP/BN tại Hội Thánh chủ quản độc lập với quan hệ sinh hoạt cơ sở theo D-020. Chi tiết lưu lịch sử, thời điểm cập nhật quan hệ và điều kiện phân bổ thuộc SRS sau khi đủ nghiệp vụ.

### Quan hệ sinh hoạt tại Hội Nhánh và Điểm Nhóm (D-035)

**APPROVED:** giữ phạm vi đơn giản theo D-020/D-034. Cơ sở quản lý danh sách người sinh hoạt từ hai nguồn: Tín Hữu chính thức của Hội Thánh chủ quản (tái sử dụng hồ sơ hiện có) và người sinh hoạt bên ngoài (thuộc Hội Thánh khác hoặc chưa thuộc Hội Thánh nào). Người bên ngoài không tự động trở thành Tín Hữu chính thức.

#### Hồ sơ người sinh hoạt bên ngoài

| Thông tin | Yêu cầu |
|---|---|
| Họ và tên | Bắt buộc |
| Hình ảnh | Không bắt buộc |
| Giới tính | Không bắt buộc |
| Ngày sinh | Không bắt buộc |
| Địa chỉ | Không bắt buộc |
| Số điện thoại | Không bắt buộc |
| Hội Thánh trực thuộc | Ghi nhận nếu có |
| Ghi chú | Không bắt buộc |

- Dùng một hồ sơ bổ sung cho cùng một người trong phạm vi Hội Thánh chủ quản, kể cả khi sinh hoạt ở nhiều cơ sở; không nhập lại thông tin cá nhân theo từng cơ sở. Không truy cập, tìm kiếm, lấy, đồng bộ hoặc sửa hồ sơ ở Hội Thánh khác chỉ vì có quan hệ sinh hoạt, kể cả Hội Thánh khác sử dụng ECHURCH.SPACE.
- Khi người bên ngoài được Hội Thánh tiếp nhận làm Tín Hữu chính thức, cho phép chuyển đổi hồ sơ hiện có, bổ sung thông tin theo D-029/D-030, bảo toàn lịch sử và quan hệ sinh hoạt; không tự động chuyển đổi do tham gia sinh hoạt, không tạo hồ sơ chính thức trùng. Khi đã là Tín Hữu chính thức đang sinh hoạt, áp dụng CP/BN theo D-032/D-033.

#### Quan hệ và trạng thái sinh hoạt tại cơ sở

Không giới hạn số lượng Hội Nhánh hoặc Điểm Nhóm mà một người được tham gia đồng thời. Mỗi cơ sở quản lý quan hệ sinh hoạt riêng, không tạo hồ sơ cá nhân riêng và không tự thay đổi Chi Phái, Ban Ngành hoặc tư cách Tín Hữu chính thức tại Hội Thánh chủ quản. Không có CP/BN nội bộ tại cơ sở (D-034).

| Trạng thái tại cơ sở | Ý nghĩa |
|---|---|
| Đang sinh hoạt | Đang tham gia sinh hoạt tại đơn vị |
| Ngưng sinh hoạt | Không còn sinh hoạt tại đơn vị |

Ghi nhận ngày bắt đầu sinh hoạt, ngày ngưng sinh hoạt và ghi chú nếu có cho từng quan hệ; trạng thái tại cơ sở độc lập với ba trạng thái Tín Hữu chính thức tại Hội Thánh (D-037).

| Trường hợp | Cách xử lý |
|---|---|
| Ngưng sinh hoạt tại một cơ sở | Không ảnh hưởng trạng thái tại cơ sở khác hoặc tự thay đổi trạng thái Tín Hữu tại Hội Thánh. |
| Chuyển từ Ngưng sinh hoạt sang Đang sinh hoạt tại cơ sở | Dùng hồ sơ cũ, bảo toàn lịch sử sinh hoạt tại cơ sở; không tạo trạng thái hoặc loại sự kiện riêng. |
| Chuyển Hội Thánh khác | Có thể tiếp tục sinh hoạt với tư cách người bên ngoài khi phù hợp thực tế; giữ hồ sơ và lịch sử Tín Hữu trước đây, không tự xóa hoặc tạo hồ sơ trùng. |
| Qua đời | Loại khỏi danh sách đang sinh hoạt của tất cả cơ sở thuộc cùng Hội Thánh khi đã ghi nhận qua đời; bảo toàn hồ sơ và lịch sử. |

Không xóa hồ sơ chỉ vì kết thúc sinh hoạt. Người phụ trách cơ sở chỉ được truy cập thông tin trong phạm vi quyền đã cấp (BA-09). Thống kê từng cơ sở theo danh sách người đang sinh hoạt, phân biệt Tín Hữu chính thức của Hội Thánh chủ quản và người bên ngoài; không cộng người ngoài vào tổng Tín Hữu chính thức, không đếm trùng người chính thức do tham gia nhiều cơ sở (BA-10). Người đã chuyển Hội Thánh khác nếu tiếp tục sinh hoạt với tư cách người ngoài được thống kê theo tư cách này, không tính thêm như Tín Hữu chính thức đang sinh hoạt của Hội Thánh chủ quản.

**APPROVED (D-036):** nhận diện/chống trùng và tái sử dụng hồ sơ chính thức, hồ sơ bổ sung, hồ sơ phục vụ Mục vụ theo mục dưới. **APPROVED (D-038):** bảo toàn lịch sử theo mục tương ứng. **APPROVED (D-061):** nhân sự phụ trách cơ sở. **APPROVED (D-086):** tiêu chí thống kê cơ sở và tổng hợp cấp HT. **APPROVED (D-076):** quyền xem/sửa hồ sơ. Điều kiện chuyển đổi hồ sơ, định dạng trường và luồng chức năng chi tiết thuộc SRS. Không tự động chuyển tư cách hoặc cấp quyền, không mở rộng phạm vi cơ sở ngoài D-034.

**Bổ sung D-091:** HN/DN tra cứu gia đình qua Tín Hữu liên kết đang thuộc phạm vi, không tạo CP/BN nội bộ, không tự tiếp nhận người ngoài thành Tín Hữu; xem [Quản lý gia đình](#quản-lý-gia-đình-d-091).

### Nhập liệu, cập nhật và chống trùng hồ sơ (D-036)

**APPROVED:** một người chỉ có một hồ sơ cá nhân trong phạm vi Hội Thánh chủ quản, dùng chung cho Tín Hữu chính thức, người sinh hoạt bên ngoài và người phục vụ Mục vụ. Không nhân bản hồ sơ vì quan hệ sinh hoạt hoặc chức vụ. Giữ phân biệt tư cách Tín Hữu, quan hệ sinh hoạt và phục vụ theo D-017/D-020/D-027/D-035.

#### Phương thức nhập và trường thông tin Tín Hữu

- MVP hỗ trợ nhập thủ công từng Tín Hữu và nhập hàng loạt danh sách Tín Hữu từ Excel. Có file mẫu, kiểm tra dữ liệu, hiển thị kết quả trước khi xác nhận nhập chính thức; chỉ rõ dòng lỗi, dòng nghi trùng để người có quyền xử lý. Không tự ghi đè hoặc hợp nhất hồ sơ dựa vào kết quả đối chiếu. Chi Phái là thông tin không bắt buộc khi nhập, áp dụng quy tắc chọn Chi Phái và đối chiếu tên trong Excel theo D-041.
- Trường bắt buộc áp dụng thống nhất khi nhập thủ công và nhập Excel; dữ liệu không hợp lệ hoặc thiếu trường bắt buộc phải được xử lý trước khi nhập chính thức.

| Thông tin | Yêu cầu |
|---|---|
| Họ và tên | Bắt buộc |
| Giới tính | Bắt buộc |
| Địa chỉ | Bắt buộc, phục vụ quản lý địa bàn và thăm viếng/chăm sóc |
| Ngày sinh | Cần bổ sung đầy đủ; cho phép tạm thiếu, cảnh báo xử lý theo D-033 |
| Trạng thái sinh hoạt | Bắt buộc; mặc định Đang sinh hoạt khi tiếp nhận mới, không ghi đè trạng thái đã biết |
| Hình ảnh, số điện thoại, email, tình trạng hôn nhân | Không bắt buộc |
| Ngày tin Chúa, ngày Báp-tem, nơi Báp-tem | Không bắt buộc thông thường; ngày cầu nguyện tin Chúa cần ghi nhận đối với Tín Hữu mới tin Chúa |

Khi người bên ngoài được tiếp nhận làm Tín Hữu chính thức, bổ sung trường bắt buộc theo bảng. Địa chỉ bắt buộc đối với hồ sơ Tín Hữu, bao gồm Tín Hữu mới tin Chúa; không tự mở rộng yêu cầu này sang hồ sơ người sinh hoạt bên ngoài theo D-035 hoặc hồ sơ phục vụ Mục vụ ngoài danh sách Tín Hữu theo D-027.

#### Phân loại Tín Hữu mới tin Chúa

- Bổ sung loại hình **Tín Hữu mới tin Chúa** trong quản lý Tín Hữu, nhận diện được trên danh sách để thuận tiện thăm viếng, chăm sóc; ghi nhận ngày cầu nguyện tin Chúa (sử dụng thông tin Ngày tin Chúa đã có theo D-029, không nhập trùng một sự kiện).
- Đây là phân loại thuộc linh trên hồ sơ, không thay thế ba trạng thái sinh hoạt D-037 và không tạo hồ sơ riêng hoặc tự thay đổi tư cách thành viên. Giữ nguyên nguyên tắc CP/BN đối với Tín Hữu chính thức đang sinh hoạt theo D-033.
- Dữ liệu phân loại, ngày cầu nguyện tin Chúa, địa chỉ và thông tin liên hệ làm đầu vào cho phân hệ Thăm viếng và Chăm sóc tích hợp sau này; hiện chỉ quản lý dữ liệu nguồn và nhận diện nhóm, chưa triển khai phân hệ riêng trong MVP. Quyền xem thông tin theo BA-09.
- APPROVED (D-038): Hội Thánh chủ động xác nhận kết thúc phân loại Tín Hữu mới tin Chúa; không tự chuyển theo thời gian hoặc khi Báp-tem. Giữ ngày cầu nguyện tin Chúa và lịch sử thuộc linh khi chuyển phân loại. APPROVED (D-083–D-085): tiêu chí thống kê. OPEN — bàn giao: nghiệp vụ/lộ trình Thăm viếng và Chăm sóc sau MVP, luồng thao tác chi tiết SRS.

#### Mã định danh và xử lý trùng lặp

- Hệ thống tự cấp mã Tín Hữu duy nhất khi tạo hồ sơ Tín Hữu trong phạm vi Hội Thánh, ổn định khi đổi tên, chuyển đơn vị hoặc thay đổi trạng thái sinh hoạt. Không dùng số điện thoại hoặc CCCD làm mã định danh. Định dạng/cơ chế kỹ thuật chờ SRS/ARCHITECTURE.
- Trước khi tạo hồ sơ, đối chiếu hồ sơ hiện có trong cùng Hội Thánh, gồm hồ sơ chính thức, hồ sơ bổ sung và hồ sơ phục vụ Mục vụ, kể cả hồ sơ ngưng sinh hoạt. Không tìm kiếm dữ liệu Hội Thánh khác.

| Dấu hiệu | Xử lý |
|---|---|
| Trùng họ tên và ngày sinh | Cảnh báo nghi trùng |
| Trùng số điện thoại | Cảnh báo để kiểm tra |
| Trùng họ tên và địa chỉ | Cảnh báo để kiểm tra |
| Trùng họ tên | Gợi ý hồ sơ có khả năng trùng |
| Không phát hiện trùng | Cho phép tạo nếu dữ liệu hợp lệ |

Cảnh báo không phải kết luận cùng một người. Người có quyền xác minh, dùng hồ sơ hiện có nếu cùng người; nếu là hai người khác nhau thì cho phép tạo hồ sơ. Không tự động hợp nhất do trùng tên, ngày sinh, địa chỉ hoặc dùng chung điện thoại.

- Tái sử dụng hồ sơ cũ khi chuyển từ Ngưng sinh hoạt sang Đang sinh hoạt; chuyển đổi hồ sơ bổ sung khi được tiếp nhận làm Tín Hữu chính thức; tái sử dụng hồ sơ khi đảm nhiệm Mục vụ hoặc khi nhân sự Mục vụ tham gia HN/DN.
- Nếu đã có hai hồ sơ của cùng một người, cho phép người có quyền hợp nhất sau xác minh, giữ thông tin cần thiết, quan hệ thành viên, chức vụ và lịch sử; không tự động hợp nhất, không làm sai lệch thống kê. Giữ mã hồ sơ chính và toàn bộ lịch sử nghiệp vụ hợp lệ theo D-038; chi tiết giải quyết dữ liệu mâu thuẫn, truy xuất mã cũ và luồng hợp nhất thuộc SRS.
- Cập nhật thông tin cá nhân tại nguồn dùng chung; mọi đơn vị sử dụng hồ sơ phản ánh dữ liệu mới trong phạm vi quyền. Không nhập lặp thông tin; không tự thay đổi CP/BN/chức vụ/trạng thái ngoài quy tắc đã duyệt.
- Chỉ cho phép người có quyền xóa hồ sơ nhập nhầm chưa phát sinh dữ liệu nghiệp vụ liên quan. Hồ sơ đã có lịch sử không xóa thông thường; sử dụng trạng thái hoặc hợp nhất khi trùng. Bảo toàn lịch sử theo D-038, chi tiết quyền tại BA-09; giữ nguyên cách ly Hội Thánh. Không suy diễn quyền xóa lịch sử hay quyền truy cập dữ liệu khác Hội Thánh.

### Quản lý và bảo toàn lịch sử Tín Hữu (D-038)

**APPROVED:** ghi nhận lịch sử tự động từ nghiệp vụ nguồn, không nhập lại và không xây dựng phân hệ lịch sử độc lập.

| Nhóm lịch sử | Nội dung |
|---|---|
| Cá nhân | Thay đổi thông tin hồ sơ |
| Thuộc linh | Ngày cầu nguyện tin Chúa, Báp-tem, thay đổi phân loại Tín Hữu |
| Trạng thái | Đang sinh hoạt, Ngưng sinh hoạt, Qua đời; thay đổi trước/sau, giữ nguyên nhân và ghi chú lý do ngưng sinh hoạt |
| Chi Phái | Tham gia, chuyển Chi Phái, chuyển ra/vào Ngoài Chi Phái |
| Ban Ngành | Tham gia, chuyển Ban, Tiễn–Đón |
| Hội Nhánh, Điểm Nhóm | Quá trình sinh hoạt riêng tại từng đơn vị |
| Chức vụ | Quá trình đảm nhiệm chức vụ, gồm Mục vụ theo D-027 |
| Hồ sơ | Tiếp nhận, chuyển đổi, hợp nhất hồ sơ |

- Tự động ghi nhận thông tin trước/sau, ngày hiệu lực, người cập nhật hoặc hệ thống thực hiện, thời điểm cập nhật. Phân biệt ngày hiệu lực nghiệp vụ và thời điểm cập nhật; không tạo sự kiện riêng Sinh hoạt trở lại hoặc dứt phép thông công (D-037).
- Giữ mã Tín Hữu khi thay đổi thông tin/trạng thái/đơn vị. Khi hợp nhất có xác minh và xác nhận của người có quyền, giữ mã hồ sơ chính và toàn bộ lịch sử nghiệp vụ hợp lệ, quan hệ, chức vụ; không tự hợp nhất, không đếm trùng. Xử lý mâu thuẫn, truy xuất mã cũ và luồng chi tiết thuộc SRS.
- Không xóa lịch sử chỉ vì Ngưng sinh hoạt, Qua đời, kết thúc quan hệ hay đổi phân loại. Hội Thánh xác nhận kết thúc phân loại mới tin Chúa, không tự chuyển theo thời gian/Báp-tem; giữ ngày cầu nguyện tin Chúa trong lịch sử theo nghiệp vụ thông thường. Giữ ghi chú lý do ngưng sinh hoạt theo D-031/D-037 (văn bản tự do, không bắt buộc).
- Cảnh báo quản trị viên khi người đang có chức vụ chuyển Ngưng sinh hoạt hoặc Qua đời; không tự chấm dứt chức vụ hoặc cấp/thu hồi quyền theo quy tắc chưa duyệt. Giữ cảnh báo chuyển Ban; xử lý chức vụ/quyền bàn giao BA-06/09.
- Chỉ người có quyền tương ứng xem lịch sử, thông tin nhạy cảm; giữ cách ly Hội Thánh. Lịch sử và nhật ký thay đổi lấy từ nghiệp vụ nguồn. Chi tiết lưu trữ, hiển thị, sửa sai, kiểm chứng thuộc SRS/ARCHITECTURE, quyền thuộc BA-09. Bảo toàn lịch sử nghiệp vụ không loại trừ yêu cầu bảo vệ dữ liệu.

**Bàn giao BA-02:** sáu nhóm nghiệp vụ đã được duyệt. Nội dung địa bàn/chuyển CP đã được tiếp nhận và chốt tại D-040/D-041/D-045 (BA-03); cấu hình tuổi, Ban con, ngoại lệ và Tiễn–Đón đã được tiếp nhận tại D-048/D-049/D-050; danh sách Ban viên phục vụ chăm sóc người Ngưng sinh hoạt đã chốt theo [D-051](#quản-lý-danh-sách-ban-viên-d-051); điều hành/chức vụ/nhân sự phụ trách đã tiếp nhận tại BA-06 theo D-057–D-062; quyền xem/sửa/nhập/hợp nhất/xóa và lịch sử đã chốt D-076/D-080; tiêu chí thống kê đã chốt D-083–D-086; OPEN: đặc tả/thiết kế (SRS/ARCHITECTURE). Không mở phân hệ Thăm viếng và Chăm sóc trong MVP; tích hợp sau MVP theo D-036. Nghiệm thu BA-02 không đồng nghĩa nghiệm thu các task phụ thuộc.

## BA-03 — Chi Phái

### Chuẩn Chi Phái v145 (D-125/D-128/D-132)
- Thẻ chọn đơn vị tối đa 7/hàng; Thêm Chi phái. KPI tổng CP, % và số TH ngoài CP, số gia đình ngoài CP, CP thiếu BĐH. Chi tiết hai cột: 6 KPI TH/gia đình/đang/ngưng/đã/chưa Báp-têm; thông tin tên, trưởng, khu vực, nơi/lịch sinh hoạt, liên hệ từ nguồn; chỉnh thông tin đúng quyền. Tình trạng, thuộc linh, đức tin hộ, hoàn cảnh đặc biệt, Tân TH; BĐH và lịch sinh hoạt cạnh nhau, biến động 5 mới nhất, công việc; danh bạ Cá nhân/Gia đình lọc/xuất.
- Đặc trách tối đa một người/CP từ BCS đương nhiệm toàn HT, nguồn nhiệm kỳ Chấp sự, ngày phân công thực tế; hết hiệu lực khi nguồn kết thúc, không tự tái phân công. BĐH do CP bầu, nhiệm kỳ riêng ngày bầu cử/bắt đầu và lịch sử; nguồn thành viên CP, cấu hình chức danh, không bầu trực tuyến.
- Chuyển CP ghi quan hệ nguồn nguyên tử, kết thúc quan hệ cũ, tạo mới, loại khỏi tổng hiện hành cũ, không tự chuyển cả hộ/hủy BN, trạng thái, quyền hay quỹ. Lịch sử care theo CP ngay trước ngưng; không tính vào tổng active.
- APPROVED (D-025): Chi Phái quản lý Tín Hữu theo vị trí địa lý; Hội Thánh xác định các địa bàn và thành lập Chi Phái theo [BA-01](#thành-lập-đơn-vị-trực-thuộc-d-025). Danh sách Tín Hữu, Ban Điều Hành và tài chính độc lập theo BA-01/06/07. Quan hệ Tín Hữu (tối đa một Chi Phái, nhóm Ngoài Chi Phái do Hội Thánh trực tiếp quản lý, không phải đơn vị tổ chức), danh sách và thống kê theo [D-032/D-033](#quan-hệ-tín-hữu-với-chi-phái-và-ban-ngành-d-032). Hồ sơ tối giản theo D-040; phân bổ/chuyển Chi Phái theo D-041; quản lý danh sách và Ngoài Chi Phái theo D-042. Cơ cấu chức danh Ban Điều Hành theo D-043; phạm vi tài chính và thống kê theo D-044. Thay đổi/ngừng hoạt động và bảo toàn lịch sử theo D-045. Quản lý nhân sự cơ bản Ban Điều Hành theo D-046; các nội dung điều hành/tài chính/quyền/thống kê đã tiếp nhận tại BA-06/07/09/10; xem báo cáo BA-03 và D-084, D-087–D-089.
- APPROVED (D-034): Chi Phái chỉ tổ chức tại Hội Thánh chủ quản, không tổ chức trong Hội Nhánh/Điểm Nhóm; sinh hoạt tại cơ sở không tự thay đổi quan hệ Chi Phái của Tín Hữu. Giữ D-032/D-033, bao gồm Ngoài Chi Phái.

### Hồ sơ Chi Phái (D-040)

**APPROVED:** chỉ cần nhập tên Chi Phái (bắt buộc) khi thành lập hoặc cập nhật thông tin Chi Phái. Không yêu cầu trường phạm vi địa bàn, ngày thành lập, giới thiệu, hình ảnh hoặc trường trạng thái hoạt động trong hồ sơ nhập liệu. Hội Thánh tự tổ chức Chi Phái theo địa lý thực tế (D-025), không quản lý địa bàn bằng trường riêng, không tự phân Tín Hữu theo địa chỉ. Giữ nguyên quy tắc thành lập linh hoạt, nguồn thành viên, Ban Điều Hành, tài chính độc lập, thống kê và bảo toàn lịch sử. Việc ngừng hoạt động theo D-026/D-045 vẫn là nghiệp vụ quản lý đơn vị, không phải trường cần nhập trong hồ sơ. Không mở rộng thay đổi hồ sơ sang các loại đơn vị khác.

### Phân bổ và chuyển Tín Hữu giữa các Chi Phái (D-041)

**APPROVED:** phân bổ thủ công theo nhu cầu thực tế của Hội Thánh, không tạo lại hồ sơ Tín Hữu và không tự động phân hoặc chuyển Chi Phái theo địa chỉ. Sử dụng danh sách Tín Hữu chính thức của cùng Hội Thánh, mỗi người tối đa một Chi Phái (D-033).

- Từ hồ sơ Tín Hữu: cho phép chọn Chi Phái khi thêm hoặc chỉnh sửa hồ sơ. Chi Phái không bắt buộc.
- Từ Chi Phái: chọn một hoặc nhiều Tín Hữu từ danh sách hiện có để bổ sung; hỗ trợ chuyển từng người hoặc nhiều người cùng lúc giữa các Chi Phái, hoặc ra nhóm Ngoài Chi Phái. Người có quyền thực hiện trực tiếp, không cần quy trình gửi yêu cầu/xét duyệt riêng. Nếu người được chọn đã thuộc Chi Phái khác, cảnh báo và xác nhận chuyển trước khi cập nhật; không để một người đồng thời thuộc hai Chi Phái.
- Khi nhập mới Tín Hữu từ Excel theo D-036, cho phép nhập tên Chi Phái đang hoạt động đã tồn tại trong cùng Hội Thánh (không chọn Chi Phái đã ngừng hoạt động theo D-045); để trống thì thuộc Ngoài Chi Phái. Tên không hợp lệ phải được cảnh báo để kiểm tra trước khi nhập chính thức; không tự tạo Chi Phái từ tên nhập sai hoặc tự ghi đè hồ sơ hiện có. Giữ bước xem trước, xác minh và chống trùng D-036. Chi tiết đối chiếu tên/luồng xử lý lỗi thuộc SRS.
- Khi thay đổi địa chỉ, không tự chuyển Chi Phái. Khi chuyển Chi Phái, tự cập nhật danh sách đơn vị cũ/mới và nhóm Ngoài Chi Phái theo D-033; giữ nguyên Ban Ngành, trạng thái Tín Hữu và quan hệ sinh hoạt cơ sở. Ngưng sinh hoạt hoặc Qua đời không xuất hiện trong danh sách đang sinh hoạt, nhưng giữ hồ sơ, quan hệ và lịch sử.
- Cảnh báo quản trị viên nếu chuyển Tín Hữu đang giữ chức vụ tại Chi Phái cũ; không tự thay đổi chức vụ/quyền, xử lý chi tiết thuộc BA-06/09.
- Tự lưu Chi Phái cũ/mới, ngày hiệu lực, người thực hiện và thời điểm cập nhật theo D-038; không nhập lại lịch sử. Phân quyền thực hiện, điều kiện chuyển và kiểm chứng chi tiết thuộc BA-09/SRS. Giữ cách ly Hội Thánh và không chuyển quỹ khi chuyển thành viên.

### Quản lý danh sách Tín Hữu và Ngoài Chi Phái (D-042)

**APPROVED:** sử dụng chung chức năng quản lý danh sách Tín Hữu cho các Chi Phái và nhóm Ngoài Chi Phái, lấy dữ liệu từ hồ sơ và quan hệ hiện có trong cùng Hội Thánh, không nhập lại thông tin hoặc tạo hai phân hệ riêng.

- Thông tin hiển thị cơ bản: họ và tên, giới tính, tuổi (từ ngày sinh nếu có), địa chỉ, số điện thoại, Ban Ngành, chức vụ nếu có. Tất cả lấy từ dữ liệu nguồn, hiển thị theo phạm vi quyền; không tự mở rộng quyền xem hồ sơ hoặc nhập thêm trường cá nhân.
- Hỗ trợ tìm kiếm Tín Hữu; lọc theo giới tính, độ tuổi, Ban Ngành, trạng thái sinh hoạt và phân loại mới tin Chúa; xem hồ sơ theo quyền; thêm/chuyển Tín Hữu theo D-041; xuất danh sách Excel theo phạm vi quyền. Chi tiết trường, bộ lọc, quyền xem/xuất và luồng thao tác thuộc SRS/BA-09.
- Mặc định hiển thị danh sách Đang sinh hoạt. Người Ngưng sinh hoạt và Qua đời vẫn tra cứu được qua bộ lọc trạng thái phù hợp trong phạm vi quyền và quan hệ tương ứng; không xóa hồ sơ, quan hệ hay lịch sử. Giữ đúng ba trạng thái D-037, phân biệt quan hệ hiện hành với lịch sử D-038.
- Ngoài Chi Phái là nhóm phân loại tự động theo D-033, do Hội Thánh trực tiếp quản lý, dùng chung danh sách, thống kê và chức năng phân bổ/chuyển với Chi Phái; không phải Chi Phái thực sự, không có Ban Điều Hành hoặc tài chính riêng, không tính vào số lượng Chi Phái. Tự cập nhật khi Tín Hữu vào/rời Chi Phái, giữ Ban Ngành và lịch sử.
- Thống kê số Tín Hữu đang sinh hoạt theo từng Chi Phái và Ngoài Chi Phái từ danh sách tương ứng; tổng theo các nhóm này không đếm trùng vì mỗi người tối đa một Chi Phái. Không đồng nhất tổng đang sinh hoạt với tổng Tín Hữu chính thức theo mọi trạng thái; các chỉ số và tiêu chí thống kê theo D-084. Không phê duyệt thêm phân hệ thăm viếng hoặc mở rộng phạm vi dữ liệu cá nhân.

**Bổ sung D-091:** truy xuất gia đình theo thành viên CP/Ngoài CP, không tự gán CP theo người đại diện gia đình; xem [BA-02](#quản-lý-gia-đình-d-091).

### Cơ cấu chức danh Ban Điều Hành Chi Phái (D-043)

**APPROVED (D-043, làm rõ D-062):** Ban Điều Hành Chi Phái thông thường có hai người: **Trưởng Chi Phái** và **Thủ quỹ** (hai chức danh cơ bản theo D-043). Hội Thánh có thể bổ sung chức danh và nhân sự theo tình hình từng CP; không áp đặt số người tối thiểu hoặc tối đa, không bắt buộc bổ nhiệm đủ hai người. Giữ giới hạn từng chức danh và kiêm nhiệm theo D-060.

- Hai chức danh cơ bản có sẵn trong cơ cấu Ban Điều Hành; có thể để trống khi thành lập hoặc chưa bổ nhiệm, giữ D-025. Số người từng chức danh và kiêm nhiệm theo D-060; không mặc nhiên cấp quyền từ chức danh. Số hai người là cơ cấu thường gặp, không phải giới hạn hệ thống.
- Giữ nguồn hồ sơ Tín Hữu chung D-017, lịch sử D-038, cảnh báo chức vụ bị ảnh hưởng D-038/D-041 và nguyên tắc không có Ban Điều Hành ở nhóm Ngoài Chi Phái D-033.
- **APPROVED (D-046) — Quản lý nhân sự Ban Điều Hành Chi Phái:** chọn người đảm nhiệm từ danh sách Tín Hữu đang sinh hoạt của chính Chi Phái; ghi nhận người đảm nhiệm, chức vụ, ngày bắt đầu đảm nhiệm và ngày kết thúc khi thôi giữ chức vụ. Người có quyền bổ sung, thay thế/thay đổi, kết thúc chức vụ, xem danh sách hiện hành và lịch sử từ nguồn; không nhập lại hồ sơ. Tự bảo toàn lịch sử theo D-038; cảnh báo khi chuyển CP, Ngưng sinh hoạt hoặc Qua đời theo D-038/D-041; không tự thay đổi chức vụ hoặc quyền. Không xây dựng quy trình bầu cử hoặc quản lý nhiệm kỳ phức tạp trong BA-03.
- **APPROVED (D-059/D-060):** ghi nhận nhân sự theo thực tế, thời gian đảm nhiệm cơ bản, số người/chức danh, kiêm nhiệm, xử lý cảnh báo và chức vụ khi ngừng đơn vị. Giữ nguồn nhân sự D-046. **APPROVED (D-073–D-080):** quyền theo BA-09. Không suy diễn quyền tự động hoặc áp dụng D-043/D-046 sang Ban Ngành hay tổ chức khác. Chi tiết luồng, trường và kiểm chứng thuộc SRS; xem [báo cáo BA-03](reports/BA-03.md#3-nội-dung-cần-chốt-và-bàn-giao).

### Tài chính và thống kê Chi Phái (D-044)

**APPROVED:** Chi Phái sử dụng chung chức năng quản lý tài chính với Hội Thánh, không xây dựng phân hệ riêng. Mỗi Chi Phái có sổ thu chi, dữ liệu, số dư và báo cáo độc lập theo D-004/D-022; giao dịch ở một đơn vị không tự động thay đổi dữ liệu tài chính đơn vị khác.

- Trưởng Chi Phái có trách nhiệm theo dõi tài chính và báo cáo; Thủ quỹ quản lý, nhập liệu thu chi; chức vụ khác theo quyền được cấp. Đây là phạm vi trách nhiệm nghiệp vụ, không tự cấp quyền hệ thống theo chức danh. Nghiệp vụ tài chính theo D-064–D-071 tại BA-07; quyền cụ thể và phạm vi giám sát thuộc BA-09.
- Chuyển Tín Hữu hoặc thay đổi Thủ quỹ không làm thay đổi quỹ hoặc mất dữ liệu tài chính. Không tạo quỹ riêng cho nhóm Ngoài Chi Phái (D-033/D-042).
- Tự tổng hợp thống kê Chi Phái từ dữ liệu nguồn: số Tín Hữu đang sinh hoạt, phân bố nam/nữ, số Tín Hữu mới tin Chúa; giữ phân loại mới tin Chúa độc lập trạng thái (D-036/D-038), không đếm trùng và không nhập thủ công số liệu đã có. Phạm vi trạng thái/thời điểm và chỉ số theo D-084; báo cáo nâng cao sau MVP.
- Báo cáo tài chính cơ bản theo kỳ (bao gồm báo cáo tháng) từ sổ của Chi Phái: tổng thu, tổng chi, số dư đầu kỳ và cuối kỳ. Số dư cuối kỳ phản ánh số dư đầu kỳ cộng thu trừ chi hợp lệ của kỳ và điều chỉnh số dư có hiệu lực nếu có, theo [D-070](#báo-cáo-tài-chính-theo-kỳ-d-070). Chi tiết kiểm chứng thuộc SRS.
- Nhóm Ngoài Chi Phái có thống kê Tín Hữu theo D-042, không có báo cáo/quỹ tài chính riêng. Tất cả dữ liệu và báo cáo tuân thủ cách ly Hội Thánh và phạm vi quyền. Không mở rộng cơ cấu chức danh hoặc quyền sang đơn vị khác.

### Thay đổi, ngừng hoạt động và bảo toàn lịch sử Chi Phái (D-045)

**APPROVED:** áp dụng các nghiệp vụ cơ bản theo D-026: đổi tên Chi Phái nhưng giữ nguyên toàn bộ dữ liệu; thành lập Chi Phái mới theo D-040; chuyển Tín Hữu theo D-041; ngừng hoạt động nhưng giữ lịch sử. Không xây dựng chức năng chia tách hoặc sáp nhập Chi Phái chuyên biệt trong MVP.

Khi ngừng hoạt động Chi Phái, người có quyền thực hiện theo trình tự nghiệp vụ:

1. Chuyển toàn bộ Tín Hữu còn thuộc Chi Phái sang Chi Phái khác hoặc nhóm Ngoài Chi Phái theo D-041, giữ hồ sơ, trạng thái Tín Hữu, Ban Ngành và lịch sử.
2. Xử lý các chức vụ Ban Điều Hành còn hiệu lực theo quy tắc điều hành và quyền được duyệt; không tự kết thúc chức vụ hoặc thay đổi quyền; xử lý theo D-060/D-079.
3. Kiểm tra, xử lý số dư tài chính về 0 và quyết toán, khóa sổ theo [D-069](#xử-lý-số-dư-khi-thay-đổi-hoặc-ngừng-hoạt-động-đơn-vị-d-069); không tự chuyển hoặc hợp nhất quỹ.
4. Xác nhận ngừng hoạt động Chi Phái.
5. Giữ toàn bộ hồ sơ và dữ liệu lịch sử (thành viên, Ban Điều Hành, sổ thu chi, báo cáo tài chính, thay đổi) để người có quyền tra cứu. Chi Phái đã ngừng hoạt động không còn trong danh sách lựa chọn khi phân bổ Tín Hữu mới, kể cả qua nhập Excel theo D-041.

Chỉ cho phép xóa Chi Phái tạo nhầm và chưa phát sinh dữ liệu nghiệp vụ; nếu đã có lịch sử thành viên, chức vụ hoặc tài chính thì dùng nghiệp vụ ngừng hoạt động, không xóa lịch sử. Giữ cách ly Hội Thánh và kiểm tra quyền. Điều kiện kiểm chứng chưa phát sinh dữ liệu, trình tự thao tác và lưu trữ chi tiết thuộc SRS/ARCHITECTURE; xử lý chức vụ/quyền/số dư thuộc BA-06/07/09. D-045 không chốt thêm cơ chế khôi phục hoạt động hoặc áp dụng quy tắc xóa này sang các loại đơn vị khác.

## BA-04 — Ban Ngành

### Chuẩn Ban Ngành v145 (D-126/D-128/D-131/D-132)
- Thẻ chọn Ban và panel chi tiết hai cột theo chuẩn Tổ chức, không phân bố tuổi/CP ở tổng quan. Thông tin, điều hành, công việc, lịch sự kiện/tháng, danh sách thực tế/tổng, tìm/lọc nâng cao và Excel.
- Danh sách tổng tự phân từ tuổi và nguyện vọng Tiễn–Đón hợp lệ; thực tế sinh hoạt là tập con quản lý riêng theo thời điểm, không đồng nhất với trạng thái TH. KPI Danh sách, Thực tế, Chưa sinh hoạt = tổng − thực tế, Tỷ lệ = thực tế/tổng (không chia 0), Giới tính, Sinh nhật tháng/quý; không KPI BĐH/ngưng HT.
- Tân TH gồm mới tin/chuyển đến; đức tin gia đình, hoàn cảnh đặc biệt, Báp-têm, hôn nhân người đủ tuổi (Độc thân gồm chưa kết hôn + ly hôn); ngoại lệ Thiếu nhi/Thiếu niên/Cao niên và nhân sự theo [BAN_NGANH_THIEU_NHI_THIEU_NIEN](BAN_NGANH_THIEU_NHI_THIEU_NIEN.md).
- Thiết lập một sidebar dùng chung tất cả Ban: 2 mốc đón/tiễn, trạng thái đang/ngưng, tên, lịch thứ/giờ cùng hàng, tuổi từ/đến, ngày bầu cử đồng thời bắt đầu nhiệm kỳ, thời hạn, cơ cấu chức danh/số lượng; một lần ghi nhận. Không cấu hình hình thức phân bổ, điều kiện giới tính/địa điểm nhóm/bật tắt thống kê. Ngưng Ban giữ preview phụ thuộc, xử lý và lịch sử.
- Liên hệ lấy Trưởng ban, riêng Thiếu nhi/Thiếu niên lấy Chấp sự đặc trách. Đặc trách từ BCS đang đảm nhiệm, nguồn nhiệm kỳ như CP; Trưởng/Phó/Thư ký/Thủ quỹ/UV Thăm viếng chăm sóc/UV Truyền giảng/UV theo cấu hình. Nguồn Thiếu nhi toàn HT, Thiếu niên thêm Anh/Chị hướng dẫn không giới hạn; không tăng ban viên vì phân công.
- APPROVED (D-025): tổ chức nhiều Ban Ngành chủ yếu theo độ tuổi; cho phép các nhóm/Ban con theo độ tuổi và nhu cầu, không cố định danh mục, giữ nguyên quy tắc Ban không phân theo tuổi và Tiễn–Đón. Xem [BA-01](#thành-lập-đơn-vị-trực-thuộc-d-025). Hồ sơ, tư cách nhóm/Ban con, cơ cấu điều hành và tài chính chung của Ban chính theo D-048; cấu hình tuổi, phân bổ và ngoại lệ theo D-049; cơ chế Tiễn–Đón tự động theo D-050; quản lý danh sách Ban viên và bộ lọc phục vụ chăm sóc theo D-051; Ban Điều Hành theo D-052, quản trị Ban theo D-053, tài chính và thống kê theo D-054; thay đổi/ngừng hoạt động và lịch sử theo D-055; quyền theo D-073–D-080.
- APPROVED: Hội Thánh cấu hình tuổi tối thiểu/tối đa cho từng Ban phân theo tuổi, cho phép không giới hạn tuổi trên; tự phân bổ tín hữu dựa vào ngày sinh và khoảng tuổi. Ban không phân theo tuổi quản lý riêng.
- APPROVED: cấu hình ngày thông báo và ngày giới hạn Tiễn–Đón; xét tuổi tại ngày giới hạn; không chuyển ngay ngày sinh nhật. Thông báo danh sách người tiễn/đón cho quản trị và Ban Điều Hành; sau ngày giới hạn tự cập nhật danh sách. Có thể lặp hằng năm.
- APPROVED: lưu lịch sử chuyển Ban; cảnh báo thiếu ngày sinh, khoảng tuổi chồng lấn hoặc thiếu, và chức vụ bị ảnh hưởng; không tự chuyển nếu thiếu ngày sinh. Giữ Chi Phái và Ban Phụ Nữ bổ sung; bảo toàn lịch sử sinh hoạt, tài chính và hoạt động. Có thể áp dụng cùng cơ chế cho lớp Thiếu Nhi khi cấu hình tuổi.
- APPROVED (yêu cầu trực tiếp): không cố định Ban hoặc số lớp. Mốc tuổi/ngày cụ thể do Hội Thánh đặt, không hardcode.
- Quy tắc bảo lưu đăng ký lớp TCN khi chuyển Ban được quy định tại BA-08 (sau MVP), không là điều kiện hoàn thành BA-04 trong MVP.
- APPROVED (D-032/D-033): bắt buộc một Ban chính theo tuổi đối với Tín Hữu đang sinh hoạt, kể cả không thường xuyên dự sinh hoạt Ban hoặc thuộc Ngoài Chi Phái; Ban chính chịu trách nhiệm thăm viếng/chăm sóc theo độ tuổi. Khoảng tuổi Ban chính phải bao phủ mọi độ tuổi, không chồng lấn; chưa phân Ban chỉ là ngoại lệ tạm thời có cảnh báo xử lý. Giữ Ban Phụ Nữ bổ sung, danh sách đang sinh hoạt, phân bổ lại khi trở về và Tiễn–Đón theo [BA-02](#quan-hệ-tín-hữu-với-chi-phái-và-ban-ngành-d-032). Ban Điều Hành được sử dụng danh sách và thông tin cần thiết phục vụ chăm sóc trong phạm vi được cấp quyền (BA-09); không mặc định được xem toàn bộ hồ sơ. Cấu hình, ngoại lệ và điều chỉnh phân bổ theo D-049. Tiễn–Đón theo D-050. APPROVED (D-051): dùng bộ lọc danh sách Ban viên phục vụ chăm sóc người mới tin Chúa và Ngưng sinh hoạt, không tạo danh sách/phân hệ chăm sóc riêng. APPROVED (D-076): quyền theo trường; định hướng tích hợp sau MVP theo D-036.

- APPROVED (D-034): Ban Ngành chỉ tổ chức tại Hội Thánh chủ quản, không tổ chức trong Hội Nhánh/Điểm Nhóm. Tín Hữu chính thức đang sinh hoạt vẫn được phân Ban chính theo tuổi tại Hội Thánh chủ quản (D-033), không phụ thuộc nơi sinh hoạt; không áp dụng Tiễn–Đón riêng cho cơ sở hoặc ép người sinh hoạt bên ngoài vào Ban của Hội Thánh chủ quản.

### Hồ sơ, cơ cấu Ban Ngành và Ban con (D-048)

**APPROVED:** hồ sơ Ban Ngành gồm tên (bắt buộc), phân loại theo độ tuổi hoặc không theo độ tuổi, tuổi tối thiểu và tuổi tối đa đối với Ban theo tuổi (cho phép không giới hạn tuổi trên). Không nhập ngày thành lập, giới thiệu hoặc hình ảnh. Giữ các quy tắc phân bổ theo tuổi, ngoại lệ Phụ Nữ bổ sung và Tiễn–Đón đã duyệt; không suy diễn quyền tham gia Ban không theo tuổi ngoài quan hệ đã chốt.

- Hội Thánh tự thành lập, đặt tên và quyết định số lượng Ban; không giới hạn số Ban hoặc Ban con, không bắt buộc có Ban con, không tạo Ban mẫu khi đăng ký Hội Thánh. Tên Ban/nhóm và khoảng tuổi không hardcode.
- Ban con là nhóm quản lý thành viên trực thuộc Ban chính, không phải đơn vị quản trị/tài chính độc lập. Chỉ một tầng Ban con trong MVP, không lồng thêm tầng. Có danh sách và thống kê riêng theo phạm vi, có thể cấu hình phân bổ theo tuổi và có người phụ trách; không có Ban Điều Hành riêng hoặc quỹ độc lập, sử dụng chung cơ cấu điều hành và tài chính của Ban chính.
- Tín Hữu thuộc Ban con vẫn là thành viên của Ban chính; không phát sinh thêm quan hệ Ban chính độc lập hoặc hồ sơ trùng. Thống kê Ban chính không đếm trùng vì quan hệ Ban con; giữ D-032/D-033, hồ sơ nguồn và lịch sử. Không áp dụng tự động cơ chế Ban con cho Hội Nhánh/Điểm Nhóm (D-034).
- **APPROVED (D-049):** cấu hình tuổi, giới hạn quan hệ Ban con, phân bổ tự động/thủ công và xử lý ngoại lệ theo mục tiếp theo. **APPROVED (D-050):** Tiễn–Đón theo lịch chung Hội Thánh. **APPROVED (D-052):** cơ cấu điều hành và quản lý người phụ trách theo D-052. **APPROVED (D-059/D-060):** thời gian đảm nhiệm cơ bản, giới hạn chức danh, kiêm nhiệm và xử lý chức vụ. **APPROVED (D-064–D-071):** nghiệp vụ tài chính BA-07. **APPROVED (D-073–D-080):** quyền theo BA-09. **APPROVED (D-085):** thống kê. **OPEN:** đặc tả SRS. Không tự cấp quyền quản trị riêng cho Ban con hoặc tạo chức năng ngoài phạm vi MVP.

### Cấu hình độ tuổi và phân bổ Tín Hữu (D-049)

**APPROVED:** hoàn thiện D-006/D-032/D-033/D-048, giữ một Ban chính theo tuổi đối với Tín Hữu đang sinh hoạt, trừ ngoại lệ tạm thời cần xử lý; Ban Phụ Nữ bổ sung tối đa một đối với Tín Hữu nữ và không bắt buộc. Không mở rộng quan hệ thành viên ngoài giới hạn đã duyệt.

- Hội Thánh cấu hình tuổi tối thiểu/tối đa cho các Ban theo tuổi, có thể không giới hạn tuổi trên; kiểm tra trước khi áp dụng, bảo đảm khoảng tuổi Ban chính bao phủ mọi độ tuổi, không thiếu hoặc chồng lấn. Không sử dụng cấu hình không hợp lệ để tự động phân Ban; cảnh báo quản trị viên sửa cấu hình. Không hardcode tên Ban hoặc mốc tuổi minh họa.
- Khi tiếp nhận Tín Hữu đang sinh hoạt bằng nhập thủ công hoặc Excel, tự xác định Ban chính theo ngày sinh, tuổi tại ngày tiếp nhận và cấu hình hợp lệ; áp dụng cả người Ngoài Chi Phái, không phụ thuộc tần suất dự sinh hoạt hoặc nơi sinh hoạt cơ sở. Giữ kiểm tra/xem trước Excel, chống trùng và hồ sơ nguồn theo D-036. Khi sinh hoạt trở lại, dùng hồ sơ cũ và tự xác định Ban phù hợp tại thời điểm trở lại. Người hiện có không tự chuyển Ban vào ngày sinh nhật, giữ cơ chế Tiễn–Đón D-006.
- Trong cùng một Ban, Tín Hữu thuộc tối đa một Ban con; tự phân theo tuổi nếu có cấu hình phù hợp, hoặc người có quyền phân thủ công vào Ban con không cấu hình tuổi. Không tự gán khi cấu hình không xác định được nhóm phù hợp. Chưa thuộc Ban con vẫn là thành viên Ban chính, không tạo thêm Ban chính hoặc hồ sơ trùng; giữ D-048. Thời điểm chuyển nhóm theo tuổi theo D-050.
- Ban Phụ Nữ bổ sung được quản lý thủ công đối với Tín Hữu nữ khi tham gia/ngưng tham gia, không bắt buộc mọi Tín Hữu nữ tham gia; giữ quan hệ này khi chuyển Ban chính. Không tự động thay đổi Chi Phái hoặc quan hệ sinh hoạt Hội Nhánh/Điểm Nhóm.
- Thiếu ngày sinh, thiếu/chồng lấn khoảng tuổi hoặc không xác định được Ban chính phù hợp: cảnh báo và đưa trường hợp chưa được phân Ban chính vào danh sách cần xử lý; không tự gán sai, không tạo đơn vị thực mang tên Ngoài Ban Ngành, không coi chưa phân Ban là lựa chọn lâu dài hoặc trạng thái Tín Hữu mới. Khi sửa ngày sinh, kiểm tra lại Ban phù hợp và xác nhận điều chỉnh nếu cần; không cho tùy ý chuyển Ban chính trái cấu hình tuổi. Khi thay đổi cấu hình tuổi, xem trước danh sách bị ảnh hưởng, không tự chuyển ngay; áp dụng cấu hình mới tại kỳ Tiễn–Đón tiếp theo theo D-050.
- Ngưng sinh hoạt/Qua đời không xuất hiện trong danh sách đang sinh hoạt, giữ hồ sơ, quan hệ và lịch sử theo D-032/D-037/D-038. Cảnh báo quản trị viên khi chuyển Ban ảnh hưởng chức vụ, không tự đổi chức vụ/quyền. Bảo toàn lịch sử, tài chính, hồ sơ nguồn và cách ly Hội Thánh; quyền xác nhận/điều chỉnh thuộc BA-09.
- **APPROVED (D-050):** lịch, thời điểm Tiễn–Đón và áp dụng cấu hình thay đổi theo mục tiếp theo. **APPROVED (D-060):** xử lý chức vụ bị ảnh hưởng. **APPROVED (D-077):** quyền cấu hình và phân bổ. **OPEN:** trường, luồng, kiểm chứng chi tiết SRS/ARCHITECTURE. Không duyệt thêm phân hệ chăm sóc hoặc mở rộng ngoại lệ thành viên.

### Cơ chế Tiễn–Đón tự động (D-050)

**APPROVED:** hoàn thiện D-006 và D-049. Mỗi Hội Thánh có một lịch Tiễn–Đón chung cho Ban chính và Ban con phân theo tuổi; Hội Thánh cấu hình ngày thông báo trước, ngày giới hạn Tiễn–Đón và tùy chọn lặp hằng năm. Không cố định ngày hoặc khoảng tuổi; không tổ chức lịch riêng tại Hội Nhánh/Điểm Nhóm.

- Tại ngày thông báo, hệ thống xét tuổi tại ngày giới hạn, lập danh sách dự kiến chuyển Ban và thông báo cho quản trị viên, Ban Điều Hành liên quan. Danh sách thể hiện người dự kiến chuyển, Ban/nhóm tiễn và đón, trường hợp đủ điều kiện và cần xử lý. Ban Điều Hành chỉ xem phần liên quan đến Ban mình trong phạm vi quyền được cấp (BA-09).
- Trong thời gian rà soát đến hết ngày giới hạn, bổ sung ngày sinh và xử lý dữ liệu sai lệch theo D-049; danh sách dự kiến tự cập nhật khi dữ liệu thay đổi. Riêng chuyển Ban định kỳ do tuổi, giữ quan hệ hiện tại đến hết ngày giới hạn; không tự chuyển vào sinh nhật. Từ ngày kế tiếp, hệ thống kiểm tra lại dữ liệu và tự chuyển đúng Ban/nhóm theo tuổi tại ngày giới hạn, cập nhật danh sách cũ/mới, ghi lịch sử; không cần xác nhận thủ công từng người.
- Khi thay đổi khoảng tuổi, xem trước danh sách bị ảnh hưởng theo D-049, áp dụng cấu hình mới tại kỳ Tiễn–Đón tiếp theo, không tự chuyển ngay. Giữ quy tắc tiếp nhận mới/sinh hoạt trở lại và điều chỉnh dữ liệu sai theo D-049, sử dụng cấu hình đang có hiệu lực.
- Ban con theo tuổi dùng chung lịch; chuyển giữa các Ban con cùng Ban không đổi quan hệ Ban chính. Khi chuyển Ban chính, kết thúc quan hệ Ban con cũ, xác định Ban con mới theo cấu hình phù hợp nếu có; giữ giới hạn tối đa một Ban con trong cùng Ban và cho phép chưa thuộc nhóm (D-049). Ban con không theo tuổi tiếp tục quản lý thủ công.
- Thiếu ngày sinh hoặc cấu hình tuổi không hợp lệ/không xác định được Ban phù hợp: cảnh báo, không tự chuyển sai; xử lý ngoại lệ theo D-049. Chỉ thực hiện Tiễn–Đón đối với Tín Hữu đang sinh hoạt; không chuyển người Ngưng sinh hoạt/Qua đời. Người giữ chức vụ vẫn chuyển Ban theo quy tắc tuổi khi đủ điều kiện, cảnh báo quản trị viên xử lý chức vụ; không tự kết thúc chức vụ hoặc đổi quyền (BA-06/09).
- Khi có lỗi thực thi, kiểm tra kết quả và tự thực hiện lại phần chưa hoàn thành, không chuyển trùng hay ghi lịch sử trùng. Bảo toàn hồ sơ nguồn, Chi Phái, quan hệ Ban Phụ Nữ bổ sung, sinh hoạt Hội Nhánh/Điểm Nhóm, tài chính và lịch sử theo D-038; không tự thay đổi chức vụ/quyền. Tiễn–Đón chỉ thay đổi quan hệ thành viên Ban/nhóm, không thay đổi dữ liệu khác.
- **OPEN:** chi tiết kỹ thuật lịch thực thi, thông báo, kiểm tra dữ liệu, phục hồi lỗi và kiểm chứng thuộc SRS/ARCHITECTURE; phạm vi quyền theo D-077/D-079, xử lý chức vụ theo D-060. Không mở rộng sang lớp CDGD/TCN (BA-08 sau MVP). Các ngày/số liệu minh họa không phải mặc định hệ thống.

### Quản lý danh sách Ban viên (D-051)

**APPROVED:** sử dụng hồ sơ Tín Hữu chính thức của Hội Thánh và quan hệ thành viên hiện có làm nguồn duy nhất cho danh sách Ban chính, Ban con và Ban Phụ Nữ bổ sung; không nhập lại hoặc tạo hồ sơ riêng. Khi hồ sơ nguồn thay đổi, danh sách Chi Phái/Ban Ngành tương ứng phản ánh thông tin cập nhật. Giữ giới hạn quan hệ D-032/D-033/D-048/D-049, Tiễn–Đón D-050 và cách ly Hội Thánh.

- Thông tin hiển thị cơ bản: họ và tên, giới tính, tuổi (tính từ ngày sinh nếu có), số điện thoại, địa chỉ, Chi Phái hiện tại, Ban con nếu có, chức vụ nếu có, trạng thái sinh hoạt, phân loại mới tin Chúa. Lấy từ nguồn hiện có; hiển thị theo quyền, không mặc định được xem toàn bộ hồ sơ.
- Cho phép xem/tìm kiếm danh sách; lọc theo giới tính, độ tuổi, Chi Phái, Ban con, trạng thái sinh hoạt và phân loại mới tin Chúa; xem hồ sơ, xuất danh sách Excel, tra cứu lịch sử chuyển Ban theo quyền. Phân bổ Ban con và thêm/kết thúc tham gia Ban Phụ Nữ bổ sung theo D-049 và quyền được cấp. Không tự ý thêm, xóa hoặc chuyển thành viên Ban chính trái cấu hình tuổi/Tiễn–Đón.
- Mặc định danh sách Đang sinh hoạt; chỉ tính người Đang sinh hoạt có quan hệ tương ứng vào số Ban viên đang sinh hoạt. Ngưng sinh hoạt và Qua đời không tính vào số đang sinh hoạt, vẫn tra cứu được theo trạng thái, quan hệ tương ứng và phạm vi quyền; bảo toàn hồ sơ, quan hệ và lịch sử, phân biệt hiện hành với lịch sử. Khi trở lại Đang sinh hoạt, dùng hồ sơ cũ và tự xác định Ban chính phù hợp tại thời điểm trở lại theo D-049. Không tạo trạng thái mới.
- Phục vụ thăm viếng/chăm sóc bằng bộ lọc ngay trong danh sách Ban viên để nhận diện Tín Hữu mới tin Chúa và Tín Hữu Ngưng sinh hoạt. Ban Điều Hành có thể xem thông tin liên hệ, địa chỉ, ngày ngưng sinh hoạt, nguyên nhân và ghi chú liên quan trong phạm vi quyền được cấp. Không tạo danh sách/phân hệ thăm viếng và chăm sóc riêng trong MVP; tích hợp sau MVP từ dữ liệu nguồn theo D-036/D-038, không nhập lại hồ sơ.
- **APPROVED (D-076/D-080):** quyền theo trường, xem/sửa/xuất và lịch sử. **APPROVED (D-085):** chỉ số thống kê. **OPEN — bàn giao:** trường, tìm kiếm/bộ lọc, luồng và kiểm chứng chi tiết SRS. Không tự cấp quyền, thay đổi trạng thái hoặc chức vụ, mở rộng quan hệ thành viên hay phạm vi MVP.

**Bổ sung D-091:** truy xuất gia đình từ Ban viên theo quyền; Tiễn–Đón không đổi liên kết hộ; thống kê gia đình và người chưa tin Chúa theo [BA-10](#thống-kê-gia-đình-d-091).

### Cơ cấu và quản lý Ban Điều Hành Ban Ngành (D-052)

**APPROVED (D-052, điều chỉnh D-062):** mỗi Ban Ngành có một Ban Điều Hành riêng. Cơ cấu thường gặp từ năm người trở lên: một Trưởng Ban, một Phó Ban, một Thủ quỹ, một Thư ký và các Ủy viên. Đây là ví dụ thực tế, không phải danh mục hoặc số lượng bắt buộc. Hội Thánh chủ động thiết lập chức danh cần sử dụng cho từng Ban; tất cả chức danh đều tùy chọn, kể cả Trưởng Ban và Thủ quỹ, không bắt buộc tạo hoặc bổ nhiệm đủ chức danh, không giới hạn tổng số nhân sự hoặc chức danh, không bắt buộc đủ năm người. Giữ khả năng thành lập trước khi bổ nhiệm theo D-025. Khi sử dụng Trưởng Ban/Thủ quỹ, giữ giới hạn mỗi chức danh tối đa một người đồng thời và không kiêm cả hai cùng Ban theo D-060; các chức danh khác linh hoạt. Không áp dụng cơ cấu này sang tổ chức khác.

- Nguồn nhân sự thông thường là Ban viên đang sinh hoạt của chính Ban, gồm Ban Phụ Nữ từ danh sách người đang tham gia. Khi cần, cho phép chọn Tín Hữu chính thức đang sinh hoạt của cùng Hội Thánh dù không thuộc Ban/nhóm đang phụ trách (ví dụ người trưởng thành điều hành Ban Thiếu Nhi hoặc phụ trách Ban con). Việc đảm nhiệm chức vụ không tạo quan hệ Ban viên bổ sung, không đổi Ban chính theo tuổi, không nhân bản hồ sơ và không tính người ngoài Ban vào số Ban viên chỉ vì chức vụ. Có thể đồng thời giữ chức vụ tại CP và BN; điều kiện kiêm nhiệm theo D-060.
- Ghi người đảm nhiệm từ hồ sơ nguồn, chức danh, ngày bắt đầu bắt buộc, ngày kết thúc khi thôi giữ; hỗ trợ bổ sung, thay đổi chức danh, thay thế, kết thúc và tra cứu danh sách hiện hành/lịch sử theo quyền. Bảo toàn lịch sử theo D-038; không xây dựng hệ thống bầu cử, bỏ phiếu hoặc quản lý nhiệm kỳ phức tạp trong MVP.
- Ban con có thể có người phụ trách khi cần, kể cả Tín Hữu đang sinh hoạt ngoài Ban theo ngoại lệ trên; không có Ban Điều Hành hoặc tài chính riêng, dùng chung điều hành/tài chính Ban chính theo D-048. Phân công không tự cấp quyền.
- Khi Tiễn–Đón, người giữ chức vụ đủ điều kiện vẫn chuyển theo D-050; cảnh báo quản trị viên khi chuyển Ban ảnh hưởng chức vụ hoặc Ngưng sinh hoạt/Qua đời. Thay đổi/thay thế/kết thúc chức vụ bảo toàn lịch sử, không tự kết thúc chức vụ hay cấp/thu hồi quyền theo quy tắc chưa duyệt.
- **APPROVED (D-059/D-060):** ghi nhận nhân sự theo thực tế, thời gian đảm nhiệm cơ bản, số người/chức danh, kiêm nhiệm và xử lý cảnh báo/chức vụ. Giữ nguồn nhân sự D-052. **APPROVED (D-077/D-079):** quyền truy cập theo phạm vi. Quyền cụ thể không mặc nhiên phát sinh từ chức danh; luồng và kiểm chứng chi tiết thuộc SRS.

### BA-04 — Quản trị và tài chính độc lập Ban Ngành (D-015)

- APPROVED: mỗi Ban Ngành là đơn vị nội bộ trực thuộc Hội Thánh, có phạm vi quản trị, nghiệp vụ và tài chính riêng; Ban con chỉ là nhóm trực thuộc, dùng chung điều hành và tài chính Ban chính theo D-048. Có cơ chế cấp tài khoản và quyền cho người được phân công để trực tiếp thêm/chỉnh sửa thông tin Ban, quản lý danh sách và thông tin Ban viên trong phạm vi được cấp quyền, thống kê Ban viên, nhập thu/chi, theo dõi số dư quỹ, xem thống kê và báo cáo tài chính của Ban. Không phụ thuộc quản trị viên Hội Thánh trong toàn bộ quá trình nhập liệu và quản lý nội bộ.
- APPROVED: người quản trị Ban chỉ thực hiện chức năng trong phạm vi quyền được cấp; thông tin Ban viên liên kết hồ sơ Tín Hữu chính thức của Hội Thánh, không tạo hồ sơ trùng. Không mặc định mỗi Ban là tenant hoặc hệ thống riêng.
- APPROVED (D-015): nguyên tắc tài chính độc lập và phạm vi tác động của giao dịch áp dụng theo [BA-07](#ba-07--tài-chính).
- APPROVED (D-053): mô hình tài khoản cá nhân, phạm vi quản trị và giới hạn chỉnh sửa hồ sơ theo mục tiếp theo. Nghiệp vụ tài chính/giám sát theo D-064–D-071; quyền giám sát theo D-078.

### Quản trị Ban Ngành (D-053)

**APPROVED:** mỗi người được giao nhiệm vụ sử dụng một tài khoản cá nhân, không dùng chung tài khoản mang tên Ban. Hội Thánh có thể cấp quyền cho nhiều người quản trị cùng một Ban hoặc một người quản trị nhiều Ban theo nhu cầu; không cần tạo tài khoản mới khi đổi chức vụ hoặc thêm nhiệm vụ. Phân biệt chức vụ với quyền hệ thống, không tự cấp quyền từ chức danh.

- Trong phạm vi Ban và quyền được cấp: xem thông tin Ban, quản lý/chỉnh sửa thông tin Ban theo D-015 (trừ cấu hình cấp Hội Thánh), quản lý Ban con, xem danh sách Ban viên, cập nhật trường được phép, quản lý Ban Điều Hành, xem danh sách Tiễn–Đón, xuất Excel, nhập/chỉnh sửa thu chi, theo dõi số dư, xem thống kê và báo cáo. Mọi thao tác đều theo quyền tương ứng; quy trình tài chính theo D-064–D-071 tại BA-07.
- Cấu hình tuổi, lịch Tiễn–Đón, thành lập/ngừng hoạt động Ban và cấp/thu hồi quyền quản trị thuộc cấp Hội Thánh, do người có thẩm quyền thực hiện; giữ D-049/D-050. Ban con không mặc nhiên có phạm vi quản trị độc lập.
- Hồ sơ Tín Hữu dùng chung: số điện thoại, email, địa chỉ có thể cập nhật khi được cấp quyền; họ tên, ngày sinh, giới tính, thông tin thuộc linh và trạng thái Tín Hữu mặc định do Hội Thánh quản lý. Không tự ý đổi Chi Phái; Ban chính theo D-049/D-050, Ban con theo D-049 và quyền, chức vụ trong Ban theo D-052 và quyền. Thay đổi hồ sơ tại nguồn phản ánh tại các đơn vị liên quan, bảo toàn lịch sử theo D-038. Không cấp quyền toàn bộ hồ sơ hoặc dữ liệu ngoài phạm vi Hội Thánh/Ban.
- Khi thay đổi người quản trị, người có thẩm quyền cấp quyền người mới, thu hồi quyền người cũ, không mất dữ liệu thành viên, tài chính, giao dịch hoặc lịch sử thao tác; không tự cấp quyền chỉ vì bổ nhiệm chức vụ. **APPROVED (D-073–D-080):** ma trận quyền, phạm vi từng trường, vai trò, luồng cấp/thu hồi và quyền giám sát; nghiệp vụ tài chính theo BA-07 (D-064–D-071), BA-10 chỉ số thống kê, SRS chi tiết thao tác/kiểm chứng.

### Tài chính và thống kê Ban Ngành (D-054)

**APPROVED:** dùng chung chức năng tài chính ECHURCH.SPACE với các đơn vị khác, không xây dựng phân hệ riêng cho từng Ban; mỗi Ban có sổ thu chi, dữ liệu, số dư và báo cáo độc lập theo D-004/D-015. Giao dịch của một Ban không tự thay đổi sổ/số dư đơn vị khác. Ban con dùng chung tài chính Ban chính, không có quỹ độc lập (D-048).

- Phạm vi MVP: quản lý thu/chi, chỉnh sửa giao dịch theo quyền và quy trình được duyệt, tự động theo dõi số dư, sổ thu chi, tìm kiếm/lọc giao dịch, báo cáo theo kỳ, xuất báo cáo Excel theo quyền và lịch sử thay đổi giao dịch. Trường nhập, danh mục, chứng từ, ghi nhận/sửa/hủy giao dịch theo D-064–D-071 tại BA-07; quyền BA-09 và đặc tả chi tiết SRS.
- Trưởng Ban theo dõi tài chính và báo cáo; Thủ quỹ quản lý quỹ, nhập thu chi; người khác theo nhiệm vụ và quyền được cấp. Trách nhiệm nghiệp vụ không tự cấp quyền (D-052/D-053). Thay Trưởng Ban/Thủ quỹ hoặc Tiễn–Đón Ban viên không đổi quỹ, không mất dữ liệu tài chính và không tự chuyển quỹ.
- Báo cáo tự tổng hợp từ sổ của Ban theo tháng, quý, năm hoặc khoảng thời gian tùy chọn: số dư đầu kỳ, tổng thu, tổng chi, chênh lệch thu–chi, số dư cuối kỳ bằng số dư đầu kỳ cộng thu trừ chi hợp lệ và điều chỉnh số dư có hiệu lực nếu có, theo [D-070](#báo-cáo-tài-chính-theo-kỳ-d-070). Không nhập lại số liệu; chi tiết kiểm chứng thuộc SRS.
- Thống kê tự động từ hồ sơ nguồn và quan hệ Ban viên: số đang sinh hoạt, số Ngưng sinh hoạt, số đang sinh hoạt thuộc phân loại mới tin Chúa, phân bố giới tính đang sinh hoạt, số dự kiến Tiễn–Đón; nếu có Ban con, thống kê từng Ban con và số chưa phân Ban con. Giữ ba trạng thái D-037, phân biệt quan hệ hiện hành/lịch sử theo D-051, giữ phân loại mới tin Chúa D-036/D-038 và danh sách dự kiến D-050. Thời điểm/phạm vi và tiêu chí chỉ số theo D-085; đặc tả chi tiết SRS.
- Không đếm trùng thành viên Ban con trong Ban chính; không tính người điều hành/phụ trách ngoài Ban là Ban viên chỉ vì chức vụ (D-052); Ngưng sinh hoạt/Qua đời không tính vào số đang sinh hoạt. Phân biệt tổng lượt thành viên Ban với số Tín Hữu duy nhất; không cộng trực tiếp các Ban theo tuổi và Ban Phụ Nữ bổ sung để tính tổng Tín Hữu, vì một người có thể xuất hiện ở cả hai. Tổng Tín Hữu cấp Hội Thánh lấy từ hồ sơ chính thức và tiêu chí trạng thái tương ứng tại BA-10, kể cả ngoại lệ tạm chưa phân Ban; không suy ra tổng chỉ từ quan hệ Ban. Không nhập thủ công số liệu có sẵn.
- **APPROVED (D-064–D-071):** nghiệp vụ tài chính, xử lý số dư/chuyển quỹ. **APPROVED (D-078):** quyền giám sát và thao tác. **APPROVED (D-085/D-088/D-089):** chỉ số/phạm vi/thời điểm báo cáo. **OPEN — bàn giao:** đặc tả và kiểm chứng SRS/ARCHITECTURE. Tất cả dữ liệu, báo cáo và xuất file theo quyền, cách ly Hội Thánh. Không mở rộng phạm vi MVP hoặc chốt giao diện.

### Thay đổi, ngừng hoạt động và bảo toàn lịch sử Ban Ngành (D-055)

**APPROVED:** thực hiện thay đổi cơ cấu bằng các nghiệp vụ cơ bản D-026; đổi tên Ban giữ nguyên dữ liệu và lịch sử; thành lập Ban/Ban con theo D-048, thay đổi tuổi theo D-049/D-050, điều hành và quản trị theo D-052/D-053. Không xây dựng chức năng chia tách/sáp nhập chuyên biệt trong MVP; khi cần, tạo Ban phù hợp, điều chỉnh cấu hình, xem trước ảnh hưởng và chuyển thành viên theo quy tắc đã duyệt. Không tự chia, chuyển hay hợp nhất quỹ.

Khi ngừng hoạt động Ban, người có thẩm quyền cấp Hội Thánh thực hiện:
1. Yêu cầu ngừng và kiểm tra ảnh hưởng đối với Ban viên, Ban con, chức vụ/người phụ trách, quyền quản trị và tài chính.
2. Xử lý thành viên theo loại Ban/nhóm và quy tắc dưới đây; đối với Ban chính theo tuổi phải có phương án tiếp nhận phù hợp và cấu hình tuổi hợp lệ, phối hợp thời điểm ngừng với kỳ Tiễn–Đón theo D-049/D-050, không ngừng sớm làm mất tính bao phủ hoặc để người đang sinh hoạt không có Ban phù hợp do việc ngừng Ban.
3. Xử lý chức vụ và quyền còn hiệu lực theo BA-06/09; không tự chấm dứt hoặc thay đổi quyền theo quy tắc chưa duyệt.
4. Kiểm tra, xử lý số dư tài chính về 0 và quyết toán, khóa sổ theo [D-069](#xử-lý-số-dư-khi-thay-đổi-hoặc-ngừng-hoạt-động-đơn-vị-d-069) đối với Ban có quỹ riêng; Ban con dùng chung quỹ Ban chính, không quyết toán riêng. Không tự chuyển/hợp nhất quỹ.
5. Xác nhận ngừng hoạt động sau khi đáp ứng điều kiện; Ban đã ngừng không tiếp nhận thành viên mới (kể cả phân bổ tự động khi nhập thủ công/Excel, trở lại hoặc Tiễn–Đón) và không xuất hiện trong danh sách Ban đang hoạt động. Bảo lưu lịch sử để tra cứu theo quyền.

Xử lý thành viên:
- Ban chính theo tuổi: chuẩn bị Ban tiếp nhận và cấu hình tuổi hợp lệ, xem trước danh sách ảnh hưởng, áp dụng cấu hình và chuyển người đang sinh hoạt theo D-049/D-050 tại kỳ Tiễn–Đón tương ứng; không tự chuyển trái tuổi, không chuyển ngay ngoài quy tắc đã duyệt. Trường hợp thiếu ngày sinh/không xác định Ban phù hợp cần xử lý theo D-049 trước khi xác nhận ngừng; không sử dụng ngoại lệ tạm để bỏ qua tính bao phủ. Không tự chuyển người Ngưng sinh hoạt/Qua đời; giữ hồ sơ, quan hệ lịch sử theo D-037/D-038/D-051 và phân bổ lại người trở về theo cấu hình đang hiệu lực.
- Ban Phụ Nữ bổ sung: kết thúc quan hệ tham gia bổ sung, giữ Ban chính và lịch sử; không thay đổi trạng thái Tín Hữu.
- Ban con theo tuổi: điều chỉnh cấu hình nhóm và phân bổ lại theo D-049/D-050; Ban con không theo tuổi: phân bổ thủ công theo quyền hoặc giữ thành viên ở Ban chính chưa thuộc Ban con. Không tạo Ban chính mới chỉ vì thay đổi nhóm; kiểm tra và xử lý người phụ trách/quan hệ nhóm khi ngừng, giữ tài chính chung Ban chính. Không thay đổi Chi Phái, sinh hoạt cơ sở, hồ sơ hoặc trạng thái Tín Hữu do thay đổi Ban.

Chỉ cho phép xóa Ban Ngành tạo nhầm chưa phát sinh dữ liệu nghiệp vụ hoặc quan hệ phụ thuộc (gồm lịch sử Ban viên, chức vụ/điều hành, tài chính, Ban con và các quan hệ liên quan); kiểm tra quyền và bảo đảm cấu hình tuổi vẫn hợp lệ. Nếu đã phát sinh dữ liệu/lịch sử thì dùng nghiệp vụ ngừng hoạt động, không xóa lịch sử. Bảo lưu lịch sử thành viên/chuyển Ban, Tiễn–Đón, Ban Điều Hành/người phụ trách, thu chi/số dư/báo cáo, thay đổi thông tin/cơ cấu và quyền quản trị; tra cứu từ chức năng tương ứng, không xây dựng phân hệ lưu trữ lịch sử riêng. Giữ cách ly Hội Thánh.

**APPROVED (D-060):** xử lý chức vụ/người phụ trách trước khi ngừng đơn vị. **APPROVED (D-069):** xử lý số dư khi ngừng đơn vị. **APPROVED (D-076–D-080):** cấp/thu hồi/quyền ngừng/xóa và tra cứu. **APPROVED (D-085):** thống kê theo thời điểm. **OPEN — bàn giao:** chi tiết kiểm chứng điều kiện, trình tự, lịch sử và tính nhất quán thuộc SRS/ARCHITECTURE. Không chốt thêm cơ chế khôi phục hoạt động hoặc chức năng chia tách/sáp nhập riêng.

**Bàn giao BA-04:** COMPLETED theo D-056, tám nhóm nghiệp vụ D-048–D-055 đã được duyệt và nghiệm thu ở cấp BA; xem [báo cáo BA-04](reports/BA-04.md) về kiểm định và các nội dung phụ thuộc. Các nội dung bàn giao BA-06/07/09/10 đã được tiếp nhận và nghiệm thu ở cấp BA theo D-063/D-072/D-081/D-090; đặc tả/thiết kế và kiểm chứng SRS/ARCHITECTURE vẫn OPEN.

## BA-05 — Ban Chuyên Trách (sau MVP — tạm hoãn)
- RECORDED: đơn vị thực hiện nhiệm vụ chuyên môn, ví dụ Ban Trường Chúa Nhật; tài chính độc lập. OPEN: quy trình phân công và quản lý.

## BA-06 — Điều hành

### Chuẩn Ban Chấp Sự/Ban Trị Sự v145 (D-129)
Áp dụng [BAN_CHAP_SU](BAN_CHAP_SU.md) cho các phần nhiệm kỳ, nhân sự, đặc trách, Công Việc, Cuộc họp và biên bản. BCS là tab đầu Tổ chức; BTS gồm Quản nhiệm từ Mục vụ và Chấp sự giữ chức danh, không tạo thêm tư cách Chấp sự. Công việc được giao riêng với chức trách, họp và biểu quyết độc lập với bầu cử. Giữ quyền, lịch sử, giới hạn chức vụ còn hiệu lực.
- APPROVED (D-016): Ban Chấp Sự (BCS) là tổ chức điều hành riêng trực thuộc Hội Thánh, do Hội Thánh bầu ra để điều hành công việc của Hội Thánh; phân biệt với Chi Phái, Ban Ngành, Ban Chuyên Trách và Ban Điều Hành của các đơn vị trực thuộc. Ban Chấp Sự thuộc phạm vi nghiệp vụ nền tảng MVP.
- APPROVED (D-003/D-016/D-021): Ban Trị Sự (BTS) gồm Mục Sư Quản Nhiệm và Chấp sự được giao chức danh; Quản nhiệm không mặc nhiên là Chấp sự. Hiển thị: Chấp sự [Tên] — [Chức danh Ban Trị Sự]. Số lượng thành viên Ban Trị Sự do từng Hội Thánh xác định phù hợp với tình hình và nhu cầu thực tế; không hardcode số lượng, không mặc định giới hạn tối thiểu, tối đa hoặc số lượng chức danh khi chưa được duyệt. D-021 chỉ thay thế quy định số lượng cố định tại D-003; các nguyên tắc còn lại của D-003 và D-016 giữ nguyên.
- APPROVED (D-017/D-025): Ban Điều Hành gắn với Chi Phái/Ban Ngành tương ứng. Riêng Chi Phái thường có hai người, hai chức danh cơ bản Trưởng Chi Phái và Thủ quỹ, chức danh khác linh hoạt theo D-062 và [D-043](#cơ-cấu-chức-danh-ban-điều-hành-chi-phái-d-043); quản lý nhân sự cơ bản theo D-046 tại cùng mục; không suy diễn D-043/D-046 sang Ban Ngành. Ban Ngành có cơ cấu thường gặp từ năm người trở lên nhưng không bắt buộc danh mục/số lượng theo D-062, nguồn nhân sự tại [D-052](#cơ-cấu-và-quản-lý-ban-điều-hành-ban-ngành-d-052); Nhiệm kỳ và ghi nhận nhân sự theo D-059; số người/chức danh, kiêm nhiệm và xử lý cảnh báo/chức vụ theo D-060. Quyền chi tiết thuộc BA-09; không áp dụng cơ cấu CP sang BN.
- APPROVED (D-061, tiếp nhận D-034): cơ chế nhân sự phụ trách Hội Nhánh/Điểm Nhóm theo mục dưới; quyền tương ứng theo D-073–D-080. Không triển khai cơ cấu Mục vụ, BCS/BTS hoặc CP/BN riêng tại cơ sở.
- APPROVED (D-057): cơ cấu, nguồn nhân sự, điều kiện bổ sung và quản lý thành viên Ban Chấp Sự theo mục dưới. APPROVED (D-058): cơ cấu, chức danh và nguồn nhân sự Ban Trị Sự theo mục dưới. APPROVED (D-059): nhiệm kỳ, ghi nhận bầu cử và thay đổi nhân sự theo mục dưới. APPROVED (D-060): kiêm nhiệm, số người/chức danh CP/BN và xử lý cảnh báo chức vụ theo mục dưới. APPROVED (D-062): đính chính cơ cấu CP/BN, trách nhiệm điều hành và chuyển giao. APPROVED (D-073–D-080): phạm vi quản trị và quyền truy cập.

### Cơ cấu và quản lý thành viên Ban Chấp Sự (D-057)

**APPROVED:** mỗi Hội Thánh có một Ban Chấp Sự do Hội Thánh bầu, số lượng Chấp sự linh hoạt không giới hạn cố định; danh sách ban đầu trống theo D-024. Thành viên gọi chung là Chấp sự; chức danh Ban Trị Sự theo D-058, giữ D-003/D-016/D-021.

- Khi bổ sung Chấp sự, chọn Tín Hữu chính thức Đang sinh hoạt của chính Hội Thánh, đã được Hội Thánh bầu chọn; không bắt buộc thuộc một CP/BN cụ thể, giữ quy tắc quan hệ hiện hành D-032/D-033/D-049. Không hardcode tuổi tối thiểu, giới tính, thời gian tin Chúa; điều kiện Báp-tem và tư cách thuộc linh theo quy định Hội Thánh, phần mềm ghi nhận kết quả bầu chọn, không tự xét duyệt tư cách thuộc linh. Không bổ sung hồ sơ người ngoài hoặc trùng một người trong danh sách Chấp sự đang đảm nhiệm.
- Dùng hồ sơ nguồn: họ tên, hình ảnh nếu có, tuổi tính từ ngày sinh nếu có, số điện thoại, CP/BN hiện tại; ghi ngày bắt đầu đảm nhiệm, ngày kết thúc khi thôi giữ; chức danh BTS lấy từ nghiệp vụ BTS nếu có. Hiển thị theo quyền, không nhập lại thông tin cá nhân hoặc tạo hồ sơ Chấp sự thứ hai cho thành viên BTS; danh sách và thông tin Hội Thánh lấy từ nguồn theo D-017.
- Chuyển CP/BN không mặc nhiên làm mất tư cách Chấp sự; khi Ngưng sinh hoạt/Qua đời cảnh báo quản trị viên theo D-038, bảo toàn lịch sử và chưa tự kết thúc chức vụ hoặc thay đổi quyền theo quy tắc chưa duyệt. Tư cách Chấp sự không mặc nhiên cấp quyền quản trị hoặc quyền chỉnh sửa tài chính.
- **APPROVED (D-058):** cơ cấu/chức danh BTS theo mục tiếp theo. **APPROVED (D-059):** nhiệm kỳ, ghi nhận bầu cử và kết thúc/thay đổi nhân sự. **APPROVED (D-060):** xử lý cảnh báo chức vụ. **APPROVED (D-062):** trách nhiệm điều hành. **APPROVED (D-073–D-080):** quyền theo BA-09. **OPEN — bàn giao:** đặc tả SRS. Không xây dựng thêm cơ chế xét duyệt tư cách thuộc linh.

### Cơ cấu và chức danh Ban Trị Sự (D-058)

**APPROVED:** Ban Trị Sự gồm Mục Sư Quản Nhiệm từ Mục vụ và các Chấp sự được giao chức danh theo D-129; giữ D-003/D-016/D-021/D-057. Hai chức danh cố định là Thư ký Hội Thánh và Thủ quỹ Hội Thánh, mỗi chức danh tối đa một người đảm nhiệm tại cùng thời điểm, cho phép để trống khi chưa bổ nhiệm. Chức danh bổ sung do Hội Thánh tự thiết lập (ví dụ Phó Thư ký, Phó Thủ quỹ, Ủy viên), có thể nhiều người đảm nhiệm cùng chức danh tùy nhu cầu; không giới hạn số chức danh bổ sung hoặc tổng số thành viên BTS. Các ví dụ không phải danh mục bắt buộc.

- Chọn người đang đảm nhiệm Chấp sự của chính Hội Thánh và có trạng thái Tín Hữu Đang sinh hoạt, ghi nhận kết quả bầu từ BCS; không chọn trực tiếp Tín Hữu chưa thuộc BCS, không tạo hồ sơ cá nhân hoặc hồ sơ Chấp sự thứ hai. Điều kiện kiêm nhiệm nhiều chức danh theo D-060.
- Ghi Chấp sự đảm nhiệm từ danh sách BCS (Quản nhiệm lấy từ Mục vụ), chức danh, ngày bắt đầu, ngày kết thúc khi thôi giữ chức danh; thông tin cá nhân lấy từ hồ sơ nguồn theo quyền. Hiển thị “Chấp sự [Tên] — [Chức danh Ban Trị Sự]” trong danh sách và thông tin Hội Thánh theo D-003/D-017/D-057. Thành viên BTS vẫn thuộc danh sách BCS, không đếm thêm Chấp sự vì chức danh BTS.
- Thôi giữ chức danh BTS không làm mất tư cách Chấp sự nếu vẫn đảm nhiệm BCS; thay đổi chức danh giữ lịch sử cũ theo D-038. Khi thôi đảm nhiệm Chấp sự phải xử lý chức danh BTS liên quan để bảo đảm BTS lấy từ BCS; trình tự kết thúc theo D-059; xử lý cảnh báo và kiêm nhiệm theo D-060. Chuyển CP/BN không mặc nhiên mất chức vụ; Ngưng sinh hoạt/Qua đời cảnh báo theo D-038/D-057, không tự chấm dứt chức vụ hoặc đổi quyền theo quy tắc chưa duyệt.
- **APPROVED (D-059):** nhiệm kỳ, ghi nhận bầu cử và trình tự kết thúc/thay đổi nhân sự theo mục tiếp theo. **APPROVED (D-060):** kiêm nhiệm và xử lý cảnh báo. **APPROVED (D-062):** trách nhiệm điều hành. **APPROVED (D-064–D-071):** nghiệp vụ tài chính BA-07. **APPROVED (D-073–D-080):** phân quyền. **OPEN — bàn giao:** chi tiết SRS. Chức danh không mặc nhiên cấp quyền quản trị hoặc chỉnh sửa tài chính; không thay đổi giới hạn quyền Mục sư quản nhiệm D-019.

### Nhiệm kỳ, ghi nhận bầu cử và thay đổi nhân sự (D-059)

**APPROVED:** Hội Thánh thiết lập nhiệm kỳ BCS/BTS từ 1–4 năm theo D-129; không bắt buộc thiết lập nhiệm kỳ ngay khi khởi tạo hoặc trước khi sử dụng hệ thống. Quản lý tên nhiệm kỳ (bắt buộc), ngày bắt đầu (bắt buộc), ngày kết thúc dự kiến (tính theo thời hạn 1–4 năm đối với BCS/BTS), ghi chú (tùy chọn), danh sách BCS từ hồ sơ Tín Hữu và BTS từ BCS theo D-057/D-058. Giữ thời gian đảm nhiệm thực tế và lịch sử, phân biệt ngày kết thúc dự kiến với ngày kết thúc thực tế.

- Hội Thánh tổ chức bầu cử bên ngoài hệ thống theo quy chế của mình. Phần mềm chỉ ghi nhận kết quả: chọn Chấp sự đã được bầu từ Tín Hữu đủ điều kiện D-057, chọn BTS từ BCS theo D-058 và ghi chức danh, xác nhận danh sách và ngày hiệu lực, cập nhật nhân sự đang đảm nhiệm và bảo toàn lịch sử. Cho phép ghi nhận từng người hoặc nhiều người trong cùng một lần cập nhật; giữ giới hạn chức danh và quan hệ BTS thuộc BCS. Không tổ chức bầu cử trực tuyến, quản lý ứng cử viên, phiếu bầu, kiểm phiếu hoặc tỷ lệ trúng cử trong MVP.
- Cho phép bổ sung, thay thế, thay đổi chức danh, kết thúc đảm nhiệm giữa nhiệm kỳ theo kết quả thực tế và quyền được cấp. Ghi ngày bắt đầu/kết thúc; khi thay người hoặc đổi chức danh, kết thúc giai đoạn cũ và ghi giai đoạn mới, không ghi đè lịch sử. Tái đắc cử ghi giai đoạn đảm nhiệm mới, dùng hồ sơ cũ. Thôi chức danh BTS giữ tư cách Chấp sự nếu còn đảm nhiệm. Khi thôi đảm nhiệm Chấp sự, hiển thị các chức danh BTS liên quan để người có thẩm quyền xác nhận kết thúc đồng thời, bảo đảm không còn chức danh BTS hiệu lực mà không có tư cách Chấp sự tương ứng. Không xóa hồ sơ hoặc lịch sử.
- Khi có ngày kết thúc dự kiến, Hội Thánh có thể cấu hình thời điểm thông báo trước; hệ thống cảnh báo sắp hết nhiệm kỳ. Không tự động kết thúc chức vụ hoặc đổi quyền chỉ vì đến hạn dự kiến; người có thẩm quyền xác nhận kết quả nhiệm kỳ mới, gia hạn hoặc thay đổi nhân sự theo thực tế. Không mặc định thời điểm hay số ngày thông báo minh họa.
- Lịch sử chức vụ tự ghi từ nghiệp vụ nguồn theo D-038, tra cứu theo quyền, không tạo phân hệ lịch sử riêng. Giữ dữ liệu và không tự cấp quyền theo chức vụ; chuyển CP/BN và thay đổi trạng thái Tín Hữu theo quyết định đã duyệt, xử lý cảnh báo chức vụ theo D-060.
- Ban Điều Hành Chi Phái/Ban Ngành tiếp tục ghi nhận người, chức vụ, ngày bắt đầu và ngày kết thúc theo D-046/D-052, ghi nhận nhân sự được chọn theo thực tế; không bắt buộc có nhiệm kỳ giống BCS/BTS, không xây dựng quản lý nhiệm kỳ/bầu cử phức tạp cho các đơn vị trong MVP.
- **APPROVED (D-060):** kiêm nhiệm, số người từng chức danh CP/BN và xử lý cảnh báo/chức vụ. **APPROVED (D-061):** nhân sự phụ trách cơ sở. **APPROVED (D-062):** trách nhiệm điều hành. **APPROVED (D-064–D-071):** tài chính BA-07. **APPROVED (D-073–D-080):** quyền theo BA-09. **OPEN — bàn giao:** luồng, lịch thông báo, hiệu lực và tiêu chí kiểm chứng chi tiết SRS/ARCHITECTURE. Không mở rộng nghiệp vụ hoặc tự đổi quyền.

### Kiêm nhiệm và xử lý chức vụ Ban Điều Hành (D-060)

**APPROVED:** một Tín Hữu có thể kiêm nhiệm nhiều chức vụ tại các tổ chức khác nhau trong cùng Hội Thánh, không giới hạn tổng số chức vụ tại các tổ chức khác nhau nếu đáp ứng điều kiện từng chức vụ. Dùng một hồ sơ nguồn, không nhân bản hồ sơ; giữ điều kiện BCS/BTS theo D-057/D-058, CP theo D-046, BN và người phụ trách Ban con theo D-052. Cho phép một người phụ trách nhiều Ban khi đáp ứng D-052; chức vụ ngoài Ban không tự tạo quan hệ thành viên.

- Giữ giới hạn D-060: mỗi chức danh Thư ký/Thủ quỹ Hội Thánh thuộc BTS, Trưởng Chi Phái/Thủ quỹ thuộc CP, và Trưởng Ban/Thủ quỹ nếu được thiết lập tại BN có tối đa một người đồng thời; cho phép để trống. Không cùng một người kiêm cả hai chức danh của cặp tương ứng trong cùng tổ chức. D-062 chỉ điều chỉnh cơ cấu/danh mục BN thành tùy chọn, không thay đổi giới hạn đảm nhiệm; chức danh khác linh hoạt, có thể kiêm nhiệm theo nhu cầu và điều kiện đã duyệt. HN/DN áp dụng riêng D-061.
- Chuyển CP theo D-041: cảnh báo chức vụ bị ảnh hưởng; người có thẩm quyền xác nhận kết thúc chức vụ tại CP cũ khi không còn đáp ứng điều kiện D-046, bổ sung người thay thế nếu cần. Không tự chuyển chức vụ sang CP mới. Chuyển BN theo Tiễn–Đón D-050 vẫn thực hiện đúng tuổi, không chặn vì chức vụ; cảnh báo người có thẩm quyền xác nhận tiếp tục phụ trách Ban cũ nếu đáp ứng ngoại lệ D-052 hoặc kết thúc chức vụ. Không thay đổi tư cách Chấp sự/BTS chỉ vì chuyển CP/BN.
- Ngưng sinh hoạt: cảnh báo, người có thẩm quyền xử lý chức vụ bị ảnh hưởng; Qua đời: cảnh báo và xác nhận kết thúc các chức vụ còn hiệu lực. Sinh hoạt trở lại không tự khôi phục chức vụ cũ. Không tự kết thúc chức vụ chỉ vì sự kiện cảnh báo; không đưa người không đáp ứng điều kiện vào bổ nhiệm mới. Thôi Chấp sự xử lý đồng thời BTS theo D-059. Trước xác nhận ngừng CP/BN (D-045/D-055), xử lý toàn bộ chức vụ còn hiệu lực của đơn vị, gồm người phụ trách Ban con khi liên quan.
- Giữ lịch sử chức vụ, hồ sơ và dữ liệu tài chính; phân biệt chức vụ nghiệp vụ với quyền hệ thống. Không mặc nhiên cấp, thu hồi hoặc mở rộng quyền từ chức danh/kiêm nhiệm; người có thẩm quyền rà soát quyền khi thay đổi chức vụ, chi tiết cấp/thu hồi và phạm vi quyền thuộc BA-09, không thay đổi D-019. Tài chính độc lập theo D-044/D-054, không tự chuyển quỹ.
- **APPROVED (D-061):** nhân sự phụ trách HN/DN. **APPROVED (D-062):** trách nhiệm điều hành. **APPROVED (D-064–D-071):** tài chính BA-07. **APPROVED (D-073–D-080):** quyền theo BA-09. **APPROVED (D-082–D-089):** thống kê BA-10. **OPEN — bàn giao:** luồng cảnh báo, điều kiện hiệu lực và kiểm chứng chi tiết thuộc SRS/ARCHITECTURE.

### Nhân sự phụ trách Hội Nhánh và Điểm Nhóm (D-061)

**APPROVED:** mỗi Hội Nhánh/Điểm Nhóm có hai chức vụ Người phụ trách và Thủ quỹ, mỗi chức vụ tối đa một người đảm nhiệm tại cùng thời điểm, được để trống khi thành lập hoặc chưa phân công; nhân sự hỗ trợ tùy nhu cầu, không giới hạn số lượng. Không cho phép một người đồng thời giữ cả hai chức vụ cố định tại cùng cơ sở. Không tạo BCS/BTS, CP/BN hoặc cơ cấu Mục vụ riêng tại cơ sở; giữ phạm vi danh sách sinh hoạt, tài chính và thống kê D-034/D-035, không tạo tenant riêng.

- Nguồn nhân sự: người đang phục vụ Mục vụ của Hội Thánh chủ quản, Chấp sự hoặc Tín Hữu chính thức Đang sinh hoạt của cùng Hội Thánh theo điều kiện chức vụ tương ứng. Người phục vụ Mục vụ ngoài danh sách Tín Hữu chính thức dùng hồ sơ Mục vụ theo D-027; người sinh hoạt bên ngoài không mặc nhiên đủ điều kiện chỉ vì sinh hoạt tại cơ sở. Không bắt buộc Người phụ trách là Chấp sự, không truy cập hồ sơ Hội Thánh khác hoặc tự tạo hồ sơ mới; việc phân công không tự tạo quan hệ sinh hoạt tại cơ sở, không thay đổi tư cách Tín Hữu/CP/BN.
- Người phụ trách chịu trách nhiệm quản lý danh sách người sinh hoạt, theo dõi tình hình sinh hoạt, thống kê và báo cáo; theo dõi tài chính, nhập thu chi nếu được cấp quyền phù hợp. Thủ quỹ chịu trách nhiệm theo dõi/quản lý tài chính, nhập thu chi; tham gia quản lý danh sách, thống kê/báo cáo theo quyền. Nhân sự hỗ trợ theo công việc được phân công và quyền tương ứng. Đây là trách nhiệm nghiệp vụ, không phải ma trận quyền; không tự cấp quyền và giữ D-019. Tài chính và báo cáo của từng cơ sở độc lập theo D-020/D-034, dùng chung chức năng tài chính.
- Cho phép một người phụ trách nhiều Hội Nhánh/Điểm Nhóm và kiêm nhiệm chức vụ khác khi được Hội Thánh phân công, đáp ứng điều kiện từng chức vụ, giữ giới hạn hai chức vụ cố định tại từng cơ sở. Ghi nhận ngày bắt đầu, ngày kết thúc đảm nhiệm và lịch sử thay đổi; hỗ trợ thay đổi nhân sự, cảnh báo khi không còn đáp ứng điều kiện hoặc kết thúc phục vụ. Không tự kết thúc chức vụ, thay đổi quyền hoặc tư cách Tín Hữu do cảnh báo; xử lý theo người có thẩm quyền và giữ lịch sử theo D-038/D-060. Khi thay Người phụ trách/Thủ quỹ, giữ toàn bộ danh sách sinh hoạt, thu chi, số dư và lịch sử của cơ sở.
- **APPROVED (D-062):** trách nhiệm điều hành tổng thể. **APPROVED (D-073–D-080):** ma trận quyền, phạm vi truy cập, cấp/thu hồi và chuyển giao, quyền tài chính/giám sát theo D-064–D-071. **APPROVED (D-082–D-089):** thống kê BA-10. **OPEN — bàn giao:** luồng cảnh báo, điều kiện và tiêu chí kiểm chứng chi tiết SRS/ARCHITECTURE. Không mặc định quyền giám sát toàn bộ của Hội Thánh chủ quản hoặc mở thêm phân hệ.

### Trách nhiệm điều hành và phạm vi nghiệp vụ (D-062)

**APPROVED:** chủ dự án đính chính cơ cấu Ban Điều Hành CP/BN và phê duyệt BA-06.6. CP thường có hai người (Trưởng Chi Phái, Thủ quỹ), có thể bổ sung theo nhu cầu, không bắt buộc đủ hai người. BN thường có từ năm người trở lên (một Trưởng Ban, một Phó Ban, một Thủ quỹ, một Thư ký và các Ủy viên), tất cả chức danh tùy chọn, không bắt buộc đủ năm người hay danh mục chức danh. Không giới hạn tổng số nhân sự của CP/BN. D-062 làm rõ D-043 và thay thế riêng phần bắt buộc danh mục chức danh BN của D-052; giữ giới hạn đảm nhiệm và kiêm nhiệm đã duyệt D-060, bao gồm Trưởng Ban/Thủ quỹ nếu được thiết lập. Không coi các số lượng minh họa là ràng buộc mới. Giữ nguồn nhân sự, lịch sử, phân bổ thành viên, tài chính độc lập và phạm vi Ban con đã duyệt.

Trách nhiệm nghiệp vụ cấp Hội Thánh (không phải ma trận quyền):
- Quản nhiệm phụ trách Mục vụ, theo dõi tình hình Hội Thánh; Phụ tá hỗ trợ Quản nhiệm và thực hiện nhiệm vụ được phân công; Nhân sự thực hiện công việc được giao theo D-019/D-027.
- Chấp sự tham gia điều hành công việc Hội Thánh; Thư ký Hội Thánh quản lý hồ sơ, thông tin tổ chức, tổng hợp báo cáo; Thủ quỹ Hội Thánh quản lý quỹ, thu chi và báo cáo tài chính Hội Thánh; chức danh bổ sung theo nhiệm vụ Hội Thánh phân công.

Trách nhiệm tại đơn vị trực thuộc, nếu có người được phân công chức vụ:
- Trưởng Chi Phái quản lý Tín Hữu và hoạt động CP, theo dõi tài chính; Trưởng Ban quản lý Ban viên, Ban con, Tiễn–Đón, hoạt động Ban và theo dõi tài chính theo D-044/D-052/D-054; giữ quyền cấu hình tuổi/lịch Tiễn–Đón cấp Hội Thánh D-053.
- Người phụ trách HN/DN quản lý người sinh hoạt, theo dõi tình hình sinh hoạt, thống kê/báo cáo và tài chính theo quyền D-061. Thủ quỹ mỗi đơn vị quản lý tài chính của đơn vị tương ứng, nhập liệu theo quyền và quy trình BA-07. Người phụ trách Ban con quản lý thành viên nhóm được phân công, không tạo Ban Điều Hành/quỹ riêng; chức danh khác theo nhiệm vụ thực tế.
- Mỗi HT/CP/BN/HN/DN có dữ liệu, sổ thu chi, số dư và báo cáo tài chính độc lập; dùng chung chức năng. Thủ quỹ Hội Thánh không mặc nhiên được chỉnh sửa tài chính đơn vị trực thuộc. Giữ nguyên D-019: Mục sư quản nhiệm không được chỉnh sửa hoặc điều chỉnh dữ liệu tài chính Hội Thánh; D-078 cụ thể hóa Quản nhiệm chỉ xem/giám sát tài chính HT theo quyền, không thực hiện thao tác ghi tài chính HT; không quy trình duyệt từng giao dịch theo D-067.
- Chuyển giao nhân sự: giữ hồ sơ, danh sách, tài chính và lịch sử; ghi người mới và thời gian hiệu lực, rà soát/cấp/thu hồi quyền theo BA-09. Dùng tài khoản cá nhân, không tạo tài khoản dùng chung hoặc tài khoản mới chỉ vì đổi chức vụ; không tự thay đổi quyền người không liên quan, không tự chuyển quỹ/thay đổi số dư do chuyển giao. Trách nhiệm không tự cấp quyền; giữ cách ly Hội Thánh.
- Không xây dựng phân hệ quản lý công việc, nhân sự chuyên sâu, quy trình phê duyệt hành chính hoặc lịch sử riêng trong MVP. Không mở rộng mô hình cơ sở theo D-034 hoặc phạm vi sau MVP.

**Bàn giao BA-06:** COMPLETED theo D-063; sáu nhóm D-057–D-062 đã duyệt, kiểm định và nghiệm thu ở cấp BA, xem [báo cáo BA-06](reports/BA-06.md). BA-07 được giao tiếp nhận nghiệp vụ tài chính theo D-063. APPROVED: nghiệp vụ tài chính D-064–D-071 (BA-07 COMPLETED D-072), tài khoản, ma trận quyền, cấp/thu hồi và phạm vi truy cập D-073–D-080. APPROVED (D-087/D-089): chỉ số nhân sự điều hành, thành viên, báo cáo từng đơn vị/tổng hợp không đếm trùng. OPEN: SRS/ARCHITECTURE luồng, hiệu lực, dữ liệu, lịch sử, kiểm soát quyền và tiêu chí kiểm chứng. Không tự phê duyệt nội dung phụ thuộc; nghiệm thu BA-06 không đồng nghĩa nghiệm thu BA-07/09/10 hoặc đặc tả/thiết kế.

## BA-07 — Tài chính

### Tài chính cấp Hội Thánh — tài sản chung và phân bổ quỹ (D-133)

**APPROVED — nghiệp vụ được chủ dự án chốt 02/01/2027; đã có Site demo, chưa triển khai Django.** Phần này thay thế các giới hạn mâu thuẫn của D-064/D-066/D-068/D-070/D-071 chỉ đối với chính HT (đặc biệt đúng hai quỹ cố định, cấm âm quỹ cố định, quỹ nguồn phải đủ số dư và chỉ chọn Tự trị/Xây dựng khi quyết toán). CP/BN giữ quỹ độc lập; HN/DN giữ D-130, bao gồm điều kiện không gộp quỹ tạm âm; không gộp hoặc tự chuyển tài sản các đơn vị vào HT. Không bổ sung tài chính Ban ngành, Chi phái, Điểm nhóm, Hội Nhánh vào module này.

- **Hai sổ logic, một nguồn tài sản:** sổ phân bổ theo quỹ và sổ tài sản thực tế HT giữ chung. Số dư VNĐ quỹ chỉ phản ánh mục đích sử dụng, không phải tiền mặt riêng. Tổng số dư VNĐ các quỹ = tiền mặt VNĐ + tổng gốc các sổ tiết kiệm VNĐ; vàng đối chiếu theo số chỉ (và loại nếu có), ngoại tệ theo từng nguyên tệ. Không định giá hay quy đổi vàng/ngoại tệ trong thống kê; không tính một tổng VNĐ cộng tài sản khác. Tổng tài chính thể hiện tập hợp tiền VNĐ, vàng và từng ngoại tệ. Tổng quan chung eChurch không hiện KPI tài chính (D-132).
- **Quỹ:** mặc định Tự trị, Xây dựng; cho thêm quỹ cố định theo nhu cầu, nhiều quỹ tạm thời riêng từng đợt/năm (Giáng sinh, Phục sinh, Thánh Kinh Hè là ví dụ, không seed tự động). Tên, ngày bắt đầu, ngày kết thúc dự kiến đối với tạm thời, ghi chú; từng quỹ có giao dịch, sổ, số dư đầu/cuối kỳ, thu/chi, điều chuyển, vàng/ngoại tệ, rà soát và Excel riêng. Tạo, chỉnh sửa, xóa quỹ chưa có lịch sử; quỹ có lịch sử chỉ ngừng/lưu trữ theo điều kiện và quyền, giữ dữ liệu; không xóa tài sản còn phân bổ. Quỹ tạm không tự kết sổ theo ngày dự kiến.
- **Dấu số:** tất cả giá trị nhập thu/chi, số lượng bán và đơn giá phải dương; số dư VNĐ bất kỳ quỹ HT (cố định hoặc tạm) được âm, không chặn dựa riêng số dư quỹ. Tiền thực tế, gốc tiết kiệm, vàng và mỗi nguyên tệ không âm; không hoàn tất khoản chi thực tế vượt nguồn tiền thanh toán hiện có. D-064/D-066 cấm âm quỹ đơn vị vẫn giữ tại đơn vị tương ứng.
- **Thu:** quỹ mặc định từ quỹ đang mở; người dâng tìm realtime từ hồ sơ được phép, hoặc nhập tên ngoài/ẩn danh; riêng Tự trị có Lạc hiến (tiền hộp, khoản dâng chung). Ngày và giờ phát sinh mặc định hiện tại, cho chỉnh trong kỳ được phép, khác thời điểm nhập tự ghi; loại tài sản VNĐ/vàng/ngoại tệ; VNĐ nhập số dương tự chuyển thành chữ; vàng nhập số chỉ dương (có phần thập phân), ngoại tệ nhập loại tiền và số lượng dương. Không nhập giá vàng/tỷ giá khi dâng; tăng đúng tài sản ở quỹ và sổ tài sản HT. Giữ bảo mật người dâng, không tạo hồ sơ TH vì dâng. Chứng từ/ghi chú theo giới hạn hiện hữu. D-065 danh mục và D-066 nội dung/hình thức thanh toán vẫn là baseline; thay đổi yêu cầu danh mục/hình thức cụ thể còn OPEN.
- **Chi:** ngày giờ, quỹ, nội dung, số tiền VNĐ dương, tự thành chữ; người nhận/ghi chú/chứng từ tùy chọn theo D-066; giảm quỹ và tiền thực tế. Ghi theo số tiền thực thanh toán, quỹ có thể âm. Chi trực tiếp bằng vàng/ngoại tệ chưa chốt.
- **Bán vàng/ngoại tệ:** trong quỹ có tài sản, chọn loại, nhập số lượng và đơn giá VNĐ thủ công, ngày giờ; tự tính thành tiền = số lượng × đơn giá. Không vượt tồn của đúng quỹ, loại tài sản và tổng tài sản. Giao dịch nguyên tử giảm số lượng quỹ và tồn chung, đồng thời tăng VNĐ của chính quỹ và tiền thực tế. Thu chuyển đổi tài sản riêng trong báo cáo VNĐ, không phải dâng hiến mới; không áp tỷ giá định kỳ, không nhập hai giao dịch rời.
- **Điều chuyển:** quỹ nguồn/đích khác nhau thuộc chính HT, cả cố định và tạm đang hoạt động; số tiền dương, ngày giờ, lý do; quyền cả hai phía. Một giao dịch đối ứng giảm nguồn/tăng đích cùng số tiền, có thể làm âm số dư VNĐ quỹ nguồn; không đổi tiền mặt, tiết kiệm hay tổng VNĐ, loại khỏi tổng thu/chi hợp nhất. Sửa/hủy xử lý đồng thời cả hai phía. Không chuyển tự động sang đơn vị độc lập.
- **Kết sổ quỹ tạm:** chọn bất kỳ quỹ cố định đang hoạt động. Dư VNĐ dương chuyển sang quỹ đích; âm bù trừ bằng giảm số dư VNĐ quỹ cố định (được âm); bằng 0 không có leg VNĐ. Vàng/ngoại tệ còn lại chuyển nguyên số lượng tương ứng, không bán/quy đổi bắt buộc. Tất cả cùng một nghiệp vụ có xác nhận/quyền/kỳ hợp lệ; hậu điều kiện mọi tài sản của quỹ tạm về 0, đóng chỉ đọc, giữ lịch sử và báo cáo. Không thay đổi tài sản thực tế HT vì kết sổ.
- **Sổ tiết kiệm:** quản lý nhiều sổ độc lập thuộc HT, không gắn quỹ nguồn; ngân hàng, số sổ, người đứng tên, gốc, ngày gửi/kỳ hạn/lãi suất/ngày đáo hạn, hình thức nhận lãi, ghi chú là trường giao diện đề xuất. Mở sổ, rút một phần nếu phù hợp, tất toán gốc chỉ chuyển giữa tiền mặt và tiền gửi, không thu/chi và không thay đổi số dư quỹ. Tái tục gốc không đổi tổng tiền/quỹ. Lãi dự kiến chỉ là thông tin, không ghi thu; khi nhận lãi thực tế, nhập số tiền dương và chọn quỹ tiếp nhận, nhận tiền mặt hoặc nhập gốc; đồng thời tăng VNĐ quỹ và tài sản tương ứng một lần. Lưu lịch sử và nhắc sắp đáo hạn. Không thực hiện chuyển tiền thật hay đồng bộ ngân hàng.
- **Khởi tạo/đối chiếu:** khai báo ngày bắt đầu và tồn tiền mặt, từng sổ, vàng, từng nguyên tệ thực tế; phân bổ tồn theo quỹ khớp tổng từng loại; tồn khởi tạo không là thu, số dư tính từ sổ, không nhập lại mỗi kỳ. Kiểm tra cân đối sổ sách khác kiểm kê thực tế: nhập số thực kiểm và báo chênh lệch; không tự chỉnh số dư cho cân. Cảnh báo dấu hiệu trùng, thiếu đối ứng, sai tồn hoặc chuyển đổi, còn dư quỹ đã đóng, sổ tất toán còn gốc; sửa/hủy có lý do, audit trước/sau và tính lại kỳ ảnh hưởng theo D-067, không tạo tồn vật chất âm tại một mốc lịch sử. Giữ cơ chế khóa/mở kỳ đã duyệt; thay đổi chính sách khóa định kỳ HT vẫn OPEN. Không tự bỏ quyền, giới hạn Quản nhiệm, chứng từ, lịch sử hay tenant.
- **Báo cáo:** Tháng/Quý/Năm/khoảng tùy chọn, số dư tại cuối kỳ, lọc theo quỹ/loại tài sản/giao dịch; đầu kỳ + thu VNĐ - chi VNĐ + chuyển vào - chuyển ra + điều chỉnh hợp lệ = cuối kỳ (tách thu dâng, thu bán, thu lãi). Tổng hợp toàn HT loại chuyển/quyết toán nội bộ, gửi/rút gốc và tồn khởi tạo khỏi thu/chi; vàng, nguyên tệ có sổ nhập/bán/chuyển/tồn riêng. Excel theo đúng bộ lọc và quyền, từng quỹ, tổng hợp, sổ tiết kiệm, quyết toán, đối chiếu; truy xuống giao dịch nguồn.

**PROPOSED — bố cục giao diện chi tiết đã trình chủ dự án, bàn giao thiết kế, chưa triển khai:** sáu tab Tổng quan / Quỹ cố định / Quỹ tạm thời / Sổ tiết kiệm / Báo cáo / Thiết lập. Tổng quan: block tổng tiền VNĐ (tiền mặt và tiết kiệm), vàng theo chỉ và ngoại tệ từng loại, số dư các quỹ, thu chi theo kỳ, sổ sắp đáo hạn, quỹ chờ kết sổ, rà soát; tuyệt đối không định giá quy đổi. Quỹ: thẻ tên căn giữa 22px, tối đa 7/hàng theo D-132; chọn quỹ cập nhật KPI đầu kỳ/thu/chi/cuối kỳ, điều chuyển đến/đi, vàng, ngoại tệ; không hiện tiền mặt/tiết kiệm của riêng quỹ. Nút Ghi nhận thu, Ghi nhận chi, Bán vàng/Ngoại tệ, Điều chuyển; tab lọc sổ tất cả/thu/chi/vàng/ngoại tệ/điều chuyển, lọc nâng cao, rà soát, Excel; chi tiết và sửa giao dịch bằng sidebar. Quỹ tạm thêm trạng thái, lọc năm, ngày kết thúc dự kiến, Kết sổ chọn quỹ cố định, preview xử lý dư/thiếu/hiện vật. Sổ tiết kiệm: KPI số sổ, tổng gốc, lãi dự kiến, sắp đáo hạn; danh sách thẻ ngân hàng/gốc/kỳ hạn/ngày đáo hạn/trạng thái, thêm, nhận lãi, tái tục, rút/tất toán. Báo cáo dùng bảng và drilldown; Thiết lập chỉ dữ liệu khởi tạo, loại vàng/ngoại tệ, nhắc đáo hạn/đối chiếu và quyền theo baseline. Form sidebar phải chuẩn D-132 (click ngoài/dirty-state, Quay lại/Ghi nhận căn giữa, dropdown chung, realtime, nhập số và tự thành chữ; ngày/giờ cùng hàng), desktop nhiều cột, tablet linh hoạt, mobile một cột/thẻ giao dịch, không cuộn về đầu khi chọn quỹ. Trường thiết lập/cấu hình bổ sung chưa được chốt riêng không tự biến thành yêu cầu bắt buộc.

**OPEN trước triển khai tương ứng:** (1) tài khoản thanh toán ngân hàng thường dùng nhận chuyển khoản, cách đưa vào tổng tiền và nguồn thanh toán; mô hình đã chốt hiện chỉ tiền mặt + tiết kiệm, không tự bỏ khả năng chuyển khoản baseline D-066 hoặc ghi nhầm tiền chuyển khoản thành tiền mặt; (2) chi trực tiếp vàng/ngoại tệ; (3) có tiếp tục bắt buộc danh mục chi theo D-065/D-066 hay chỉ nội dung; (4) chính sách chốt/khóa tháng/năm HT, giữ D-067 cho đến quyết định mới. Đặc tả không cấp quyền thay đổi Django, Site, DB, quyền/hạ tầng hoặc deploy.

### Dự án & Công việc — tài chính cấp Hội Thánh (D-134)

**APPROVED 02/01/2027.** Bổ sung tab Dự án & Công việc vào Tài chính cấp Hội Thánh theo D-133, giữ các tab quỹ, lịch sử và tiết kiệm. Dự án là đối tượng theo dõi mục đích nhiều tháng/năm, không là quỹ mới/đơn vị giữ tiền.
- Tạo/chỉnh sửa qua Right Sidebar: tên, người phụ trách từ nhân sự HT, ngày bắt đầu, ngày dự kiến hoàn thành tùy chọn, kinh phí dự tính VNĐ tùy chọn, quỹ tiếp nhận dâng hiến cố định của HT đang hoạt động (Tự trị/Xây dựng hoặc cố định được cấu hình theo D-133), ghi chú. Không có lựa chọn quỹ tạm riêng/cấp kinh phí/phân bổ. Ngày bắt đầu và ngày kết thúc thực tế là căn cứ trạng thái; dự kiến không tự đóng.
- Kinh phí dự tính chỉ là số tham khảo, có thể điều chỉnh và lưu lịch sử; không tạo bất kỳ bút toán/giữ tiền/hạn mức hay tính phần trăm huy động. Không chặn chi vì vượt dự tính; D-133 cho âm số dư VNĐ quỹ, vẫn kiểm tiền thực tế đủ, quyền và khóa kỳ.
- Ghi thu trực tiếp tại dự án mặc định quỹ tiếp nhận; hoặc ghi từ quỹ cố định phù hợp, chọn tùy chọn dự án. Ngày giờ, người dâng (tín hữu tìm realtime, cá nhân/tổ chức/HT khác, ẩn danh), số tiền, loại tài sản và ghi chú/hình thức tiếp nhận theo form hiện hành. Không thêm textbox nội dung thu riêng. Không tạo TH vì dâng. Thu chỉ tăng quỹ/tài sản một lần và được truy xuất tại dự án. Không tự đổi quỹ tiếp nhận của giao dịch lịch sử; thay mặc định không được làm sai nguồn cũ.
- Chi chủ yếu là nguồn quỹ HT; chọn quỹ cố định chi trả, nội dung chi chi tiết, danh mục chi, người nhận trong/ngoài HT (cá nhân/tổ chức), ngày giờ, số tiền VNĐ, hình thức thanh toán, ghi chú/chứng từ nếu được phép. Cùng giao dịch sổ quỹ và dự án, không nhập lại, không trung gian, không gắn chuyển giữa quỹ thành chi dự án. Giữ quyền và lịch sử chỉnh sửa; không xóa/hủy từ UI mới.
- Danh sách thẻ dự án, chi tiết 3 KPI: tổng chi thực tế từ quỹ HT; tổng dâng hiến VNĐ; chênh lệch chi − thu (có thể âm, không gọi số dư quỹ/không suy diễn khoản dâng đã sử dụng). Vàng/ngoại tệ hiển thị nguyên đơn vị theo D-133, không quy đổi hoặc cộng vào VNĐ; bán tài sản là chuyển đổi không phải dâng mới. Kinh phí dự tính chỉ hiện thông tin/tổng kết để đối chiếu thủ công.
- Không biểu đồ, không thanh tiến độ. Hai block thông tin và tổng hợp theo quỹ chi trả, nguồn dâng trong/ngoài/ẩn danh; bảng chi phí theo danh mục, sổ giao dịch mặc định Khoản chi, tab Dâng hiến/Tất cả, lọc quỹ và tháng/quý/năm/từ–đến/toàn bộ dự án; chi tiết từng bản ghi, xuất Excel toàn kỳ, báo cáo in/PDF qua trình duyệt. Tổng các chỉ số theo kỳ, không đổi theo lọc loại/quỹ của sổ chi tiết.
- Kết thúc dự án chọn ngày thực tế không trước ngày bắt đầu hoặc giao dịch cuối, ghi chú; tổng kết toàn bộ thời gian và lưu chỉ đọc. Không tự phát sinh giao dịch, không kết chuyển/quyết toán một quỹ giả. Nếu còn khoản dâng dành riêng xử lý theo mục đích và quyết định HT, không suy từ chênh lệch báo cáo là số tiền có thể tự do sử dụng. Không thay D-130 đơn vị trực thuộc.

### Hội Nhánh/Điểm Nhóm đa quỹ v145 (D-130)
Áp dụng [HOI_NHANH_DIEM_NHOM](HOI_NHANH_DIEM_NHOM.md). Từng HN/DN hai quỹ cố định Tự trị/Xây dựng và nhiều tạm; xóa tạm chỉ khi chưa có lịch sử, gộp số dư không âm đúng ngày vào quỹ cố định cùng đơn vị, khóa chỉ đọc, giữ lịch sử. Chuyển nội bộ nguyên tử, loại khỏi thu/chi hợp nhất; CP/BN một quỹ; cơ chế HT riêng được cập nhật theo D-133 phía trên. Không thay đổi quyền người dâng, hạch toán, khóa kỳ hay giới hạn upload chứng từ. Khi ngừng đơn vị kiểm mọi quỹ, không chỉ một quỹ.
- APPROVED (D-004/D-015/D-020): tài chính Hội Thánh, Chi Phái, Ban Ngành, Hội Nhánh, Điểm Nhóm và Ban Chuyên Trách (khi triển khai sau MVP) độc lập. Mỗi đơn vị có dữ liệu thu, chi, sổ thu chi, số dư và báo cáo riêng; giao dịch của một đơn vị không tự động làm thay đổi sổ thu chi hoặc số dư của đơn vị khác.
- APPROVED (D-014/D-015/D-022): trong giai đoạn 1 (MVP), Hội Thánh, Chi Phái, Ban Ngành, Hội Nhánh và Điểm Nhóm quản lý thu, chi, số dư và báo cáo cơ bản theo đơn vị độc lập. Tài chính Ban Chuyên Trách chuyển giai đoạn 2. Quyền quản trị Ban Ngành xem BA-04; ràng buộc Mục sư quản nhiệm xem BA-09.
- APPROVED (D-044): Chi Phái dùng chung chức năng tài chính Hội Thánh, sổ/dữ liệu/số dư/báo cáo riêng; Trưởng Chi Phái theo dõi tài chính và báo cáo, Thủ quỹ quản lý và nhập thu chi theo quyền được cấp; không tự cấp quyền theo chức danh. Báo cáo cơ bản theo kỳ gồm thu, chi, số dư đầu/cuối kỳ; thay đổi thành viên hoặc Thủ quỹ không làm thay đổi quỹ hoặc mất dữ liệu tài chính. Xem [BA-03](#tài-chính-và-thống-kê-chi-phái-d-044); nghiệp vụ theo D-064–D-071, quyền giám sát theo D-078; đặc tả chi tiết thuộc SRS.
- APPROVED (D-054): Ban Ngành dùng chung chức năng tài chính, sổ/dữ liệu/số dư/báo cáo độc lập, Ban con không có quỹ riêng. Phạm vi chức năng, trách nhiệm Trưởng Ban/Thủ quỹ và báo cáo đầu kỳ, thu, chi, chênh lệch, cuối kỳ theo [BA-04](#tài-chính-và-thống-kê-ban-ngành-d-054); giữ dữ liệu khi thay nhân sự/chuyển Ban viên, không tự cấp quyền hoặc chuyển quỹ. Nghiệp vụ tài chính theo D-064–D-071, quyền giám sát theo D-078.
- APPROVED (D-034): Hội Nhánh/Điểm Nhóm sử dụng chung khuôn khổ quản lý tài chính của Hội Thánh chủ quản (thu, chi, số dư, thống kê/báo cáo theo quyền); mỗi đơn vị vẫn có sổ, dữ liệu và số dư độc lập theo D-004/D-020, không triển khai phân hệ tài chính riêng cho từng loại cơ sở. Không mặc định quyền giám sát hoặc quy trình tài chính chi tiết đã được chốt.
- APPROVED (D-061): Người phụ trách cơ sở theo dõi tài chính và có thể nhập thu chi theo quyền; Thủ quỹ chịu trách nhiệm theo dõi/quản lý tài chính và nhập thu chi theo quyền. Giữ dữ liệu, số dư và lịch sử khi đổi nhân sự; không tự cấp quyền từ chức vụ hoặc kiêm nhiệm. Xem [BA-06](#nhân-sự-phụ-trách-hội-nhánh-và-điểm-nhóm-d-061); nghiệp vụ tài chính theo D-064–D-071, quyền giám sát theo D-078.
- APPROVED (D-062): trách nhiệm tài chính theo chức vụ nếu được phân công; Thủ quỹ Hội Thánh không mặc nhiên chỉnh sửa quỹ đơn vị khác, không tự cấp quyền hoặc chuyển quỹ khi thay nhân sự. Nghiệp vụ theo D-064–D-071, quyền giám sát theo D-078; giữ D-019.
- APPROVED (D-064): mô hình sổ/quỹ, số dư khởi tạo, chuyển tiếp số dư và nguyên tắc quyết toán quỹ phát sinh theo mục dưới. APPROVED (D-065): danh mục các khoản thu và chi theo mục dưới. APPROVED (D-066): nhập liệu thu chi và chứng từ theo mục dưới. APPROVED (D-067): ghi nhận, sửa/hủy, khóa sổ, điều chỉnh số dư và lịch sử theo mục dưới. APPROVED (D-068): chuyển quỹ, kết chuyển và quyết toán quỹ phát sinh theo mục dưới. APPROVED (D-069): xử lý số dư khi thay đổi/ngừng đơn vị theo mục dưới. APPROVED (D-070): báo cáo tài chính theo kỳ theo mục dưới. APPROVED (D-071): báo cáo tổng hợp và giám sát tài chính theo mục dưới. Không triển khai kế toán kép trong MVP.
- APPROVED (D-071): tổng hợp tài chính của chính HT, bảng theo dõi đơn vị độc lập, giám sát và cảnh báo theo quyền. Giữ D-068/D-069. APPROVED (D-078): ma trận quyền tài chính, phạm vi xem/giám sát/xuất/chỉnh sửa và giới hạn Quản nhiệm. APPROVED (D-079): cấp/thu hồi/chuyển giao. APPROVED (D-080): bảo mật/lịch sử; không mặc định cấp Hội Thánh có quyền giám sát toàn bộ đơn vị.

### Mô hình sổ/quỹ và số dư khởi tạo (D-064)

**APPROVED:** quản lý sổ thu chi đơn giản, mỗi quỹ có sổ, dữ liệu, số dư và báo cáo riêng. Tài chính Hội Thánh độc lập với từng Chi Phái, Ban Ngành, Hội Nhánh, Điểm Nhóm; tổng quỹ Hội Thánh chỉ gồm các quỹ của chính Hội Thánh, không gồm số dư đơn vị trực thuộc. Dùng chung chức năng, không dùng chung tiền quỹ; không tự chuyển hoặc hợp nhất tài chính các đơn vị.

- Hội Thánh khởi tạo mặc định hai quỹ cố định hoạt động liên tục (D-133 cho thêm quỹ cố định): Quỹ Tự Trị và Quỹ Xây Dựng. Không tạo sẵn hoặc tự động tạo quỹ Giáng Sinh, Phục Sinh, Thánh Kinh Hè hay quỹ theo mùa khác. Khi phát sinh chương trình, người có quyền chủ động tạo quỹ theo nhu cầu, tên tự đặt, ngày bắt đầu bắt buộc, ngày kết thúc dự kiến tùy chọn, không giới hạn số quỹ phát sinh; mỗi đợt/năm có quỹ riêng, không ghi đè lịch sử đợt trước.
- Mỗi CP/BN có một quỹ và sổ thu chi; mỗi HN/DN tự khởi tạo Tự trị và Xây dựng, thêm quỹ tạm theo D-130; Ban con dùng chung quỹ Ban chính, Ngoài Chi Phái không có quỹ; không tạo quỹ riêng cho Mục vụ, BCS/BTS, tài chính BCT sau MVP. Các mục đích thu chi khác nhau phân loại bằng danh mục theo D-065.
- Khởi tạo tài chính từng quỹ: đơn vị xác định từ nguồn, ngày bắt đầu quản lý bắt buộc, số dư khởi tạo mặc định 0 đồng, cho phép khai báo tồn quỹ thực tế khi chuyển sang phần mềm, ghi chú tùy chọn, tự ghi người và thời điểm thực hiện. Không bắt buộc nhập lại lịch sử trước ngày bắt đầu. Số dư khởi tạo không là khoản thu phát sinh; được sửa theo quyền khi chưa phát sinh giao dịch, sau đó không sửa trực tiếp mà điều chỉnh có lịch sử theo D-067.
- Số dư tự tính từ số dư khởi tạo cộng thu hợp lệ trừ chi hợp lệ, bao gồm biến động kết chuyển nội bộ được ghi nhận; không nhập lại số dư thủ công. Không tạo sổ mới khi sang tháng/năm hoặc thay Thủ quỹ; số dư cuối kỳ trước là số dư đầu kỳ sau. Báo cáo tháng dùng cách gọi “Tháng [X] mang sang” (tháng trước, thể hiện năm khi cần, kể cả qua năm), khoản mang sang không là thu mới; tháng bắt đầu dùng số dư khởi tạo tương ứng. Giữ sổ và lịch sử khi đổi tên đơn vị, đổi nhân sự/chuyển thành viên.
- Quỹ phát sinh được phép âm để phản ánh thâm hụt thực tế, thay cho đề xuất cấm âm tuyệt đối. Khi quyết toán: dư thì kết chuyển phần dư vào Quỹ Tự Trị hoặc Quỹ Xây Dựng; thiếu thì chọn một trong hai quỹ cố định chi bù phần thiếu; bằng 0 thì kết thúc không cần kết chuyển. Hội Thánh chọn quỹ nhận/bù khi quyết toán, người có thẩm quyền xác nhận; không tự kết chuyển hoặc đóng theo ngày dự kiến. Sau khi xử lý hết dư/thiếu, đóng quỹ với số dư 0, không hiển thị trong danh sách quỹ đang hoạt động, giữ đầy đủ sổ/lịch sử/báo cáo để tra cứu. D-133 cho phép mọi quỹ HT âm VNĐ; giữ cấm âm quỹ đơn vị; trường hợp quỹ nguồn không đủ bù và chi tiết quyết toán theo D-068; hiệu lực giao dịch, sửa/hủy và khóa sổ theo D-067, không tự ghi nhận giao dịch sai thực tế hoặc đóng quỹ còn thâm hụt.
- Kết chuyển và bù thâm hụt giữa các quỹ thuộc chính Hội Thánh là biến động nội bộ, giảm quỹ chuyển và tăng quỹ nhận cùng số tiền, không thay đổi tổng tồn quỹ Hội Thánh; không tính trùng vào tổng thu/chi thực tế bên ngoài. Không đồng nhất với khoản hỗ trợ giữa các đơn vị độc lập theo D-068; xử lý ngừng đơn vị theo D-069, báo cáo theo kỳ D-070, tổng hợp/giám sát D-071. Giữ D-019 và nguyên tắc không tự cấp quyền theo chức vụ, phạm vi quyền BA-09.
- Ngoài MVP: kế toán kép, công nợ, tài sản cố định, khấu hao, đồng bộ ngân hàng tự động và kế toán chuyên nghiệp. **APPROVED (D-065/D-066):** danh mục, trường nhập thu chi và chứng từ. **APPROVED (D-067):** ghi nhận/sửa/hủy/điều chỉnh số dư, khóa sổ và lịch sử. **APPROVED (D-068):** chuyển quỹ, quyết toán và bù thâm hụt. **APPROVED (D-069):** xử lý số dư khi thay đổi/ngừng đơn vị. **APPROVED (D-070):** báo cáo theo kỳ. **APPROVED (D-071):** tổng hợp/giám sát. **APPROVED (D-073–D-080):** quyền theo BA-09. **OPEN — bàn giao:** chi tiết SRS/ARCHITECTURE.

### Danh mục các khoản thu và chi (D-065)

**APPROVED:** phân biệt quỹ và danh mục thu chi: quỹ có sổ/số dư riêng theo D-064; danh mục chỉ phân loại giao dịch của quỹ, không có số dư độc lập, không tạo quỹ mới. Mỗi quỹ quản lý danh mục thu và chi riêng theo nhu cầu; đơn vị tự thiết lập theo quyền, không bắt buộc dùng danh mục của Hội Thánh, không áp đặt danh mục cố định, không giới hạn số lượng. Danh mục một cấp trong MVP, không triển khai danh mục nhiều cấp.

- Ví dụ tham khảo, không phải danh mục bắt buộc hoặc tự tạo: Quỹ Tự Trị có thu tiền dâng phần mười, tiền dâng Chúa Nhật, cảm tạ, đặc biệt, hỗ trợ, thu khác; chi Mục vụ, nhân sự, điện nước, văn phòng phẩm, sinh hoạt, truyền giáo, thăm viếng, bảo trì, chi khác. Quỹ Xây Dựng có thu tiền dâng/hỗ trợ xây dựng, thu khác; chi vật liệu, nhân công, thi công, trang thiết bị, chi khác.
- CP/BN/HN/DN tự thiết lập theo nhu cầu, ví dụ thu tiền dâng, đóng góp, cảm tạ, hỗ trợ, thu khác; chi sinh hoạt, thăm viếng, thông công, quà tặng, chi khác. Ban con dùng chung quỹ Ban chính, không tạo danh mục gắn với quỹ riêng. Quỹ phát sinh có danh mục phù hợp từng chương trình (ví dụ thu tiền dâng/hỗ trợ Giáng Sinh, chi trang trí, âm thanh ánh sáng, quà, ẩm thực), không tự tạo quỹ hoặc danh mục theo mùa khi khởi tạo Hội Thánh.
- Quản lý danh mục: tạo, đổi tên, sắp xếp thứ tự, ngừng sử dụng, xóa danh mục chưa sử dụng theo quyền; không xóa danh mục đã phát sinh giao dịch. Ngừng sử dụng không làm mất giao dịch và báo cáo lịch sử, không dùng danh mục ngừng sử dụng cho giao dịch mới; đổi tên giữ liên kết dữ liệu, chi tiết hiển thị lịch sử thuộc SRS, giữ quy tắc D-067/D-070. Không tự thay đổi số dư vì đổi tên/ngừng danh mục.
- “Tháng X mang sang” tự tính, số dư khởi tạo không là thu phát sinh; kết chuyển quỹ và bù thâm hụt giữa các quỹ của Hội Thánh là giao dịch nội bộ theo D-064, không nhập như thu/chi thông thường, không đưa vào danh mục thu chi thường để tính trùng. Giữ nguyên cách ly quỹ/đơn vị và D-019, chức vụ không tự cấp quyền.
- **APPROVED (D-066):** trường nhập, người dâng/đối tượng và chứng từ. **APPROVED (D-067):** ghi nhận/sửa/hủy/khóa sổ/lịch sử. **APPROVED (D-068):** chuyển quỹ/quyết toán. **APPROVED (D-069):** xử lý số dư khi thay đổi/ngừng đơn vị. **APPROVED (D-070):** báo cáo theo danh mục/kỳ. **APPROVED (D-071):** tổng hợp/giám sát. **APPROVED (D-073–D-080):** quyền theo BA-09. **OPEN — bàn giao:** đặc tả và thiết kế chi tiết SRS/ARCHITECTURE. Không coi các ví dụ danh mục là dữ liệu khởi tạo bắt buộc.

### Nhập liệu thu chi và chứng từ (D-066)

**APPROVED:** sử dụng chung cấu trúc nhập liệu thu chi thủ công cho các quỹ HT/CP/BN/HN/DN theo D-064/D-065, kiểm soát phạm vi quỹ, đơn vị và quyền. Đơn vị tự xác định theo phạm vi quản lý; chọn quỹ đang hoạt động; ngày thu/chi bắt buộc, mặc định ngày hiện tại; loại Thu hoặc Chi, danh mục tương ứng đang sử dụng, nội dung và số tiền lớn hơn 0 bắt buộc. Hình thức thanh toán là tiền mặt hoặc chuyển khoản. Người dâng tiền/người nhận tiền, chứng từ và ghi chú tùy chọn. Mã giao dịch, người nhập và thời điểm nhập tự ghi nhận. Ngày phát sinh thu/chi tách biệt thời điểm nhập; cho phép nhập bổ sung giao dịch đã phát sinh trong kỳ được phép, hiệu lực và kỳ theo D-067.

- Đối với khoản thu, nếu ghi nhận người dâng là Tín Hữu thì chọn hồ sơ hiện có theo phạm vi được cấp; người ngoài có thể nhập tên nếu cần, hỗ trợ người dâng ẩn danh và khoản dâng chung không cần xác định từng người. Không tạo hồ sơ Tín Hữu mới vì dâng tiền. Dữ liệu dâng cá nhân được bảo mật theo quyền, không mặc nhiên công khai cho BCS/BDH; quyền xem chi tiết BA-09.
- Chứng từ đính kèm tùy chọn, hỗ trợ nhiều chứng từ cho một giao dịch: hóa đơn, biên lai, phiếu thu/chi, ảnh chụp chứng từ, ảnh giao dịch chuyển khoản, PDF. Không bắt buộc có chứng từ đối với mọi khoản thu/chi; quản lý truy cập chứng từ theo quyền. Chi tiết định dạng, giới hạn, lưu trữ và bảo mật thuộc SRS/ARCHITECTURE.
- Kiểm tra số tiền dương, đủ trường bắt buộc, quỹ đang hoạt động, danh mục đúng loại và đang sử dụng của quỹ; không ghi mới vào quỹ đã đóng hoặc danh mục đã ngừng. Cảnh báo giao dịch có dấu hiệu trùng lặp, không đồng nhất cảnh báo với kết luận trùng thực tế. Chi mọi quỹ HT được âm VNĐ theo D-133, không ghi chi làm âm quỹ đơn vị theo D-064. Nhập ngoài kỳ được phép xử lý theo D-067; chỉ giao dịch có hiệu lực mới cập nhật số dư.
- Kết chuyển quỹ và bù thâm hụt là nghiệp vụ riêng theo D-064/D-065/D-068, không nhập hai lần như thu/chi thông thường. Không tự cấp quyền theo chức vụ; giữ D-019 và cách ly Hội Thánh/đơn vị. MVP ưu tiên nhập thủ công; chưa tự đọc hóa đơn, đồng bộ ngân hàng, kế toán kép hoặc công nợ.
- **APPROVED (D-067):** ghi nhận/sửa/hủy, kỳ được phép, điều chỉnh số dư và lịch sử. **APPROVED (D-068):** chuyển quỹ/quyết toán. **APPROVED (D-069):** xử lý số dư khi thay đổi/ngừng đơn vị. **APPROVED (D-070):** báo cáo theo kỳ. **APPROVED (D-071):** tổng hợp/giám sát. **APPROVED (D-078/D-080):** quyền và bảo mật thông tin người dâng/chứng từ. **OPEN — bàn giao:** chi tiết kiểm chứng SRS/ARCHITECTURE.

### Ghi nhận, chỉnh sửa, hủy giao dịch, khóa sổ và lịch sử (D-067)

**APPROVED:** áp dụng chung từng quỹ HT/CP/BN/HN/DN theo D-064–D-066. Người có quyền nhập ghi nhận thu/chi thực tế, hệ thống kiểm tra thông tin, quyền, phạm vi, danh mục, số dư và kỳ được phép; sau xác nhận lưu hợp lệ, giao dịch có hiệu lực trực tiếp, tự cập nhật số dư và báo cáo. Không bắt buộc phê duyệt từng giao dịch hoặc nhiều cấp trong MVP; quyết định cho phép thu/chi thực tế tuân thủ quy định nội bộ Hội Thánh, không xây dựng quy trình phê duyệt hành chính. Quyền nhập không mặc nhiên gồm sửa/hủy/khóa sổ.

- Hai trạng thái giao dịch chính: Có hiệu lực (tính vào số dư/báo cáo) và Đã hủy (không tính vào số dư/tổng thu chi, giữ lịch sử). Người có quyền sửa giao dịch trong kỳ chưa khóa được sửa ngày giao dịch trong kỳ được phép, danh mục, nội dung, số tiền, người dâng/nhận, hình thức thanh toán, chứng từ, ghi chú; không đổi quỹ hoặc loại Thu/Chi trực tiếp, phải hủy bản ghi sai và ghi nhận lại hợp lệ. Không sửa mã giao dịch, người nhập ban đầu, thời điểm nhập ban đầu. Bắt buộc lý do sửa, tự lưu dữ liệu trước/sau, người và thời gian sửa. Hệ thống tự tính lại số dư và báo cáo các kỳ bị ảnh hưởng.
- Người có quyền hủy giao dịch ghi rõ lý do (ví dụ nhập trùng, nhập sai); không xóa vĩnh viễn giao dịch đã ghi nhận. Hủy loại bỏ tác động của bản ghi sai khỏi tổng thu/chi và số dư, không dùng hủy để che giấu khoản tiền thực tế đã thu/chi. Sửa/hủy phải kiểm tra lại điều kiện số dư D-064, kể cả các kỳ bị ảnh hưởng; giữ ngoại lệ quỹ phát sinh được âm. Không bỏ qua khóa sổ hoặc quy định về quyền.
- Khóa sổ theo tháng, riêng từng quỹ, do người có quyền thực hiện sau đối chiếu; không tự động khóa cuối tháng. Kỳ mở cho phép nhập thêm/sửa/hủy theo quyền và điều kiện nghiệp vụ; kỳ khóa không nhập/sửa/hủy, chỉ xem/xuất báo cáo theo quyền. Khi phát hiện sai sót sau khóa, người có quyền đặc biệt mở lại kỳ với lý do, xử lý và khóa lại; cảnh báo ảnh hưởng số dư mang sang và các kỳ sau, yêu cầu đối chiếu lại trước xác nhận thay đổi ảnh hưởng kỳ đã khóa. Không âm thầm thay đổi báo cáo kỳ đã khóa. Chi tiết luồng nhất quán khi nhiều kỳ bị ảnh hưởng và kiểm chứng thuộc SRS/ARCHITECTURE; không suy diễn quyền mở/khóa từ chức vụ.
- Số dư khởi tạo được sửa theo quyền khi chưa phát sinh giao dịch theo D-064; sau đó không sửa trực tiếp, ghi điều chỉnh có lý do và lịch sử, không tính vào khoản tiền dâng hoặc chi phí thông thường. Nếu kỳ liên quan đã khóa, xử lý theo quy trình mở lại kỳ. Kiểm soát số dư và lịch sử theo cùng nguyên tắc, tự tính lại các kỳ bị ảnh hưởng, không nhập số dư thủ công.
- Tự ghi lịch sử thao tác quan trọng (tạo, sửa, hủy, điều chỉnh, khóa/mở khóa sổ), người thực hiện, thời gian, hành động, dữ liệu trước/sau khi thay đổi, lý do sửa/hủy/điều chỉnh/mở lại kỳ. Lịch sử khóa/mở thuộc quỹ và kỳ tương ứng, có thể truy vết giao dịch liên quan; không cho phép sửa/xóa lịch sử qua chức năng nghiệp vụ thông thường. Giữ bảo mật dữ liệu người dâng/chứng từ D-066 và cách ly đơn vị/tenant.
- Giữ D-019: Mục sư quản nhiệm không được chỉnh sửa hoặc điều chỉnh dữ liệu tài chính Hội Thánh; Thủ quỹ HT không mặc nhiên chỉnh sửa tài chính CP/BN hoặc đơn vị khác. Tách quyền nhập/sửa/hủy/khóa/mở khóa/xem lịch sử theo D-078; không tự cấp quyền theo chức danh.
- **APPROVED (D-068):** chuyển quỹ, kết chuyển/quyết toán, nguồn không đủ bù và sửa/hủy liên quan. **APPROVED (D-069):** xử lý số dư khi thay đổi/ngừng đơn vị. **APPROVED (D-070):** báo cáo theo kỳ. **APPROVED (D-071):** tổng hợp/giám sát. **APPROVED (D-073–D-080):** quyền theo BA-09. **OPEN — bàn giao:** luồng chi tiết, nhất quán dữ liệu, lịch sử và kiểm chứng SRS/ARCHITECTURE.

### Chuyển quỹ, kết chuyển và quyết toán (D-068)

**APPROVED:** phân biệt chuyển quỹ nội bộ thuộc chính Hội Thánh với khoản hỗ trợ/đóng góp giữa các đơn vị có tài chính độc lập. Giữ D-064–D-067, D-019 và nguyên tắc chức vụ không tự cấp quyền.

- Chuyển quỹ nội bộ Hội Thánh: cho phép giữa Tự Trị và Xây Dựng theo hai chiều; từ quỹ cố định đến quỹ phát sinh để cấp kinh phí hoặc bù thâm hụt; từ quỹ phát sinh về quỹ cố định để kết chuyển số dư. Quỹ chuyển và quỹ nhận khác nhau, cùng thuộc tài chính của chính Hội Thánh. Người có quyền chuyển quỹ tương ứng ghi nhận một lần; hệ thống cập nhật đồng thời giảm quỹ chuyển và tăng quỹ nhận cùng số tiền, không nhập hai lần như thu chi thường, không làm đổi tổng tồn quỹ Hội Thánh và không tính trùng tổng thu/chi thực tế bên ngoài. Đây là ghi nhận biến động tài chính, không phải chức năng tự chuyển tiền ngân hàng.
- Thông tin chuyển quỹ: quỹ chuyển đi, quỹ nhận, ngày chuyển, số tiền dương, nội dung/lý do bắt buộc; chứng từ tùy chọn; mã chuyển quỹ, người thực hiện và thời gian tự ghi. Kiểm tra quyền, cả hai quỹ, kỳ giao dịch và số dư theo D-064/D-067; nếu không hợp lệ, không cập nhật số dư bất kỳ quỹ nào. Không làm âm quỹ cố định hoặc quỹ đơn vị, giữ ngoại lệ thâm hụt quỹ phát sinh.
- Quyết toán quỹ phát sinh: hệ thống tự tính khoản phải kết chuyển hoặc bù theo số dư hiện tại (gồm tồn khởi tạo, giao dịch có hiệu lực và các biến động liên quan), không yêu cầu nhập lại số tiền quyết toán. Dư thì chọn Tự Trị hoặc Xây Dựng nhận phần dư; thiếu thì chọn một trong hai quỹ cố định bù đủ phần thiếu; bằng 0 thì không cần chuyển. Người có quyền xác nhận quyết toán và đóng khi số dư bằng 0, giữ toàn bộ lịch sử, không tự đóng theo ngày kết thúc dự kiến. Nếu quỹ được chọn không đủ bù, cảnh báo và không ghi giao dịch làm âm quỹ cố định; có thể chọn quỹ cố định còn lại nếu đủ, hoặc giữ quỹ phát sinh chưa quyết toán để xử lý sau. Không tự lấy tiền từ quỹ khác, không đóng quỹ còn thâm hụt.
- Khoản hỗ trợ/đóng góp giữa HT và CP/BN/HN/DN hoặc giữa các đơn vị trực thuộc: mỗi bên tự ghi nhận thu/chi thực tế đã giao nhận vào sổ riêng theo quyền và D-066/D-067, ví dụ HT chi hỗ trợ Ban Thanh Niên, Ban ghi thu hỗ trợ từ HT khi thực nhận. Không tự sinh giao dịch hoặc thay đổi số dư sổ của bên kia; không tự điều chuyển/hợp nhất tiền giữa đơn vị độc lập. Không coi quỹ CP/BN/HN/DN là quỹ nội bộ HT hoặc cộng vào tổng tồn quỹ HT; Thủ quỹ HT không mặc nhiên có quyền sửa sổ của đơn vị khác. Mỗi đơn vị xử lý sửa/hủy giao dịch của mình theo D-067.
- Sửa/hủy chuyển quỹ nội bộ: không sửa hoặc hủy riêng một phía; xử lý đồng thời hai quỹ, bắt buộc lý do, giữ lịch sử và kiểm tra quyền, số dư, kỳ khóa của cả hai quỹ cùng các kỳ chịu ảnh hưởng theo D-067. Nếu liên quan quỹ phát sinh đã đóng, phải xử lý lại việc quyết toán theo quyền trước khi thay đổi, không âm thầm đổi số dư quỹ đã đóng. Bảo toàn tính nhất quán hai phía và lịch sử; chi tiết luồng xử lý và kiểm chứng SRS/ARCHITECTURE, quyền BA-09.
- **APPROVED (D-069):** xử lý số dư khi thay đổi/ngừng đơn vị. **APPROVED (D-070):** báo cáo theo kỳ, phân biệt chuyển nội bộ và thu chi thực tế. **APPROVED (D-071):** tổng hợp/giám sát. **APPROVED (D-078):** phạm vi quyền chuyển, sửa/hủy, quyết toán và xử lý lại quyết toán. **OPEN — bàn giao:** chi tiết SRS/ARCHITECTURE.

### Xử lý số dư khi thay đổi hoặc ngừng hoạt động đơn vị (D-069)

**APPROVED:** áp dụng đối với CP/BN/HN/DN có quỹ độc lập, giữ D-026/D-045/D-055 và D-064–D-068. Đổi tên giữ nguyên quỹ và lịch sử; thành lập đơn vị mới khởi tạo quỹ theo D-064; thay Thủ quỹ, chuyển Tín Hữu, Tiễn–Đón không chuyển tiền quỹ; không tự chia/hợp nhất hoặc chuyển quỹ vì thay đổi cơ cấu. Không xây dựng nghiệp vụ chia tách/sáp nhập chuyên biệt.

- Khi ngừng hoạt động, Hội Thánh quyết định phương án xử lý tồn quỹ theo tình hình thực tế, không mặc định phải chuyển về Quỹ Tự Trị hoặc Quỹ Xây Dựng. Có thể bàn giao về Hội Thánh, chuyển cho đơn vị tiếp nhận, sử dụng hết cho hoạt động cuối cùng hoặc phân bổ cho nhiều đơn vị. Ghi thu/chi thực tế theo từng khoản, từng quỹ và quyền; khoản bàn giao giữa đơn vị độc lập mỗi bên tự ghi theo giao nhận thực tế D-068, không tự cập nhật sổ bên kia, không nhập chung sổ hoặc chuyển lịch sử giao dịch sang đơn vị nhận.
- Trước xác nhận ngừng, đối chiếu giao dịch, chứng từ và số dư thực tế; xác định phương án xử lý; ghi nhận thu/chi bàn giao theo D-066–D-068; quyết toán, kiểm tra số dư cuối cùng bằng 0 và khóa sổ theo D-067; xác nhận ngừng chỉ khi đáp ứng điều kiện tài chính và các điều kiện thành viên, chức vụ, quyền đã duyệt. Không xác nhận ngừng khi tồn quỹ chưa xử lý hết; không tự tạo giao dịch điều chỉnh nhằm đưa số dư về 0. Giữ trình tự D-045/D-055 và điều kiện riêng từng đơn vị, không suy diễn điều kiện xóa hoặc khôi phục hoạt động sang đơn vị khác.
- Sau ngừng: không nhập thu chi mới hoặc sửa giao dịch thông thường, giữ sổ, chứng từ, số dư, báo cáo và lịch sử để tra cứu/xuất Excel theo quyền, không xóa dữ liệu tài chính. Nếu phát hiện sai sót sau quyết toán, xử lý lại quyết toán theo quyền và quy tắc khóa/mở kỳ, lý do, lịch sử, đối chiếu ảnh hưởng D-067; nếu có bàn giao thì giữ D-068, bảo đảm số dư cuối cùng được xử lý đầy đủ. Không âm thầm đổi số dư đã quyết toán, không tự khôi phục hoạt động đơn vị. Chi tiết luồng xử lý và kiểm chứng thuộc SRS/ARCHITECTURE, quyền BA-09.
- Ban con không có quỹ độc lập nên khi ngừng không quyết toán quỹ riêng; tài chính vẫn thuộc Ban chính, không chia/chuyển tiền theo thành viên Ban con. Ngoài Chi Phái không có quỹ theo D-064. Quyết toán quỹ phát sinh của chính Hội Thánh tiếp tục áp dụng D-064/D-068, không đồng nhất với ngừng đơn vị.
- **APPROVED (D-070):** báo cáo theo kỳ. **APPROVED (D-071):** tổng hợp/giám sát. **APPROVED (D-078–D-080):** quyền quyết toán/khóa sổ/xử lý lại và tra cứu sau ngừng. **APPROVED (D-088):** thống kê theo thời điểm. **OPEN — bàn giao:** đặc tả luồng và kiểm chứng SRS/ARCHITECTURE. Giữ tài chính độc lập, D-019 và chức vụ không tự cấp quyền.

### Báo cáo tài chính theo kỳ (D-070)

**APPROVED:** áp dụng chung cho quỹ HT/CP/BN/HN/DN, tự tổng hợp từ cùng sổ thu chi nguồn theo quyền, không nhập lại số liệu hoặc tạo sổ báo cáo riêng; bảo toàn tài chính độc lập theo D-064 và các quy tắc D-065–D-069.

- Kỳ báo cáo: tháng theo lịch từ đầu đến cuối tháng, quý theo bốn quý trong năm, năm từ 01/01 đến 31/12, khoảng từ ngày đến ngày tùy chọn; với quỹ phát sinh có thể báo cáo toàn bộ thời gian hoạt động của chương trình. Căn cứ ngày phát sinh có hiệu lực, không dùng thời điểm nhập thay ngày thu chi; giữ phạm vi thời gian thực tế của dữ liệu từ ngày khởi tạo quỹ. Báo cáo tháng hiển thị “Tháng X mang sang” theo D-064, gồm năm khi cần; tháng đầu dùng tồn khởi tạo tương ứng.
- Mẫu báo cáo cơ bản gồm đơn vị, quỹ, kỳ, đơn vị tính VNĐ, số dư mang sang/đầu kỳ, thu và chi theo danh mục thực tế, tổng thu, tổng chi, chênh lệch thu–chi; trình bày riêng kết chuyển vào/ra nội bộ, chênh lệch kết chuyển và điều chỉnh số dư nếu có, tồn cuối kỳ. Phần ký Thủ quỹ/người xác nhận khi in tùy chọn, không tạo quy trình duyệt giao dịch. Danh mục hiển thị từ cấu hình thực tế, không áp đặt mẫu danh mục.
- Chỉ tính giao dịch và biến động có hiệu lực. Không tính giao dịch đã hủy, số dư khởi tạo, khoản mang sang, kết chuyển nội bộ HT hoặc điều chỉnh tồn khởi tạo vào thu/chi thông thường. Khoản hỗ trợ/đóng góp/bàn giao giữa các đơn vị độc lập ghi thu/chi thực tế của từng bên theo D-068/D-069. Tồn cuối kỳ = tồn đầu kỳ + tồn khởi tạo phát sinh trong khoảng chưa nằm trong tồn đầu kỳ (nếu có) + tổng thu - tổng chi + kết chuyển vào - kết chuyển ra + điều chỉnh số dư có hiệu lực trong kỳ (giá trị có dấu). Tồn khởi tạo được phản ánh đúng một lần tại thời điểm bắt đầu quản lý, không tính là thu và không cộng trùng nếu đã phản ánh trong tồn đầu kỳ; khi ngày khởi tạo nằm trong khoảng báo cáo rộng hơn, thể hiện riêng tồn khởi tạo phát sinh trong khoảng để đối chiếu công thức. Không tính lại điều chỉnh đã phản ánh trong tồn đầu kỳ. Báo cáo quý/năm tổng hợp thu chi theo kỳ, không cộng các số dư cuối tháng thành tồn cuối quý/năm.
- Loại báo cáo: tổng hợp thu chi, theo danh mục, sổ chi tiết từng giao dịch, quyết toán (thu/chi, dư/thâm hụt, kết quả xử lý), thống kê thu chi theo thời gian so sánh tháng. Tìm/lọc theo ngày, quỹ, danh mục, loại thu/chi, hình thức thanh toán và từ khóa nội dung; tra cứu người dâng/chứng từ theo quyền. Kết quả lọc danh mục chỉ phản ánh phạm vi lọc, không gọi là tồn quỹ toàn bộ. Giữ lịch sử danh mục theo D-065, chi tiết hiển thị và kiểm chứng SRS.
- Xem trên website, xuất Excel (.xlsx), PDF và in theo quyền trong MVP; chưa gửi báo cáo tự động qua email. Báo cáo xuất nhất quán với dữ liệu đang được phép xem, ghi rõ đơn vị/quỹ/kỳ, thời điểm xuất và tình trạng khóa sổ, phản ánh phạm vi lọc nếu có. Không tự khóa sổ khi xuất.
- Kỳ mở cập nhật theo giao dịch hợp lệ; kỳ khóa giữ số liệu đã đối chiếu; mở lại/xử lý/đối chiếu các kỳ ảnh hưởng và khóa lại theo D-067, không âm thầm sửa báo cáo kỳ khóa. Quỹ phát sinh đóng và đơn vị ngừng vẫn tra cứu báo cáo lịch sử theo quyền D-068/D-069. Không mặc nhiên đưa người dâng tiền hoặc chứng từ vào báo cáo tổng hợp; quyền xem/xuất chi tiết thuộc BA-09. Giữ D-019, cách ly tenant/đơn vị, chức vụ không tự cấp quyền.
- **APPROVED (D-071):** tổng hợp nhiều quỹ HT, giám sát đơn vị và chống trùng. **APPROVED (D-078/D-080):** quyền xem/xuất chi tiết. **APPROVED (D-082–D-089):** thống kê BA-10. **OPEN — bàn giao:** đặc tả/thiết kế và kiểm chứng SRS/ARCHITECTURE.

### Báo cáo tổng hợp và giám sát tài chính (D-071)

**APPROVED:** phân biệt báo cáo tổng hợp tài chính của chính Hội Thánh với bảng theo dõi tài chính các đơn vị trực thuộc có quỹ độc lập; dùng dữ liệu nguồn theo D-064–D-070 và phạm vi được cấp quyền, không hợp nhất sổ hoặc tiền quỹ giữa các đơn vị.

- Tổng hợp HT chỉ gồm Tự Trị, Xây Dựng và các quỹ phát sinh thuộc chính HT tại thời điểm/kỳ báo cáo; bao gồm phát sinh lịch sử của quỹ đã quyết toán trong kỳ, không loại bỏ thu chi vì quỹ đã đóng. Tính tồn đầu/cuối cùng thời điểm, thu chi và điều chỉnh theo D-070; kết chuyển nội bộ HT triệt tiêu ở tổng hợp toàn HT, không tăng tổng thu/chi thực tế; chi/thu hỗ trợ giữa các đơn vị độc lập vẫn là thu/chi thực tế của chính bên ghi nhận theo D-068/D-069. Không cộng số dư CP/BN/HN/DN vào tổng tồn HT. Nếu chỉ có quyền xem một phần quỹ, phải thể hiện đúng phạm vi được cấp, không gắn nhãn tổng HT đầy đủ.
- Bảng theo dõi đơn vị trực thuộc: từng CP/BN/HN/DN một dòng riêng theo cùng kỳ, tồn đầu/mang sang, thu, chi, tồn cuối và thể hiện điều chỉnh nếu có theo D-070. Không tạo tổng tiền chung của các đơn vị hoặc gộp sổ thành báo cáo tài chính HT. Chỉ hiển thị đơn vị trong quyền xem; ngoài phạm vi hoặc chưa có dữ liệu không được coi là số dư 0. Ban con dùng chung quỹ Ban chính, Ngoài Chi Phái không có quỹ; không tính lặp. Tra cứu lịch sử đơn vị ngừng theo D-069.
- Phạm vi giám sát: xem tổng thu/chi/tồn, báo cáo theo kỳ và xuất báo cáo theo quyền; xem từng giao dịch, người dâng tiền, chứng từ, lịch sử chỉnh sửa là các quyền riêng. Giám sát không đồng nghĩa quyền chỉnh sửa. Giữ D-019: Mục sư quản nhiệm không được chỉnh sửa hoặc điều chỉnh dữ liệu tài chính Hội Thánh. Không mặc định Thủ quỹ HT sửa tài chính đơn vị khác, không tự cấp quyền theo chức vụ, không mở quyền toàn tenant chỉ vì cấp Hội Thánh; giữ D-023, cách ly tenant và đơn vị. Ma trận quyền theo D-078; luồng cấp/thu hồi theo D-079.
- Cảnh báo cơ bản trong phạm vi được xem: quỹ phát sinh âm (thâm hụt), quá ngày kết thúc dự kiến khi chưa quyết toán, tháng trước chưa khóa sổ, giao dịch có dấu hiệu trùng, đơn vị chuẩn bị ngừng còn tồn quỹ, kỳ báo cáo mở lại cần đối chiếu. Chỉ cảnh báo, không tự chuyển tiền, khóa sổ, quyết toán, sửa giao dịch hoặc mở rộng quyền. Không xây dựng thông báo tài chính tự động hoặc quy trình kiểm toán phức tạp trong MVP.
- **APPROVED (D-078–D-080):** ma trận quyền tài chính và bảo mật người dâng/chứng từ/lịch sử. **APPROVED (D-088):** thống kê tài chính theo D-070/D-071. **APPROVED (D-089):** báo cáo tổng quan và quyền xem/xuất. **OPEN — bàn giao:** SRS đặc tả luồng và tiêu chí kiểm thử; ARCHITECTURE dữ liệu, nhất quán giao dịch và báo cáo, bảo mật/cách ly. Không coi các nội dung bàn giao hoặc triển khai kỹ thuật là đã nghiệm thu.

**Bàn giao BA-07:** COMPLETED theo D-072 ngày 03/12/2026; 8/8 nhóm D-064–D-071 đã duyệt, kiểm định và nghiệm thu cấp nghiệp vụ, xem [báo cáo BA-07](reports/BA-07.md). BA-09 được giao tiếp nhận quyền tài chính và các nội dung bàn giao BA-01/02/03/04/06/07; BA-10 và SRS/ARCHITECTURE tiếp nhận phần tương ứng. Nghiệm thu BA-07 không đồng nghĩa nghiệm thu phân quyền, đặc tả/thiết kế hoặc triển khai.

## BA-08 — Cơ Đốc Giáo Dục (sau MVP — tạm hoãn)
- APPROVED (yêu cầu trực tiếp): đổi tên phân hệ Trường Chúa Nhật thành Cơ Đốc Giáo Dục, quản lý mọi lớp học Hội Thánh.
- APPROVED (yêu cầu trực tiếp, D-005): lớp TCN tương ứng từng Ban Ngành thực tế; nếu Ban Thiếu Nhi có lớp trực thuộc, tạo lớp TCN tương ứng từng lớp; nếu không chia, một lớp tương ứng Ban. Danh sách học viên đăng ký đầu năm học riêng, không lấy trực tiếp toàn bộ thành viên Ban; điểm danh theo danh sách đăng ký.
- APPROVED (yêu cầu trực tiếp, D-005): Thánh Kinh Hè và Chứng Đạo có cơ chế tạo và quản lý lớp riêng, không phụ thuộc danh sách TCN.
- APPROVED (D-006, liên quan BA-04): khi triển khai Cơ Đốc Giáo Dục sau MVP, chuyển Ban không tự động chuyển lớp TCN; giữ nguyên đăng ký lớp TCN. Quy tắc này không yêu cầu triển khai lớp TCN trong MVP.
- PROPOSED: quản lý chương trình/đợt/lớp/giáo viên/buổi học và lưu lịch sử bằng cơ chế dùng chung; chi tiết chờ chốt.

## BA-09 — Người dùng và quyền hạn
- RECORDED: phân quyền theo Hội Thánh và phạm vi trách nhiệm; cách ly dữ liệu.
- APPROVED (D-014/D-015): xác thực, phân quyền và cách ly dữ liệu là nền tảng MVP; hỗ trợ quyền quản trị theo phạm vi Ban Ngành tại BA-04.
- APPROVED (D-019/D-078): Mục sư quản nhiệm không được phép chỉnh sửa hoặc điều chỉnh dữ liệu tài chính Hội Thánh; D-078 mở rộng giới hạn thành chỉ xem/giám sát theo quyền, không ghi tài chính HT, kể cả khi kiêm Church Admin. Không mặc định chức vụ Quản nhiệm đồng nghĩa quyền quản trị toàn bộ hệ thống.
- APPROVED (D-020): quan hệ sinh hoạt tại Hội Nhánh/Điểm Nhóm không mặc nhiên cho phép truy cập, tìm kiếm, đồng bộ hoặc chỉnh sửa hồ sơ cá nhân thuộc Hội Thánh khác; bảo toàn cách ly dữ liệu Hội Thánh.
- APPROVED (D-023): quản trị viên ECHURCH.SPACE xử lý ngoại lệ đăng ký Hội Thánh theo [BA-01](#nguyên-tắc-khởi-tạo-hội-thánh-d-022); không mặc nhiên có quyền truy cập hồ sơ Tín Hữu hoặc tài chính của các Hội Thánh. Quyền quản trị nền tảng theo D-075; giữ giới hạn D-023.
- APPROVED (D-053): tài khoản cá nhân, quản trị một/nhiều Ban theo quyền, phân định phạm vi và nhóm trường hồ sơ tại [BA-04](#quản-trị-ban-ngành-d-053). APPROVED (D-074): vai trò và cơ chế quyền. APPROVED (D-073–D-080): ma trận quyền, luồng cấp/thu hồi, quản trị Ban Ngành và bảo mật; quyền của Phụ tá/Nhân sự theo nhiệm vụ được cấp. APPROVED (D-078): quyền tài chính/giám sát, giới hạn Quản nhiệm chỉ xem/giám sát tài chính HT theo quyền, không ghi tài chính HT. APPROVED (D-076): quyền xem/sửa, nhập, hợp nhất, xóa, xuất và lịch sử hồ sơ dùng chung, kể cả hồ sơ người sinh hoạt bên ngoài theo D-035/D-036. Không mặc định quyền ngoài phạm vi được cấp.
- APPROVED (D-062): trách nhiệm nghiệp vụ tại [BA-06](#trách-nhiệm-điều-hành-và-phạm-vi-nghiệp-vụ-d-062) không phải quyền hệ thống; chuyển giao chức vụ dùng tài khoản cá nhân, rà soát/cấp/thu hồi theo quyền được duyệt tại BA-09, không tự thay đổi quyền người không liên quan; giữ ràng buộc D-019. Ma trận quyền và luồng nghiệp vụ theo D-073–D-080; đặc tả chi tiết thuộc SRS/ARCHITECTURE.
- APPROVED (D-064–D-071): nghiệp vụ tài chính tại [BA-07](#ba-07--tài-chính); D-071 phân biệt giám sát và chỉnh sửa, quyền tổng hợp/chi tiết người dâng/chứng từ/lịch sử/xuất tách biệt theo phạm vi. APPROVED (D-078–D-080): ma trận quyền và cấp/thu hồi, giữ D-019/D-023, không mặc nhiên cấp quyền theo chức vụ.

- **Điều hướng BA-09 (D-072):** tiếp nhận bàn giao BA-01/02/03/04/06/07, gồm tài khoản cá nhân, quản trị viên nền tảng và Hội Thánh, vai trò/phạm vi quyền, quyền hồ sơ và tổ chức, tài chính/giám sát, cấp/thu hồi và chuyển giao, bảo mật/lịch sử. Tám nhóm nghiệp vụ đã chốt D-073–D-080, không cấp quyền từ chức danh; giữ D-019/D-020/D-023/D-024/D-053/D-062/D-071. Không tự mở rộng phạm vi MVP. 

### Mô hình tài khoản, người dùng và phạm vi truy cập (D-073)

**APPROVED:** mỗi người sử dụng một tài khoản cá nhân theo D-053/D-062, không dùng chung tài khoản hoặc tạo tài khoản riêng theo từng chức vụ/đơn vị. Phân biệt hồ sơ Tín Hữu, tài khoản đăng nhập, chức vụ và quyền hệ thống; không mặc nhiên cấp quyền từ chức danh. Chỉ người có nhu cầu sử dụng hệ thống cần tài khoản, không bắt buộc mọi Tín Hữu đăng nhập.

- Ba nhóm người dùng ở cấp nghiệp vụ: quản trị viên ECHURCH.SPACE, quản trị viên Hội Thánh, người dùng Hội Thánh. Đây là phân loại trách nhiệm, không mặc nhiên cấp toàn quyền hoặc tạo các loại tài khoản riêng cho Mục sư, Chấp sự, Thư ký, Thủ quỹ, Trưởng CP/BN. Vai trò và cơ chế quyền theo D-074; quyền quản trị nền tảng/HT theo D-075. Quản trị nền tảng không mặc nhiên truy cập dữ liệu nội bộ HT theo D-023; giữ D-019.
- Thông tin tài khoản: họ tên, email dùng đăng nhập và mật khẩu bắt buộc; số điện thoại, ảnh đại diện tùy chọn; liên kết hồ sơ Tín Hữu hoặc nhân sự nếu có; Hội Thánh xác định theo phạm vi được cấp; trạng thái, ngày tạo và lần đăng nhập gần nhất do hệ thống quản lý. Khi người đã có hồ sơ nguồn được cấp tài khoản thì liên kết hồ sơ hiện có, không nhân bản hồ sơ hoặc nhập lại toàn bộ thông tin cá nhân; hỗ trợ nhân sự Mục vụ ngoài danh sách Tín Hữu chính thức theo D-027, không tự đổi tư cách Tín Hữu.
- HT mới: đăng ký thông tin tối thiểu D-024 và tài khoản người đăng ký, xác minh email, kiểm tra hợp lệ theo D-023; kích hoạt HT và tài khoản quản trị đầu tiên trong điều kiện bình thường, giữ xử lý ngoại lệ trùng/bất thường. Người đăng ký không nhất thiết là Quản nhiệm. HT đã tồn tại: người có quyền quản trị gửi lời mời qua email, người được mời xác nhận email và tự thiết lập mật khẩu; không tự cấp quyền vào HT hiện có do đăng ký từ bên ngoài. Quản trị viên không cần biết mật khẩu người khác. Luồng cấp/thu hồi theo D-079, bảo mật chi tiết BA-09.8.
- Phạm vi quyền: nền tảng, HT, từng CP/BN/HN/DN; một tài khoản HT có thể được cấp nhiều nhiệm vụ và nhiều đơn vị trong cùng HT, một lần đăng nhập sử dụng các quyền được cấp. Phạm vi không đồng nghĩa toàn quyền; không tự truy cập đơn vị khác, HT khác hoặc tự cấp thêm quyền. Trong MVP, tài khoản người dùng HT chỉ có phạm vi hoạt động tại một HT tại một thời điểm, chưa hỗ trợ quản trị đồng thời nhiều HT bằng một tài khoản. Khi chuyển HT, thu hồi và cấp lại quyền rõ ràng theo D-079, không tự chuyển dữ liệu giữa HT, giữ cách ly D-020. Giữ tài khoản khi đổi chức vụ/thêm nhiệm vụ.
- Ba trạng thái tài khoản: Chờ kích hoạt (được mời chưa xác nhận), Đang hoạt động (được đăng nhập theo quyền), Đã vô hiệu hóa (không được truy cập). Thôi chức vụ không nhất thiết vô hiệu hóa nếu còn nhiệm vụ khác; trạng thái tài khoản độc lập trạng thái sinh hoạt Tín Hữu. Vô hiệu hóa giữ lịch sử thao tác, giao dịch và người thực hiện; chi tiết luồng BA-09.7/08.
- Ngoài MVP: tài khoản cho toàn bộ Tín Hữu, cổng thông tin cá nhân Tín Hữu, mạng xã hội nội bộ, đăng nhập Facebook/Google, quản trị đồng thời nhiều HT bằng một tài khoản. Không mở rộng nghiệp vụ đã nghiệm thu.
- **APPROVED (D-074):** vai trò/cơ chế quyền. **APPROVED (D-075):** quản trị nền tảng/HT. **APPROVED (D-076):** quyền hồ sơ. **APPROVED (D-077):** quyền tổ chức/điều hành. **APPROVED (D-078):** quyền tài chính/giám sát. **APPROVED (D-079):** cấp/thu hồi/chuyển giao. **APPROVED (D-080):** bảo mật và lịch sử. **OPEN — bàn giao:** đặc tả, thiết kế và kiểm chứng SRS/ARCHITECTURE. Ma trận quyền nghiệp vụ theo D-074–D-080; quyền thống kê theo D-089; đặc tả/thiết kế vẫn OPEN.

### Vai trò và cơ chế phân quyền (D-074)

**APPROVED:** phân quyền theo vai trò (nhóm quyền), quyền thao tác và phạm vi quản lý cụ thể; dùng tài khoản cá nhân theo D-073, không hardcode quyền theo chức danh Hội Thánh. Cùng vai trò có thể áp dụng ở các phạm vi khác nhau, không cần tạo vai trò mới chỉ vì khác đơn vị.

- Cung cấp nhóm quyền mẫu để thuận tiện cấp quyền: Quản trị Hội Thánh, Quản lý Tín Hữu, Quản lý đơn vị, Quản lý tài chính, Giám sát, Chỉ xem. Đây là mẫu nhóm quyền hệ thống, không phải chức danh hoặc quyền mặc nhiên; Hội Thánh được tùy chỉnh nhóm theo nhu cầu trong giới hạn được phép. Có thể dùng nhóm mẫu và điều chỉnh quyền theo nhiệm vụ thực tế; không xây dựng cấp bậc quản trị trung gian phức tạp. Thành phần quyền và phạm vi cấp tuân thủ D-075–D-079; đặc tả ma trận quyền cụ thể thuộc SRS, không coi ví dụ là ma trận quyền chính thức.
- Nhóm chức năng: quản trị tài khoản (mời/cấp/thu hồi), Tín Hữu (xem/thêm/sửa/nhập Excel/hợp nhất), cơ cấu tổ chức, điều hành, tài chính (xem/nhập/sửa/hủy/khóa sổ/quyết toán), thống kê (xem/xuất), lịch sử. Tách thao tác quan trọng, không suy diễn quyền sửa/xuất từ quyền xem; giữ các quyền riêng về dữ liệu người dâng, chứng từ, lịch sử và giám sát D-071. Chi tiết theo BA-09.3–09.8.
- Một người có thể được cấp nhiều vai trò tại các phạm vi khác nhau trong cùng HT theo D-073. Kết hợp các quyền hợp lệ theo từng cặp quyền thao tác và phạm vi được cấp, không kết hợp chéo quyền của vai trò này với phạm vi vai trò khác để mở rộng truy cập; không lan quyền sang đơn vị/quỹ hoặc HT khác. Phạm vi cấp HT không mặc nhiên bao gồm mọi quyền tại đơn vị trực thuộc; giữ D-019/D-020/D-023/D-053/D-062/D-071.
- Mặc định từ chối khi chưa được cấp quyền. Kiểm tra phía server tài khoản đang hoạt động, đúng HT hoặc phạm vi nền tảng tương ứng, đúng đơn vị/quỹ/dữ liệu, đúng quyền thao tác, giới hạn nghiệp vụ và bảo mật bắt buộc; không chỉ ẩn giao diện. Chỉ cho phép khi đáp ứng đầy đủ; giới hạn bắt buộc ưu tiên hơn quyền cấp, kể cả khi có nhiều vai trò. Không thể dùng vai trò hoặc quyền quản trị để vượt D-019 (Quản nhiệm không chỉnh sửa/điều chỉnh tài chính HT), hoặc ranh giới tenant. Giữ D-023, không mặc nhiên cho quản trị nền tảng đọc/sửa dữ liệu nội bộ HT.
- Quản lý nhóm quyền theo thẩm quyền: tạo, đổi tên, thay đổi quyền; trước xác nhận thay đổi quyền trong nhóm, cảnh báo tài khoản bị ảnh hưởng. Ngừng sử dụng nhóm thu hồi quyền phát sinh từ nhóm đó, giữ quyền độc lập còn hợp lệ từ nguồn cấp khác; không xóa trực tiếp nhóm đang được sử dụng. Không tự đổi quyền do đổi chức vụ. Người cấp quyền không được cấp quyền hoặc phạm vi vượt thẩm quyền được giao, không tự cấp thêm quyền cho bản thân (kể cả thông qua sửa nhóm quyền). Giữ lịch sử thay đổi quyền; luồng cấp/thu hồi/chuyển giao theo D-079, bảo mật và kiểm chứng BA-09.8/SRS/ARCHITECTURE.
- **APPROVED (D-075):** quyền quản trị nền tảng/HT. **APPROVED (D-076):** ma trận quyền hồ sơ. **APPROVED (D-077):** quyền tổ chức/điều hành. **APPROVED (D-078):** quyền tài chính/giám sát. **APPROVED (D-079):** cấp/thu hồi/chuyển giao. **APPROVED (D-080):** bảo mật/lịch sử. **APPROVED (D-089):** quyền thống kê. **OPEN — bàn giao:** thiết kế và kiểm chứng SRS/ARCHITECTURE. Không áp đặt danh sách chức vụ hoặc mở rộng phạm vi MVP.

### Quản trị cấp ECHURCH.SPACE và Hội Thánh (D-075)

**APPROVED:** hai cấp quản trị chính: quản trị nền tảng ECHURCH.SPACE (Platform Admin) và quản trị nội bộ Hội Thánh (Church Admin). Tài khoản cá nhân, vai trò/phạm vi quyền theo D-073/D-074; không mặc nhiên cấp toàn quyền hoặc tạo tầng Super Admin riêng trong HT.

- Platform Admin: theo thẩm quyền quản lý danh sách/thông tin đăng ký HT, xử lý đăng ký trùng lặp/bất thường theo D-023, theo dõi tình trạng hệ thống và số lượng HT/tài khoản, hỗ trợ sự cố tài khoản quản trị theo xác minh, tạm ngừng quyền sử dụng khi có sự cố bảo mật. Chỉ xem thông tin cần thiết cho vận hành nền tảng, không mặc nhiên xem hồ sơ Tín Hữu, tài chính, tiền dâng, chứng từ hoặc quản lý người dùng nội bộ; không chỉnh sửa dữ liệu nghiệp vụ HT, không tự đăng nhập dưới danh nghĩa người dùng, không tự hợp nhất dữ liệu HT. Duy trì cách ly tenant; khôi phục đặc biệt theo quy định dưới đây, không cấp quyền truy cập nghiệp vụ cho quản trị nền tảng vì hỗ trợ.
- Church Admin: quản trị trong chính HT được cấp phạm vi, thiết lập thông tin HT theo quyền, mời người dùng, quản lý nhóm quyền, cấp/thu hồi và vô hiệu hóa tài khoản theo thẩm quyền D-074. Thiết lập cơ cấu, quản lý hồ sơ theo quyền nghiệp vụ; quản lý tài chính và giám sát đơn vị là quyền riêng. Không truy cập HT khác; quyền quản trị tài khoản không đồng nghĩa toàn quyền nghiệp vụ; không cấp vượt thẩm quyền hoặc tự nâng quyền, giữ D-019/D-071/D-074. Không ai được biết mật khẩu người khác hoặc xóa lịch sử thao tác qua chức năng nghiệp vụ.
- Khi HT đăng ký hợp lệ, xác minh email và kích hoạt tự động trong điều kiện bình thường, cấp quyền quản trị ban đầu cho tài khoản người đăng ký theo D-023/D-024/D-073; không buộc người đăng ký là Quản nhiệm. Church Admin không phải chức danh bắt buộc trong cơ cấu; HT lựa chọn người phù hợp (ví dụ Thư ký, Chấp sự, nhân sự kỹ thuật). Phạm vi quyền quản trị ban đầu đủ quản lý người dùng và phân quyền theo quy định, không mặc nhiên có toàn quyền nghiệp vụ.
- Mỗi HT duy trì ít nhất một tài khoản quản trị đang hoạt động đủ quyền quản lý người dùng; cho phép nhiều quản trị viên, không giới hạn số cố định, khuyến khích hai người nhưng không bắt buộc. Không cho vô hiệu hóa hoặc thu hồi quyền khiến mất quản trị viên cuối cùng khi chưa có người thay thế đủ quyền; kiểm soát cả thay đổi nhóm quyền theo D-074. Xử lý tình huống sự cố bảo mật và khôi phục đặc biệt theo thẩm quyền, không giữ quyền truy cập của tài khoản bị xâm nhập chỉ để đáp ứng số lượng; chi tiết luồng an toàn BA-09.7/08.
- Chuyển giao: cấp quyền cho tài khoản cá nhân người thay thế, xác minh tài khoản/quyền hợp lệ trước khi thu hồi quyền quản trị người cũ; giữ tài khoản cũ nếu còn nhiệm vụ khác, không chuyển mật khẩu, đổi tên tài khoản thành người khác hoặc chuyển lịch sử thao tác sang người thay thế. Ghi nhận người thực hiện và lịch sử.
- Khôi phục: quên mật khẩu qua email đã xác minh; khi một quản trị viên thôi nhiệm vụ, người có thẩm quyền còn lại xử lý chuyển giao. Nếu mất quyền truy cập quản trị viên cuối cùng, Platform Admin hỗ trợ xác minh và khôi phục đặc biệt; phải xác minh thẩm quyền đại diện HT, có căn cứ, lý do và lịch sử xử lý, không cấp quyền chỉ dựa vào yêu cầu hỗ trợ. Tranh chấp quyền quản trị không tự chuyển giao khi chưa xác minh. Tài khoản bị xâm nhập phải được xử lý vô hiệu hóa quyền truy cập bị ảnh hưởng theo thẩm quyền; không tự mở rộng quyền hoặc sửa dữ liệu nghiệp vụ. Luồng xác minh/khôi phục, bảo mật và kiểm chứng chi tiết BA-09.7/08, SRS/ARCHITECTURE.
- **APPROVED (D-076):** quyền hồ sơ. **APPROVED (D-077):** quyền tổ chức/điều hành. **APPROVED (D-078):** quyền tài chính/giám sát. **APPROVED (D-079):** cấp/thu hồi/chuyển giao, bảo vệ quản trị cuối cùng và khôi phục. **APPROVED (D-080):** bảo mật/lịch sử. **APPROVED (D-082–D-089):** thống kê BA-10. **OPEN — bàn giao:** đặc tả, thiết kế và kiểm chứng SRS/ARCHITECTURE.

### Quyền quản lý hồ sơ Tín Hữu (D-076)

**APPROVED:** Hội Thánh quản lý hồ sơ gốc dùng chung; CP/BN/HN/DN chỉ truy cập theo phạm vi và quyền D-073–D-075. Không tạo hồ sơ riêng từng đơn vị, không mặc nhiên cấp quyền từ chức vụ. Các bảng dưới đây là giới hạn có thể cấp quyền, không phải quyền mặc định.

| Nghiệp vụ | Cấp HT | CP/BN | HN/DN |
|---|---|---|---|
| Xem danh sách thuộc phạm vi | Theo quyền | Theo quyền | Theo quyền |
| Xem hồ sơ chi tiết | Theo quyền | Giới hạn trường/phạm vi | Giới hạn trường/phạm vi |
| Tạo Tín Hữu chính thức, nhập danh sách Tín Hữu từ Excel | Theo quyền | Không | Không |
| Cập nhật liên hệ | Theo quyền | Theo quyền | Theo quyền |
| Sửa nhận dạng, thuộc linh, trạng thái Tín Hữu | Theo quyền | Không | Không |
| Quản lý quan hệ sinh hoạt tại cơ sở | Theo quyền | Không áp dụng | Theo quyền |
| Hợp nhất, xóa hồ sơ nhập nhầm | Theo quyền và điều kiện D-036/D-038 | Không | Không |
| Xuất danh sách Excel | Quyền riêng | Quyền riêng | Quyền riêng |
| Xem lịch sử | Theo quyền | Giới hạn phạm vi | Giới hạn phạm vi |

| Trường hồ sơ Tín Hữu chính thức | Cấp HT | Đơn vị trực thuộc |
|---|---|---|
| Họ tên, hình ảnh, giới tính, ngày sinh | Xem/sửa theo quyền | Chỉ xem theo quyền |
| Địa chỉ, điện thoại, email | Xem/sửa theo quyền | Xem/sửa theo quyền |
| Tình trạng hôn nhân, ngày tin Chúa, ngày/nơi Báp-tem, phân loại mới tin Chúa | Xem/sửa theo quyền | Chỉ xem khi có quyền tương ứng |
| Trạng thái Tín Hữu | Xem/sửa theo quyền | Chỉ xem theo quyền |
| Lý do ngưng sinh hoạt | Xem/sửa theo quyền | Chỉ xem khi có quyền tương ứng |
| Lịch sử hồ sơ | Theo quyền | Theo phạm vi và quyền |
| Gia đình, người đại diện gia đình, quan hệ, khai báo người chưa tin Chúa (D-091/D-092) | Xem/quản lý nguồn theo quyền | Tra cứu theo phạm vi, trường và quyền; không tự cấp quyền sửa hoặc xem người thân ngoài phạm vi |

- Cập nhật liên hệ thực hiện tại hồ sơ nguồn, phản ánh ở các đơn vị có quyền sử dụng; bảo toàn lịch sử D-038. Không tự thay đổi trạng thái, tư cách, CP/BN hoặc chức vụ do cập nhật liên hệ. Giữ trường và điều kiện nhập liệu đã duyệt D-029–D-038; ma trận quyền không thay đổi quy tắc dữ liệu.
- Quan hệ thành viên: phân bổ/chuyển CP theo D-041 do người có quyền thực hiện trực tiếp, cảnh báo/xác nhận khi cần; cho phép người có quyền phân bổ tại CP tìm/chọn hồ sơ cùng HT với thông tin tối thiểu cần thiết, không suy diễn quyền xem đầy đủ. Ban chính tự phân theo D-049/D-050, không tùy ý chuyển trái tuổi; Ban con và Phụ Nữ bổ sung theo D-049 và quyền; quan hệ sinh hoạt từng HN/DN theo D-035 và quyền tại cơ sở. Chỉ cấp HT có quyền chuyển tư cách Tín Hữu chính thức. Quyền tổ chức/điều hành theo D-077.
- Người sinh hoạt bên ngoài: cấp HT và HN/DN có thể được cấp quyền thêm, tìm/tái sử dụng hồ sơ bổ sung, cập nhật hồ sơ bổ sung trong phạm vi được cấp và quản lý trạng thái sinh hoạt tại cơ sở; dùng một hồ sơ chung cùng HT, không tạo bản sao theo cơ sở. HN/DN không tự chuyển thành Tín Hữu chính thức hoặc hợp nhất. Nhân sự Mục vụ ngoài danh sách chính thức: người có quyền quản lý Mục vụ tạo/tái sử dụng hồ sơ bổ sung theo D-027. Không tự đổi tư cách Tín Hữu; không truy cập, tìm kiếm, đồng bộ hoặc sửa hồ sơ HT khác theo D-020/D-035.
- Chống trùng theo D-036: đối chiếu cùng HT, cảnh báo chỉ với thông tin tối thiểu được phép xem; người có quyền xác minh và tái sử dụng nếu phù hợp. Nếu vượt phạm vi xác minh hoặc cần hợp nhất, chuyển người có thẩm quyền cấp HT xử lý; không tự hợp nhất, không lợi dụng đối chiếu để khai thác dữ liệu ngoài quyền. Bảo toàn quan hệ và lịch sử. Hợp nhất/xóa chỉ cấp HT có quyền; chỉ xóa hồ sơ nhập nhầm chưa phát sinh dữ liệu liên quan, không xóa do Ngưng sinh hoạt/Qua đời. Giữ D-036/D-038.
- Quyền xuất Excel tách quyền xem; chỉ xuất hồ sơ và trường được phép truy cập. Lịch sử theo quyền và phạm vi từng đơn vị, không mặc nhiên xem lịch sử đơn vị khác hoặc hồ sơ hiện tại của người đã chuyển khỏi đơn vị; giữ tra cứu lịch sử liên quan theo D-038/D-042/D-051. Không sửa/xóa lịch sử qua nghiệp vụ thông thường. Kiểm soát phía server cho danh sách, chi tiết, tìm kiếm, đối chiếu, nhập/xuất và lịch sử theo D-074. Không mở phân hệ Thăm viếng và Chăm sóc trong MVP.
- **APPROVED (D-077):** quyền tổ chức/điều hành. **APPROVED (D-078):** quyền tài chính/giám sát. **APPROVED (D-079):** cấp/thu hồi/chuyển giao. **APPROVED (D-080):** bảo mật/lịch sử. **APPROVED (D-082–D-089):** thống kê BA-10. **OPEN — bàn giao:** đặc tả chi tiết trường, luồng, điều kiện và kiểm chứng SRS/ARCHITECTURE.

**Bổ sung D-091/D-092:** quyền gia đình theo [BA-02](#quản-lý-gia-đình-d-091), không mở rộng quyền hồ sơ nguồn D-076; truy xuất ngược, tổng hợp, trường nhạy cảm, tìm/chọn, cập nhật và xuất đều phải kiểm tra phạm vi và quyền.

### Quyền quản lý cơ cấu tổ chức và điều hành (D-077)

**APPROVED:** phân định quyền quản lý cơ cấu cấp Hội Thánh và quản lý nội bộ đơn vị trực thuộc theo D-073–D-076. Hội Thánh quyết định cơ cấu; đơn vị quản lý nội bộ trong phạm vi được giao, không tự thay đổi cơ cấu chung. Bảng dưới đây là giới hạn có thể cấp quyền, không phải quyền tự động.

| Nghiệp vụ | Cấp HT | CP | BN | HN/DN |
|---|---|---|---|---|
| Thành lập đơn vị trực thuộc | Theo quyền | Không | Không | Không |
| Đổi tên/cập nhật thông tin đơn vị | Theo quyền | Theo quyền tại CP | Theo quyền tại BN | Theo quyền tại cơ sở |
| Thành lập/quản lý Ban con | Theo quyền | Không áp dụng | Theo quyền tại Ban chính | Không áp dụng |
| Cấu hình độ tuổi Ban và lịch Tiễn–Đón | Theo quyền | Không áp dụng | Không | Không áp dụng |
| Xác nhận ngừng hoạt động đơn vị trực thuộc | Theo quyền | Không | Không | Không |
| Xóa đơn vị tạo nhầm | Theo quyền và điều kiện đã duyệt | Không | Không | Không |
| Tra cứu lịch sử tổ chức | Theo quyền | Theo quyền/phạm vi | Theo quyền/phạm vi | Theo quyền/phạm vi |

- Chỉ xóa đơn vị theo loại và điều kiện đã duyệt, giữ D-045/D-055; không áp quy tắc xóa CP/BN sang HN/DN. Cập nhật thông tin giữ đúng trường đã duyệt tại D-025/D-040/D-048/D-053; không mở thêm trường hoặc cơ cấu. Ban con dùng chung quản trị, điều hành và tài chính của Ban chính, không tạo cấp độc lập. HN/DN không có Mục vụ/BCS/BTS/CP/BN riêng.
- Quyền nhân sự: quản lý Quản nhiệm/Phụ tá/Nhân sự Mục vụ, BCS/BTS, nhiệm kỳ BCS/BTS, ghi nhận kết quả bầu cử và phân công Người phụ trách/Thủ quỹ HN/DN thuộc cấp HT. Quản lý Ban Điều Hành CP/BN có thể cấp ở HT hoặc CP/BN tương ứng; người phụ trách Ban con do HT hoặc Ban chính quản lý theo quyền. Cấp/thu hồi quyền hệ thống do người có thẩm quyền riêng theo D-074/D-075, không suy diễn từ quyền ghi nhận chức vụ. Giữ nguồn nhân sự, điều kiện, thời gian, giới hạn và kiêm nhiệm D-027/D-046/D-052/D-057–D-062, không mở bầu cử trực tuyến, nhân sự chuyên sâu hoặc phê duyệt hành chính.
- Nhóm nghiệp vụ tham khảo theo trách nhiệm D-062: Quản nhiệm Mục vụ/theo dõi HT; Phụ tá hỗ trợ Mục vụ theo phân công; Nhân sự theo nhiệm vụ; Chấp sự theo dõi/điều hành theo nhiệm vụ; Thư ký HT hồ sơ/cơ cấu/nhân sự/báo cáo; Thủ quỹ HT tài chính HT; Trưởng CP/BN quản lý đơn vị tương ứng; người phụ trách HN/DN quản lý cơ sở; người phụ trách Ban con quản lý thành viên nhóm được phân công. Đây không phải quyền cố định hoặc mẫu quyền mặc định theo chức danh; dùng nhóm quyền tùy chỉnh D-074. Bổ nhiệm ghi nhận kết quả thực tế, cảnh báo rà soát/cấp quyền phù hợp; kết thúc chức vụ rà soát và xử lý quyền, không tự cấp/thu hồi hoặc mở rộng quyền do chức vụ/kiêm nhiệm. Chi tiết BA-09.7. Giữ D-019.
- Tiễn–Đón: cấp HT có quyền cấu hình tuổi/lịch theo D-049/D-050/D-053, xem danh sách dự kiến và rà soát theo quyền; Ban chỉ xem phần liên quan Ban mình, rà soát Ban viên và quản lý Ban con theo quyền, không sửa ngày sinh theo D-076. Cả hai cấp không được tùy ý chuyển Ban chính trái quy tắc; hệ thống tự thực thi D-050 không cần xác nhận từng người. Xử lý chức vụ ảnh hưởng theo quyền/phạm vi và D-060, không tự thay đổi quyền do Tiễn–Đón.
- Ngừng hoạt động CP/BN/HN/DN chỉ do người có thẩm quyền cấp HT xác nhận; kiểm tra và xử lý quan hệ thành viên theo loại đơn vị, chức vụ, quyền quản trị, quyết toán tồn quỹ về 0 và khóa sổ đối với đơn vị có quỹ riêng theo D-069, rồi xác nhận khi đáp ứng điều kiện. Giữ trình tự và điều kiện D-026/D-045/D-055/D-060/D-069, không áp điều kiện riêng của CP/BN sang HN/DN khi chưa chốt. Quyền xác nhận ngừng không mặc nhiên cấp quyền thực hiện các thao tác hồ sơ, nhân sự, quyền hoặc tài chính liên quan. Tra cứu lịch sử theo quyền, không xóa lịch sử vì thay đổi tổ chức/nhân sự; không tự khôi phục hoạt động hoặc chuyển/hợp nhất quỹ. Chi tiết xử lý quyền BA-09.7.
- **APPROVED (D-078):** quyền tài chính/giám sát. **APPROVED (D-079):** cấp/thu hồi/chuyển giao. **APPROVED (D-080):** bảo mật/lịch sử. **APPROVED (D-082–D-089):** thống kê BA-10. **OPEN — bàn giao:** đặc tả và kiểm chứng SRS/ARCHITECTURE.

### Quyền quản lý và giám sát tài chính (D-078)

**APPROVED:** quyền tài chính gắn từng quỹ, đơn vị, thao tác theo D-064–D-071/D-073–D-077. Các quỹ thuộc chính HT và từng CP/BN/HN/DN độc lập; một tài khoản có thể được cấp nhiều quỹ nhưng quyền của quỹ này không tự áp dụng cho quỹ khác. Giữ Ban con dùng chung quỹ Ban chính, Ngoài Chi Phái không quỹ.

| Nghiệp vụ | Quản lý tài chính | Nhập liệu | Giám sát |
|---|---|---|---|
| Xem số dư, báo cáo thu chi | Mẫu | Mẫu | Mẫu |
| Xem giao dịch chi tiết | Mẫu | Mẫu | Riêng |
| Quản lý danh mục thu chi | Mẫu | Không trong mẫu | Không trong mẫu |
| Nhập giao dịch | Mẫu | Mẫu | Không trong mẫu |
| Chỉnh sửa, hủy giao dịch | Mẫu | Không trong mẫu | Không trong mẫu |
| Khai báo/điều chỉnh số dư khởi tạo, khóa/mở lại kỳ, tạo quỹ phát sinh, chuyển nội bộ, quyết toán | Riêng từng thao tác | Không trong mẫu | Không trong mẫu |
| Xem người dâng, xem chứng từ | Riêng | Riêng | Riêng |
| Xem lịch sử chỉnh sửa | Riêng | Không trong mẫu | Riêng |
| Xuất báo cáo | Riêng | Riêng | Riêng |

Mẫu là nhóm quyền tham khảo tùy chỉnh theo D-074, không phải loại tài khoản hoặc quyền mặc nhiên; Riêng là quyền phải được cấp tương ứng, không suy diễn từ quyền khác. Các giới hạn bắt buộc ưu tiên mọi nhóm quyền.

- Quản nhiệm: D-078 cụ thể hóa và mở rộng D-019 đối với tài chính của chính HT, chỉ được xem/giám sát theo quyền (tổng thu, tổng chi, tồn, báo cáo; chi tiết giao dịch, người dâng, chứng từ, lịch sử, xuất theo quyền riêng). Không được nhập mới, sửa/hủy giao dịch, khai báo/điều chỉnh số dư, khóa/mở kỳ, chuyển quỹ, tạo/thay đổi thiết lập quỹ/danh mục hoặc quyết toán và các thao tác ghi tài chính HT khác, kể cả kiêm Church Admin hoặc có nhóm quyền cho phép. Không mở rộng giới hạn này mặc nhiên sang quỹ độc lập CP/BN/HN/DN; ở đó vẫn phải kiểm tra quyền/phạm vi và giới hạn nghiệp vụ tương ứng. Không cấp quyền xem mặc nhiên vì chức vụ.
- Thủ quỹ HT quản lý các quỹ thuộc HT được giao; Thủ quỹ CP/BN/HN/DN quản lý quỹ đơn vị tương ứng theo quyền. Nhập/sửa/hủy, danh mục, báo cáo theo quyền cụ thể; khai báo/điều chỉnh số dư, khóa/mở kỳ, tạo quỹ phát sinh, chuyển quỹ, quyết toán là các quyền riêng. Không mặc nhiên sửa quỹ đơn vị khác. Trưởng CP/BN, người phụ trách HN/DN và người khác theo trách nhiệm D-044/D-054/D-061/D-062, được cấp quyền phù hợp, không tự cấp từ chức vụ. Cấp HT có thể giám sát nhiều đơn vị theo phạm vi được cấp, không mặc nhiên xem tất cả hoặc có quyền nhập/sửa/hủy. Tổng hợp và bảng theo dõi đúng phạm vi D-071, không gộp quỹ.
- Bảo mật người dâng: tách quyền xem giao dịch, xem danh tính người dâng, xem chứng từ, xem lịch sử và xuất. Không có quyền xem danh tính thì không được lộ danh tính qua danh sách, tìm kiếm, nội dung/chứng từ, lịch sử hoặc file xuất; quyền xem chứng từ/lịch sử/xuất không vượt giới hạn thông tin người dâng. Quyền ghi nhận người dâng khi nhập liệu phải phù hợp, không mặc nhiên cho phép tra cứu lịch sử tiền dâng của Tín Hữu. Giữ D-066/D-070/D-071/D-076; chi tiết xử lý trường nhạy cảm, chứng từ và kiểm chứng SRS/ARCHITECTURE, BA-09.8.
- Chuyển nội bộ HT (Tự Trị/Xây Dựng hoặc cấp kinh phí quỹ phát sinh): cần quyền chuyển tại cả hai quỹ. Quyết toán kết chuyển dư/bù thiếu cần quyền quyết toán và quyền chuyển liên quan cả hai phía; số dư 0 không cần quyền chuyển nếu không phát sinh chuyển. Sửa/hủy chuyển quỹ cần quyền tương ứng ở cả hai phía. Thiếu một quyền hoặc vi phạm điều kiện D-064/D-067/D-068 thì từ chối toàn bộ, không cập nhật một phía. Quyết toán khi ngừng đơn vị hoặc xử lý lại quyết toán phải có quyền tài chính tương ứng tại đơn vị theo D-069; quyền xác nhận ngừng D-077 không thay thế quyền tài chính. Khoản hỗ trợ giữa đơn vị độc lập mỗi bên ghi thực tế theo quyền riêng D-068.
- Giữ D-067: giao dịch nhập hợp lệ có hiệu lực trực tiếp, không bắt buộc Quản nhiệm/BTS duyệt từng khoản, không quy trình phê duyệt nhiều cấp. Quyết định chi thực tế thuộc điều hành HT, không đồng nhất ghi nhận giao dịch. Không quyền nào vượt số dư, khóa sổ, quỹ đóng, bảo mật hoặc cách ly tenant; kiểm tra phía server theo D-074, không chỉ giao diện.
- **APPROVED (D-079):** cấp/thu hồi/chuyển giao. **APPROVED (D-080):** bảo mật/lịch sử. **APPROVED (D-082–D-089):** thống kê BA-10. **OPEN — bàn giao:** đặc tả và kiểm chứng SRS/ARCHITECTURE. Không thay đổi mô hình tài chính hoặc mở thêm quy trình ngoài MVP.

### Cấp quyền, thu hồi và chuyển giao quyền (D-079)

**APPROVED:** quản lý vòng đời quyền trên tài khoản cá nhân theo D-073–D-078, tách chức vụ và quyền; giữ cấp/thu hồi quyền Ban Ngành thuộc cấp HT theo D-053. Không mặc nhiên cấp thẩm quyền quản trị quyền cho người quản lý đơn vị. Người có thẩm quyền cấp/thu hồi thực hiện trực tiếp trong phạm vi được giao, không thêm quy trình phê duyệt nhiều tầng.

- Cấp quyền: chọn tài khoản hiện có hoặc mời qua email; xác định phạm vi HT/đơn vị/quỹ; chọn nhóm quyền và điều chỉnh quyền cần thiết trong giới hạn D-074–D-078; kiểm tra thẩm quyền, phạm vi, trạng thái, giới hạn bắt buộc, xác nhận và lưu lịch sử. Quyền chỉ có hiệu lực khi tài khoản đã kích hoạt và các điều kiện còn hợp lệ. Dữ liệu cấp quyền: người được cấp, nhóm quyền, phạm vi bắt buộc; ngày cấp/người cấp và trạng thái do hệ thống quản lý; ngày hết hạn và ghi chú nhiệm vụ tùy chọn. Không đặt ngày hết hạn thì duy trì đến khi thu hồi hoặc mất điều kiện hiệu lực theo quy tắc đã duyệt. Có ngày hết hạn thì tự hết hiệu lực khi đến hạn, không cần thao tác thủ công.
- Thu hồi/sửa quyền: người có thẩm quyền xác nhận, lý do bắt buộc; chỉ loại quyền từ nhiệm vụ/nguồn cấp bị thu hồi, giữ quyền độc lập còn hợp lệ. Thu hồi và hết hạn có hiệu lực ngay kể cả khi đang đăng nhập, không chờ lần đăng nhập tiếp theo; kiểm tra hiệu lực phía server tại thời điểm truy cập/thao tác. Giữ D-074 về thay đổi/ngừng nhóm, cảnh báo ảnh hưởng, không tự cấp thêm hoặc cấp vượt thẩm quyền; kiểm tra giới hạn Quản nhiệm D-078 và cách ly tenant.
- Rà soát theo sự kiện: bổ nhiệm nhắc cấp quyền phù hợp; thôi chức vụ, chuyển CP, Tiễn–Đón, Ngưng sinh hoạt cảnh báo rà soát/thu hồi quyền liên quan; Qua đời cảnh báo vô hiệu hóa tài khoản; khi Tín Hữu được ghi nhận Đang sinh hoạt trở lại không tự khôi phục quyền cũ (không tạo trạng thái Tín Hữu mới ngoài D-037). Không tự cấp/thu hồi quyền chỉ vì chức vụ hoặc thay đổi quan hệ sinh hoạt, giữ D-060/D-062/D-077, trừ việc quyền hết hạn hoặc điều kiện bắt buộc không còn đáp ứng. Đơn vị ngừng hoạt động phải xử lý quyền quản lý trước xác nhận ngừng theo D-069/D-077; giữ quyền tra cứu lịch sử nếu được cấp hợp lệ.
- Chuyển giao tài chính: đối chiếu và bàn giao sổ/chứng từ/số dư/báo cáo thực tế; cấp quyền tương ứng cho tài khoản cá nhân người nhận, thu hồi quyền tài chính người cũ theo thẩm quyền, giữ quyền độc lập khác nếu còn nhiệm vụ. Không chuyển mật khẩu, không thay đổi danh tính người thực hiện, tạo quỹ mới, nhập lại tồn đầu hoặc tự thay đổi số dư/lịch sử. Chuyển giao quản trị giữ D-075: người thay phải được xác minh tài khoản và quyền hợp lệ trước thu hồi người cũ trong điều kiện bình thường.
- Lời mời và tài khoản: mời qua email; lời mời chưa sử dụng có thể thu hồi; lời mời hết hạn gửi lời mời mới, không dùng lại lời mời hết hiệu lực. Email đã có tài khoản thì tái sử dụng tài khoản phù hợp sau xác minh, không tạo trùng hoặc tự cấp quyền. Vô hiệu hóa chặn toàn bộ truy cập, giữ lịch sử; kích hoạt lại phải rà soát và xác nhận quyền, không tự khôi phục quyền đã thu hồi/hết hạn. Không xóa tài khoản đã có lịch sử. Đặt lại mật khẩu do người dùng tự thực hiện qua email xác minh; không chuyển mật khẩu hoặc cho quản trị viên biết mật khẩu. Chi tiết bảo mật lời mời/phiên đăng nhập BA-09.8.
- Chuyển HT: thu hồi toàn bộ quyền HT cũ, bảo toàn lịch sử thao tác tại HT cũ, HT mới mời và cấp quyền phù hợp, người dùng xác nhận lời mời rồi kích hoạt phạm vi HT mới. Không hoạt động đồng thời tại hai HT trong MVP, không tự chuyển hồ sơ Tín Hữu, tài chính hoặc dữ liệu nghiệp vụ. Nếu là quản trị cuối cùng HT cũ, xử lý chuyển giao/khôi phục theo D-075 trước khi hoàn tất chuyển thông thường. Giữ cách ly D-020 và D-073.
- Bảo vệ quản trị cuối cùng: trong điều kiện bình thường từ chối thu hồi/vô hiệu hóa/thay đổi nhóm làm mất quản trị cuối cùng đủ quyền; cảnh báo quyền quản trị sắp hết hạn và yêu cầu bố trí người thay. Không cho thiết lập quyền có thời hạn nếu khi hết hạn HT sẽ không còn quản trị viên đủ quyền; kiểm tra khi thay đổi quyền liên quan để không tạo tình huống hết hạn làm mất quản trị cuối cùng. Không giữ quyền bị xâm nhập chỉ để bảo đảm số lượng: chặn truy cập và khôi phục đặc biệt theo D-075. Mất quyền email quản trị cuối cùng, Platform Admin hỗ trợ xác minh đại diện HT, căn cứ/lý do/lịch sử; không tự chuyển giao khi tranh chấp chưa xác minh, không mặc nhiên truy cập dữ liệu nội bộ HT.
- Lịch sử cấp/sửa/thu hồi: tự ghi người thực hiện, tài khoản chịu ảnh hưởng, thời gian, phạm vi, quyền trước/sau, lý do bắt buộc khi thay đổi quyền hiện có hoặc thu hồi; hết hạn tự động ghi nhận là sự kiện hệ thống. Không sửa/xóa lịch sử qua chức năng nghiệp vụ thường. Giữ lịch sử theo HT/phạm vi cũ khi chuyển giao hoặc chuyển HT; quyền xem lịch sử và bảo mật phiên BA-09.8.
- **APPROVED (D-080):** bảo mật, phiên đăng nhập và lịch sử. **APPROVED (D-082–D-089):** thống kê BA-10. **OPEN — bàn giao:** đặc tả/thiết kế, nhất quán hiệu lực quyền, thời hạn lời mời/quyền, luồng khôi phục và kiểm chứng SRS/ARCHITECTURE.

### Bảo mật và lịch sử thao tác (D-080)

**APPROVED:** bảo mật tài khoản, phiên đăng nhập, cách ly dữ liệu, kiểm soát truy cập và truy vết thao tác quan trọng theo D-073–D-079; quyền tối thiểu, mặc định từ chối, giữ D-019/D-020/D-023/D-053/D-062/D-067/D-078. Không mở phân hệ kiểm toán phức tạp.

- Tài khoản: email/mật khẩu và xác minh email bắt buộc; đổi mật khẩu tự thực hiện, quên mật khẩu qua email đã xác minh; không lưu mật khẩu dạng có thể đọc lại hoặc cho quản trị viên biết mật khẩu. Giới hạn và tạm chặn thử đăng nhập sai nhiều lần. Theo D-122, xác thực hai lớp (2FA) bắt buộc với Platform Admin, tùy chọn với tài khoản Hội Thánh kể cả Church Admin; đã bật thì phải xác thực. Sau xác minh email và đăng nhập hợp lệ, tài khoản Hội Thánh chưa bật 2FA vào thẳng trang quản lý. Giữ yêu cầu 2FA khôi phục đặc biệt. Lời mời và liên kết khôi phục có thời hạn, chỉ sử dụng một lần, không dùng lại khi hết hạn/thu hồi. Khôi phục đặc biệt có xác minh theo D-075/D-079; không bỏ qua bảo mật để khôi phục quyền. Độ dài/chính sách mật khẩu, thời hạn liên kết, giới hạn thử và luồng thiết lập/khôi phục 2FA thuộc SRS/ARCHITECTURE.
- Phiên đăng nhập: đăng xuất kết thúc phiên hiện tại, hết hạn yêu cầu đăng nhập lại; thu hồi/hết hạn quyền mất hiệu lực ngay theo D-079 kể cả đang đăng nhập, không dùng quyền cũ của phiên. Vô hiệu hóa tài khoản và đặt lại mật khẩu chấm dứt toàn bộ phiên cũ; hỗ trợ đăng xuất khỏi tất cả thiết bị. Khi bị xâm nhập chặn truy cập theo thẩm quyền; chuyển HT chấm dứt quyền truy cập HT cũ trước kích hoạt phạm vi mới. Kiểm tra trạng thái, quyền hiện hành, tenant, đơn vị/quỹ/trường và thao tác ở server theo D-074/D-076–D-079; không chỉ ẩn giao diện.
- Cách ly và dữ liệu nhạy cảm: áp dụng cả danh sách, tìm kiếm, thống kê, báo cáo, chứng từ, lịch sử, truy cập file và xuất dữ liệu; không đọc/ghi chéo HT, không lộ dữ liệu ngoài phạm vi qua đối chiếu trùng, tìm kiếm, file, báo cáo hoặc lịch sử. Bảo vệ thông tin cá nhân và thuộc linh theo D-076, tài chính theo quỹ/thao tác, danh tính người dâng và chứng từ theo quyền riêng D-078; quyền xem lịch sử/chứng từ/xuất không vượt giới hạn trường và phạm vi nguồn. Tài khoản/quyền chỉ người có thẩm quyền; Platform Admin không mặc nhiên truy cập nội bộ HT. Không công khai bí mật bảo mật.
- Lưu lịch sử bắt buộc: tài khoản (tạo, kích hoạt, vô hiệu hóa, khôi phục); phân quyền (cấp, sửa, thu hồi, hết hạn); Tín Hữu (tạo, sửa, chuyển trạng thái, hợp nhất, xóa đủ điều kiện); CP (phân bổ, chuyển thành viên, thay đổi cơ cấu); BN (phân bổ, Tiễn–Đón, cấu hình); điều hành (bổ nhiệm, kết thúc chức vụ, chuyển giao); tài chính (nhập, sửa, hủy, điều chỉnh, chuyển quỹ, khóa/mở sổ, quyết toán); tổ chức (thành lập, đổi tên, ngừng hoạt động); xuất hồ sơ/báo cáo; bảo mật (đăng nhập thành công/thất bại, khôi phục, truy cập bị từ chối và bất thường). Giữ các lịch sử nghiệp vụ nguồn theo D-038/D-045/D-050/D-055/D-059/D-060/D-067/D-069/D-079, không tạo phân hệ kiểm toán riêng. Không cần ghi từng di chuyển chuột, mở menu, xem trang thông thường.
- Nội dung lịch sử: người thực hiện (hoặc hệ thống đối với tự động), thời gian, thao tác, đối tượng, phạm vi, kết quả, dữ liệu trước/sau khi phù hợp, lý do bắt buộc theo nghiệp vụ tương ứng (đặc biệt D-067/D-079). Bảo toàn người thực hiện và lịch sử khi đổi tài khoản/quyền/đơn vị/HT. Không ghi mật khẩu, mã xác thực, token, khóa hoặc bí mật bảo mật. Ba nhóm: lịch sử nghiệp vụ, lịch sử phân quyền và nhật ký bảo mật; đây là phân loại thông tin, không quyết định schema hay lưu trữ vật lý.
- Quyền xem: Platform Admin xem vận hành/bảo mật nền tảng theo quyền, không mặc nhiên xem nghiệp vụ nội bộ; Church Admin xem lịch sử quản trị tài khoản/quyền trong HT theo thẩm quyền, không mặc nhiên xem lịch sử tài chính hoặc người dâng; quản lý Tín Hữu/đơn vị/Thủ quỹ xem lịch sử được cấp đúng phạm vi và trường; người giám sát có quyền lịch sử riêng. Không tài khoản nào sửa/xóa lịch sử qua nghiệp vụ thông thường. Không dùng nhật ký để vượt D-076/D-078.
- Cảnh báo/xử lý: đăng nhập sai liên tiếp giới hạn thử; truy cập ngoài quyền, tự nâng quyền hoặc chéo HT bị từ chối và ghi nhận; xâm nhập chặn truy cập và xử lý khôi phục; mất quản trị cuối cùng khôi phục đặc biệt theo D-075/D-079. Không xây dựng phát hiện xâm nhập bằng AI hoặc trung tâm giám sát chuyên biệt trong MVP.
- **OPEN — bàn giao kỹ thuật:** SRS/ARCHITECTURE đặc tả và thiết kế băm mật khẩu an toàn, HTTPS, 2FA và khôi phục, thời hạn/thu hồi phiên và lời mời, kiểm soát tenant phía server/database, truy cập file/chứng từ, tính toàn vẹn nhật ký và bảo vệ dữ liệu nhạy cảm, bảo mật backup và kiểm chứng khôi phục; kiểm thử cả truy cập hợp lệ và bị từ chối, kể cả đường truy cập trực tiếp. Thông số bảo mật, thời hạn lưu nhật ký, chính sách lưu giữ dữ liệu cá nhân cần chốt trước production; không coi đã duyệt chính sách lưu giữ vô hạn hoặc giải pháp kỹ thuật. D-089 chốt quyền xem/xuất thống kê và báo cáo theo phạm vi D-074/D-076/D-078/D-080, không mở quyền qua số liệu tổng hợp.

**Bàn giao BA-09:** COMPLETED theo D-081 ngày 04/12/2026; 8/8 nhóm D-073–D-080 đã duyệt, kiểm định và nghiệm thu cấp nghiệp vụ, xem [báo cáo BA-09](reports/BA-09.md). BA-10 được giao tiếp nhận thống kê và báo cáo theo phạm vi quyền đã duyệt; đặc tả, thiết kế và kiểm thử triển khai vẫn OPEN.

## BA-10 — Thống kê và báo cáo

### Chuẩn trình bày và nguồn v145 (D-128/D-131/D-132)
- Trang Thống kê Tín hữu chỉ Toàn HT, Năm/Quý/Tháng; tình trạng 3 nhóm, đời sống thuộc linh và độ tuổi học Báp-têm, hôn nhân từ 18, lễ thành hôn nhà thờ/tư gia theo số cặp, Tân TH theo 2 nguồn, giới tính/tuổi. Site hiện hành còn biểu đồ tháp tuổi và ly hôn riêng ở biểu đồ hôn nhân HT (ưu tiên bản hiện hành theo yêu cầu 01/01); chỉ tiêu Độc thân 18–55 và thống kê đơn vị nhóm chưa kết hôn + ly hôn. Không đổi trạng thái hôn nhân gốc; thiếu dữ liệu không ép nhóm.
- Tách quy mô hiện hành và thống kê lịch sử; drill-down và Excel phải khớp số, thời kỳ, phạm vi và quyền. HN/DN phân biệt người ngoài, không cộng trùng; gia đình đếm mã duy nhất trong tập. Ban Ngành thực tế và tổng riêng; Báp-têm Thiếu nhi chỉ thông báo, Thiếu niên có số liệu.

**Điều hướng (D-090):** COMPLETED — 8/8 nhóm D-082–D-089 đã duyệt, tiếp nhận BA-01/02/03/04/06/07/09; đã kiểm định tập trung và được chủ dự án nghiệm thu cấp BA ngày 04/12/2026, xem [báo cáo BA-10](reports/BA-10.md). Không mở rộng sang báo cáo nâng cao, không thay đổi nghiệp vụ hoặc quyền đã nghiệm thu.
- APPROVED (D-014/D-015): thống kê Ban viên và báo cáo tài chính cơ bản theo phạm vi đơn vị trong MVP (BA-04/BA-07); báo cáo nâng cao tạm hoãn.
- APPROVED (D-020, liên quan BA-02): phân biệt tổng số Tín Hữu chính thức của Hội Thánh, số người sinh hoạt tại từng Hội Nhánh và số người sinh hoạt tại từng Điểm Nhóm. Người sinh hoạt tại cơ sở nhưng không thuộc Hội Thánh chủ quản không được tính vào danh sách hoặc tổng số Tín Hữu chính thức của Hội Thánh chủ quản. Tín Hữu chính thức sinh hoạt tại nhiều cơ sở chỉ tính một lần trong tổng số Tín Hữu chính thức; không cộng trực tiếp số người sinh hoạt các cơ sở để xác định tổng này. Thống kê và báo cáo cơ bản tại cơ sở thuộc giai đoạn 1 theo D-022.
- APPROVED (D-035): thống kê người đang sinh hoạt tại từng Hội Nhánh/Điểm Nhóm theo hai nhóm Tín Hữu chính thức của Hội Thánh chủ quản và người sinh hoạt bên ngoài, giữ nguyên nguyên tắc D-020; không cộng người ngoài vào tổng Tín Hữu chính thức, không đếm trùng người chính thức vì sinh hoạt nhiều cơ sở.
- APPROVED (D-033/D-042): có danh sách và thống kê theo từng Chi Phái và nhóm Ngoài Chi Phái; số người đang sinh hoạt lấy từ danh sách tương ứng, không đếm trùng, không tính Ngoài Chi Phái là một Chi Phái thực sự. Giữ quy tắc trạng thái; tiêu chí tổng số Tín Hữu chính thức theo mọi trạng thái đã chốt D-083. Xem [BA-03](#quản-lý-danh-sách-tín-hữu-và-ngoài-chi-phái-d-042).
- APPROVED (D-036): nhận diện/lọc Tín Hữu mới tin Chúa phục vụ chăm sóc, dùng ngày cầu nguyện tin Chúa; tiêu chí cấp HT theo D-083, CP/Ngoài CP theo D-084, BN/Ban con theo D-085. D-086 chốt chỉ số HN/DN theo hai nguồn người sinh hoạt, không xác lập chỉ số mới tin Chúa riêng tại cơ sở; không tự mở rộng chỉ số.
- APPROVED (D-044): thống kê Chi Phái tự tổng hợp số Tín Hữu đang sinh hoạt, phân bố nam/nữ và số Tín Hữu mới tin Chúa từ dữ liệu nguồn; không nhập lại, không đếm trùng. Báo cáo tài chính theo BA-07. Chỉ số và thời điểm theo D-084, cách trình bày chi tiết thuộc SRS; không mặc định tổng đang sinh hoạt là tổng Tín Hữu chính thức.
- APPROVED (D-054): thống kê Ban viên từ nguồn theo [BA-04](#tài-chính-và-thống-kê-ban-ngành-d-054), gồm đang sinh hoạt, Ngưng sinh hoạt, đang sinh hoạt mới tin Chúa, phân bố giới tính đang sinh hoạt, dự kiến Tiễn–Đón, thống kê Ban con/chưa phân Ban con nếu có; không đếm trùng Ban con, người ngoài Ban giữ chức vụ, hoặc quan hệ Phụ Nữ khi tính số Tín Hữu duy nhất. Tiêu chí chi tiết theo D-085, báo cáo tài chính giữ BA-07; không cộng trực tiếp số Ban viên để tính tổng Tín Hữu.
- APPROVED (D-083–D-089): tiêu chí Tín Hữu cấp HT, CP/Ngoài CP, BN/Ban con/Tiễn–Đón, HN/DN, nhân sự điều hành, tài chính/tổng hợp và báo cáo tổng quan/quyền xem/xuất; giữ BA-07/09. OPEN: đặc tả/thiết kế SRS/ARCHITECTURE; BA-10 COMPLETED theo D-090.

### Nguyên tắc thống kê chung (D-082)

**APPROVED:** Tự tổng hợp thống kê/báo cáo cơ bản từ hồ sơ nguồn, quan hệ thành viên/sinh hoạt, thời gian đảm nhiệm chức vụ, cấu hình tuổi/lịch Tiễn–Đón và sổ thu chi từng quỹ; không nhập lại hoặc duy trì số liệu thống kê thủ công. Mặc định hiện tại; thống kê tại một thời điểm theo ngày hiệu lực và phát sinh trong khoảng theo sự kiện tương ứng, chỉ dùng lịch sử đủ căn cứ, không suy đoán quá khứ từ hiện trạng. Phân biệt người duy nhất với lượt quan hệ/chức vụ; không cộng nhóm chồng lấn thành tổng người; không tính người ngoài vào tổng Tín Hữu chính thức, không cộng quỹ độc lập vào tổng HT. Phân biệt dữ liệu thiếu/chưa có/ngoài quyền với số 0; ghi rõ phạm vi và thời điểm/kỳ. Cách ly HT, quyền xem/xuất riêng theo D-074/D-076/D-078/D-080, giữ D-070/D-071 về tài chính; không mở báo cáo nâng cao.

**APPROVED (D-083–D-088):** chỉ số cấp HT, CP/Ngoài CP, BN/Ban con/Tiễn–Đón, HN/DN, điều hành và tài chính. **APPROVED (D-089):** báo cáo tổng quan, quyền xem/xuất. **OPEN — bàn giao:** SRS/ARCHITECTURE hoàn thiện truy vấn, lịch sử, biểu mẫu và kiểm chứng. Không thay đổi nghiệp vụ nguồn hoặc coi đã triển khai.

### Thống kê Tín Hữu cấp Hội Thánh (D-083)

Bổ sung chỉ tiêu gia đình và người chưa tin Chúa theo [D-091/D-092](#thống-kê-gia-đình-d-091); giữ nguyên các chỉ tiêu người và phạm vi quyền đã duyệt.

**APPROVED:** Tổng hồ sơ Tín Hữu chính thức cấp HT tại thời điểm thống kê gồm ba trạng thái Đang sinh hoạt, Ngưng sinh hoạt, Qua đời, tính mỗi người một lần theo tư cách chính thức tại thời điểm đó; phân biệt tổng hồ sơ với số đang sinh hoạt. Không tính hồ sơ chỉ là người ngoài/Mục vụ hoặc người đã chuyển tư cách sang ngoài vào tổng chính thức hiện hành; giữ hồ sơ/lịch sử và không suy diễn đổi tư cách từ trạng thái. Phân bố nam/nữ và tuổi mặc định trong nhóm đang sinh hoạt; tuổi theo ngày sinh và ngày thống kê, lọc khoảng tuổi linh hoạt, dữ liệu thiếu riêng, không suy tuổi từ Ban Ngành. Chỉ số mới tin Chúa hiện tại gồm người đang sinh hoạt còn phân loại mới tin Chúa theo D-036/D-038; Hội Thánh xác nhận kết thúc phân loại, không tự hết hạn theo thời gian/Báp-tem. Số người cầu nguyện tin Chúa trong kỳ lấy ngày cầu nguyện trong khoảng, tính người duy nhất thuộc phạm vi Tín Hữu chính thức tại thời điểm thống kê, không đồng nhất với tiếp nhận mới, ngày nhập hoặc Báp-tem; giữ ngày nguồn sau kết thúc phân loại, không suy đoán ngày thiếu. Giữ D-082 và quyền BA-09, không mở phân hệ chăm sóc hoặc báo cáo nâng cao.

**APPROVED (D-084–D-088):** CP/Ngoài CP, BN/Ban con/Tiễn–Đón, HN/DN, điều hành và tài chính. **OPEN — bàn giao:** đặc tả trường, bộ lọc, biểu mẫu và kiểm chứng SRS/ARCHITECTURE. Không thay đổi BA-02 đã nghiệm thu.

### Thống kê Chi Phái và Ngoài Chi Phái (D-084)

**APPROVED:** Thống kê từng Chi Phái và Ngoài Chi Phái từ hồ sơ Tín Hữu chính thức, quan hệ CP có hiệu lực và trạng thái theo D-042/D-044/D-082/D-083; mặc định Đang sinh hoạt, tra cứu Ngưng sinh hoạt/Qua đời theo quan hệ nguồn và quyền; nam/nữ, tuổi và mới tin Chúa trong nhóm đang sinh hoạt, lọc theo tiêu chí đã duyệt. Ngoài CP tự động gồm người chính thức không có quan hệ CP tại thời điểm, không phải CP thực, không BDH/quỹ riêng; thiếu lịch sử không suy ra Ngoài CP. Khi đủ dữ liệu và quyền toàn HT, tổng đang sinh hoạt các CP hoạt động cộng Ngoài CP bằng tổng đang sinh hoạt cấp HT, mỗi người một nhóm, không tính Ngoài CP vào số CP thực; phạm vi một phần ghi rõ. Chuyển CP phản ánh theo ngày hiệu lực, không đếm hai nơi tại một thời điểm, không đổi BN/trạng thái/quỹ; đổi tên giữ lịch sử, CP ngừng không tính hiện hành, tra cứu lịch sử hợp lệ theo quyền. Sai lệch cảnh báo đối chiếu, không tự sửa nguồn. Giữ tài chính riêng theo BA-07, điều hành BA-10.6, quyền xem/xuất BA-09/D-082, không mở chức năng ngoài MVP.

**APPROVED (D-085–D-088):** BN/Ban con/Tiễn–Đón, HN/DN, điều hành và tài chính. **OPEN — bàn giao:** đặc tả, biểu mẫu, kiểm chứng SRS/ARCHITECTURE. Không thay đổi BA-03 đã nghiệm thu.

### Thống kê Ban Ngành, Ban con và Tiễn–Đón (D-085)

Bổ sung chỉ tiêu gia đình và người chưa tin Chúa theo [D-091/D-092](#thống-kê-gia-đình-d-091); giữ nguyên các chỉ tiêu người và phạm vi quyền đã duyệt.

**APPROVED:** Thống kê BN/Ban con từ hồ sơ Tín Hữu chính thức, quan hệ hiệu lực, trạng thái và quyền; mặc định Đang sinh hoạt, tra cứu Ngưng sinh hoạt/Qua đời theo quan hệ/lịch sử; nam/nữ, tuổi, mới tin Chúa đang sinh hoạt, bộ lọc D-051/D-083. Với Ban có Ban con, tổng đang sinh hoạt từng Ban con cộng số chưa phân Ban con bằng số đang sinh hoạt Ban nếu đủ dữ liệu/quyền; không cộng Ban con lần hai, không quỹ/BDH riêng. Tổng đang sinh hoạt các Ban chính theo tuổi cộng số tạm chưa phân Ban chính bằng tổng đang sinh hoạt HT khi đủ dữ liệu/phạm vi; ngoại lệ cần cảnh báo, không tạo Ban Ngoài BN; Phụ Nữ bổ sung thống kê riêng, phân biệt lượt quan hệ và người duy nhất, không tính người giữ chức vụ ngoài Ban là Ban viên. Tiễn–Đón theo lịch chung D-050: dự kiến tiễn/đón theo tuổi ngày giới hạn, cập nhật khi nguồn đổi, giữ quan hệ đến hết ngày giới hạn, từ ngày kế tiếp kiểm tra lại và thực hiện; dự kiến không đổi số hiện hành. Có thể hiển thị số sau chuyển dự kiến với giả định đủ điều kiện, không biến động khác. Thống kê thực tế thành công từ lịch sử, ngoại lệ/chưa thực hiện/lỗi còn lại riêng, không đếm lặp khi chạy lại; tách chuyển Ban chính và chuyển Ban con trong cùng Ban, không tính chuyển nhóm khi chuyển Ban chính thành lần chuyển Ban chính thứ hai; đối chiếu tiễn/đón cùng phạm vi và loại chuyển, không giả định bằng nhau nếu tiếp nhận từ ngoại lệ chưa phân Ban hoặc phạm vi quyền một phần. Chỉ người đang sinh hoạt đủ điều kiện; thiếu ngày sinh/cấu hình cảnh báo không tự chuyển sai, chức vụ không cản chuyển hợp lệ, không tự đổi chức vụ/quyền; giữ CP, Phụ Nữ, HN/DN, trạng thái, quỹ và lịch sử. Ban ngừng tra cứu lịch sử theo quyền, không suy đoán quá khứ thiếu. Giữ D-082–D-083, D-048–D-055, BA-07/09, không mở nghiệp vụ ngoài MVP.

**APPROVED (D-086–D-088):** HN/DN, điều hành và tài chính. **OPEN — bàn giao:** đặc tả chỉ số, biểu mẫu, truy vấn và kiểm chứng SRS/ARCHITECTURE. Không thay đổi BA-04 đã nghiệm thu.

### Thống kê Hội Nhánh và Điểm Nhóm (D-086)

**APPROVED:** Từng HN/DN thống kê người Đang sinh hoạt mặc định theo quan hệ cơ sở có hiệu lực, loại người đã ghi nhận Qua đời; tách Tín Hữu chính thức HT chủ quản và người bên ngoài theo tư cách tại thời điểm, hai nhóm không trùng; không dùng trạng thái HT thay trạng thái cơ sở. Tra cứu Ngưng sinh hoạt và lịch sử theo quyền, không tạo trạng thái thứ ba ở cơ sở. Thống kê nam/nữ, tuổi nếu có của người đang sinh hoạt, thiếu dữ liệu thể hiện riêng; lọc theo tư cách, trạng thái cơ sở, giới tính/tuổi và thời điểm. Tổng hợp HT: số HN/DN hoạt động, từng cơ sở, tổng lượt quan hệ đang sinh hoạt và số người duy nhất trong phạm vi đủ dữ liệu/quyền, tách chính thức/ngoài; không cộng lượt thành người hoặc cộng người ngoài/tổng cơ sở vào tổng TH chính thức D-083. Một người nhiều cơ sở tính một lần mỗi cơ sở và một lần trong tổng người duy nhất. Người chính thức Ngưng sinh hoạt tại HT nhưng đang sinh hoạt cơ sở vẫn tính tại cơ sở theo quan hệ, không tính vào đang sinh hoạt cấp HT. Tiếp nhận người ngoài hoặc chuyển tư cách ra ngoài cập nhật phân nhóm theo hiệu lực, giữ hồ sơ/lịch sử, không tự đổi trạng thái/CP/BN/quỹ do thống kê; ngưng một cơ sở không ảnh hưởng cơ sở khác, qua đời loại khỏi mọi danh sách đang sinh hoạt; đổi người phụ trách không đổi số người sinh hoạt, đơn vị ngừng chỉ tra cứu lịch sử, không suy diễn dữ liệu thiếu, phạm vi một phần ghi rõ. Không CP/BN nội bộ, không truy cập chéo HT, tài chính riêng BA-07, điều hành BA-10.6, quyền xem/xuất riêng D-082/BA-09; không mở báo cáo nâng cao hoặc phân hệ điểm danh.

**APPROVED (D-087/D-088):** điều hành và tài chính. **OPEN — bàn giao:** đặc tả chỉ số, biểu mẫu, truy vấn và kiểm chứng SRS/ARCHITECTURE. Không thay đổi BA-01/02 đã nghiệm thu.

### Thống kê nhân sự điều hành (D-087)

**APPROVED:** Thống kê Mục vụ (Quản nhiệm/Phụ tá/Nhân sự, hình thức phục vụ nếu có), BCS, BTS, BDH CP/BN, người phụ trách Ban con, HN/DN (Người phụ trách/Thủ quỹ/hỗ trợ) từ hồ sơ và thời gian đảm nhiệm/phục vụ nguồn; hiện hành theo hiệu lực thực tế, lịch sử theo thời điểm/kỳ và quyền. Tách số người duy nhất, số lượt chức vụ/phân công và số người kiêm nhiệm (từ hai phân công đồng thời khác nhau; tư cách Chấp sự nền của BTS không tự tính thành chức danh kiêm nhiệm bổ sung); BCS bao gồm BTS, không cộng BCS với BTS thành tổng người, tổng nhân sự điều hành/phục vụ cấp HT khử trùng theo hồ sơ nguồn. Mục vụ ngoài danh sách TH chính thức vẫn tính nhân sự phục vụ nếu đủ điều kiện, không tăng tổng TH; chức vụ không tự tạo Ban viên/quan hệ cơ sở/tài khoản/quyền. Báo vị trí cố định hoặc chức danh đã thiết lập còn trống theo D-027/D-058/D-060/D-061/D-062, không ép đủ số người/danh mục CP/BN, chức danh BN tùy chọn, chức danh linh hoạt nhiều người thống kê thực tế, không suy số thiếu. Phân biệt phân công đang hiệu lực và cảnh báo chưa xử lý (sắp/đến hạn dự kiến, Ngưng sinh hoạt/Qua đời, chuyển CP/BN, kết thúc phục vụ hoặc không đủ điều kiện); chưa xác nhận kết thúc không tự coi đã thôi, không trình bày trường hợp cảnh báo là đủ điều kiện không vấn đề; tách số trường hợp và số người, xử lý theo quyền và D-059/D-060. Lịch sử bắt đầu/kết thúc/thay đổi từ nguồn, không đếm trùng do tái đắc cử hoặc lịch sử khi tính tại thời điểm; không tự kết thúc vì đến hạn dự kiến, không tự đổi chức vụ, quyền, trạng thái, tổ chức/quỹ. Phạm vi một phần và dữ liệu thiếu không là 0, bảo mật hồ sơ theo quyền; giữ D-019/D-027/D-038/D-046/D-052/D-057–D-062/D-082/D-083/D-086 và BA-09; không mở quản lý nhân sự chuyên sâu, lương, bầu cử, chấm công.

**APPROVED (D-088):** tài chính. **OPEN — bàn giao:** đặc tả chỉ số, biểu mẫu, truy vấn và kiểm chứng SRS/ARCHITECTURE. Không thay đổi BA-06 đã nghiệm thu.

### Thống kê tài chính và tổng hợp (D-088)

**APPROVED:** Thống kê tài chính từ duy nhất sổ nguồn BA-07; mặc định tháng hiện tại đến ngày thống kê nếu chưa hết tháng, hỗ trợ tháng/quý/năm/khoảng tùy chọn và toàn chương trình quỹ phát sinh; ghi rõ ngày bắt đầu/kết thúc, phạm vi, VNĐ, tình trạng khóa/mở lại. Chỉ biến động có hiệu lực theo ngày phát sinh, loại giao dịch hủy; tồn đầu (Tháng X mang sang), tồn khởi tạo phát sinh chưa nằm trong tồn đầu, thu/chi thực tế, chênh lệch, kết chuyển vào/ra và điều chỉnh có dấu riêng, tồn cuối theo D-070; không cộng lặp số dư các kỳ hoặc tính tồn khởi tạo/điều chỉnh/kết chuyển thành thu chi. Tổng hợp chính HT chỉ Tự Trị/Xây Dựng/quỹ phát sinh, kể cả phát sinh lịch sử quỹ đóng, cùng thời điểm/kỳ; kết chuyển nội bộ triệt tiêu khi đủ phạm vi; nếu quyền chỉ một phần, ghi rõ phạm vi, không gọi tổng HT đầy đủ, không loại bỏ kết chuyển qua ranh giới phạm vi khi đối chiếu tồn. Bảng CP/BN/HN/DN từng đơn vị một dòng, không cộng tổng tiền các đơn vị hoặc gộp vào HT; Ban con chung quỹ, Ngoài CP/Mục vụ/BCS/BTS không quỹ riêng; hỗ trợ giữa đơn vị độc lập ghi thu/chi từng bên, không triệt tiêu như kết chuyển nội bộ HT. So sánh thu chi theo tháng, danh mục thực tế, không gọi số liệu lọc là tồn toàn quỹ. Cảnh báo D-071 (quỹ phát sinh âm, quá hạn chưa quyết toán, tháng trước chưa khóa, nghi trùng, đơn vị chuẩn bị ngừng còn tồn, kỳ mở lại), không tự sửa/khóa/chuyển/quyết toán. Quỹ đóng/đơn vị ngừng tra cứu lịch sử, thiếu dữ liệu/ngoài quyền khác 0, kỳ khóa giữ số đã đối chiếu, kỳ mở cập nhật, mở lại theo D-067. Web/Excel/PDF/in nhất quán số và quyền; người dâng/chứng từ/lịch sử/chi tiết riêng, Quản nhiệm không ghi tài chính chính HT kể cả kiêm quản trị, giám sát khác sửa. Giữ D-064–D-071/D-078/D-080/D-082, không mở dự toán, kế toán kép, báo cáo nâng cao hay email tự động.

**OPEN — bàn giao:** đặc tả chỉ số, biểu mẫu, truy vấn và kiểm chứng SRS/ARCHITECTURE. Không thay đổi BA-07 đã nghiệm thu.

### Báo cáo tổng quan, quyền xem/xuất và bàn giao (D-089)

Bổ sung chỉ tiêu gia đình và người chưa tin Chúa theo [D-091/D-092](#thống-kê-gia-đình-d-091); giữ nguyên các chỉ tiêu người và phạm vi quyền đã duyệt.

**APPROVED:** Báo cáo tổng quan HT tập hợp chỉ số D-083–D-088: TH, CP/Ngoài CP, BN/Ban con/Tiễn–Đón, HN/DN, điều hành, tài chính chính HT và bảng theo dõi đơn vị độc lập, cảnh báo nghiệp vụ theo quyền; đơn vị chỉ nhóm liên quan, không hardcode cơ cấu, không nhập lại số liệu. Mặc định hiện tại với chỉ số thời điểm, tài chính tháng hiện tại đến ngày thống kê theo D-088; lọc theo thời điểm/kỳ/phạm vi từng chỉ số, ghi loại số, ngày/kỳ, phạm vi, phân biệt thiếu/chưa có/ngoài quyền với 0, chỉ dùng lịch sử đủ căn cứ; không cộng chồng lấn/gộp quỹ. Tổng quan và chi tiết cùng định nghĩa/phạm vi/thời điểm. Quyền xem tổng hợp, danh sách/chi tiết/trường nhạy cảm/lịch sử và xuất tách riêng; chỉ xuất khi có cả quyền xem và xuất tương ứng, không mở chi tiết qua bấm chỉ số, tìm/lọc, đối chiếu tổng/chênh lệch hoặc tải trực tiếp trái quyền; không tiết lộ dữ liệu hạn chế qua tổng, lọc, suy luận, không gắn nhãn đầy đủ cho phạm vi một phần. Platform Admin/Church Admin/chức vụ không mặc nhiên có quyền nghiệp vụ; kiểm tra tenant và quyền hiệu lực phía server trên mọi đường truy cập kể cả file tạo trước, thu hồi/hết hạn chặn truy cập hệ thống ngay, không thể thu hồi file đã tải về thiết bị. Xem web, xuất Excel danh sách/thống kê cơ bản theo quyền; tài chính web/Excel/PDF/in theo D-070; không mặc định PDF/in phi tài chính hoặc email tự động. File xuất chỉ số/trường/phạm vi/kỳ được phép, nhất quán nguồn và bộ lọc tại thời điểm xuất, ghi HT/đơn vị, kỳ/thời điểm dữ liệu, thời điểm xuất, phạm vi và tình trạng khóa tài chính nếu có; lịch sử xuất D-080 ghi người/thời gian/phạm vi/loại/kết quả, không ghi bí mật hoặc dữ liệu nhạy cảm thừa. Không mở báo cáo tùy biến nâng cao, gửi tự động, dự báo, xếp hạng. Bàn giao SRS định nghĩa chỉ số, trường, bộ lọc, mẫu/xuất, quyền và tiêu chí kiểm chứng; ARCHITECTURE truy vấn/hiệu lực lịch sử, chống trùng, nhất quán tài chính, kiểm soát tenant/trường/file, nhật ký, hiệu năng và kiểm thử; UX/UI sau đặc tả theo ROADMAP. Giữ D-019/D-064–D-080/D-082–D-088, không chốt giải pháp kỹ thuật, thiết kế giao diện hoặc triển khai tại BA.

**Bàn giao BA-10:** COMPLETED theo D-090; 8/8 nhóm D-082–D-089 đã duyệt, kiểm định tập trung và nghiệm thu cấp BA, xem [báo cáo BA-10](reports/BA-10.md). Các nội dung đặc tả, thiết kế, triển khai, kiểm thử phần mềm, thông số bảo mật/thời hạn lưu nhật ký/chính sách dữ liệu trước production còn OPEN; BA-05/08 và báo cáo nâng cao giữ sau MVP.

### Thống kê gia đình (D-091)

**APPROVED — bổ sung BA-10 theo D-091/D-092:** HT và BN có sáu chỉ tiêu: tổng số gia đình; số gia đình Có người chưa tin Chúa; số gia đình Không; số gia đình Chưa khai báo; tổng số người chưa tin Chúa đã khai báo; tỷ lệ gia đình Có người chưa tin Chúa trên tổng số gia đình trong phạm vi (không có mẫu số thì không tính tỷ lệ). Báo riêng số gia đình Có nhưng chưa khai số lượng để không nhầm tổng đã khai báo với tổng thực tế. Không suy diễn dữ liệu thiếu là 0; giữ D-082/D-089 về phạm vi, thời điểm, quyền xem/xuất, bảo mật và dữ liệu thiếu.

- Người đại diện gia đình theo D-092 là Tín Hữu được chọn, không phải chủ hộ thực tế/pháp lý. Đổi người đại diện không tạo gia đình mới, không đếm lặp hoặc đổi phạm vi thống kê của gia đình nếu quan hệ thành viên không đổi. D-094: khi chờ chọn đại diện mới vẫn thống kê từ thành viên chính thức liên kết hợp lệ theo phạm vi/bộ lọc; nếu không còn thành viên chính thức thì kết thúc quản lý hiện hành, không tính ở thời điểm sau kết thúc, giữ lịch sử.
- Mỗi chỉ tiêu lấy từ tập mã gia đình duy nhất có ít nhất một Tín Hữu thuộc phạm vi/bộ lọc thống kê tương ứng; HT sử dụng nguồn trực tiếp, BN sử dụng quan hệ Ban viên có hiệu lực, không cộng dồn các Ban thành tổng HT. Cùng gia đình có nhiều Ban viên trong một Ban chỉ tính một lần; có thể tính ở từng Ban khác nhau, kể cả Phụ Nữ bổ sung, nhưng toàn HT chỉ một lần. Tổng người chưa tin Chúa cộng số lượng đã khai báo của từng gia đình duy nhất; Có nhưng thiếu số lượng vẫn tính gia đình Có, không cộng số người chưa biết. Không cộng vào tổng Tín Hữu chính thức hoặc suy diễn danh tính.
- CP/Ngoài CP/HN/DN hỗ trợ danh sách và số gia đình theo quan hệ nguồn, không tạo quan hệ đơn vị mới; không cộng số gia đình các đơn vị thành tổng HT. Chỉ tiêu chi tiết người chưa tin Chúa bắt buộc tại HT và BN; không mặc định mở quyền hoặc chỉ tiêu nhạy cảm tại đơn vị khác. Có thể đối chiếu số Tín Hữu liên kết/chưa liên kết gia đình theo quyền; không biến người chưa liên kết thành một gia đình giả định.
- Ví dụ giả lập: gia đình G1 có ba Ban viên thuộc ba Ban khác nhau, khai 2 người chưa tin Chúa; mỗi Ban có G1 tính 1 gia đình/2 người đã khai báo; tổng HT vẫn 1 gia đình/2 người. Nếu hai Ban viên cùng Ban, Ban đó vẫn chỉ tính G1 một lần. Thống kê theo bộ lọc/trạng thái/hiệu lực nguồn D-082–D-086; chi tiết mặc định, phạm vi lịch sử, biểu mẫu, ma trận quyền và kiểm chứng thuộc SRS. Tổng quan HT/BN bổ sung các chỉ tiêu theo D-089, không mở báo cáo nâng cao.

**Nghiệm thu giai đoạn BA MVP (D-093 — 04/12/2026):** 8/8 BA MVP COMPLETED, bao gồm bổ sung D-091/D-092; [báo cáo BA MVP](reports/BA-MVP.md). Kế hoạch SRS-01–11 được duyệt; đặc tả tại SRS, không tự bổ sung hoặc thay đổi nghiệp vụ; BA-05/08 sau MVP.

**Bổ sung D-095 — đăng ký/xác minh:** Đăng ký bình thường tự kích hoạt sau xác minh email và đủ điều kiện D-023/D-024; chỉ nghi trùng/bất thường cần xác minh thủ công. Platform Admin có thẩm quyền xác minh ngoại lệ; không tự hợp nhất hoặc cấp quyền vào HT hiện hữu. Khôi phục quản trị đặc biệt chỉ khi xác minh được thẩm quyền đại diện HT, lưu căn cứ/lý do/kết quả/lịch sử; nếu chưa đủ căn cứ hoặc tranh chấp chưa xác minh thì không cấp quyền. Không mở quyền nghiệp vụ hoặc bỏ xác minh. Tiêu chí phát hiện, phương pháp đối chiếu, hình thức chứng cứ và quy trình xác minh kỹ thuật cụ thể bàn giao ARCHITECTURE để đề xuất theo nguyên tắc này; chính sách mới hoặc thay đổi quyền cần phê duyệt trước triển khai tương ứng.

**Bàn giao D-096 — yêu cầu phi chức năng:** Phê duyệt bàn giao thông số kỹ thuật bảo mật/xác thực (mật khẩu, thử sai, 2FA/khôi phục, phiên và liên kết), hiệu năng/khả năng chịu tải/khả dụng, sao lưu/khôi phục (RPO/RTO), dung lượng và giới hạn file, chính sách lưu giữ dữ liệu/nhật ký sang Architecture & System Design để xác định có căn cứ quy mô, vận hành và chi phí. Giữ mọi ràng buộc nghiệp vụ và bảo mật D-074–D-080/D-089, NFR-ISO-01/NFR-SEC-01. Bắt buộc có thông số/chính sách được duyệt và tiêu chí đo kiểm trước triển khai chức năng tương ứng, đầy đủ trước production; không coi đã duyệt giá trị cụ thể, SLA, chi phí, công nghệ hay quyền thực thi thiết kế/production. Không bỏ hoặc hạ yêu cầu.
