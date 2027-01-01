# Ban Chấp Sự — Module Tổ chức

**APPROVED D-129 — 01/01/2027, chuẩn giao diện Site v145. Chưa triển khai Django.** Tài liệu này chi tiết BA-06 và FR-BCS/FR-BTS; thay nội dung UI phiên bản cũ, không thay phân quyền và lịch sử.

## Bố cục và nhiệm kỳ
- Tab đầu tiên trước Chi Phái, Ban Ngành, Hội Nhánh/Điểm Nhóm. Không KPI đầu trang. Dùng component Ban Ngành: trái nhiệm kỳ, Công Việc và Cuộc họp; phải nhân sự và biên bản. Màn hình hẹp một cột, đưa nhân sự ngay sau nhiệm kỳ. Tab nhân sự gạch chân, tìm kiếm, Xuất Excel và nút thêm đồng bộ.
- Một nhiệm kỳ mở tại một thời điểm, không bắt buộc tạo khi khởi tạo HT. Ngày bầu cử = ngày bắt đầu; thời hạn 1–4 năm; kết thúc dự kiến hiển thị ngày phục vụ cuối cùng (mốc kỷ niệm trừ một ngày). Có tiến độ, lịch sử và nút Kết thúc nhiệm kỳ: chọn ngày thực tế, lý do, xác nhận, có thể sớm. Không tự đóng hoặc tự tái cử khi đến hạn dự kiến. Nhiệm kỳ kế tiếp tạo chủ động.
- Kết thúc thực tế ghi lịch sử, chấm dứt quan hệ BCS/BTS và đặc trách CP/BN phụ thuộc nguồn; không xóa hồ sơ, công việc, cuộc họp hay tự đổi quyền độc lập.

## Nhân sự và thiết lập
- Chấp sự là thánh chức chung, danh sách Chấp Sự gồm cả Chấp sự giữ chức danh BTS. Tab Trị Sự gồm Mục Sư Quản Nhiệm lấy từ Mục vụ/HT và Chấp sự giữ chức danh. Không tạo Chấp sự giả cho Mục Sư, không đếm trùng. Tên Quản nhiệm hiển thị toàn hệ thống “Mục Sư + tên”, không ghi tiền tố vào hồ sơ.
- Form chọn tín hữu đủ điều kiện từ nguồn HT, ngày hiệu lực và chức danh BTS nếu có. Không có chức danh “Chấp sự” hoặc lựa chọn “Không giữ chức danh Ban Trị Sự”; mặc định không chọn, có thể bỏ chọn. Thư ký/Thủ quỹ HT mỗi chức danh tối đa một người đồng thời, giữ giới hạn kiêm nhiệm hiện hành.
- Sidebar thiết lập danh mục chức danh, công việc/chức trách có thể chọn nhiều, trạng thái phục vụ và thời hạn mặc định 1–4 năm. Công việc chức trách (danh mục phân công) khác với từng công việc thực tế HT giao.
- Sidebar nhân sự có hai nhóm độc lập Đặc trách Ban Ngành và Đặc trách Chi Phái, không bắt buộc; lấy danh sách đơn vị nguồn, có thể nhiều đơn vị, tối đa một đặc trách tại cùng một đơn vị/thời điểm; không lặp danh mục thiết lập. Hiển thị và cập nhật cùng quan hệ phân công ở module tương ứng, nguồn nhiệm kỳ Chấp sự đang đảm nhiệm. Tái đắc cử không tự tái phân công.

## Công Việc
- Hai cột thẻ (màn hình hẹp một cột), nút Thêm công việc. Trường: Công việc (tên), Người phụ trách (dropdown Chấp sự), Nội dung (textbox), Trạng thái (Đang chờ / Đang triển khai / Đã hoàn thành), Chi phí thực tế VND chỉ nhập khi hoàn thành, Ghi chú.
- Đã hoàn thành vẫn lưu và xem được, không xuất hiện trong việc cần xử lý Home. Chi phí thông tin không tự ghi bút toán tài chính. Giữ lịch sử khi hết nhiệm kỳ; không tự tạo công việc từ biểu quyết.

