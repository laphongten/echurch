# Kiến trúc kỹ thuật

Trạng thái: nền tảng mã nguồn đã tồn tại; thiết kế chức năng chưa được nghiệm thu.

## Hiện trạng kiểm tra từ GitHub
Tại commit nền c1aef413bebf6220c644b6b1052862e05cb89277, repository public laphongten/echurch, nhánh main, có manage.py, config/, accounts/, requirements.txt và .github/workflows/ci.yml. Dependencies thể hiện Django 5.2, Gunicorn, psycopg. CI dùng Python 3.12 và PostgreSQL 16, chạy dependency check, Django check, migration check, migrate và test. Đây là quan sát mã nguồn, không khẳng định CI đã pass, dịch vụ VPS đang chạy hoặc production đã triển khai.

## Định hướng đã trao đổi, cần xác nhận khi thiết kế
Ứng dụng web thống nhất, Django, PostgreSQL, giao diện server-rendered; HTMX, Caddy, systemd, Ubuntu VPS và môi trường development/production là định hướng trước đó, chưa xác minh đầy đủ cấu hình thực tế. Tránh microservices và kế toán kép không cần thiết. Phải cách ly dữ liệu từng Hội Thánh, bảo vệ dữ liệu tín hữu và tài chính, không đưa bí mật lên repository.

## Chưa thiết kế
Domain model, ERD, database schema, API, quyền hạn kỹ thuật và kiến trúc triển khai chi tiết chờ BRD/SRS tương ứng. Không lấy đề xuất kỹ thuật làm quyết định đã duyệt.

## Ràng buộc kiến trúc theo phạm vi MVP

