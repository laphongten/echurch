# ECHURCH.SPACE — Điều hướng công việc hiện tại

## 1. Vai trò và phạm vi

WORKFLOW.md là nguồn điều hướng task hiện tại, phạm vi được giao, bước tiếp theo và bàn giao giữa các phiên làm việc. AGENTS.md quy định quyền hạn và cách làm việc; ROADMAP xác định kế hoạch task, PROGRESS ghi tiến độ thực tế, DECISIONS ghi quyết định, tài liệu chuyên trách xác định yêu cầu và báo cáo task lưu bằng chứng. Không sao chép toàn bộ các nguồn này vào WORKFLOW.

Áp dụng AGENTS.md hiện hành, đặc biệt mục 4.1 (Auto-Approval), 7.1 (End-to-End Execution), 8 (bàn giao) và 9 (Definition of Done). WORKFLOW không tự cấp thêm quyền hoặc thay đổi quy định AGENTS.md.

## 2. Khởi tạo và tiếp quản phiên làm việc

1. Đọc AGENTS.md từ repository chính thức trước tiên, sau đó WORKFLOW.md.
2. Xác định yêu cầu mới nhất của chủ dự án, task/giai đoạn hiện hành, phạm vi được giao, trạng thái và điều kiện hoàn thành.
3. Đọc các nguồn và báo cáo liên quan được tham chiếu; kiểm tra lại nguồn, trạng thái Git và bằng chứng theo AGENTS.md khi áp dụng.
4. Khôi phục checkpoint: việc đã làm, việc còn lại, blocker, phê duyệt đang chờ và bước tiếp theo. Xác minh trạng thái trước khi thực hiện lại thao tác có tác dụng phụ.
5. Tiếp tục đúng phạm vi đã được giao; không dùng lịch sử chat hay bản cache thay thế nguồn chính thức. Nếu có yêu cầu mới, xác định phạm vi mới, bảo toàn trạng thái task đang dang dở và kiểm tra phụ thuộc. Yêu cầu chỉ đọc, phân tích hoặc review không tự cấp quyền sửa file hay triển khai.

## 3. Điều hướng công việc hiện tại

| Trường | Giá trị |
|---|---|
| Repository | `laphongten/echurch` |
| Nhánh nguồn chính thức | `main` |
| Giai đoạn | Business Analysis |
| Task hiện tại | BA-01 — Cơ cấu tổ chức Hội Thánh |
| Trạng thái | IN_PROGRESS — chưa nghiệm thu toàn bộ |
| Phạm vi điều hướng | Xác định cơ cấu Hội Thánh, Chi Phái, Ban Ngành, Ban Chuyên Trách và quan hệ tổ chức; rà soát các điểm còn mở với chủ dự án |
| Phạm vi được cấp quyền | Chưa có căn cứ trong nguồn chính thức về việc giao thực thi liên tục BA-01 đến BA-10 hoặc toàn bộ ROADMAP. BA-01 là task điều hướng hiện tại; chỉ thực thi theo yêu cầu cụ thể của chủ dự án và quyền tại AGENTS.md |
| Ngoài phạm vi BA-01 | Thiết kế database, giao diện, lập trình, triển khai production |
| Task kế tiếp dự kiến | BA-02 — Quản lý tín hữu; chưa tự động cấp quyền thực thi |

Tham chiếu bắt buộc cho BA-01: [PRODUCT](docs/PRODUCT.md), [BRD](docs/BRD.md), [DECISIONS](docs/DECISIONS.md), [ROADMAP](docs/ROADMAP.md), [PROGRESS](docs/PROGRESS.md). Báo cáo dự kiến: `docs/reports/BA-01.md` (chưa tồn tại tại checkpoint hiện hành; đọc khi đã được tạo hợp lệ).

Tiêu chí hoàn thành BA-01:

