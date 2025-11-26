# -*- coding: utf-8 -*-
"""
TEST - Lưu file ds 2024 và tìm ghi chú user pass của 10.1.2.200
"""

import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

import requests
import os

API_URL = "http://127.0.0.1:8001/api/chat"
UPLOAD_URL = "http://127.0.0.1:8001/api/upload-file"
USER_EMAIL = "onsm@oshima.vn"

def test_search_file():
    """Test 1: Tìm file ds 2024"""
    print("\n" + "="*70)
    print("🔍 TEST 1: Tìm file 'ds 2024'")
    print("="*70)
    
    payload = {
        "user_email": USER_EMAIL,
        "message": "tìm file có tên ds 2024",
        "mode": "AGENT"
    }
    
    try:
        response = requests.post(API_URL, json=payload, timeout=30)
        
        if response.ok:
            result = response.json()
            print(f"\n✅ Success: {result.get('success')}")
            print(f"\n💬 Response:\n{result.get('response')}")
            
            # Check if file_data exists
            if 'file_data' in result:
                file_data = result['file_data']
                print(f"\n📁 File Data:")
                print(f"   - Original Name: {file_data.get('original_name')}")
                print(f"   - Saved Path: {file_data.get('saved_path')}")
                print(f"   - File URL: {file_data.get('file_url')}")
                print(f"   - Is Image: {file_data.get('is_image')}")
        else:
            print(f"\n❌ HTTP Error: {response.status_code}")
            print(f"Response: {response.text[:500]}")
            
    except requests.exceptions.ConnectionError:
        print("\n❌ CONNECTION ERROR: API server chưa chạy!")
        print("   Hãy start server trước: python api_server.py")
    except Exception as e:
        print(f"\n❌ Error: {e}")

def test_search_credentials():
    """Test 2: Tìm ghi chú user pass của 10.1.2.200"""
    print("\n" + "="*70)
    print("🔍 TEST 2: Tìm ghi chú 'user pass của 10.1.2.200'")
    print("="*70)
    
    payload = {
        "user_email": USER_EMAIL,
        "message": "user pass của 10.1.2.200?",
        "mode": "AGENT"
    }
    
    try:
        response = requests.post(API_URL, json=payload, timeout=30)
        
        if response.ok:
            result = response.json()
            print(f"\n✅ Success: {result.get('success')}")
            print(f"\n💬 Response:\n{result.get('response')}")
            print(f"\n🔧 Tool Used: {result.get('tool_used', 'N/A')}")
            
            # Extract credentials if found
            response_text = result.get('response', '')
            if 'user:' in response_text.lower() and 'pass:' in response_text.lower():
                print("\n🔑 CREDENTIALS FOUND!")
            else:
                print("\n⚠️ No credentials pattern detected in response")
        else:
            print(f"\n❌ HTTP Error: {response.status_code}")
            print(f"Response: {response.text[:500]}")
            
    except requests.exceptions.ConnectionError:
        print("\n❌ CONNECTION ERROR: API server chưa chạy!")
        print("   Hãy start server trước: python api_server.py")
    except Exception as e:
        print(f"\n❌ Error: {e}")

def test_view_all_notes():
    """Test 3: Xem tất cả ghi chú để verify"""
    print("\n" + "="*70)
    print("📝 TEST 3: Xem tất cả ghi chú")
    print("="*70)
    
    payload = {
        "user_email": USER_EMAIL,
        "message": "xem danh sách ghi chú",
        "mode": "AGENT"
    }
    
    try:
        response = requests.post(API_URL, json=payload, timeout=30)
        
        if response.ok:
            result = response.json()
            print(f"\n✅ Success: {result.get('success')}")
            print(f"\n💬 Response:\n{result.get('response')[:1000]}")  # Limit to 1000 chars
        else:
            print(f"\n❌ HTTP Error: {response.status_code}")
            
    except Exception as e:
        print(f"\n❌ Error: {e}")

def main():
    print("\n" + "🚀"*35)
    print("TESTING: TÌM FILE & GHI CHÚ")
    print("🚀"*35)
    
    # Test 1: Tìm file ds 2024
    test_search_file()
    
    import time
    time.sleep(1)
    
    # Test 2: Tìm credentials
    test_search_credentials()
    
    time.sleep(1)
    
    # Test 3: Xem tất cả ghi chú
    test_view_all_notes()
    
    print("\n" + "="*70)
    print("✅ TESTS COMPLETED")
    print("="*70 + "\n")

if __name__ == "__main__":
    main()
