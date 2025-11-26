# 🎯 PROMPT CHO MESSAGE MỚI - FIX CORE_LOGIC

## 📋 CONTEXT

Đang refactor app.py (11028 dòng) sang core_logic package.

**Cấu trúc hiện tại**:
```
core_logic/
├── executor.py (1420 dòng) - Business logic layer
├── engine.py (648 dòng) - Orchestrator
└── tools/ - Module wrappers
```

**API** đang dùng `core_logic` ✅ hoạt động

**Chainlit** (`app_notes.py`) cũng dùng `core_logic` ✅ nhưng **KẾT QUẢ SAI**

## 🔴 VẤN ĐỀ

`executor.py` chỉ có **LOGIC CƠ BẢN** (simplified), thiếu ~80% features từ `app.py`:

### Test FAILED:
```
Query: "user pass của 10.1.2.200"
Expected: "admin/P@ssw0rd"
Got: "user to=browser code" ❌ SAI
```

### So sánh:

**app.py** `hoi_thong_tin()` - **1245 dòng FULL**:
- ✅ GPT Semantic Filter (2 modes: TÊN vs GHI CHÚ)
- ✅ Auto-Fallback (tìm tên → không thấy → tìm ghi chú)
- ✅ Python Filter (loại FILE/IMAGE/REMINDER)
- ✅ File Type Classification
- ✅ Prompt CỰC MẠNH (LLM luôn trả password)

**executor.py** `execute_hoi_thong_tin()` - **140 dòng BASIC**:
- ✅ Basic RAG search
- ❌ THIẾU tất cả features trên
- ❌ Prompt yếu → LLM từ chối trả password

## 🎯 NHIỆM VỤ

**COPY 100% LOGIC** từ `app.py` vào `executor.py`:

### 1. `execute_hoi_thong_tin()` (PRIORITY 1)
```
Source: app.py lines 7255-8500 (~1245 dòng)
Target: core_logic/executor.py
Replace: Lines 72-210 (current basic version)
```

**Thay đổi khi copy**:
- `cl.user_session.get("vectorstore")` → `self.ctx.vectorstore`
- `cl.user_session.get("llm_logic")` → `self.ctx.llm_logic`
- `cl.user_session.get("user_email")` → `self.ctx.user_email`
- `await cl.Message(...).send()` → `return dict(...)`
- BỎ TẤT CẢ UI code (cl.Action, cl.Image, cl.CustomElement)

### 2. Verify `execute_luu_thong_tin()` (PRIORITY 2)
```
Source: app.py lines 6340-6800 (~460 dòng)
Target: core_logic/executor.py lines 231-390
Status: ✅ ĐÃ CÓ logic (Sentence Window) - CHỈ CẦN VERIFY
```

### 3. Các tools khác (PRIORITY 3 - SAU)
- execute_tao_cong_viec
- execute_tim_kiem_file
- execute_xoa_file
- ...

## 📁 FILES CẦN CHỈNH

1. **i:\AI\core_logic\executor.py** - Main file cần edit
2. **i:\AI\app.py** - Source để copy logic (lines 6340-8500)

## ✅ TEST

Sau khi copy xong, chạy:
```powershell
.\venv311\Scripts\python.exe test_compare_logic.py
```

Expected output:
```
TEST 2: HỎI THÔNG TIN
✅ KẾT QUẢ ĐÚNG: Tìm thấy thông tin chính xác
Expected: admin/P@ssw0rd
Got: user: admin, pass: P@ssw0rd ✅
```

## 🚀 BẮT ĐẦU

Bắt đầu với `execute_hoi_thong_tin()` - copy FULL 1245 dòng từ app.py lines 7255-8500.

---

**File này**: `i:\AI\PROMPT_NEXT_MESSAGE.md`
**Created**: 2025-11-21 15:52
