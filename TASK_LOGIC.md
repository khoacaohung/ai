Logic tạo Task hiện tại
Dưới đây là quy trình xử lý của hàm tao_cong_viec (trong app.py) khi bạn thực hiện lệnh:
Nhận thông tin đầu vào:
Nhận title (tiêu đề), due_date (hạn), description (mô tả), priority, tags, và assigned_to_name (tên người được giao).
Tìm người được giao (assigned_to_name):
Hệ thống gọi hàm search_users_by_name để tìm user trong database (ưu tiên Postgres app_users, fallback sang SQLite).
Nếu tìm thấy nhiều người trùng tên: Hệ thống sẽ yêu cầu bạn chọn thủ công.
Nếu không tìm thấy: Báo lỗi "Không tìm thấy user nào...".
Nếu tìm thấy 1 người: Tự động lấy email của người đó để gán.
Xử lý dữ liệu tự động (dùng AI):
Hạn chót (due_date): Dùng LLM để chuyển đổi ngôn ngữ tự nhiên (ví dụ: "chiều mai", "thứ 2 tuần sau") thành ngày giờ cụ thể.
Tags: Nếu người dùng không nhập tag, hệ thống dùng LLM phân tích tiêu đề để tự động gán tag (ví dụ: "work", "family").
Lưu vào Database:
Gọi hàm tm.create_task (trong task_manager.py) để INSERT task mới vào bảng tasks trong PostgreSQL.
Gửi thông báo:
Gọi api_server.send_assignment_notification.
Nếu người được giao đang online: Gửi thông báo realtime.
Nếu offline: Lưu thông báo vào bảng pending_messages.
Phản hồi:
Gửi tin nhắn xác nhận cl.Message về giao diện chat với nội dung "✅ Đã tạo công việc...". (Đây là bước có thể gây ra lỗi FileNotFoundError nếu thư mục session bị thiếu).