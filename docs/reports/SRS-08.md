# SRS-08 — Tài chính

Căn cứ: BRD BA-07, D-064–071/D-078–080, SRS-01–07. Đặc tả tại [SRS.md](../SRS.md#srs-08--đặc-tả-tài-chính). Commit gốc 936bc72ceee4ac944aef778136872edbbc58c92d.

- 11/11 mã FR-FIN; 87 ca kiểm chứng dự kiến, mã duy nhất. Kiểm tra truy vết mã, phạm vi, quyền Quản nhiệm, quỹ độc lập, công thức tồn, hủy/sửa/khóa, chuyển đồng thời, quyết toán và báo cáo.
- Làm rõ luồng đối chiếu/mở kỳ chịu ảnh hưởng trước khi làm đổi kỳ khóa theo D-067; không tự mở kỳ hoặc thêm duyệt giao dịch. Tồn đầu, khởi tạo, biến động có hiệu lực tách đúng D-070.
- Bàn giao thông số kỹ thuật file/lưu giữ/nhất quán/hiệu năng SRS-10 và ARCHITECTURE, không đặt giá trị chưa phê duyệt. Không phát sinh quyết định nghiệp vụ mới.
- Kết quả: COMPLETED phần đã duyệt, kiểm định tài liệu; chưa chạy ca kiểm thử phần mềm. Chuyển SRS-09 theo D-093.

## Bổ sung truy vết nghiệp vụ Site v145 — 01/01/2027
**Phạm vi: tài liệu, chưa triển khai/kiểm thử Django.** Báo cáo và số liệu nghiệm thu phía trên là baseline lịch sử; phần quy tắc mâu thuẫn được thay theo D-130 tại [DECISIONS](../DECISIONS.md), [BRD](../BRD.md), [SRS](../SRS.md) và [ARCHITECTURE](../ARCHITECTURE.md).

- Thay đổi: Đa quỹ HN/DN, chuyển nội bộ, gộp, xóa, kỳ và Excel, giữ quỹ cũ không mất sổ.
- Kiểm chứng bổ sung: V145-07 tại [SRS](../SRS.md#đặc-tả-bổ-sung-site-v145--d-125d-132-01012027); chưa chạy, không ghi PASS; cần kiểm nguồn/model/service/UI, quyền và regression trước triển khai.
- Không thay trạng thái nghiệm thu baseline, không tự mở lại task hoặc cấp quyền deploy.

## Bổ sung nghiệp vụ cấp Hội Thánh D-133 — 02/01/2027

Chủ dự án chốt nguyên tắc tài sản chung, số dư phân bổ theo quỹ và yêu cầu cập nhật nghiệp vụ. [DECISIONS](../DECISIONS.md), [BRD](../BRD.md#tài-chính-cấp-hội-thánh--tài-sản-chung-và-phân-bổ-quỹ-d-133), [SRS FIN133-01–12](../SRS.md#đặc-tả-bổ-sung-tài-chính-cấp-hội-thánh-d-133), [ARCHITECTURE](../ARCHITECTURE.md). D-133 thay quy tắc cũ mâu thuẫn chỉ cho chính HT; không thay D-130/đơn vị trực thuộc, quyền hoặc lịch sử. Kiểm chứng tài liệu và truy vết; 12 nhóm kiểm chứng dự kiến chưa chạy. Giữ kết quả nghiệm thu lịch sử, không coi đã triển khai/test Django/Site; OPEN theo BRD.

## Bổ sung Dự án & Công việc — D-134 (02/01/2027)

Chủ dự án chốt dự án là mục đích theo dõi giao dịch quỹ HT, không có quỹ tạm riêng/hạn mức/cấp phát. [BRD](../BRD.md), [SRS FIN134-01–07](../SRS.md), [ARCHITECTURE](../ARCHITECTURE.md), [DECISIONS](../DECISIONS.md). Site v153 source f7ba9a37dc9f1409b20f221b0d340523b35c9023: các kiểm thử Node check_church_finance, check_finance_projects, check_money_input PASS (giả lập dữ liệu demo và submit). Không chạy test Django, chưa kiểm browser/permission server. Giữ baseline và kiểm định Django sau khi được giao.


## Đồng bộ tài chính theo Site v156 — D-135 (02/01/2027)

Chủ dự án chốt bản tổng hợp nghiệp vụ và yêu cầu chỉ cập nhật GitHub, lấy v156 làm chuẩn. [DECISIONS](../DECISIONS.md), [BRD BA-07](../BRD.md#tài-chính-cấp-hội-thánh--tài-sản-chung-và-phân-bổ-quỹ-d-133), [SRS FIN133–135](../SRS.md#đồng-bộ-module-tài-chính-theo-site-v156-d-135), [ARCHITECTURE](../ARCHITECTURE.md). Nội dung: tài sản chung/quỹ, kỳ mùa bật/tắt/kết sổ, thu chi người trong/ngoài, tiền nhóm 3, không Hủy giao dịch, bán/điều chuyển, Công việc (chi lũy kế, dâng VNĐ, cân đối thu−chi, thiếu nguồn có điều kiện, gross chi cuối), sổ tiết kiệm, khai tồn/kiểm kê, lịch sử/Excel, sidebar và quyền. Các diễn giải cân đối không tạo giao dịch; thiếu nguồn không phải công nợ. D-130/đơn vị và D-067/D-019/D-078 giữ hiệu lực.

Bằng chứng: source Site v156 8e320256579befd6691ea9480bca1409c401c114; chạy lại check_church_finance.cjs, check_finance_projects.cjs và check_money_input.cjs trên nguồn này, PASS bằng dữ liệu giả lập. Không kiểm thử browser đầy đủ, Django, migration, quyền server, chứng từ. Các ca FIN135-01–10 là tiêu chí dự kiến, không coi đã nghiệm thu. OPEN theo BRD (tài khoản thanh toán, công nợ, chứng từ, danh mục, khóa kỳ, chi nguyên tài sản, báo cáo chính thức, khởi tạo đầy đủ). Site lưu browser-local, chưa tách tài khoản thanh toán; form khai tồn chưa đầy đủ, không sử dụng như sổ tài chính thực. PR #247 chỉ Markdown, không sửa Django, DB, Site, VPS hoặc quyền; không thay kết quả nghiệm thu baseline.