- Xác định đầy đủ, nhất quán cơ cấu và quan hệ tổ chức trong phạm vi BA-01; phân biệt yêu cầu đã chốt với đề xuất và điểm còn mở.
- Rà soát các quy tắc liên quan trong BRD và DECISIONS; không tự mặc định quy trình tách/sáp nhập, thay đổi cơ cấu hoặc tổ chức Ban Chuyên Trách đã được phê duyệt. Chi tiết thuộc BA khác được ghi nhận đúng nơi và không để lại phụ thuộc bắt buộc chưa giải quyết của BA-01.
- Chủ dự án phê duyệt kết quả nghiệp vụ BA-01; kiểm tra đầy đủ, nhất quán và đường dẫn tham chiếu.
- Cập nhật BRD, DECISIONS khi có quyết định, ROADMAP, PROGRESS, `docs/reports/BA-01.md` và WORKFLOW theo trách nhiệm từng nguồn; đáp ứng Definition of Done tại AGENTS.md mục 9.

## 4. Quy trình thực thi task

Khi chủ dự án giao thực thi, xác định phạm vi quyền hạn theo một trong các mức: một task; nhóm task được chỉ định; một giai đoạn; hoặc toàn bộ ROADMAP (chỉ khi được cấp quyền rõ ràng). Ghi nhận yêu cầu/phê duyệt làm căn cứ, giới hạn và task thuộc phạm vi khi tiếp quản hoặc thay đổi phạm vi. Danh sách task và bước dự kiến không tự cấp quyền.

Thực hiện liên tục theo AGENTS.md mục 4.1 và 7.1:

1. Xác định đầu vào, phạm vi, phụ thuộc, rủi ro và tiêu chí hoàn thành.
2. Trực tiếp thực thi bằng công cụ và quyền hiện có (Execution First).
3. Kiểm tra, kiểm thử hoặc kiểm định phù hợp; đối chiếu kết quả với tiêu chí.
4. Sửa lỗi an toàn, tái kiểm và kiểm định cuối cùng; tìm phương án thay thế phù hợp khi gặp lỗi.
5. Cập nhật các nguồn liên quan, trạng thái, bằng chứng và báo cáo; xác nhận Definition of Done.
6. Tiếp tục task kế tiếp nếu đáp ứng mục 6 và nằm trong phạm vi được giao.

Không dừng xin duyệt kế hoạch nội bộ, thao tác an toàn hoặc kết quả trung gian đủ điều kiện Auto-Approval. Quyết định nghiệp vụ mới, rủi ro cao và các ngoại lệ vẫn tuân thủ AGENTS.md; không bỏ qua test lỗi, kiểm tra bắt buộc hay quyền hạn.

## 5. Quản lý trạng thái và blocker

| Trạng thái | Ý nghĩa |
|---|---|
| NOT_STARTED | Chưa mở task chính thức; có thể đã thảo luận |
| PARTIAL | Đã ghi nhận/chốt một phần yêu cầu, chưa nghiệm thu toàn bộ; không đồng nghĩa đang được giao thực thi |
| IN_PROGRESS | Task đã mở, đang hoàn thiện hoặc còn việc phải làm |
| AWAITING_APPROVAL | Còn quyết định hoặc phê duyệt bắt buộc chưa có |
| BLOCKED | Thiếu điều kiện bắt buộc hoặc không còn phương án an toàn, khả thi trong quyền hạn |
| COMPLETED | Đạt toàn bộ Definition of Done theo AGENTS.md |

Giữ trạng thái đúng thực tế và đồng bộ ROADMAP/PROGRESS khi có thay đổi. NOT_STARTED hoặc PARTIAL có thể chuyển IN_PROGRESS khi task được mở đúng phạm vi và đủ điều kiện. Khi hết blocker hoặc có phê duyệt hợp lệ, tiếp tục IN_PROGRESS nếu còn việc; chỉ chuyển COMPLETED sau kiểm định cuối cùng.

Khi cần dừng phần bị ảnh hưởng, ghi rõ nguyên nhân, phạm vi, bằng chứng, phương án đã thử phù hợp, điều kiện để tiếp tục và hỗ trợ/phê duyệt cần thiết. Tiếp tục phần độc lập được phép nếu có; cập nhật checkpoint. Không coi lỗi công cụ đơn lẻ, lỗi test thông thường hay một đề xuất chưa duyệt ở task khác là blocker của toàn bộ task.

## 6. Điều kiện hoàn thành và chuyển task