## Cuộc họp và biên bản
- Danh sách hai cột, tên tự động “Họp Chấp Sự ngày dd/mm/yyyy”; ngày/giờ/hình thức, đồng bộ lịch chung. Địa điểm mặc định nhà thờ HT; chọn Khác phải nhập địa điểm.
- Chủ tọa mặc định Mục Sư Quản Nhiệm; chọn Khác nhập tên thay thế, không thêm nhãn “Tên chủ tọa khác”. Lưu tên thực tế của cuộc họp.
- Thư ký là dropdown Chấp sự đương nhiệm, mặc định người giữ chức danh Thư ký HT. Nếu chưa có thư ký hoặc người đã chọn vắng mặt, bỏ chọn, yêu cầu chọn Chấp sự tham dự làm thư ký tạm. Không radio, không nhập tên tự do, không nhãn “Tên Thư ký cuộc họp khác”; không thay chức danh HT. Khi sửa biên bản lịch sử, hiển thị tên cũ không khớp danh sách và yêu cầu chọn hợp lệ trước lưu thay đổi.
- Mặc định thành viên tham dự; mỗi dòng vắng mặt chọn một người trong danh sách thành viên tại cuộc họp (gồm cả Quản nhiệm), chọn Có báo cáo hoặc Không có báo cáo riêng. Thêm/xóa nhiều dòng, không trùng; đổi người phải chọn lại báo cáo; bỏ trống không ghi vắng mặt. Không khách mời hay lý do vắng mặt. Lưu snapshot roster theo thời điểm, không thay theo nhân sự hôm nay.
- Nội dung là textbox lặp, thêm/xóa nội dung độc lập. Biểu Quyết là textbox lặp riêng, mỗi mục chọn Thông qua hoặc Không thông qua. Ghi chú cuối. Không nhập tiêu đề/thảo luận riêng, số phiếu, tỷ lệ, quyết định, người thực hiện, hạn, tạo task từ biểu quyết, kết luận chung hoặc trạng thái biên bản thủ công. Biểu quyết ghi nhận kết quả họp, không bầu cử trực tuyến. Cuộc họp mới tự phân loại đã lên lịch hoặc bản nháp theo nội dung. Giữ trường lịch sử/biên bản đã xác nhận cũ, không xóa dữ liệu khi đổi form.
- Biên bản tìm kiếm nội dung/lọc năm tháng theo nhiệm kỳ xem; có xuất Word/in. Mỗi buổi có thể tải một PDF scan (Site giới hạn 25 MB); mở/tải, kể cả bổ sung scan cho biên bản cũ đã xác nhận. Site dùng IndexedDB cục bộ, không dùng để lưu dữ liệu thật. Django cần kho private, giới hạn an toàn được xác minh, kiểm PDF, phân quyền xem/tải/sửa theo tenant, audit, backup/restore. Không mặc nhiên thay quota hiện hành hoặc mở upload tài chính.

## Kiểm chứng dự kiến
- BCS-01: UI/tab, danh sách Trị Sự có Quản nhiệm nhưng không tăng số Chấp sự; chọn rỗng chức danh không tạo BTS; đặc trách độc lập, nhiều chức trách.
- BCS-02: 1–4 năm, ngày bầu cử/bắt đầu, hết hạn dự kiến không tự đóng; kết thúc sớm giữ lịch sử và đóng đúng đặc trách, nhiệm kỳ kế không tự tái phân công.
- BCS-03: nhiều công việc, chi phí chỉ khi hoàn thành, Home lọc việc chưa hoàn tất, không có transaction tài chính phát sinh tự động.
- BCS-04: mặc định nhà thờ/Quản nhiệm/thư ký; địa điểm và chủ tọa Khác; nhiều vắng mặt không trùng, báo cáo riêng; thư ký vắng phải chọn Chấp sự có mặt; giữ roster lịch sử.
- BCS-05: thêm/xóa nội dung và biểu quyết độc lập; đúng kết quả, ghi chú; PDF đúng họp, tải theo quyền, từ chối sai tenant/tệp không hợp lệ, phục hồi; lọc và xuất đúng nhiệm kỳ. Desktop/tablet/mobile, không lỗi cuộn, không mất dữ liệu cũ.
