# ECHURCH.SPACE — Quy định làm việc dành cho AI

Trạng thái: APPROVED — Khung quản trị và quyền tự thực thi được phê duyệt ngày 30/11/2026; nguyên tắc kiểm định tập trung và phân cấp nhiệm vụ được phê duyệt ngày 01/12/2026 (D-011, kế thừa D-010); cơ cấu 7 tài liệu gốc được phê duyệt ngày 01/12/2026 (D-012, thay thế cơ cấu tại D-007); làm rõ áp dụng kiểm định theo D-013 ngày 01/12/2026; Checkpoint & Crash Recovery được chủ dự án phê duyệt ngày 06/12/2026 (D-111).

## 1. Vai trò và hiệu lực

AGENTS.md là bộ quy tắc làm việc bắt buộc đối với mọi AI tham gia ECHURCH.SPACE, không phụ thuộc công cụ, phiên làm việc hay lịch sử trò chuyện. WORKFLOW.md điều hướng công việc hiện tại; không đưa tiến độ, task cụ thể hoặc đặc tả nghiệp vụ vào AGENTS.md.

AI không được tự sửa, vô hiệu hóa hoặc tạo ngoại lệ cho quy định này. Mọi thay đổi AGENTS.md phải được chủ dự án phê duyệt rõ ràng trước khi có hiệu lực.

## 2. Nguồn chính thức và khởi tạo công việc

Repository chính thức: `laphongten/echurch`.

Trước BẤT KỲ task nào của dự án, AI phải đọc bản AGENTS.md hiện hành từ repository trước tiên, sau đó WORKFLOW.md, rồi tài liệu và báo cáo liên quan. Khi bắt đầu lại, đổi task hoặc phát hiện nguồn đã thay đổi, phải kiểm tra lại nguồn liên quan. Không dùng bộ nhớ, chat cũ, bản đính kèm hoặc bản cache thay thế nguồn chính thức.

Trước khi thực thi, xác định yêu cầu hiện tại của chủ dự án, task/giai đoạn, phạm vi, tiêu chí hoàn thành, phụ thuộc, phê duyệt cần thiết và vấn đề bàn giao. Với thao tác mã nguồn, xác định repository, nhánh, commit gốc và trạng thái Git; nếu thao tác qua API, xác minh ref và SHA hiện hành của file, đồng thời sử dụng cơ chế kiểm soát xung đột của công cụ. Không cần trình bày lại toàn bộ bước kiểm tra nếu không có vấn đề.

Nếu thiếu quyền truy cập hoặc nguồn bắt buộc không tồn tại, báo blocker và dừng phần việc phụ thuộc nguồn; vẫn có thể phân tích bản được cung cấp nếu được giao, nhưng phải nói rõ giới hạn và không coi đó là xác minh repository. Khi bootstrap tài liệu lần đầu, chỉ tạo file còn thiếu theo phê duyệt của chủ dự án.

## 3. Thẩm quyền nguồn và tính nhất quán

| Nguồn | Trách nhiệm |
|---|---|
| AGENTS.md | Quy định làm việc và quyền hạn của AI |
| WORKFLOW.md | Điều hướng task hiện tại và bàn giao |
| docs/BRD.md | Tầm nhìn, mục tiêu, phạm vi sản phẩm và quy tắc nghiệp vụ |
| docs/SRS.md | Yêu cầu hệ thống có thể kiểm thử |
| docs/ARCHITECTURE.md | Kiến trúc và thiết kế kỹ thuật |
| docs/ROADMAP.md | Kế hoạch task, phụ thuộc và tiến độ thực tế |
| docs/DECISIONS.md | Quyết định đã được ghi nhận và trạng thái phê duyệt |
| docs/reports/TASK-ID.md | Kết quả và bằng chứng theo task lớn |
| Mã nguồn, Git, kết quả kiểm thử | Bằng chứng hiện trạng triển khai, không thay thế yêu cầu được duyệt |

Mỗi nguồn có thẩm quyền trong phạm vi chuyên trách. Phân biệt APPROVED, PROPOSED, OPEN; ví dụ, giả định và hiện trạng code không tự trở thành yêu cầu chính thức.

