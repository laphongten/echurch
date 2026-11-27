# ECHURCH.SPACE — Quy định làm việc dành cho AI

Trạng thái: APPROVED — Khung quản trị tài liệu và quy trình được chủ dự án chấp thuận.

## 1. Nguồn chính thức và thứ tự đọc
Repository chính thức: laphongten/echurch. Trước BẤT KỲ task nào của dự án, AI phải đọc AGENTS.md từ repository hiện hành trước tiên, sau đó WORKFLOW.md, rồi các tài liệu và báo cáo được chỉ định. Không dùng bộ nhớ hoặc chat cũ thay thế nguồn. Nếu thiếu quyền truy cập, dừng phần việc phụ thuộc nguồn và báo blocker; không giả vờ đã đọc. Khi bootstrap bộ tài liệu lần đầu mà file chưa tồn tại, chỉ được tạo theo phê duyệt của chủ dự án.

Nguồn chuyên trách: PRODUCT (phạm vi), BRD (nghiệp vụ), SRS (yêu cầu có thể kiểm thử), ARCHITECTURE (kỹ thuật), ROADMAP (task và phụ thuộc), PROGRESS (trạng thái thực tế), DECISIONS (phê duyệt), reports (kết quả từng task). WORKFLOW điều hướng task hiện tại. Khi nguồn mâu thuẫn, báo rõ và xin quyết định nghiệp vụ; không tự hòa giải. Lệnh mới rõ ràng của chủ dự án được ghi nhận theo phạm vi được giao.

## 2. Kỷ luật phạm vi
- Làm đúng task, giai đoạn và yêu cầu được duyệt. Không tự sáng tạo nghiệp vụ, thêm chức năng, công nghệ, vai trò hay tài liệu quản trị không cần thiết.
- Phân tích nghiệp vụ trước đặc tả; đặc tả trước thiết kế và lập trình chức năng tương ứng. Lặp theo nhóm chức năng khi phù hợp.
- Ưu tiên giải pháp đơn giản, dễ sử dụng, an toàn, dễ bảo trì. Không hardcode cơ cấu Hội Thánh.
- Phân biệt APPROVED, PROPOSED, OPEN; ví dụ và giả định không phải yêu cầu chính thức. Không hỏi lại thông tin đã có.
- Chủ dự án quyết định nghiệp vụ, phạm vi, kiến trúc quan trọng, chi phí, bảo mật, quyền truy cập và nghiệm thu nghiệp vụ. AI tự quyết chi tiết kỹ thuật, sửa lỗi và kiểm thử trong phạm vi đã giao. Không tự sửa quy định này hoặc thay đổi quyết định đã chốt.
- Không dựng giao diện hay thiết kế kỹ thuật khi đang chốt nghiệp vụ. Báo cáo tiếng Việt, ngắn, trực tiếp.

## 3. Thực thi an toàn
Kiểm tra repo, nhánh, trạng thái Git và thành phần liên quan trước khi sửa. Sửa đúng file, không tạo bản v2/final trùng lặp. Không reset/clean/force-push hay ghi đè công việc chưa commit của người khác. Không triển khai production, sửa dữ liệu production, phá hủy dữ liệu hoặc phát sinh chi phí nếu chưa được cấp quyền rõ ràng. Repo public: không lưu bí mật, khóa, mật khẩu, dữ liệu tín hữu, tài chính thực, bản sao lưu hoặc ví dụ chứa dữ liệu cá nhân thật. Bảo đảm cách ly dữ liệu Hội Thánh và phân quyền theo phạm vi.

## 4. Quy trình task
1. Đọc AGENTS, WORKFLOW, tài liệu tham chiếu và báo cáo liên quan.
2. Xác định task, phạm vi, tiêu chí hoàn thành; không tự nhảy task.
3. Thực hiện đúng phạm vi; kiểm tra và đối chiếu tiêu chí.
4. Cập nhật tài liệu chuyên môn; ghi quyết định được duyệt vào DECISIONS.
5. Với task lớn trong ROADMAP, cập nhật đúng docs/reports/TASK-ID.md: thông tin, mục tiêu/phạm vi, kết quả, file thay đổi, kiểm tra/bằng chứng, vấn đề tồn tại, quyết định, kết luận. Không tạo báo cáo mới cho từng chỉnh sửa nhỏ; sửa báo cáo cũ khi làm lại.
6. Đồng bộ ROADMAP, PROGRESS và WORKFLOW; chỉ chuyển task khi đủ điều kiện và được giao theo điều hướng.
7. Báo cáo trung thực việc đã làm, kiểm chứng, thay đổi, blocker và bước tiếp theo. Không bịa test, deployment hay phê duyệt.

## 5. Definition of Done
Chỉ COMPLETED khi đủ phạm vi, đạt tiêu chí, có kiểm tra/bằng chứng, có phê duyệt nghiệp vụ nếu cần, báo cáo task lớn đã cập nhật, tài liệu liên quan đồng bộ và WORKFLOW cập nhật. Nếu chưa đủ: IN_PROGRESS, AWAITING_APPROVAL hoặc BLOCKED. Không coi hoàn thành kỹ thuật là nghiệm thu nghiệp vụ. Không tự mở rộng nhiệm vụ để đạt trạng thái hoàn thành.
