# Đặc tả yêu cầu phần mềm

Trạng thái: NOT_STARTED — chưa có SRS được nghiệm thu. BRD đang được hoàn thiện. Không dùng file này để tự suy diễn chức năng.

Sau khi nhóm nghiệp vụ được duyệt, đặc tả từng yêu cầu với mã, nguồn BRD/quyết định, tác nhân, đầu vào, xử lý, kết quả, ràng buộc và tiêu chí nghiệm thu. Đặc tả yêu cầu phi chức năng về cách ly dữ liệu, phân quyền, bảo mật, hiệu năng, sao lưu và phục hồi khi đến giai đoạn phù hợp. Không thiết kế/lập trình trước khi đủ yêu cầu tương ứng.

## Phạm vi đặc tả MVP

Tham chiếu [BRD — Phạm vi sản phẩm và MVP](BRD.md#phạm-vi-sản-phẩm-và-mvp), BA-02/03/04/07 và các chức năng nền tảng BA-01/06/09/10. Chỉ đặc tả phần đã được duyệt; các phân hệ sau MVP không là điều kiện nghiệm thu MVP. Không đặc tả chi tiết Ban Chuyên Trách, Cơ Đốc Giáo Dục, tài chính Ban Chuyên Trách hoặc báo cáo nâng cao trong giai đoạn này.

D-022 chốt giai đoạn 1 (MVP) tập trung quản lý Tín Hữu và tài chính, gồm Mục vụ, Hội Nhánh, Điểm Nhóm và các nghiệp vụ liên quan ở mức cần thiết; giai đoạn 2 gồm Ban Chuyên Trách, tài chính tương ứng, Cơ Đốc Giáo Dục và báo cáo nâng cao. Khởi tạo Hội Thánh theo nguyên tắc BA-01/D-022, không áp đặt cơ cấu mẫu; đăng ký tự động và xử lý ngoại lệ theo D-023. Chưa đặc tả trước các nội dung OPEN.

## Yêu cầu hệ thống đã có căn cứ nghiệp vụ — baseline, chưa nghiệm thu SRS

Nguồn: [BRD BA-04](BRD.md#ba-04--quản-trị-và-tài-chính-độc-lập-ban-ngành-d-015), [BA-07](BRD.md#ba-07--tài-chính), BA-02/09; D-014/D-015/D-019/D-020/D-022/D-023/D-024. Các yêu cầu dưới đây có thể kiểm thử từ quy tắc nghiệp vụ được duyệt; không xác lập ma trận quyền hoặc quy trình nghiệp vụ chưa chốt.

| Mã | Yêu cầu hệ thống | Tiêu chí kiểm chứng |
|---|---|---|
| FR-HT-01 | Cho phép đăng ký và kích hoạt Hội Thánh tự động trong điều kiện bình thường theo [BRD BA-01](BRD.md#nguyên-tắc-khởi-tạo-hội-thánh-d-022) (D-023), không cần phê duyệt thủ công cho mọi đăng ký. | Đăng ký đáp ứng điều kiện hợp lệ và không có dấu hiệu bất thường theo đặc tả chi tiết được kích hoạt không cần quản trị viên phê duyệt; dữ liệu Hội Thánh được cách ly. |
| FR-HT-02 | Phải có cơ chế phát hiện, xác minh và xử lý đăng ký trùng lặp hoặc bất thường theo D-023, hỗ trợ quản trị viên ECHURCH.SPACE xử lý ngoại lệ; không tự động hợp nhất dữ liệu hoặc cấp quyền vào Hội Thánh đã tồn tại. | Với tình huống trùng lặp/bất thường theo tiêu chí sẽ đặc tả, hệ thống hỗ trợ xác minh và xử lý bởi người có quyền; không tự hợp nhất dữ liệu hoặc cấp quyền trái phép vào Hội Thánh hiện có. |
| FR-HT-03 | Khởi tạo Hội Thánh theo [BRD BA-01](BRD.md#nguyên-tắc-khởi-tạo-hội-thánh-d-022) (D-024): thông tin đăng ký tối thiểu, hồ sơ Hội Thánh, không gian quản lý độc lập, tài khoản quản trị đầu tiên, không tự tạo cơ cấu hoặc dữ liệu mẫu; cho phép bổ sung thiết lập trong quá trình sử dụng. | Đăng ký hợp lệ và kích hoạt với thông tin tối thiểu theo BRD; có hồ sơ Hội Thánh và tài khoản quản trị đầu tiên đúng phạm vi; dữ liệu tổ chức, Tín Hữu và giao dịch tài chính ban đầu trống; người được cấp quyền sử dụng chức năng phù hợp mà không phải hoàn tất toàn bộ cơ cấu. |
| FR-BN-01 | Cho phép người dùng được cấp quyền quản trị Ban Ngành thêm/chỉnh sửa thông tin Ban và quản lý danh sách, thông tin Ban viên trong phạm vi được cấp. | Người có quyền thực hiện được thao tác được cấp trên Ban của mình mà không cần quản trị viên Hội Thánh nhập thay; thao tác ngoài quyền bị từ chối. |
| FR-BN-02 | Liên kết Ban viên với hồ sơ Tín Hữu chính thức trong cùng Hội Thánh; không nhân bản hồ sơ vì quan hệ Ban. | Việc quản lý quan hệ Ban viên không tạo hồ sơ Tín Hữu trùng; từ chối liên kết chéo Hội Thánh. |
| FR-BN-03 | Cung cấp thống kê Ban viên theo phạm vi Ban được cấp quyền. | Kết quả thống kê phù hợp danh sách Ban viên và không tiết lộ dữ liệu ngoài phạm vi. |
| FR-FIN-01 | Quản lý thu, chi, số dư và báo cáo cơ bản riêng cho Hội Thánh, Chi Phái, Ban Ngành, Hội Nhánh và Điểm Nhóm. Người được cấp quyền Ban có thể trực tiếp nhập thu/chi và xem số dư, báo cáo Ban. | Nhập thu/chi hợp lệ ở một đơn vị; số dư và báo cáo của đơn vị đó phản ánh giao dịch; sổ và số dư các đơn vị khác không tự thay đổi. |
| FR-FIN-02 | Kiểm soát quyền truy cập dữ liệu tài chính theo đơn vị và Hội Thánh. | Người được cấp quyền thao tác trong phạm vi được cấp; yêu cầu đọc/ghi ngoài phạm vi, kể cả qua yêu cầu trực tiếp tới server, bị từ chối. |
| FR-FIN-03 | Theo [BRD BA-09](BRD.md#ba-09--người-dùng-và-quyền-hạn) (D-019), Mục sư quản nhiệm không được chỉnh sửa hoặc điều chỉnh dữ liệu tài chính Hội Thánh. | Khi chức vụ tương ứng được triển khai, thử thao tác chỉnh sửa/điều chỉnh trực tiếp trên server và qua giao diện: bị từ chối, dữ liệu tài chính Hội Thánh không thay đổi; thao tác của người có quyền hợp lệ vẫn hoạt động. Không suy diễn quyền xem, nhập mới hoặc duyệt. |
| NFR-ISO-01 | Duy trì cách ly dữ liệu Hội Thánh và thực thi quyền phía server theo phạm vi; Ban Ngành là đơn vị nội bộ, không mặc định tenant riêng. | Thử truy cập hợp lệ và truy cập ngoài quyền/chéo Hội Thánh đối với hồ sơ, Ban viên, thống kê và tài chính; không trả hoặc sửa dữ liệu trái quyền. |

Ràng buộc liên quan khi triển khai chức năng tương ứng: hồ sơ chính thức, quan hệ sinh hoạt và thống kê theo [BRD BA-02](BRD.md#ba-02--tín-hữu)/[BA-10](BRD.md#ba-10--thống-kê-và-báo-cáo); cách ly dữ liệu theo BA-09 (không cho phép truy cập, tìm kiếm, đồng bộ hoặc sửa hồ sơ Hội Thánh khác chỉ vì quan hệ sinh hoạt); tài chính độc lập theo BA-07 (D-020). Ban Trị Sự không bị ràng buộc số lượng cố định theo [BA-06](BRD.md#ba-06--điều-hành) (D-021). FR-FIN-01 bao gồm tài chính Hội Nhánh/Điểm Nhóm theo D-022; FR-BN-02 giữ nguyên nguyên tắc hồ sơ Ban viên chính thức, không tự áp dụng ngoại lệ của cơ sở. Đặc tả chi tiết Mục vụ, sinh hoạt cơ sở và thống kê chờ BA tương ứng; khởi tạo theo D-024/FR-HT-03, chi tiết tài khoản và quyền chờ BA-09, trình tự chức năng và tiêu chí kiểm chứng chi tiết hoàn thiện tại SRS. Không đặc tả chi tiết chức năng chưa chốt.

Đặc tả chi tiết FR-HT-01/02/03: trường thông tin tài khoản và đối chiếu (giữ yêu cầu thông tin tối thiểu theo D-024), điều kiện phát hiện trùng lặp/bất thường, trạng thái đăng ký, luồng xác minh, kết quả xử lý và bộ tình huống kiểm chứng sẽ hoàn thiện tại giai đoạn SRS trên cơ sở BA-01/BA-09. Phương pháp so sánh và giải pháp kỹ thuật thuộc ARCHITECTURE; không coi các đề xuất trước đây là tiêu chí đã chốt.

Đầu vào cụ thể, trường dữ liệu, tác nhân chi tiết, quy trình cấp quyền, quyền sửa hồ sơ chung/quản lý nhiều Ban, giám sát cấp Hội Thánh, duyệt/sửa/hủy giao dịch, chuyển quỹ và báo cáo tổng hợp vẫn chờ BA tương ứng theo BRD. Chưa xác nhận triển khai hoặc kết quả kiểm thử.