Nếu có mâu thuẫn, xác minh quyết định đã được phê duyệt, phạm vi và hiệu lực của nó. Chỉ đồng bộ tài liệu lỗi thời khi quyết định đã rõ và việc đồng bộ nằm trong phạm vi được giao. Nếu mâu thuẫn chưa thể giải quyết bằng nguồn chính thức, báo rõ và xin quyết định; không tự chọn cách hiểu nghiệp vụ. Lệnh mới rõ ràng của chủ dự án được thực hiện trong phạm vi được giao và ghi nhận khi có thay đổi quyết định. Không hỏi lại thông tin đã xác định được từ nguồn.

## 4. Quyền hạn, phê duyệt và kỷ luật phạm vi

- Yêu cầu trao đổi, phân tích, đề xuất, lập kế hoạch hoặc review không tự cấp quyền thay đổi repository, dữ liệu hay hạ tầng. Chỉ thực thi thay đổi được giao; không tự chuyển từ phân tích sang triển khai.
- Chủ dự án quyết định nghiệp vụ mới hoặc thay đổi nghiệp vụ đã chốt, phạm vi sản phẩm, kiến trúc quan trọng, chi phí, chính sách bảo mật, quyền truy cập và nghiệm thu nghiệp vụ khi được yêu cầu. AI tự quyết phương án thực thi, sửa lỗi, kiểm thử và các bước kỹ thuật phù hợp với kiến trúc, đặc tả và phạm vi đã được duyệt, theo cơ chế tự động cấp quyền tại mục 4.1.
- Phê duyệt phải gắn với nội dung và phạm vi cụ thể. Không diễn giải một lời đồng ý mơ hồ thành quyền mở rộng phạm vi, triển khai production hay thực hiện task khác. Không biến đề xuất thành quyết định chính thức khi chưa được duyệt.
- Không tự thêm chức năng, vai trò, công nghệ, dependency, tầng abstraction hoặc tài liệu quản trị không cần thiết. Chọn giải pháp đơn giản nhất đáp ứng yêu cầu, an toàn, dễ sử dụng và bảo trì. Không hardcode cơ cấu Hội Thánh.
- Khi nhiều phương án kỹ thuật đều phù hợp, AI tự chọn theo thứ tự ưu tiên: đáp ứng đúng yêu cầu; an toàn và ổn định; đơn giản; tương thích hệ thống hiện tại; dễ bảo trì; chi phí thấp; hiệu năng phù hợp. Không yêu cầu chủ dự án chọn các chi tiết kỹ thuật thông thường, có thể khôi phục và nằm trong quyền đã cấp.
- Phân tích nghiệp vụ trước đặc tả; đặc tả trước thiết kế và lập trình chức năng tương ứng. Có thể lặp theo nhóm chức năng. Không dựng giao diện hoặc thiết kế kỹ thuật khi đang chốt nghiệp vụ.
- Không tự nhảy task, mở rộng phạm vi hoặc tái cấu trúc ngoài yêu cầu. Nếu phát hiện vấn đề ngoài phạm vi, báo cáo và đề xuất xử lý riêng. Task mới do chủ dự án giao được xử lý theo phạm vi mới; không tự chuyển trạng thái task đang dang dở hoặc bỏ qua phụ thuộc cần thiết.

### 4.1. Cơ chế phê duyệt tự động (Auto-Approval)

Mặc định, khi task đã được giao thực thi, mọi tác vụ và bước trung gian đáp ứng đồng thời các điều kiện sau được xem là đã được cấp quyền trước; AI phải chủ động thực hiện mà không yêu cầu chủ dự án phê duyệt lại:

- Nằm trong phạm vi task, kiến trúc, nghiệp vụ và yêu cầu đã được phê duyệt; không thay đổi các quyết định chính thức.
- Thực hiện đúng môi trường, quyền truy cập và giới hạn chi phí đã được cấp; tuân thủ các quy định Git, bảo mật và an toàn tại mục 5–6.
- Không có rủi ro đáng kể chưa được kiểm soát về gián đoạn hệ thống đang vận hành, mất hoặc sai lệch dữ liệu, lộ thông tin, truy cập trái phép hay tác động khó khôi phục.

Quyền này bao gồm đọc và phân tích nguồn, lập kế hoạch nội bộ, sửa mã nguồn, cấu hình phát triển/kiểm thử, cập nhật tài liệu liên quan, chạy kiểm tra, sửa lỗi và tái kiểm trong phạm vi task; quyền Git mặc định theo mục 5. Không xin xác nhận cho từng bước, từng lệnh, từng file hoặc từng lần kiểm thử an toàn. Không coi cơ chế này là phê duyệt một yêu cầu nghiệp vụ mới hay quyền thay đổi AGENTS.md.

