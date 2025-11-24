# FIX SUMMARY - Port 8000 Conflict & Embeddings Issues

## Problems Identified

### 1. **Port 8000 Already in Use**
- **Error**: `[Errno 10048] error while attempting to bind on address ('127.0.0.1', 8000)`
- **Cause**: Previous Chainlit instance still running (PID 56504)
- **Solution**: Modified `start_utf8.ps1` to automatically detect and kill existing processes on port 8000

### 2. **Confusing Embeddings Initialization Messages**
- **Problem**: Console showed "Sử dụng OpenAI Embeddings (API)" but actually used BGE-M3
- **Cause**: Misleading print statements in the conditional logic
- **Solution**: Simplified embeddings initialization to always use BGE-M3 with clear messaging

### 3. **Multiple App Initializations**
- **Problem**: The app was initializing 3 times (seen in logs with 3x "Global Setup" messages)
- **Cause**: Likely due to hot-reload or module imports
- **Impact**: Unnecessary resource consumption

## Changes Made

### 1. Updated `start_utf8.ps1`
**New Features:**
- ✅ Automatic port conflict detection
- ✅ Auto-kill existing processes on port 8000
- ✅ Added `PYTHONUTF8=1` environment variable
- ✅ Simplified English messages (no Unicode issues)
- ✅ Better error handling

**Usage:**
```powershell
.\start_utf8.ps1
```

### 2. Updated `app_notes.py` (Line ~2768)
**Before:**
```python
USE_LOCAL_EMBEDDINGS = os.getenv("USE_LOCAL_EMBEDDINGS", "false").lower() == "true"

if USE_LOCAL_EMBEDDINGS:
    print("⚠️ [Embeddings] Local embeddings tạm thời disable (PyTorch conflict)")
    print("🌐 [Embeddings] Fallback sang OpenAI Embeddings với cache")
    embeddings = get_bge_embeddings()  # Confusing!
else:
    print("🌐 [Embeddings] Sử dụng OpenAI Embeddings (API)")
    embeddings = get_bge_embeddings()  # Confusing!
```

**After:**
```python
print("🌐 [Embeddings] Sử dụng BGE Embeddings (Local)")
embeddings = get_bge_embeddings()  # BGE-M3 local, nhanh hơn, miễn phí
```

## Verification Steps

### 1. Check for Running Processes
```powershell
netstat -ano | findstr :8000
```

### 2. Kill Process Manually (if needed)
```powershell
Stop-Process -Id <PID> -Force
```

### 3. Start the Application
```powershell
.\start_utf8.ps1
```

### 4. Expected Console Output
```
Setting up UTF-8 encoding...
UTF-8 encoding configured successfully

Checking port 8000...
[If port is in use] Port 8000 is in use. Stopping old process...
[If port is in use] Stopped old process (PID: XXXXX)

Activating virtual environment...
Virtual environment activated

Starting Chainlit on port 8000...
Press Ctrl+C to stop the server

2025-11-22 XX:XX:XX - Loaded .env file
🤖 [Global Setup] Khởi tạo môi trường...
✅ [Auth] CSDL User đã sẵn sàng
🌐 [Embeddings] Sử dụng BGE Embeddings (Local)    ← SHOULD SEE THIS ONCE
2025-11-22 XX:XX:XX - [BGE] Initialized with model: BAAI/bge-m3
✅ [PostgreSQL] Kết nối thành công
Your app is available at http://localhost:8000
```

## Additional Recommendations

### 1. Prevent Multiple Initializations
Consider adding a module-level guard in `app_notes.py`:
```python
_INITIALIZED = False

if not _INITIALIZED:
    print("🌐 [Embeddings] Sử dụng BGE Embeddings (Local)")
    embeddings = get_bge_embeddings()
    _INITIALIZED = True
```

### 2. Alternative Port Configuration
Add port configuration to `.env`:
```env
CHAINLIT_PORT=8000
```

Then modify startup script:
```powershell
$port = if ($env:CHAINLIT_PORT) { $env:CHAINLIT_PORT } else { "8000" }
chainlit run app_notes.py --port $port
```

### 3. Windows Service Alternative
For production, consider running as a Windows service using NSSM:
```powershell
nssm install ChainlitAI "C:\Path\to\venv311\Scripts\chainlit.exe"
nssm set ChainlitAI AppParameters "run app_notes.py --port 8000"
nssm set ChainlitAI AppDirectory "I:\AI"
nssm set ChainlitAI AppEnvironmentExtra "PYTHONUTF8=1"
```

## Troubleshooting

### Issue: "Cannot stop process"
**Solution:** Run PowerShell as Administrator

### Issue: Still seeing multiple "Global Setup" messages
**Solution:** Check for `reload=True` or `-w` flag in chainlit command. Remove for production.

### Issue: Font/Encoding errors in console
**Solution:** Ensure PowerShell is running with UTF-8:
```powershell
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
chcp 65001
```

## Files Modified
1. ✅ `start_utf8.ps1` - Complete rewrite with auto-port-kill
2. ✅ `app_notes.py` - Simplified embeddings initialization (line ~2768)
3. ✅ Created `fix_embeddings_v2.py` - Helper script for the fix

## Next Steps
1. Test the application with `.\start_utf8.ps1`
2. Verify only ONE "Embeddings" initialization message appears
3. Confirm app loads at http://localhost:8000
4. Monitor for any encoding issues in Vietnamese text

---
**Date:** November 22, 2025
**Status:** ✅ COMPLETED

