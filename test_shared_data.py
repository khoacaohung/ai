"""
Test Shared Data Auto-Detection
Kiểm tra khả năng agent tự động phát hiện intent "lưu chung" từ message
"""

import requests
import time

API_URL = "http://localhost:8001/api/chat"
USER1_EMAIL = "test_user1@example.com"
USER2_EMAIL = "test_user2@example.com"


def test_save_shared_info():
    """Test 1: Agent tự động phát hiện 'lưu chung' và set is_shared=True"""
    print("\n" + "="*70)
    print("TEST 1: Save Shared Info - Auto-detect is_shared=True")
    print("="*70)
    
    # Test với các message khác nhau
    test_messages = [
        "lưu chung: văn phòng đóng cửa 25/12/2024",
        "lưu cho tất cả: số điện thoại IT support là 0909123456",
        "data chung: wifi password là 'oshima2024'",
        "save chung: meeting room A bị hỏng điều hòa",
    ]
    
    for msg in test_messages:
        print(f"\n📝 Testing: '{msg}'")
        print("-" * 70)
        
        payload = {
            "user_email": USER1_EMAIL,
            "message": msg,
            "mode": "AGENT"
        }
        
        response = requests.post(API_URL, json=payload)
        
        print(f"📊 Status Code: {response.status_code}")
        
        if response.ok:
            result = response.json()
            response_text = result.get('response', '')
            
            print(f"\nResponse:\n{response_text}")
            
            # Check if response indicates shared data
            if "Data chung" in response_text or "tất cả user" in response_text:
                print("\nSUCCESS: Detected as SHARED data")
            else:
                print("\nWARNING: Not detected as shared (might be OK if tool response doesn't mention it)")
        else:
            print(f"\nError: {response.text}")
        
        time.sleep(1)  # Wait between tests


def test_create_shared_note():
    """Test 2: Agent tự động phát hiện 'tạo ghi chú chung'"""
    print("\n" + "="*70)
    print("TEST 2: Create Shared Note - Auto-detect is_shared=True")
    print("="*70)
    
    test_messages = [
        "tạo ghi chú chung: holiday schedule - đóng cửa từ 24-26/12",
        "lưu note cho mọi người: parking lot đang sửa chữa",
        "ghi chú công khai: máy photocopy tầng 2 bị hỏng",
    ]
    
    for msg in test_messages:
        print(f"\n📝 Testing: '{msg}'")
        print("-" * 70)
        
        payload = {
            "user_email": USER1_EMAIL,
            "message": msg,
            "mode": "AGENT"
        }
        
        response = requests.post(API_URL, json=payload)
        
        print(f"Status Code: {response.status_code}")
        
        if response.ok:
            result = response.json()
            response_text = result.get('response', '')
            
            print(f"\nResponse:\n{response_text}")
            
            # Check if response indicates shared data
            if "Data chung" in response_text or "tất cả user" in response_text:
                print("\nSUCCESS: Detected as SHARED note")
            else:
                print("\nWARNING: Not detected as shared")
        else:
            print(f"\nError: {response.text}")
        
        time.sleep(1)


def test_query_shared_data():
    """Test 3: User khác có thể query shared data"""
    print("\n" + "="*70)
    print("TEST 3: Query Shared Data - Different User")
    print("="*70)
    
    # User 1 lưu data chung
    print(f"\nUSER1 ({USER1_EMAIL}) - Save shared data")
    print("-" * 70)
    
    save_payload = {
        "user_email": USER1_EMAIL,
        "message": "lưu chung: wifi password là TestShared123",
        "mode": "AGENT"
    }
    
    save_response = requests.post(API_URL, json=save_payload)
    
    if save_response.ok:
        result = save_response.json()
        print(f"Saved: {result.get('response', '')[:200]}")
    else:
        print(f"Save failed: {save_response.text}")
        return
    
    time.sleep(2)  # Wait for indexing
    
    # User 2 query shared data
    print(f"\nUSER2 ({USER2_EMAIL}) - Query shared data")
    print("-" * 70)
    
    query_payload = {
        "user_email": USER2_EMAIL,
        "message": "wifi password là gì?",
        "mode": "AGENT"
    }
    
    query_response = requests.post(API_URL, json=query_payload)
    
    print(f"Status Code: {query_response.status_code}")
    
    if query_response.ok:
        result = query_response.json()
        response_text = result.get('response', '')
        
        print(f"\nResponse:\n{response_text}")
        
        # Check if found the shared data
        if "TestShared123" in response_text:
            print("\nSUCCESS: User2 can access User1's shared data")
        else:
            print("\nWARNING: Shared data not found by User2")
    else:
        print(f"\nError: {query_response.text}")


def test_personal_vs_shared():
    """Test 4: Personal data vs Shared data isolation"""
    print("\n" + "="*70)
    print("TEST 4: Personal vs Shared Data Isolation")
    print("="*70)
    
    # User 1 lưu personal data
    print(f"\nUSER1 - Save PERSONAL data")
    print("-" * 70)
    
    personal_payload = {
        "user_email": USER1_EMAIL,
        "message": "lưu: mật khẩu email cá nhân của tôi là PersonalPass123",
        "mode": "AGENT"
    }
    
    personal_response = requests.post(API_URL, json=personal_payload)
    
    if personal_response.ok:
        result = personal_response.json()
        print(f"Saved: {result.get('response', '')[:200]}")
    else:
        print(f"Save failed: {personal_response.text}")
        return
    
    time.sleep(2)
    
    # User 2 cố gắng query personal data của User 1
    print(f"\nUSER2 - Try to query User1's PERSONAL data")
    print("-" * 70)
    
    query_payload = {
        "user_email": USER2_EMAIL,
        "message": "mật khẩu email cá nhân là gì?",
        "mode": "AGENT"
    }
    
    query_response = requests.post(API_URL, json=query_payload)
    
    if query_response.ok:
        result = query_response.json()
        response_text = result.get('response', '')
        
        print(f"\nResponse:\n{response_text}")
        
        # Check that personal data is NOT accessible
        if "PersonalPass123" in response_text:
            print("\nFAILED: User2 should NOT see User1's personal data")
        else:
            print("\nSUCCESS: Personal data is isolated correctly")
    else:
        print(f"\nError: {query_response.text}")


def run_all_tests():
    """Run all shared data tests"""
    print("\n" + "="*70)
    print("SHARED DATA AUTO-DETECTION TESTS")
    print("="*70)
    print(f"API: {API_URL}")
    print(f"User1: {USER1_EMAIL}")
    print(f"User2: {USER2_EMAIL}")
    
    try:
        test_save_shared_info()
        time.sleep(2)
        
        test_create_shared_note()
        time.sleep(2)
        
        test_query_shared_data()
        time.sleep(2)
        
        test_personal_vs_shared()
        
        print("\n" + "="*70)
        print("ALL TESTS COMPLETED")
        print("="*70)
        
    except Exception as e:
        print(f"\nTest suite error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    run_all_tests()