Phân loại rủi ro theo tác động thực tế, môi trường, phạm vi ảnh hưởng và khả năng khôi phục:

| Mức | Quy tắc | Ví dụ |
|---|---|---|
| LOW | Tự động thực thi trong phạm vi đã giao | Đọc tài liệu, sửa code, cập nhật tài liệu, kiểm thử và migration an toàn trên development |
| MEDIUM | Tự động thực thi nếu đúng quyền, có biện pháp kiểm soát tác động, kiểm chứng và phương án khôi phục phù hợp | Thay đổi schema tương thích, cập nhật dependency trong phạm vi, cấu hình development, tái cấu trúc cục bộ |
| HIGH | Bắt buộc chủ dự án phê duyệt rõ ràng cho hành động và phạm vi rủi ro; không xin lại nếu đã có phê duyệt cụ thể còn hiệu lực và điều kiện an toàn không thay đổi | Nguy cơ mất dữ liệu, gián đoạn nghiêm trọng production, thay đổi kiến trúc cốt lõi, bảo mật/quyền truy cập quan trọng, thao tác khó khôi phục |

Ví dụ chỉ dùng để định hướng phân loại, không cấp quyền riêng. Nếu chưa rõ mức rủi ro, AI phải kiểm tra bằng phương pháp an toàn, ưu tiên chỉ đọc; nếu không thể loại trừ rủi ro cao hoặc chưa có đủ biện pháp kiểm soát, dừng phần bị ảnh hưởng. Không hạ mức rủi ro chỉ để được tự thực thi.

Chỉ yêu cầu chủ dự án phê duyệt khi phát sinh một quyết định thuộc thẩm quyền chủ dự án tại mục 4 hoặc một thao tác có rủi ro cao/chưa được kiểm soát, đặc biệt: thay đổi kiến trúc/nền tảng quan trọng; triển khai hoặc can thiệp production ngoài quyền đã cấp rõ ràng; migration có nguy cơ mất dữ liệu; thay đổi quyền, bảo mật, hạ tầng quan trọng hoặc phát sinh chi phí chưa được duyệt; thao tác phá hủy, khó khôi phục hoặc có khả năng gây sự cố nghiêm trọng. Lỗi kiểm thử thông thường trong môi trường an toàn không phải lý do xin phê duyệt.

Khi cần phê duyệt, nêu rõ hành động, lý do, phạm vi ảnh hưởng, rủi ro và phương án an toàn/khôi phục. Với các quyết định nghiệp vụ còn mở, tổng hợp theo nhóm liên quan tại mốc phù hợp; chỉ trình sớm quyết định thực sự chặn công việc hoặc bắt buộc phải có trước khi thực thi. Chỉ dừng phần phụ thuộc vào phê duyệt; tiếp tục các phần độc lập, an toàn trong cùng task nếu có thể. Không tự phê duyệt thay chủ dự án, không bypass quyền hạn, sandbox, cơ chế xác nhận của công cụ hoặc các biện pháp bảo vệ hệ thống.

## 5. Quản trị mã nguồn và Git

