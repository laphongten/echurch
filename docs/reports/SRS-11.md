# SRS-11 — Kiểm định tổng thể (phần độc lập)

Ngày 04/12/2026. Căn cứ D-093, AGENTS mục 4.1/7/8/9, ROADMAP SRS, BRD/DECISIONS và [SRS.md](../SRS.md#srs-11--kiểm-định-tổng-thể-và-điểm-chờ-quyết-định). Snapshot kiểm định: a6d55704091cc72618709b5cae4e559571b36f23.

## Kết quả kiểm định tài liệu

| Task | Mã đặc tả | TC dự kiến | Trạng thái |
|---|---:|---:|---|
| SRS-01 | Danh mục 72 | — | COMPLETED |
| SRS-02 | 9 | 32 | COMPLETED |
| SRS-03 | 8 | 50 | COMPLETED phần chức năng đã duyệt |
| SRS-04 | 14 | 71 | AWAITING_APPROVAL (gia đình) |
| SRS-05 | 3 | 21 | COMPLETED |
| SRS-06 | 10 | 59 | COMPLETED |
| SRS-07 | 6 | 41 | COMPLETED |
| SRS-08 | 11 | 87 | COMPLETED |
| SRS-09 | 9 | 78 | COMPLETED phần độc lập |
| SRS-10 | 2 | 28 | AWAITING_APPROVAL (NFR/chính sách) |
| Tổng SRS-02–10 | 72 | 467 | Chưa nghiệm thu SRS |

Kiểm tra bằng xử lý nội dung file đọc từ GitHub:
- PASS 72/72 mã baseline hiện hành duy nhất và 72 mục chi tiết duy nhất, không thiếu hoặc thừa mã chi tiết; 72/72 mã ánh xạ đúng một task trong ma trận. So với commit c89ad26dd7f38670e402a5a783226ca962eaf916: 70 mã cũ giữ đủ, thêm đúng FR-HT-06/FR-CP-03. Tham chiếu FR-TH-03 chỉ mã đã ngừng hiệu lực.
- PASS 467/467 mã TC duy nhất; chưa chạy TC trên ứng dụng; các ca phụ thuộc OPEN còn phải bổ sung/chốt kỳ vọng. Không tính số mã thành mức hoàn thành yêu cầu bắt buộc.
- PASS 93/93 mã D duy nhất; mã D được tham chiếu trong SRS đều tồn tại; D-091/D-092 giữ nguyên nghiệp vụ gia đình, D-093 phê duyệt BA MVP/SRS. 8/8 BA MVP COMPLETED, BA-05/08 giữ sau MVP.
- PASS kiểm tra đường dẫn/anchor Markdown nội bộ: 265 liên kết giữa 6 nguồn SRS/ROADMAP/WORKFLOW/BRD/DECISIONS/ARCHITECTURE và 10 báo cáo SRS; thêm 46 liên kết từ 6 nguồn tới các báo cáo BA/SETUP và AGENTS. Đích đọc tại snapshot, không phát hiện anchor thiếu trong phạm vi kiểm tra; không kiểm tra toàn bộ repo, link ngoài hoặc CI.
- PASS đối chiếu trọng điểm nội dung: nguồn TH/CP/BN, gia đình không nhân bản, HN/DN không CP/BN nội bộ, điều hành không tự cấp quyền, tài chính độc lập, cấm Quản nhiệm ghi quỹ chính HT, thống kê không cộng chồng lấn, 2FA quản trị, quyền server. Phần OPEN không được kiểm định là đã quyết định; đây là rà soát tài liệu, không xác minh triển khai.

## OPEN và quyết định cần chủ dự án

- OPEN-SRS-02 chặn phần còn lại SRS-04; các ngoại lệ liên kết gia đình, thay đại diện qua đời/đổi tư cách, không còn thành viên, nhập Excel/hợp nhất xung đột. Đề xuất cụ thể trong SRS-11, chưa áp vào nghiệp vụ.
- OPEN-SRS-01, OPEN-SRS-04, OPEN-SRS-05 chờ xác nhận tiêu chí xác minh, chính sách/giá trị bảo mật, lưu giữ dữ liệu, hiệu năng/khả dụng/khôi phục hoặc mốc bàn giao có điều kiện được phê duyệt. Không tự mở thiết kế hoặc cấu hình.
- OPEN-SRS-03 đã làm rõ ma trận trong SRS-03/04/08/09 và NFR-ISO-01; các quyền ngoại lệ còn theo OPEN-SRS-02/04. Không tự cấp quyền.
- Các điểm đề xuất có thể ảnh hưởng dữ liệu, quyền hoặc chi phí nên thuộc thẩm quyền chủ dự án. Sau quyết định, đồng bộ BRD/DECISIONS nếu thay đổi nghiệp vụ, SRS/ARCHITECTURE theo phạm vi được duyệt, cập nhật báo cáo task bị ảnh hưởng, bổ sung TC và tái kiểm. Không tự duyệt D mới.

## Kết luận

SRS-11 AWAITING_APPROVAL (phần độc lập đã kiểm định, chưa đủ điều kiện nghiệm thu toàn bộ); SRS-04/10 AWAITING_APPROVAL. 8/11 task SRS COMPLETED trong phạm vi đã duyệt. Chưa thiết kế kỹ thuật, viết code, test phần mềm hoặc can thiệp production. Không chuyển giai đoạn trước khi xử lý OPEN và nghiệm thu đúng thẩm quyền.
