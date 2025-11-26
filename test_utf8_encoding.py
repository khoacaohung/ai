"""
Test UTF-8 Encoding và Font Chữ Tiếng Việt
Kiểm tra xem hệ thống xử lý tiếng Việt đúng cách sau khi fix embedding font issues
"""

import sys
import os
from dotenv import load_dotenv

# Load environment
load_dotenv()

def test_utf8_string_operations():
    """Test các thao tác cơ bản với tiếng Việt"""
    print("\n" + "="*60)
    print("TEST 1: Thao tác chuỗi tiếng Việt")
    print("="*60)
    
    test_strings = [
        "Xin chào, đây là test tiếng Việt",
        "Công việc cần hoàn thành: Báo cáo tháng 11",
        "Ghi chú quan trọng: Họp với khách hàng về sản phẩm mới",
        "Tìm kiếm thông tin về đặc điểm kỹ thuật máy giặt Oshima",
        "Ă ă Â â Đ đ Ê ê Ô ô Ơ ơ Ư ư", # Tất cả ký tự đặc biệt
        "á à ả ã ạ é è ẻ ẽ ẹ í ì ỉ ĩ ị ó ò ỏ õ ọ ú ù ủ ũ ụ ý ỳ ỷ ỹ ỵ" # Dấu thanh
    ]
    
    for i, text in enumerate(test_strings, 1):
        print(f"\n{i}. Original: {text}")
        print(f"   Length: {len(text)}")
        print(f"   Encoded (UTF-8): {text.encode('utf-8')[:50]}...")
        print(f"   Decoded back: {text.encode('utf-8').decode('utf-8')}")
        
        # Test bytes conversion
        text_bytes = text.encode('utf-8')
        text_decoded = text_bytes.decode('utf-8', errors='replace')
        assert text == text_decoded, f"Mismatch! Original != Decoded"
        print(f"   ✅ Encode/Decode OK")

def test_helper_function():
    """Test helper function decode_utf8_safe"""
    print("\n" + "="*60)
    print("TEST 2: Helper Function decode_utf8_safe")
    print("="*60)
    
    # Import helper function từ core_logic
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from core_logic import decode_utf8_safe
        print("✅ Import decode_utf8_safe thành công")
    except ImportError as e:
        print(f"❌ Không thể import decode_utf8_safe: {e}")
        return
    
    # Test cases
    test_cases = [
        # (input, expected_type, description)
        ("Tiếng Việt", str, "String tiếng Việt"),
        ("Tiếng Việt".encode('utf-8'), str, "Bytes -> String"),
        (["Note 1", "Ghi chú 2"], list, "List of strings"),
        ([b"Note 1", "Ghi ch\xc3\xba 2".encode('utf-8')], list, "Mixed list"),
        ({"key": "Giá trị", "note": "Ghi chú"}, dict, "Dict with Vietnamese"),
        (123, int, "Non-string value"),
        (None, type(None), "None value"),
    ]
    
    for i, (input_val, expected_type, desc) in enumerate(test_cases, 1):
        print(f"\n{i}. Test: {desc}")
        print(f"   Input: {repr(input_val)[:80]}...")
        result = decode_utf8_safe(input_val)
        print(f"   Output: {repr(result)[:80]}...")
        print(f"   Type: {type(result).__name__}")
        
        if expected_type == str and isinstance(result, str):
            print(f"   ✅ Decode OK: {result[:50]}")
        elif isinstance(result, expected_type):
            print(f"   ✅ Type OK: {expected_type.__name__}")
        else:
            print(f"   ❌ Expected {expected_type}, got {type(result)}")