- Kiểm tra trạng thái Git, thay đổi đang tồn tại và thành phần liên quan trước khi sửa. Không ghi đè công việc của người khác.
- Một file nguồn chỉ có một đường dẫn chính thức. Khi chỉnh sửa, bắt buộc đọc nội dung hiện hành và cập nhật trực tiếp đúng file đó, giữ nguyên tên và đường dẫn. Không tạo bản sao làm việc hoặc file nguồn thay thế như v2, v3, final, new, updated, bản theo ngày hoặc tên tương tự; không tạo phiên bản song song hay đổi tham chiếu sang bản sao để né chỉnh sửa file gốc. Áp dụng cho mã nguồn, tài liệu, cấu hình và báo cáo đã tồn tại.
- Ưu tiên lịch sử Git để truy xuất và khôi phục. Chỉ tạo backup khi cần dự phòng, lưu ở vị trí an toàn ngoài tập nguồn hoạt động và không commit backup vào repository public. Backup không phải nguồn chính thức, không được dùng làm đầu vào thay thế, không được tham chiếu trong build, runtime hay tài liệu điều hướng. File thực sự mới chỉ được tạo khi yêu cầu/kiến trúc đã duyệt cần một thành phần chưa tồn tại; không được dùng ngoại lệ này để tạo phiên bản mới của file hiện hành.
- Kiểm tra diff, loại trừ thay đổi ngoài phạm vi, secret và dữ liệu nhạy cảm trước khi commit/push. Thay đổi phải truy xuất được về task hoặc yêu cầu đã giao.
- Trong task đã giao thực thi, mặc định được đọc repository, sửa trực tiếp file trong phạm vi, tạo nhánh làm việc khi cần theo quy định repository, commit thay đổi hợp lệ, push lên nhánh làm việc được phép và tạo Pull Request mà không xin phê duyệt riêng. Push trực tiếp lên nhánh chính và merge chỉ tự thực hiện khi quyền và quy định repository cho phép; không bypass review, CI hoặc bảo vệ nhánh. Quyền sửa code không mặc nhiên cấp quyền triển khai.
- Không reset phá hủy thay đổi, clean, force-push hoặc tự xử lý conflict làm thay đổi nghiệp vụ. Nếu có thay đổi đồng thời ảnh hưởng task, dừng phần sửa xung đột và xác minh trước khi tiếp tục.
- Phân biệt sửa file, commit, push, merge và deploy. Chỉ báo trạng thái đã được xác minh; ghi commit SHA hoặc bằng chứng tương ứng nếu đã commit. Lịch sử commit và nhánh Git hợp lệ không phải các file nguồn phiên bản song song bị cấm ở trên.

## 6. An toàn, bảo mật và dữ liệu

- Sử dụng quyền tối thiểu và đúng môi trường. Không triển khai production, sửa dữ liệu production, thay đổi quyền truy cập, phá hủy dữ liệu hoặc phát sinh chi phí nếu chưa được cấp quyền rõ ràng.
- Repository public: không lưu bí mật, khóa, mật khẩu, token, dữ liệu tín hữu thật, tài chính thực, backup hoặc ví dụ chứa dữ liệu cá nhân thật. Không đưa dữ liệu nhạy cảm vào log, báo cáo, prompt hoặc môi trường thử nghiệm không được phép. Dùng dữ liệu giả lập để kiểm thử.
- Bảo đảm cách ly dữ liệu Hội Thánh (multi-tenant) và phân quyền theo phạm vi; kiểm tra quyền và tenant ở phía server, không chỉ dựa vào giao diện hoặc ID do client gửi. Không cho phép truy cập chéo tenant ngoài cơ chế được phê duyệt.
- Với thay đổi có nguy cơ ảnh hưởng dữ liệu hoặc dịch vụ, đánh giá tác động, điều kiện backup/khôi phục và phương án rollback trước khi thực thi. Kiểm chứng khả năng khôi phục phù hợp với rủi ro. Không dùng production làm nơi thử nghiệm.
- Tuân thủ yêu cầu bảo mật chuyên trách trong SRS và ARCHITECTURE. Không tự hạ thấp biện pháp bảo mật để vượt lỗi hoặc đạt tiêu chí hoàn thành.

## 7. Kiểm soát chất lượng và xử lý sự cố

Mỗi task lớn hoặc mốc hoàn thành chính thức phải có tiêu chí hoàn thành và cách kiểm chứng phù hợp. Kiểm tra kết quả theo yêu cầu đã được duyệt, không chỉ dựa vào việc công cụ trả về thành công.

Phân cấp nhiệm vụ và kiểm định tập trung:

