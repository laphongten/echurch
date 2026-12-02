# ECHURCH.SPACE — Điều hướng và bàn giao công việc

Quy định làm việc, quyền hạn, kiểm soát chất lượng và Definition of Done áp dụng theo [AGENTS.md](AGENTS.md) hiện hành. File này chỉ lưu điều hướng, phạm vi thực thi, mốc công việc và checkpoint; không định nghĩa lại các quy định của AGENTS.md.

## 1. Điều hướng hiện tại

| Trường | Giá trị |
|---|---|
| Nhánh nguồn chính thức | `main` |
| Giai đoạn ROADMAP | Business Analysis |
| Active Task | BA-02 — phân tích nghiệp vụ quản lý Tín Hữu |
| Roadmap Task | BA-02 — Quản lý Tín Hữu |
| Trạng thái Roadmap Task | IN_PROGRESS — chưa nghiệm thu |
| Resume Task | BA-02 — phân tích bảo toàn lịch sử Tín Hữu |
| Phạm vi BA-02 | Hồ sơ Tín Hữu, trạng thái/vòng đời, quan hệ CP/BN, quan hệ sinh hoạt HN/DN và người ngoài, nguyên tắc nhập/cập nhật/chống trùng, bảo toàn lịch sử; xem BRD/ROADMAP và bàn giao BA-01 |
| Ngoài phạm vi BA-02 | Quản lý CP/BN chi tiết (BA-03/04), điều hành BA-06, tài chính BA-07, ma trận quyền BA-09, chỉ số báo cáo BA-10, phân hệ giai đoạn 2, đặc tả kỹ thuật, thiết kế, lập trình và production |
| Task kế tiếp dự kiến | BA-03 — Quản lý Chi Phái (sau BA-02, khi đủ điều kiện và được giao) |
| Mốc kiểm định/nghiệm thu kế tiếp của ROADMAP | Hoàn thành BA-02 theo [ROADMAP](docs/ROADMAP.md#mốc-hoàn-thành) |

## 2. Phạm vi được giao và tiếp quản

- Lệnh thực thi gần nhất: chủ dự án ngày 02/12/2026 yêu cầu rút gọn trạng thái Tín Hữu thành Đang sinh hoạt, Ngưng sinh hoạt, Qua đời; bỏ nghiệp vụ dứt phép thông công và loại sự kiện riêng Sinh hoạt trở lại (D-037); phạm vi chuyển task theo D-028 giữ nguyên.
- Phạm vi lệnh này: đóng BA-01 trên cơ sở nghiệm thu đã có, mở BA-02 và phân tích nghiệp vụ theo BRD/ROADMAP; cập nhật nguồn theo các quyết định được duyệt, không tự phê duyệt nghiệp vụ mới, không tự nghiệm thu BA-02 hoặc mở BA-03 trở đi; chưa đặc tả/thiết kế/lập trình, không thay đổi database, hạ tầng hoặc production. Không cấp quyền thực thi toàn bộ ROADMAP.
- Khi giao hoặc thay đổi phạm vi, ghi căn cứ yêu cầu/phê duyệt, task hoặc nhóm task được giao, giới hạn, điều kiện và tình trạng hiệu lực. Quyền đã cấp hợp lệ được tiếp quản giữa các phiên cho đến khi hoàn thành, hết hạn theo điều kiện đã cấp, bị thu hồi hoặc thay đổi; kiểm tra lại khi căn cứ, quyền hạn hoặc điều kiện an toàn thay đổi theo AGENTS.md. Không xin lại chỉ vì đổi phiên, AI hoặc công cụ.
- Khi có việc phát sinh, cập nhật Active Task và giữ Roadmap Task/Resume Task nếu công việc nghiệp vụ đang dang dở. Nếu chủ dự án tạm dừng, giữ trạng thái thực tế của task (IN_PROGRESS nếu còn dang dở và không có blocker/chờ duyệt) và ghi rõ lý do, điểm tiếp tục trong checkpoint; không cần trạng thái PAUSED riêng.

## 3. Đầu vào và mốc hoàn thành BA-02

Nguồn liên quan: [BRD BA-02](docs/BRD.md#ba-02--tín-hữu), [DECISIONS](docs/DECISIONS.md), [ROADMAP](docs/ROADMAP.md), [bàn giao BA-01](docs/reports/BA-01.md#4-nội-dung-còn-mở-và-bàn-giao). Báo cáo BA-02: `docs/reports/BA-02.md` (chưa tạo, cập nhật khi đến mốc phù hợp).

Phụ thuộc và tiêu chí hoàn thành BA-02: xem [ROADMAP — thứ tự ưu tiên và phụ thuộc](docs/ROADMAP.md#thứ-tự-ưu-tiên-và-phụ-thuộc-mvp) và [mốc hoàn thành](docs/ROADMAP.md#mốc-hoàn-thành). Nghiệp vụ và trạng thái phê duyệt xem BRD/DECISIONS. Không coi phân hệ tạm hoãn là điều kiện hoàn thành BA-01 hoặc MVP.

## 4. Điều hướng mốc kiểm định

Mốc hiện tại: BA-02 — hoàn thiện nghiệp vụ và kiểm định tập trung, trình nghiệm thu theo tiêu chí ROADMAP mục 3; BA-01 đã hoàn thành theo D-028. Nguyên tắc phân cấp task/subtask, thời điểm kiểm thử, kiểm định tập trung và Definition of Done áp dụng duy nhất theo AGENTS.md mục 7, 7.1, 8 và 9.

Phê duyệt quyết định nghiệp vụ còn mở: áp dụng AGENTS.md mục 4.1.

## 5. Checkpoint và bàn giao

Lưu checkpoint khi có thay đổi điều hướng/phạm vi, tại mốc tiến độ có ý nghĩa của task lớn, trước thao tác quan trọng hoặc khó khôi phục, và khi tạm dừng/bàn giao. Áp dụng quy định checkpoint và kiểm định tại AGENTS.md mục 7 và 8. Ưu tiên lưu chi tiết vào báo cáo task hiện hành và tham chiếu tại đây.

Đối với task kỹ thuật đang dang dở, checkpoint hoặc báo cáo tham chiếu ghi khi phù hợp: nhánh làm việc, commit gốc, commit gần nhất đã xác minh, file/phần đã thay đổi, thay đổi chưa commit/chưa lưu, kết quả kiểm tra đã có, kiểm tra còn lại, thao tác chưa xác định kết quả, việc còn lại và bước tiếp tục cụ thể. Phân biệt nội dung đã lưu có thể khôi phục với thay đổi cục bộ chưa chắc truy cập được ở phiên mới. Ghi blocker/phê duyệt đang chờ và điều kiện tiếp tục nếu có. Các quy định Git, bảo mật và xử lý lỗi áp dụng AGENTS.md.

### Checkpoint hiện tại — 02/12/2026

- Đã hoàn thành trước đó: SETUP-01 (xem [báo cáo SETUP-01](docs/reports/SETUP-01.md)), đồng bộ quy định kiểm định D-011/D-013 và tinh giản nguồn D-012. Cập nhật phạm vi MVP và tài liệu theo D-014/D-015; đồng bộ cơ cấu điều hành cấp Hội Thánh theo D-003/D-016, không thay đổi tiến độ BA.
- BA-01 COMPLETED theo D-028, kết quả kiểm định và nghiệm thu xem [báo cáo BA-01](docs/reports/BA-01.md). Bằng chứng rà soát tại commit `44bbaee88027db217391ffa37ffba4c0d6bad0aa`; không thay đổi nghiệp vụ đã chốt.
- BA-02 IN_PROGRESS: đã tiếp nhận nguồn hồ sơ D-017, quan hệ sinh hoạt D-020, CP theo địa lý/BN theo tuổi D-025, bảo toàn lịch sử D-026 và nguồn hồ sơ Mục vụ D-027. Các nguyên tắc đã duyệt giữ nguyên. Chủ dự án đã duyệt ba nhóm thông tin hồ sơ Tín Hữu theo D-029 và loại bỏ trường nghề nghiệp theo D-030; chốt trạng thái, nguyên nhân ngưng sinh hoạt, ghi chú và bảo toàn hồ sơ theo D-031, sau đó D-037 rút gọn còn ba trạng thái, bỏ nghiệp vụ dứt phép thông công và thời hạn/cảnh báo liên quan; chốt quan hệ CP/BN và tác động trạng thái theo D-032; D-033 điều chỉnh tối đa một Chi Phái, nhóm Ngoài Chi Phái tự động do Hội Thánh quản lý (không phải đơn vị tổ chức/quỹ riêng), bắt buộc một Ban chính theo tuổi để chăm sóc/thăm viếng, chỉ tạm chưa phân Ban khi có ngoại lệ cần xử lý, giữ Ban Phụ Nữ bổ sung/Tiễn–Đón. D-034 chốt phạm vi Hội Nhánh/Điểm Nhóm: không có CP/BN nội bộ, quản lý danh sách sinh hoạt và tài chính dùng chung khuôn khổ Hội Thánh nhưng dữ liệu độc lập; giữ nguồn thành viên D-020. D-035 chốt hồ sơ bổ sung dùng chung, tiếp nhận thành Tín Hữu chính thức giữ lịch sử, không giới hạn số cơ sở, hai trạng thái sinh hoạt riêng và quy tắc xử lý khi ngưng/chuyển về Đang sinh hoạt/chuyển Hội Thánh/qua đời, thống kê hai nguồn và cách ly dữ liệu. D-036 chốt nhập thủ công/Excel, mã Tín Hữu, trường bắt buộc gồm địa chỉ, chống trùng, tái sử dụng/hợp nhất có quyền, cập nhật nguồn và xóa hồ sơ nhập nhầm chưa có dữ liệu liên quan; phân loại Tín Hữu mới tin Chúa, ngày cầu nguyện tin Chúa và định hướng tích hợp Thăm viếng và Chăm sóc sau MVP. D-037 bỏ loại sự kiện riêng Sinh hoạt trở lại; chỉ ghi nhận cập nhật trạng thái trước/sau trên hồ sơ cũ. FR-TH-03 ngừng hiệu lực. Chi tiết trường dữ liệu, luồng và tiêu chí kiểm chứng thuộc SRS.
- Còn lại: bảo toàn lịch sử chi tiết ở cấp nghiệp vụ, gồm hợp nhất hồ sơ; tiêu chí kết thúc phân loại Tín Hữu mới tin Chúa chưa chốt; tác động trạng thái đối với chức vụ; phối hợp BA-03/04 về địa bàn/tuổi/ngoại lệ, BA-06/09 về chức vụ/quyền và nhân sự phụ trách HN/DN, BA-10 về thống kê; đề xuất danh sách riêng thăm viếng người Ngưng sinh hoạt chưa chốt, không mở phân hệ Thăm viếng và Chăm sóc trong MVP. Không coi các điểm OPEN hoặc RECORDED là APPROVED.
- Blocker: không có blocker chuyển task; các quyết định nghiệp vụ mới cần chủ dự án duyệt theo AGENTS mục 4.1.
- Phê duyệt đang chờ: chưa có nghiệm thu BA-02; chưa chốt các nội dung OPEN nêu trên.
- Tiếp theo: phân tích bảo toàn lịch sử Tín Hữu, hồ sơ bổ sung và quan hệ phục vụ Mục vụ, bao gồm lịch sử khi hợp nhất, ở cấp BRD; giữ D-017/D-026/D-027/D-031/D-035/D-036/D-037; phần đề xuất lịch sử chi tiết vẫn chưa duyệt; sau đó xử lý các nhóm còn mở trong phạm vi BA-02. Không mở BA-03 trước nghiệm thu BA-02 và yêu cầu phù hợp. ROADMAP chưa được duyệt như lộ trình phát triển mã nguồn hoàn chỉnh.