Căn cứ [BRD](BRD.md#phạm-vi-sản-phẩm-và-mvp) và [SRS](SRS.md#yêu-cầu-hệ-thống-đã-có-căn-cứ-nghiệp-vụ--baseline-chưa-nghiệm-thu-srs), D-014/D-015/D-022:

- Giữ Hội Thánh là ranh giới cách ly dữ liệu; Chi Phái và Ban Ngành là phạm vi nghiệp vụ nội bộ. Không tạo tenant hoặc ứng dụng riêng cho từng Ban.
- Cơ chế xác thực và phân quyền phía server phải hỗ trợ phạm vi Hội Thánh/đơn vị, kiểm tra quyền đối với thao tác và truy vấn dữ liệu; không dựa vào ID do client gửi hoặc chỉ ẩn giao diện.
- Duy trì hồ sơ Tín Hữu chính thức dùng chung trong Hội Thánh; quan hệ Ban viên tham chiếu hồ sơ này, tránh dữ liệu trùng. Phạm vi sửa hồ sơ chung chờ nghiệp vụ được duyệt.
- Cách ly sổ, số dư và báo cáo tài chính theo đơn vị; thao tác của một đơn vị không tự động làm thay đổi sổ hoặc số dư đơn vị khác. Kiểm soát cả đọc và ghi.
- Giữ khả năng bổ sung phân hệ sau MVP mà không đặt chúng làm phụ thuộc bắt buộc, không xây sẵn schema/API/module chưa cần thiết.

Đây là ràng buộc thiết kế, không phải thiết kế chi tiết hay quyết định thay đổi kiến trúc cốt lõi. Domain model, schema, cơ chế quyền cụ thể, giao dịch, triển khai và các nội dung OPEN chờ SRS/BA tương ứng. Không thiết kế chi tiết phân hệ tạm hoãn.

## Ràng buộc mở rộng theo nghiệp vụ đã duyệt (D-019/D-020/D-021)

Áp dụng khi thiết kế chức năng tương ứng theo [BRD BA-01](BRD.md#ba-01--cơ-cấu-tổ-chức), BA-02/06/07/09/10 và SRS; D-022 đưa Mục vụ, Hội Nhánh và Điểm Nhóm vào giai đoạn 1 (MVP), với phạm vi nghiệp vụ cần thiết theo BRD.

- Phân biệt tư cách Tín Hữu chính thức và quan hệ sinh hoạt cơ sở, tái sử dụng hồ sơ chính thức trong Hội Thánh chủ quản, không nhân bản hồ sơ vì nhiều quan hệ sinh hoạt; thống kê chính thức tách khỏi số người sinh hoạt cơ sở.
- Hội Nhánh và Điểm Nhóm là đơn vị sinh hoạt nội bộ trực thuộc Hội Thánh; theo D-034, tập trung danh sách người sinh hoạt, tài chính, thống kê tương ứng, không thiết kế CP/BN nội bộ hoặc mô hình Hội Thánh thu nhỏ đầy đủ; tái sử dụng chức năng chung. Không mặc định tenant riêng, không thay đổi ranh giới cách ly Hội Thánh; quan hệ sinh hoạt không cấp quyền truy cập hồ sơ xuyên tenant. Quản lý người sinh hoạt bên ngoài theo D-035; nhận diện/chống trùng theo D-036, quyền chi tiết chờ BA-09.
- Áp dụng chung khuôn khổ/chức năng tài chính Hội Thánh cho Hội Nhánh/Điểm Nhóm theo D-034/FR-FIN-01, không phân hệ riêng; cách ly dữ liệu và số dư từng đơn vị; không mặc định quyền giám sát của Hội Thánh chủ quản. Thực thi hạn chế chỉnh sửa/điều chỉnh tài chính Hội Thánh đối với Mục sư quản nhiệm ở phía server theo BA-09/SRS.
- Cơ cấu tổ chức linh hoạt: không hardcode số lượng Ban Trị Sự hoặc danh mục chức danh, số lượng Phụ tá/Nhân sự; các giới hạn và quyền chưa chốt không tự trở thành thiết kế.
- Theo D-025/D-040, hỗ trợ thành lập đơn vị linh hoạt, hồ sơ nhập liệu Chi Phái chỉ gồm tên, không yêu cầu trường địa bàn, ngày thành lập, giới thiệu, hình ảnh hoặc trạng thái; giữ nghiệp vụ ngừng hoạt động theo D-026, Chi Phái theo địa lý, Ban Ngành chủ yếu theo tuổi và nhóm/Ban con theo nhu cầu; không hardcode địa bàn, khoảng tuổi hay danh mục Ban. Giữ ranh giới tenant Hội Thánh và quy tắc tài chính đã duyệt; thiết kế phân bổ địa lý, quan hệ Ban con và quyền cụ thể chờ BA/SRS, không mặc định thêm tầng quản trị bắt buộc.

- Theo D-026/FR-HT-05, thiết kế thay đổi cơ cấu bằng các chức năng cơ bản, bảo toàn hồ sơ và lịch sử khi đổi tên, chuyển thành viên hoặc ngừng hoạt động; không xây dựng chức năng chia tách/sáp nhập chuyên biệt trong MVP, không tự động chuyển/hợp nhất quỹ. Cơ chế lưu lịch sử, trạng thái đơn vị, quan hệ và xử lý số dư chờ BA/SRS tương ứng.

- Theo D-027/FR-MV-01/02/03, quản lý Mục vụ ở phạm vi tối giản; bảo đảm tối đa một Quản nhiệm đang đảm nhiệm tại mỗi Hội Thánh, cho phép vị trí trống, không cố định số lượng Phụ tá/Nhân sự. Tái sử dụng hồ sơ Tín Hữu hiện có, hỗ trợ hồ sơ người phục vụ bên ngoài mà không tự thay đổi tư cách Tín Hữu, giữ cách ly dữ liệu và lịch sử phục vụ; chức vụ không tự cấp quyền, giữ FR-FIN-03. Cơ chế dữ liệu, kiểm tra thời gian đảm nhiệm và quyền cụ thể chờ SRS/BA-09; không xây dựng hệ thống quản trị nhân sự chuyên sâu.

- Theo D-031/D-037/FR-TH-02, chỉ quản lý ba trạng thái Đang sinh hoạt, Ngưng sinh hoạt, Qua đời; phân biệt trạng thái với nguyên nhân, lưu lịch sử thay đổi và tái sử dụng hồ sơ hiện có. Không tạo trạng thái hoặc loại sự kiện riêng Sinh hoạt trở lại; không thiết kế nghiệp vụ dứt phép thông công, khôi phục phép thông công hoặc thời hạn/cảnh báo phục vụ xét dứt phép thông công (FR-TH-03 ngừng hiệu lực). Giữ cách ly dữ liệu và quyền theo phạm vi, kể cả nguyên nhân/ghi chú; thiết kế lưu lịch sử theo D-038, chi tiết chờ SRS, không tự quyết thay đổi chức vụ/quyền.

- Theo D-032/D-033/D-041/FR-TH-04/05/06/07, bảo đảm tối đa một Chi Phái, bắt buộc một Ban chính theo tuổi đối với Tín Hữu đang sinh hoạt và ngoại lệ tạm chưa phân Ban có cảnh báo, Ban Phụ Nữ bổ sung; chuyển CP/BN độc lập, bảo toàn lịch sử. D-041: thao tác phân bổ/chuyển CP thủ công từng người hoặc hàng loạt, dùng hồ sơ nguồn, cảnh báo/xác nhận khi đã thuộc CP khác, cập nhật danh sách cũ/mới/Ngoài Chi Phái và cảnh báo chức vụ bị ảnh hưởng; không tự phân/chuyển theo địa chỉ. Danh sách đang sinh hoạt dựa vào trạng thái và quan hệ tương ứng, không xóa hồ sơ vì trạng thái; phân bổ lại khi trở về theo nghiệp vụ đã duyệt. Giữ Tiễn–Đón, cách ly Hội Thánh và quyền theo phạm vi; không hardcode danh mục Ban, không có CP/BN nội bộ tại Hội Nhánh/Điểm Nhóm (D-034); giữ CP/BN tại Hội Thánh độc lập với sinh hoạt cơ sở. Chi tiết kỹ thuật chờ SRS; xử lý chức vụ/quyền chờ BA-06/09.

- D-033: Ngoài Chi Phái là phân loại tự động theo quan hệ Chi Phái hiện hành, không phải Chi Phái, không tạo đơn vị tổ chức/tenant, Ban Điều Hành hoặc quỹ độc lập. Hội Thánh quản lý trực tiếp danh sách và thống kê nhóm; không đếm nhóm như Chi Phái thực sự. Kiểm tra cấu hình tuổi Ban chính bao phủ mọi độ tuổi, không chồng lấn; ngoại lệ dữ liệu/cấu hình cần được cảnh báo và xử lý, không tự gán sai. Giữ cơ chế Tiễn–Đón; người Ngoài Chi Phái vẫn phải phân Ban chính. Thiết kế chi tiết, quyền theo trường và thống kê chờ BA/SRS tương ứng; không tạo phân hệ thăm viếng riêng.

- Theo D-034/FR-HT-04/FR-TH-08, không tạo cấp Chi Phái/Ban Ngành dưới Hội Nhánh/Điểm Nhóm; quản lý danh sách sinh hoạt theo đơn vị bằng nguồn hồ sơ theo D-020. Không tự tạo cơ cấu Mục vụ/điều hành riêng; nhân sự phụ trách chờ BA-06/09. Hồ sơ ngoài và trạng thái sinh hoạt theo D-035/FR-TH-09/10; nhập/cập nhật/chống trùng theo D-036; chi tiết thiết kế chờ SRS. Giữ ranh giới tenant, quyền và tài chính độc lập.

- D-035/FR-TH-09/10: duy trì hồ sơ bổ sung dùng chung trong phạm vi Hội Thánh chủ quản và quan hệ sinh hoạt riêng không giới hạn số cơ sở; tách hai trạng thái cơ sở với ba trạng thái chính thức D-037, bảo toàn lịch sử khi kết thúc/khôi phục hoặc tiếp nhận thành Tín Hữu chính thức. Xử lý chuyển Hội Thánh, qua đời và cập nhật trạng thái theo BRD; không tự đổi tư cách, không nhân bản hồ sơ hay truy cập xuyên tenant. Thống kê theo hai nguồn tại từng cơ sở, không đếm trùng tổng chính thức; chi tiết nhận diện, thiết kế lịch sử, quyền và tiêu chí thống kê chờ BA/SRS tương ứng.

- D-036/FR-TH-11/12/13: bảo đảm hồ sơ cá nhân dùng chung trong Hội Thánh, mã Tín Hữu ổn định, không dùng điện thoại/CCCD làm định danh, kiểm tra trường bắt buộc (gồm địa chỉ đối với Tín Hữu) thống nhất khi nhập thủ công/Excel. Theo D-041, đối chiếu tên CP với đơn vị hiện có trong cùng Hội Thánh, khi nhập mới để trống thì Ngoài Chi Phái, cảnh báo tên không hợp lệ trước nhập, không tự tạo đơn vị hoặc ghi đè hồ sơ cũ; chi tiết đối chiếu chờ SRS. Cảnh báo trùng không tự hợp nhất; xác minh/hợp nhất có quyền, bảo toàn quan hệ và lịch sử; xóa hồ sơ nhập nhầm chỉ khi chưa có dữ liệu nghiệp vụ liên quan. Phân loại mới tin Chúa độc lập trạng thái, dùng Ngày tin Chúa để ghi ngày cầu nguyện tin Chúa và chuẩn bị dữ liệu cho tích hợp Thăm viếng và Chăm sóc sau này, không triển khai phân hệ riêng trong MVP. Hội Thánh xác nhận kết thúc phân loại theo D-038, không tự chuyển; thiết kế mã, đối chiếu, xử lý xung đột, lịch sử và quyền chờ SRS/BA-09; giữ cách ly Hội Thánh.

- D-038/FR-TH-14: tự ghi lịch sử từ nghiệp vụ nguồn, trước/sau, ngày hiệu lực, người/hệ thống, thời điểm cập nhật; giữ mã chính, quan hệ, chức vụ và lịch sử hợp lệ khi hợp nhất có xác minh; giữ ngày cầu nguyện tin Chúa và nguyên nhân/ghi chú ngưng sinh hoạt. Không thiết kế phân hệ lịch sử độc lập hoặc tự chuyển phân loại theo thời gian/Báp-tem. Cảnh báo quản trị khi người có chức vụ chuyển Ngưng sinh hoạt/Qua đời; không tự thay đổi chức vụ/quyền chưa chốt. Thiết kế lưu trữ, xử lý mâu thuẫn, truy xuất chờ SRS; quyền BA-09, điều hành BA-06. Giữ cách ly Hội Thánh.

Không xác lập ERD, database schema, API, domain model, ma trận quyền hoặc cơ chế chia sẻ hồ sơ xuyên tenant tại đây. Kiến trúc cốt lõi giữ nguyên; phạm vi MVP theo D-022. Khởi tạo theo D-022/D-024 và FR-HT-03: không áp đặt cơ cấu tổ chức mẫu, không tạo dữ liệu mẫu; thông tin quản lý Hội Thánh lấy nhân sự và thống kê từ dữ liệu nguồn theo D-018. Chi tiết chờ SRS/BA-09. Đăng ký Hội Thánh tự động và xử lý ngoại lệ trùng lặp/bất thường theo D-023 và SRS FR-HT-01/02; duy trì cách ly dữ liệu, không tự động hợp nhất hoặc cấp quyền vào Hội Thánh đã tồn tại. Phương pháp so sánh, chuẩn hóa dữ liệu, thuật toán phát hiện và giải pháp kỹ thuật chống trùng lặp sẽ được xác định tại giai đoạn thiết kế sau khi có đặc tả SRS tương ứng; chưa lựa chọn thuật toán, ngưỡng hay cơ chế lưu trữ. Ban Chuyên Trách, tài chính tương ứng, Cơ Đốc Giáo Dục và báo cáo nâng cao thuộc giai đoạn 2.