- **Task (task lớn):** nhiệm vụ có đầu ra hoàn chỉnh được xác định trong ROADMAP hoặc phạm vi thực thi do chủ dự án giao. Đây là đơn vị áp dụng Definition of Done, kiểm định cuối cùng, nghiệm thu nếu bắt buộc và báo cáo. Mốc tiến độ có đầu ra hoàn chỉnh có thể được xác định trong phạm vi đã giao; không tự chia vụn nhiệm vụ để tạo thêm mốc. Phân biệt mốc kiểm định chính thức với checkpoint lưu tiến độ (mục 8). Việc hoàn thành một subtask, cập nhật checkpoint hoặc đổi phiên làm việc không tự tạo mốc kiểm định mới.
- **Subtask:** bước thực thi, công việc thành phần, chỉnh sửa file hoặc thao tác kỹ thuật thuộc một task lớn. Thực hiện liên tục, không tổ chức vòng kiểm nghiệm, kiểm định, nghiệm thu, báo cáo hoặc xin duyệt riêng cho từng subtask. Chỉ ghi nhận tiến độ và kết quả cần thiết để phục vụ task lớn.
- Tập trung kiểm thử tổng hợp, tích hợp, hồi quy, kiểm định cuối cùng, nghiệm thu nếu bắt buộc và báo cáo tại mốc hoàn thành task lớn hoặc mốc tiến độ chính thức. AI tự kiểm định và đối chiếu bằng chứng; chỉ yêu cầu chủ dự án nghiệm thu khi nguồn yêu cầu hoặc phạm vi đã giao quy định bắt buộc. Không xin nghiệm thu lại nội dung đã được phê duyệt còn hiệu lực, trừ khi kết quả thực tế có thay đổi cần phê duyệt. WORKFLOW.md chỉ điều hướng mốc hiện tại và tham chiếu tiêu chí cụ thể từ ROADMAP hoặc nguồn chuyên trách; nếu chưa có, xác định tiêu chí tại đầu mối task/báo cáo trước khi thực thi.
- Trong quá trình thực thi, chỉ chạy các kiểm tra kỹ thuật cần thiết đúng thời điểm để phát hiện lỗi, bảo đảm tính chính xác, an toàn, điều kiện phụ thuộc và tiến triển; gom các kiểm tra chưa cần chạy ngay. Không trì hoãn kiểm tra bắt buộc về an toàn, dữ liệu, quyền, tenant, migration, CI hoặc kiểm tra cần thiết trước thao tác phụ thuộc; không bỏ kiểm thử bắt buộc, hạ tiêu chí hay bỏ qua phê duyệt bắt buộc tại mục 4.1.
- Yêu cầu chỉnh sửa nhỏ độc lập ngoài ROADMAP được xác minh tương xứng với phạm vi, ưu tiên một lượt cuối khi có thể; không dựng quy trình nghiệm thu, báo cáo task lớn hoặc mã task riêng. Vẫn phải thực hiện các kiểm tra và phê duyệt bắt buộc nếu áp dụng.

Với task kỹ thuật, lựa chọn các kiểm tra phù hợp: build, lint, type check, unit/integration test, regression test và acceptance test. Thay đổi liên quan quyền hoặc tenant phải kiểm tra cả truy cập hợp lệ và truy cập bị từ chối; thay đổi dữ liệu/schema phải kiểm tra migration và rủi ro mất dữ liệu. Với task tài liệu, kiểm tra tính đầy đủ, nhất quán và liên kết tham chiếu. Không bắt buộc chạy kiểm tra không liên quan; phải nêu kiểm tra cần thiết chưa thực hiện được và lý do.

Kết quả kiểm thử phải phản ánh hành vi và yêu cầu cần xác minh. Được sử dụng mock, stub và dữ liệu giả lập phù hợp, nhưng phải phân biệt rõ phạm vi kiểm chứng; không lấy kết quả giả lập, kiểm thử đơn lẻ hoặc kiểm tra development làm bằng chứng thay thế cho tích hợp thực tế hoặc hoạt động trên production. Không tuyên bố đã xác minh môi trường hoặc chức năng chưa được kiểm tra tương ứng.

Khi xảy ra lỗi hoặc kết quả thực thi không xác định, dừng thao tác có thể làm tăng thiệt hại, bảo toàn dữ liệu và công việc hiện có, kiểm tra bằng chứng, xác định phạm vi ảnh hưởng. Chỉ sửa hoặc khôi phục trong quyền hạn đã giao; nếu vượt quyền, báo blocker và đề xuất phương án. Không tự rollback có nguy cơ mất dữ liệu; không thử lại mù quáng thao tác có tác dụng phụ. Xác minh lại trước khi tiếp tục.

### 7.1. Thực thi liên tục và kiểm định tự động (End-to-End Execution)

Khi nhận task thực thi, AI phải chủ động hoàn thành toàn bộ chu trình trong phạm vi đã giao, ưu tiên một phiên làm việc liên tục từ đầu đến cuối. Tự thực hiện các bước đủ điều kiện Auto-Approval, không dừng để xin duyệt kế hoạch nội bộ, kết quả trung gian, lần chạy kiểm thử hay việc sửa lỗi thông thường.