Chỉ chuyển task khi đồng thời: task hiện tại đạt Definition of Done; các nguồn liên quan và báo cáo đã đồng bộ; task kế tiếp đáp ứng phụ thuộc; task kế tiếp thuộc phạm vi được chủ dự án giao.

Nếu được giao một task, kết thúc và bàn giao khi task đó đạt yêu cầu. Nếu được giao nhóm task hoặc giai đoạn, tự tiếp tục những task đủ điều kiện theo thứ tự đã duyệt mà không xin phép lại từng task. Chỉ thực thi toàn bộ ROADMAP khi có quyền rõ ràng. Không tự bỏ qua task, tự mở rộng phạm vi hoặc tự nghiệm thu nghiệp vụ chưa được phê duyệt.

## 7. Cập nhật tài liệu và báo cáo

- Cập nhật trực tiếp file nguồn hiện hành đúng tên và đường dẫn; không tạo file phiên bản song song. Dùng lịch sử Git và chỉ backup theo AGENTS.md mục 5.
- Cập nhật nguồn chuyên trách khi yêu cầu hoặc kết quả thuộc trách nhiệm của nguồn thay đổi. Ghi quyết định đã phê duyệt vào DECISIONS; không đánh dấu đề xuất là APPROVED.
- Với task lớn trong ROADMAP, tạo báo cáo nếu chưa tồn tại và task được giao cần báo cáo; nếu đã có thì cập nhật trực tiếp `docs/reports/TASK-ID.md`. Ghi mục tiêu, phạm vi, kết quả, file thay đổi, kiểm chứng, bằng chứng, vấn đề còn tồn tại, quyết định và kết luận. Không tạo báo cáo riêng cho chỉnh sửa nhỏ.
- Khi bắt đầu, chuyển task, đổi phạm vi, tạm dừng, gặp blocker, chờ duyệt hoặc kết thúc có thay đổi đáng kể, cập nhật WORKFLOW và nguồn liên quan theo trách nhiệm. Chỉ ghi trạng thái đã xác minh; không sao chép toàn bộ báo cáo vào WORKFLOW.
- Bàn giao tối thiểu gồm task/giai đoạn, phạm vi được giao, trạng thái, checkpoint, việc đã làm, việc còn lại, blocker, phê duyệt đang chờ, bước tiếp theo và tham chiếu bằng chứng/báo cáo. Nếu thiếu quyền lưu, nói rõ giới hạn.

## 8. Checkpoint và bàn giao hiện tại

- Checkpoint: 01/12/2026 — cập nhật điều hướng theo đề xuất được chủ dự án phê duyệt, tương thích AGENTS.md và D-009; không thay đổi trạng thái nghiệp vụ.
- Đã hoàn thành: SETUP-01; đã đọc lại 10 file và kiểm tra phạm vi commit `743d3f70f9d8c23d3435826b1ebf1be384e6102b`. Xem [báo cáo SETUP-01](docs/reports/SETUP-01.md). BRD/DECISIONS đã ghi nhận các yêu cầu hiện có; BA-01 chưa nghiệm thu.
- Còn lại: rà soát BA-01, đặc biệt quy trình thay đổi cơ cấu và tổ chức Ban Chuyên Trách trong phạm vi BA-01; xác định các điểm cần chủ dự án quyết định, hoàn thiện nguồn và báo cáo theo tiêu chí mục 3 khi được giao.
- Blocker: chưa ghi nhận blocker kỹ thuật hoặc truy cập đối với việc rà soát tài liệu BA-01. Báo cáo BA-01 chưa tồn tại; đây là hạng mục cần hoàn thiện trong task, không phải bằng chứng đã hoàn thành.
- Phê duyệt đang chờ: nghiệm thu nghiệp vụ BA-01 chưa có; các điểm OPEN phải được rà soát trước khi trình quyết định cụ thể. Không ghi nhận phê duyệt thực thi toàn bộ giai đoạn hoặc ROADMAP.
- Bước tiếp theo: khi chủ dự án giao tiếp tục BA-01, đọc các tham chiếu tại mục 3, đối chiếu yêu cầu và tập trung xử lý điểm còn mở; không tự chuyển sang BA-02.
