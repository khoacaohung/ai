# -*- coding: utf-8 -*-
"""
TEST INDIVIDUAL TOOLS - Test từng tool một
"""

import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

import requests
import json

API_URL = "http://127.0.0.1:8001/api/chat"
USER_EMAIL = "onsm@oshima.vn"

def test_tool(test_name, message):
    """Helper function để test 1 tool"""
    print("\n" + "="*70)
    print(f"🧪 TEST: {test_name}")
    print(f"💬 Message: {message}")
    print("="*70)
    
    payload = {
        "user_email": USER_EMAIL,
        "message": message,
        "mode": "AGENT"
    }
    
    try:
        response = requests.post(API_URL, json=payload, timeout=30)
        
        print(f"\n📊 Status Code: {response.status_code}")
        
        if response.ok:
            result = response.json()
            print(f"\n✅ Success: {result.get('success')}")
            print(f"\n💬 Response:\n{result.get('response', 'N/A')[:500]}")  # Limit output
            print(f"\n🔧 Tool Used: {result.get('tool_used', 'N/A')}")
            return True
        else:
            print(f"\n❌ HTTP Error: {response.status_code}")
            print(f"Response: {response.text[:500]}")
            return False
            
    except requests.exceptions.ConnectionError:
        print("\n❌ CONNECTION ERROR: API server chưa chạy!")
        print("   Hãy start server trước: python api_server.py")
        return False
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """Run all tests"""
    print("\n" + "🚀"*35)
    print("TESTING INDIVIDUAL TOOLS")
    print("🚀"*35)
    
    tests = [
        # Task Tools
        ("Xem danh sách công việc", "xem danh sách công việc của tôi"),
        ("Tạo task mới", "tạo task họp team ngày mai 10h, priority cao"),
        
        # Note Tools  
        ("Xem ghi chú", "xem danh sách ghi chú"),
        ("Tạo ghi chú", "tạo ghi chú: test note created at " + str(__import__('datetime').datetime.now())),
        
        # File Tools (chỉ search, không upload vì cần multipart)
        ("Tìm file", "tìm file có tên 2024"),
        
        # RAG Tools
        ("Hỏi thông tin", "user pass của 10.1.2.200?"),
        ("Lưu thông tin", "lưu thông tin: test data created at " + str(__import__('datetime').datetime.now())),
    ]
    
    passed = 0
    failed = 0
    
    for test_name, message in tests:
        result = test_tool(test_name, message)
        if result:
            passed += 1
        else:
            failed += 1
        
        # Delay giữa các test
        import time
        time.sleep(1)
    
    # Summary
    print("\n" + "="*70)
    print("📊 TEST SUMMARY")
    print("="*70)
    print(f"✅ Passed: {passed}/{len(tests)}")
    print(f"❌ Failed: {failed}/{len(tests)}")
    print(f"📈 Success Rate: {(passed/len(tests)*100):.1f}%")
    print("="*70 + "\n")

if __name__ == "__main__":
    main()