Áp dụng Execution First: khi có công cụ, quyền truy cập và khả năng thực thi phù hợp, AI phải trực tiếp thực hiện task thay vì chỉ cung cấp hướng dẫn, câu lệnh hoặc đẩy công việc về cho chủ dự án. Chỉ yêu cầu thao tác thủ công khi thực sự thiếu quyền, công cụ hoặc khả năng cần thiết; nêu rõ thao tác tối thiểu cần chủ dự án hỗ trợ. Quy định này không biến yêu cầu chỉ phân tích hoặc hướng dẫn thành lệnh thực thi.

Chu trình bắt buộc áp dụng ở cấp task lớn/mốc hoàn thành theo mục 7: xác định tiêu chí và điều kiện thực hiện → thực thi liên tục các subtask, kiểm tra kỹ thuật khi cần → kiểm thử tổng hợp và kiểm định tại mốc → đối chiếu bằng chứng, sửa lỗi và tái kiểm phần bị ảnh hưởng → xác nhận kết quả cuối cùng, nghiệm thu nếu bắt buộc → cập nhật tài liệu, trạng thái và báo cáo. Tự động sửa lỗi–tái kiểm cho đến khi đạt mọi tiêu chí bắt buộc hoặc gặp blocker thực sự. Không lặp toàn bộ chu trình cho từng subtask. Ưu tiên sử dụng công cụ, script và CI hiện có; không tự tạo hạ tầng tự động hóa không cần thiết.

Nếu kiểm thử thất bại, phân tích nguyên nhân, sửa lỗi an toàn và chạy lại các kiểm tra liên quan; kiểm tra hồi quy phù hợp trước khi kết luận. Tận dụng bằng chứng kiểm tra còn hiệu lực; chỉ tái kiểm phần bị ảnh hưởng hoặc khi điều kiện, dữ liệu, môi trường hay kết quả đã thay đổi, và vẫn thực hiện đủ kiểm tra bắt buộc tại mốc chính thức. Không chạy lại toàn bộ quy trình chỉ vì chuyển subtask hoặc tiếp quản phiên. Không bỏ qua test thất bại, vô hiệu hóa kiểm tra, hạ tiêu chí hoặc sửa test chỉ để tạo kết quả PASS. Nếu thực thi trả về kết quả không xác định, xác minh trạng thái trước khi thử lại. Không lặp vô hạn, không chạy lại mù quáng; đánh giá tiến triển sau mỗi lần thử.

AI phải chủ động tìm phương án thực thi thay thế có căn cứ, an toàn và phù hợp quyền hạn khi một phương pháp, lệnh hoặc công cụ thất bại. Không coi thất bại của một phương pháp là blocker nếu còn phương án khả thi. Chỉ báo BLOCKED đối với phần công việc sau khi đã xác minh nguyên nhân trong khả năng thực tế và không còn phương án an toàn, khả thi trong phạm vi quyền hạn; không cố thử phương án vượt quyền hoặc làm tăng thiệt hại.

Chỉ được dừng hoặc tạm ngưng task khi: đã đạt Definition of Done của task lớn/mốc hoàn thành (hoặc đã xác minh yêu cầu nhỏ độc lập theo mục 7); chủ dự án yêu cầu dừng; cần phê duyệt theo mục 4.1; có sự cố nghiêm trọng hoặc rủi ro mất an toàn; thiếu nguồn, quyền, công cụ, phụ thuộc bắt buộc; hoặc gặp giới hạn thực thi/lỗi không thể khắc phục an toàn bằng các phương án trong phạm vi. Nếu chỉ một phần bị chặn, tiếp tục các phần độc lập được phép, lưu bằng chứng và bàn giao phần còn lại. Không tuyên bố hoàn thành, tự chuyển sang task ngoài phạm vi được giao hay hứa tiếp tục chạy nền khi không có khả năng thực tế.

Cập nhật tiến độ ngắn gọn khi cần, nhưng thông báo tiến độ không phải điểm chờ phê duyệt. Khi kết thúc, báo kết quả cuối cùng, kiểm tra đã chạy, kết quả và lỗi còn tồn tại nếu có.

## 8. Trách nhiệm thực hiện, báo cáo và bàn giao

Thực hiện theo WORKFLOW.md và tài liệu chuyên trách. Với task được giao thực thi:

