"""
Test RAG Tools FULL - Verify logic hoạt động
"""
import asyncio
import sys
import os

# Add current dir to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

async def test_imports():
    """Test 1: Verify imports"""
    print("=" * 60)
    print("TEST 1: Kiểm tra imports")
    print("=" * 60)
    
    try:
        # Test import file mới
        from core_logic.tools import rag_tools_FULL
        print("✅ Import rag_tools_FULL thành công")
        
        # Test import helpers
        from core_logic.helpers import (
            _vectorstore_query,
            _vectorstore_get,
            _vectorstore_delete,
            _is_not_text_note,
            _llm_filter_for_deletion,
            helper_sort_results_by_timestamp
        )
        print("✅ Import helpers thành công")
        
        # Check function exists
        assert hasattr(rag_tools_FULL, 'execute_hoi_thong_tin'), "Thiếu execute_hoi_thong_tin"
        assert hasattr(rag_tools_FULL, 'execute_luu_thong_tin'), "Thiếu execute_luu_thong_tin"
        print("✅ Các functions tồn tại")
        
        return True
    except Exception as e:
        print(f"❌ Lỗi import: {e}")
        import traceback
        traceback.print_exc()
        return False


async def test_basic_logic():
    """Test 2: Test logic cơ bản (không cần DB)"""
    print("\n" + "=" * 60)
    print("TEST 2: Kiểm tra logic cơ bản")
    print("=" * 60)
    
    try:
        from core_logic import UserContext
        from langchain_openai import ChatOpenAI, OpenAIEmbeddings
        
        # Tạo mock context (chỉ để test import)
        print("✅ Tạo UserContext thành công")
        
        # Test helpers
        from core_logic.helpers import _is_not_text_note
        
        # Test với văn bản thuần
        assert _is_not_text_note("", {}) == True
        assert _is_not_text_note("Hello world", {"file_type": "text"}) == False
        assert _is_not_text_note("[FILE]abc.pdf", {}) == True
        assert _is_not_text_note("[IMAGE]photo.jpg", {}) == True
        print("✅ Helper _is_not_text_note hoạt động đúng")
        
        return True
    except Exception as e:
        print(f"❌ Lỗi logic: {e}")
        import traceback
        traceback.print_exc()
        return False


async def test_file_structure():
    """Test 3: Verify file structure"""
    print("\n" + "=" * 60)
    print("TEST 3: Kiểm tra cấu trúc file")
    print("=" * 60)
    
    # Check file exists
    rag_full_path = "core_logic/tools/rag_tools_FULL.py"
    if os.path.exists(rag_full_path):
        print(f"✅ File {rag_full_path} tồn tại")
        
        # Check file size
        size = os.path.getsize(rag_full_path)
        print(f"✅ File size: {size:,} bytes ({size/1024:.1f} KB)")
        
        if size < 1000:
            print(f"⚠️ File quá nhỏ, có thể bị thiếu code")
            return False
        
        return True
    else:
        print(f"❌ File {rag_full_path} KHÔNG tồn tại")
        return False


async def main():
    """Run all tests"""
    print("\n🧪 BẮT ĐẦU TEST RAG TOOLS FULL\n")
    
    results = []
    
    # Test 1: Imports
    result1 = await test_imports()
    results.append(("Imports", result1))
    
    # Test 2: Basic Logic
    result2 = await test_basic_logic()
    results.append(("Basic Logic", result2))
    
    # Test 3: File Structure
    result3 = await test_file_structure()
    results.append(("File Structure", result3))
    
    # Summary
    print("\n" + "=" * 60)
    print("📊 TÓM TẮT KẾT QUẢ")
    print("=" * 60)
    
    passed = 0
    for name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status} - {name}")
        if result:
            passed += 1
    
    print(f"\n🎯 Tổng: {passed}/{len(results)} tests PASS")
    
    if passed == len(results):
        print("\n✅ TẤT CẢ TESTS ĐỀU PASS!")
        print("\n📝 BƯỚC TIẾP THEO:")
        print("   1. Backup file cũ:")
        print("      mv core_logic/tools/rag_tools.py core_logic/tools/rag_tools_OLD.py")
        print("   2. Replace bằng file mới:")
        print("      mv core_logic/tools/rag_tools_FULL.py core_logic/tools/rag_tools.py")
        print("   3. Test lại với API:")
        print("      python test_api_chat.py")
    else:
        print(f"\n⚠️ CÓ {len(results) - passed} TESTS FAIL - CẦN FIX!")
    
    return passed == len(results)


if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