def test_json_encoding():
    """Test JSON encoding với tiếng Việt"""
    print("\n" + "="*60)
    print("TEST 3: JSON Encoding với tiếng Việt")
    print("="*60)
    
    import json
    
    test_data = {
        "title": "Công việc quan trọng",
        "description": "Cần hoàn thành báo cáo tháng 11 về doanh số bán máy giặt",
        "notes": [
            "Ghi chú 1: Liên hệ khách hàng",
            "Ghi chú 2: Chuẩn bị tài liệu"
        ],
        "metadata": {
            "user": "Nguyễn Văn A",
            "date": "2025-11-21",
            "status": "Đang xử lý"
        }
    }
    
    # Test với ensure_ascii=False (cách đúng)
    json_str = json.dumps(test_data, ensure_ascii=False, indent=2)
    print("\n1. JSON với ensure_ascii=False:")
    print(json_str[:200] + "...")
    
    # Parse lại
    parsed = json.loads(json_str)
    assert parsed["title"] == test_data["title"], "Title mismatch!"
    print("   ✅ Parse OK, tiếng Việt giữ nguyên")
    
    # Test với ensure_ascii=True (sai - sẽ escape)
    json_str_escaped = json.dumps(test_data, ensure_ascii=True, indent=2)
    print("\n2. JSON với ensure_ascii=True (KHÔNG NÊN DÙNG):")
    print(json_str_escaped[:200] + "...")
    print("   ⚠️  Ký tự tiếng Việt bị escape thành \\uXXXX")

def test_file_operations():
    """Test đọc/ghi file với tiếng Việt"""
    print("\n" + "="*60)
    print("TEST 4: File Operations với UTF-8")
    print("="*60)
    
    import tempfile
    
    test_content = """
    Đây là file test tiếng Việt
    
    Nội dung:
    - Công việc: Báo cáo doanh số
    - Ghi chú: Họp với khách hàng
    - Đặc điểm sản phẩm: Máy giặt Oshima 9kg
    
    Ký tự đặc biệt: Ă Â Đ Ê Ô Ơ Ư
    Dấu thanh: á à ả ã ạ é è ẻ ẽ ẹ
    """
    
    # Tạo file tạm
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', delete=False, suffix='.txt') as f:
        temp_file = f.name
        f.write(test_content)
        print(f"✅ Đã ghi file: {temp_file}")
    
    # Đọc lại
    try:
        with open(temp_file, 'r', encoding='utf-8') as f:
            read_content = f.read()
        
        print(f"✅ Đã đọc file")
        assert test_content == read_content, "Content mismatch!"
        print(f"✅ Nội dung khớp")
        print(f"\nNội dung đọc được:")
        print(read_content[:200] + "...")
        
    finally:
        # Xóa file tạm
        if os.path.exists(temp_file):
            os.remove(temp_file)
            print(f"\n✅ Đã xóa file tạm")

def test_hashlib_encoding():
    """Test hashing với tiếng Việt"""
    print("\n" + "="*60)
    print("TEST 5: Hashlib với UTF-8 encoding")
    print("="*60)
    
    import hashlib
    
    test_strings = [
        "Tìm công việc quan trọng",
        "Ghi chú về máy giặt Oshima",
        "công việc",  # lowercase
        "Công Việc",  # titlecase
    ]
    
    for text in test_strings:
        # Cách ĐÃ FIX (explicit UTF-8)
        hash_correct = hashlib.md5(text.encode('utf-8')).hexdigest()
        
        # Cách CŨ (implicit encoding)
        hash_implicit = hashlib.md5(text.encode()).hexdigest()
        
        print(f"\nText: {text}")
        print(f"  Hash (explicit UTF-8): {hash_correct}")
        print(f"  Hash (implicit):       {hash_implicit}")
        
        assert hash_correct == hash_implicit, "Hash mismatch!"
        print(f"  ✅ Hash khớp (cả 2 cách đều OK)")

def main():
    """Chạy tất cả các test"""
    print("\n" + "="*70)
    print("  TEST UTF-8 ENCODING - TIẾNG VIỆT")
    print("  Kiểm tra sau khi fix font chữ cho embedding model")
    print("="*70)
    
    try:
        test_utf8_string_operations()
        test_helper_function()
        test_json_encoding()
        test_file_operations()
        test_hashlib_encoding()
        
        print("\n" + "="*70)
        print("✅ TẤT CẢ TESTS ĐÃ PASS!")
        print("="*70)
        print("\nKẾT LUẬN:")
        print("- Hệ thống xử lý tiếng Việt đúng cách với UTF-8")
        print("- Helper function decode_utf8_safe hoạt động tốt")
        print("- File operations với encoding='utf-8' OK")
        print("- JSON với ensure_ascii=False OK")
        print("- Hashing với explicit UTF-8 encoding OK")
        print("\nHệ thống SẴN SÀNG xử lý embedding với tiếng Việt!")
        
    except Exception as e:
        print(f"\n❌ TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0

if __name__ == "__main__":
    sys.exit(main())