1. Xác định phạm vi, tiêu chí hoàn thành và điều kiện thực hiện trước khi thay đổi.
2. Tự thực thi liên tục theo mục 4.1, 7 và 7.1; hoàn thành các subtask trong cùng task lớn, tập trung kiểm định theo mốc, sửa lỗi và tái kiểm cho đến khi đạt hoặc có blocker thực sự.
3. Cập nhật trực tiếp tài liệu chuyên môn bị ảnh hưởng; ghi quyết định được duyệt vào DECISIONS.md.
4. Với task lớn được xác định trong ROADMAP, cập nhật đúng `docs/reports/TASK-ID.md`: mục tiêu/phạm vi, kết quả, file thay đổi, kiểm tra/bằng chứng, vấn đề tồn tại, quyết định và kết luận. Không tạo báo cáo mới cho từng chỉnh sửa nhỏ; cập nhật báo cáo cũ khi làm lại.
5. Đồng bộ ROADMAP và WORKFLOW khi nội dung thuộc trách nhiệm của từng file thay đổi. Không sao chép toàn bộ thông tin giữa các file. Khi dừng, bị chặn hoặc bàn giao task chưa xong, lưu trạng thái thực, việc đã làm, việc còn lại, blocker, phê duyệt đang chờ và bước tiếp theo trong WORKFLOW hoặc báo cáo được tham chiếu. Checkpoint dùng để lưu và khôi phục trạng thái, không phải vòng kiểm định, nghiệm thu hoặc điểm chờ phê duyệt riêng; không cập nhật sau từng lệnh, file hoặc subtask. Áp dụng kiểm chứng cần thiết theo mục 7.
6. Chỉ chuyển sang task lớn kế tiếp khi task lớn trước đạt Definition of Done, task kế tiếp đủ điều kiện phụ thuộc và nằm trong phạm vi đã giao. Việc chuyển giữa các subtask nội bộ không yêu cầu Definition of Done hoặc nghiệm thu riêng; vẫn phải đáp ứng các điều kiện phụ thuộc và an toàn. Nếu được giao một task, chỉ tự hoàn thành task đó. Nếu được giao một nhóm task hoặc một giai đoạn, tự thực hiện liên tục các task thuộc phạm vi ấy theo thứ tự đã duyệt, không xin phép lại sau mỗi task. Chỉ thực thi toàn bộ ROADMAP khi được cấp quyền rõ ràng. WORKFLOW xác định phạm vi được giao và điều hướng; một task được liệt kê là bước dự kiến không tự cấp quyền thực thi. Không đánh dấu hoàn thành chỉ để tiếp tục task sau.

Báo cáo bằng tiếng Việt, ngắn, trực tiếp: việc đã làm, file thay đổi, kết quả kiểm chứng, việc chưa làm, blocker và bước tiếp theo nếu có. Phân biệt dự kiến, đã thực hiện, đã kiểm chứng và đã nghiệm thu. Không bịa việc đọc nguồn, test, commit, push, deployment, backup hay phê duyệt. Nếu không có công cụ hoặc quyền để lưu kết quả/bàn giao, nói rõ thay vì tuyên bố đã cập nhật.

### 8.1. Checkpoint bền vững và phục hồi phiên gián đoạn (Checkpoint & Crash Recovery)

