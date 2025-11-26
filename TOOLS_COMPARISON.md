# TOOLS COMPARISON - appold.py vs core_logic

## ✅ TOOLS TRONG appold.py (31 tools)

### RAG & Memory (3 tools)
1. `luu_thong_tin` - Lưu ghi chú/thông tin (SENTENCE WINDOW)
2. `hoi_thong_tin` - Tìm kiếm thông tin trong RAG
3. `xoa_ghi_chu` - Xóa ghi chú

### Task Management (9 tools)
4. `xem_danh_sach_cong_viec` - Xem danh sách công việc
5. `tao_cong_viec` - Tạo công việc
6. `danh_dau_hoan_thanh` - Đánh dấu hoàn thành
7. `xoa_cong_viec` - Xóa công việc (có 2 version: by ID và by nội dung)
8. `sua_cong_viec` - Sửa công việc
9. `tao_cong_viec_cho_nguoi` - Tạo công việc giao cho người khác
10. `dat_lich_cong_viec` - Đặt lịch công việc
11. `tim_cong_viec_theo_ngay` - Tìm công việc theo ngày
12. `tim_cong_viec_qua_han` - Tìm công việc quá hạn

### File Management (3 tools)
13. `tim_kiem_file` - Tìm file theo tên
14. `xoa_file_da_luu` - Xóa file
15. `xem_danh_sach_file` - Xem danh sách file

### Reminders (3 tools)
16. `dat_lich_nhac_nho` - Tạo lời nhắc
17. `xem_lich_nhac` - Xem lời nhắc
18. `xoa_nhac_nho` - Xóa lời nhắc

### Product Search - SELL Mode (2 tools)
19. `searchlistproductnew` - Tìm sản phẩm
20. `get_product_detail` - Chi tiết sản phẩm

### User Management (4 tools)
21. `tim_nguoi_dung` - Tìm người dùng
22. `xem_danh_sach_user` - Xem danh sách user
23. `lay_thong_tin_user` - Lấy thông tin user
24. `doi_mat_khau_user` - Đổi mật khẩu user

### Others (7 tools)
25. `goi_chart_dashboard` - Gọi chart dashboard
26. `hien_thi_web` - Hiển thị web
27. `xem_bo_nho` - Xem bộ nhớ
28. `xem_tu_dien_fact` - Xem từ điển fact
29. `push_thu` - Push thử
30. `# xem_viec_chua_hoan_thanh` (commented)
31. `# xem_viec_da_hoan_thanh` (commented)

---

## ⚠️ TOOLS TRONG core_logic/engine.py (12 tools ACTIVE)

### RAG & Memory
1. ✅ `hoi_thong_tin` 
2. ✅ `luu_thong_tin`
3. ✅ `xoa_ghi_chu`

### Task Management
4. ✅ `xem_danh_sach_cong_viec`
5. ✅ `tao_cong_viec`
6. ✅ `danh_dau_hoan_thanh`
7. ❌ THIẾU: `xoa_cong_viec`
8. ❌ THIẾU: `sua_cong_viec`
9. ❌ THIẾU: `tao_cong_viec_cho_nguoi`
10. ❌ THIẾU: `dat_lich_cong_viec`
11. ❌ THIẾU: `tim_cong_viec_theo_ngay`
12. ❌ THIẾU: `tim_cong_viec_qua_han`

### File Management
13. ✅ `tim_kiem_file`
14. ✅ `xoa_file` (tên khác: `xoa_file_da_luu` trong appold)
15. ✅ `luu_file` (NEW - không có trong appold, chỉ có trong API)
16. ❌ THIẾU: `xem_danh_sach_file`

### Reminders
17. ✅ `tao_loi_nhac` (tên khác: `dat_lich_nhac_nho` trong appold)
18. ✅ `xem_loi_nhac` (tên khác: `xem_lich_nhac` trong appold)
19. ✅ `xoa_loi_nhac` (tên khác: `xoa_nhac_nho` trong appold)

### Product Search
20. ✅ `tim_san_pham` (tên khác: `searchlistproductnew` trong appold)
21. ❌ THIẾU: `get_product_detail`

### THÊM MỚI (không có trong appold)
22. ❌ `xem_ghi_chu` (COMMENTED OUT - không có trong appold)
23. ❌ `tao_ghi_chu` (COMMENTED OUT - không có trong appold)

---

## 📋 KẾ HOẠCH HÀNH ĐỘNG

### BƯỚC 1: XÓA/COMMENT tools THỪA (không có trong appold)
- [x] `xem_ghi_chu` - ĐÃ COMMENT
- [x] `tao_ghi_chu` - ĐÃ COMMENT

### BƯỚC 2: KIỂM TRA VÀ SỬA logic 3 tools CƠ BẢN
Priority: Test ghi chú trước

#### 2.1. `luu_thong_tin` ⚠️ CẦN KIỂM TRA
**appold.py logic**:
- Sentence Window Retrieval
- entry_type: "parent_doc" (document chính)
- entry_type: "search_chunk" (chunks nhỏ)
- KHÔNG CÓ entry_type: "note"

**core_logic hiện tại**: CẦN CHECK XEM ĐÚNG CHƯA

#### 2.2. `hoi_thong_tin` ⚠️ CẦN KIỂM TRA
**appold.py logic**:
- Filter: entry_type = "parent_doc"
- Tìm trong cả personal + SHARED data
- LLM summarize results

**core_logic hiện tại**: ĐÚNG (đã revert về parent_doc)

#### 2.3. `xoa_ghi_chu` ⚠️ CẦN KIỂM TRA
**appold.py logic**: 
- Tìm notes bằng vector search + LLM filter
- Hiển thị danh sách với nút xóa (Chainlit UI)
- Xóa từng note riêng lẻ

**core_logic hiện tại**: CẦN CHECK

### BƯỚC 3: TEST VERIFICATION
- [ ] Test `luu_thong_tin`: "lưu: tôi thích ăn phở"
- [ ] Test `hoi_thong_tin`: "tôi thích ăn gì?"
- [ ] Test `xoa_ghi_chu`: "xóa ghi chú về ăn"

### BƯỚC 4: THÊM TOOLS THIẾU (nếu cần)
- Task tools: `xoa_cong_viec`, `sua_cong_viec`, etc.
- File tools: `xem_danh_sach_file`
- Product: `get_product_detail`

---

## 🎯 HÀNH ĐỘNG NGAY

1. ✅ Document này đã tạo
2. ⏳ Check logic `luu_thong_tin` trong core_logic vs appold
3. ⏳ Check logic `xoa_ghi_chu` trong core_logic vs appold
4. ⏳ Test 3 tools cơ bản
5. ⏳ Fix bugs nếu có