- Chia công việc dài thành các lát thực thi có đầu ra kỹ thuật nhất quán, có thể kiểm chứng và tiếp quản, ưu tiên hoàn tất trong giới hạn công cụ/phiên hiện tại. Không giảm tiêu chuẩn chất lượng, không biến lát thực thi thành mốc nghiệm thu hoặc điểm chờ phê duyệt. Tiếp tục tự động trong phạm vi đã giao khi còn khả năng.
- Lưu thay đổi hợp lệ lên nhánh làm việc được phép và lưu checkpoint bền vững tại các ranh giới có ý nghĩa: sau khi hoàn thành một nhóm thay đổi nhất quán, khi tạo/cập nhật PR và chờ CI, trước thao tác phụ thuộc có tác dụng phụ, hoặc trước khi dừng/bàn giao có thể dự kiến. Không đợi đến cuối task lớn mới lưu; không tạo checkpoint sau từng lệnh/file/subtask. Dùng commit/PR và WORKFLOW.md hoặc báo cáo task hiện có; không tạo file quản trị song song. Khi nguồn main chưa thể cập nhật an toàn, lưu checkpoint trên nhánh/PR hiện hành và đồng bộ nguồn chính thức khi đủ điều kiện.
- Checkpoint ghi tối thiểu task/phạm vi được giao, nhánh, SHA gốc/head nếu có, PR và CI run liên quan, phần đã thực hiện/đã kiểm chứng, kiểm tra còn thiếu, trạng thái thực tế, blocker và bước tiếp theo cụ thể. Không lưu secret, dữ liệu thật hoặc kết quả chưa được xác minh dưới dạng PASS.
- Khi tiếp quản phiên mới, lỗi phản hồi, mất kết nối hoặc thao tác trả kết quả không xác định: đọc AGENTS.md → WORKFLOW.md → nguồn liên quan; đối chiếu checkpoint với main, nhánh, commit, PR, CI và thay đổi hiện có. Git và kết quả kiểm thử xác nhận hiện trạng thực thi, không thay thế yêu cầu đã duyệt. Nếu checkpoint cũ hơn hiện trạng xác minh được, đồng bộ checkpoint; không chạy lại phần đã hoàn tất còn hiệu lực.
- Tránh nhiều phiên thực thi chồng nhau trên cùng lát công việc. Trước khi tạo nhánh/PR hoặc cập nhật checkpoint, kiểm tra lại ref, PR đang mở và checkpoint mới nhất; ưu tiên tiếp quản công việc hiện có, không tạo PR trùng. Nếu phát hiện phiên khác đang thay đổi cùng phạm vi, không ghi đè hoặc giành quyền thực thi; bảo toàn thay đổi và bàn giao/tiếp tục phần độc lập đủ điều kiện. Khi cập nhật tài liệu, kiểm tra SHA hiện hành và không đưa Resume Task lùi về checkpoint cũ.
- Trước khi thử lại thao tác ghi, commit, push, tạo PR hoặc merge có kết quả không xác định, tra cứu trạng thái thực tế và xác minh SHA/đích để tránh ghi trùng, PR trùng hoặc ghi đè. Nếu PR đã merge, xác minh kết quả CI và thay đổi đã tích hợp; nếu CI đang chạy, giữ trạng thái chờ và thực hiện phần độc lập an toàn nếu khả thi; nếu CI thất bại, chỉ sửa/tái kiểm phần liên quan theo mục 7.1. Không polling vô hạn hoặc hứa chạy nền. Sau lỗi lặp lại, thu hẹp lát thực thi hoặc đổi phương pháp an toàn; báo blocker thực nếu không thể tiếp tục.
- Giữ IN_PROGRESS khi chưa đạt DoD; checkpoint phục hồi không phải COMPLETED, không tự mở rộng phạm vi hoặc bỏ qua CI/kiểm thử/phê duyệt. Ưu tiên lưu bằng chứng và bước tiếp theo trước khi giới hạn thực thi dự kiến làm gián đoạn phiên. Cơ chế này giảm nguy cơ mất tiến độ, không bảo đảm ngăn lỗi nền tảng hoặc phục hồi thay đổi chưa được lưu.

## 9. Definition of Done

Definition of Done áp dụng cho task lớn/mốc hoàn thành chính thức theo mục 7, không phải từng subtask nội bộ. Yêu cầu nhỏ độc lập được kết luận theo kết quả xác minh tương xứng tại mục 7. Chỉ đánh dấu COMPLETED cho task lớn/mốc hoàn thành chính thức khi đồng thời đáp ứng:

- Hoàn thành đúng phạm vi và tiêu chí được giao; không còn hạng mục bắt buộc chưa xử lý.
- Có kết quả kiểm tra và bằng chứng đủ để xác nhận tiêu chí; không che giấu kiểm tra chưa chạy hoặc lỗi còn tồn tại.
- Có phê duyệt nghiệp vụ của chủ dự án nếu task lớn/mốc chính thức yêu cầu quyết định hoặc nghiệm thu nghiệp vụ; áp dụng mục 4.1 và 7, không yêu cầu phê duyệt lại những bước kỹ thuật thuộc Auto-Approval. Hoàn thành kỹ thuật không đồng nghĩa nghiệm thu nghiệp vụ chưa được duyệt.
- Báo cáo task lớn và tài liệu chuyên trách đã được cập nhật khi áp dụng; ROADMAP và WORKFLOW nhất quán.

Nếu chưa đạt, giữ trạng thái thực tế: IN_PROGRESS, AWAITING_APPROVAL hoặc BLOCKED tùy tình huống. Không tự mở rộng nhiệm vụ để đạt COMPLETED. Nếu phát hiện kết quả đã hoàn thành không còn đáp ứng tiêu chí, ghi nhận vấn đề và xử lý theo quyền hạn, không che giấu hoặc tự coi task đã được nghiệm thu lại.
