# -*- coding: utf-8 -*-
"""
TEST API CHAT - Demo cách gọi /api/chat từ bên ngoài

File này demo cách sử dụng API endpoint mới để xử lý message
với FULL LOGIC (agent, tools, RAG) mà KHÔNG cần Chainlit UI

Author: AI Assistant
Date: 2024-01-20
"""

import sys
import io

# Fix encoding for Windows PowerShell
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

import requests
import json
import time  # Thêm time để sleep giữa các test
from datetime import datetime  # Thêm datetime cho test notes

# ============================================================================
# CONFIGURATION
# ============================================================================

API_URL = "http://127.0.0.1:8001/api/chat"
USER_EMAIL = "onsm@oshima.vn"  # User lưu data

# ============================================================================
# TEST CASES
# ============================================================================

def test_rag_query():
    """Test 1: Hỏi thông tin trong bộ nhớ"""
    print("\n" + "="*70)
    print("TEST 1: RAG Query - 'user pass của 10.1.2.200?'")
    print("="*70)
    
    payload = {
        "user_email": USER_EMAIL,
        "message": "user pass của 10.1.2.200?",
        "user_name": "Test User",
        "mode": "AGENT"
    }
    
    response = requests.post(API_URL, json=payload)
    
    print(f"\n📊 Status Code: {response.status_code}")
    
    if response.ok:
        result = response.json()
        print(f"\n✅ Success: {result.get('success')}")
        print(f"\n💬 Response:\n{result.get('response')}")
        print(f"\n🔧 Tool Used: {result.get('tool_used')}")
        print(f"\n⏰ Timestamp: {result.get('timestamp')}")
    else:
        print(f"\n❌ Error: {response.text}")

def test_task_list():
    """Test 2: Xem danh sách công việc"""
    print("\n" + "="*70)
    print("TEST 2: Task List - 'xem danh sách công việc'")
    print("="*70)
    
    payload = {
        "user_email": USER_EMAIL,
        "message": "xem danh sách công việc của tôi",
        "mode": "AGENT"
    }
    
    response = requests.post(API_URL, json=payload)
    
    print(f"\n📊 Status Code: {response.status_code}")
    
    if response.ok:
        result = response.json()
        print(f"\n✅ Success: {result.get('success')}")
        print(f"\n💬 Response:\n{result.get('response')}")
        print(f"\n🔧 Tool Used: {result.get('tool_used')}")
    else:
        print(f"\n❌ Error: {response.text}")

def test_create_task():
    """Test 3: Tạo công việc mới"""
    print("\n" + "="*70)
    print("TEST 3: Create Task - 'tạo task họp team ngày mai 10h'")
    print("="*70)
    
    payload = {
        "user_email": USER_EMAIL,
        "message": "tạo task họp team ngày mai 10h sáng, priority cao",
        "mode": "AGENT"
    }
    
    response = requests.post(API_URL, json=payload)
    
    print(f"\n📊 Status Code: {response.status_code}")
    
    if response.ok:
        result = response.json()
        print(f"\n✅ Success: {result.get('success')}")
        print(f"\n💬 Response:\n{result.get('response')}")
        print(f"\n🔧 Tool Used: {result.get('tool_used')}")
    else:
        print(f"\n❌ Error: {response.text}")

def test_complete_task():
    """Test 3.5: Đánh dấu task hoàn thành"""
    print("\n" + "="*70)
    print("TEST 3.5: Complete Task - 'đánh dấu task 1 hoàn thành'")
    print("="*70)
    
    payload = {
        "user_email": USER_EMAIL,
        "message": "đánh dấu task số 1 hoàn thành",
        "mode": "AGENT"
    }
    
    response = requests.post(API_URL, json=payload)
    
    print(f"\n📊 Status Code: {response.status_code}")
    
    if response.ok:
        result = response.json()
        print(f"\n✅ Success: {result.get('success')}")
        print(f"\n💬 Response:\n{result.get('response')}")
        print(f"\n🔧 Tool Used: {result.get('tool_used')}")
    else:
        print(f"\n❌ Error: {response.text}")

def test_search_file():
    """Test 3.7: Tìm kiếm file"""
    print("\n" + "="*70)
    print("TEST 3.7: Search File - 'tìm file báo cáo'")
    print("="*70)
    
    payload = {
        "user_email": USER_EMAIL,
        "message": "tìm file báo cáo tháng 11",
        "mode": "AGENT"
    }
    
    response = requests.post(API_URL, json=payload)
    
    print(f"\n📊 Status Code: {response.status_code}")
    
    if response.ok:
        result = response.json()
        print(f"\n✅ Success: {result.get('success')}")
        print(f"\n💬 Response:\n{result.get('response')}")
        print(f"\n🔧 Tool Used: {result.get('tool_used')}")
    else:
        print(f"\n❌ Error: {response.text}")

def test_delete_file():
    """Test 3.8: Xóa file"""
    print("\n" + "="*70)
    print("TEST 3.8: Delete File - 'xóa file test'")
    print("="*70)
    
    payload = {
        "user_email": USER_EMAIL,
        "message": "xóa file test delete",
        "mode": "AGENT"
    }
    
    response = requests.post(API_URL, json=payload)
    
    print(f"\n📊 Status Code: {response.status_code}")
    
    if response.ok:
        result = response.json()
        print(f"\n✅ Success: {result.get('success')}")
        print(f"\n💬 Response:\n{result.get('response')}")
        print(f"\n🔧 Tool Used: {result.get('tool_used')}")
        
        # Verify deletion
        if "Đã xóa" in result.get('response', ''):
            print("\n✅ File đã được xóa thành công")
        else:
            print("\n⚠️ Có thể file chưa được xóa hoàn toàn")
    else:
        print(f"\n❌ Error: {response.text}")

def test_upload_file():
    """Test 3.9: Upload file"""
    print("\n" + "="*70)
    print("TEST 3.9: Upload File - Upload file test")
    print("="*70)
    
    import os
    import tempfile
    
    # Create a test file
    test_content = """Test File for Upload
This is a test document to verify file upload functionality.
Date: 2024-01-20
Category: Test
"""
    
    # Save to temp file
    temp_dir = tempfile.gettempdir()
    test_file_path = os.path.join(temp_dir, "test_upload.txt")
    
    with open(test_file_path, 'w', encoding='utf-8') as f:
        f.write(test_content)
    
    print(f"\n📁 Created test file: {test_file_path}")
    
    # Upload via API
    upload_url = "http://127.0.0.1:8001/api/upload-file"
    
    try:
        with open(test_file_path, 'rb') as f:
            files = {'file': ('test_upload.txt', f, 'text/plain')}
            data = {
                'user_email': USER_EMAIL,
                'user_note': 'Test upload from API',
                'fact_key': 'general',
                'fact_label': 'Chung',
                'process_content': 'true'
            }
            
            response = requests.post(upload_url, files=files, data=data)
        
        print(f"\n📊 Status Code: {response.status_code}")
        
        if response.ok:
            result = response.json()
            print(f"\n✅ Success: {result.get('success')}")
            print(f"\n💬 Message: {result.get('message')}")
            
            file_data = result.get('file_data', {})
            if file_data:
                print(f"\n📄 File Data:")
                print(f"  - Original Name: {file_data.get('original_name')}")
                print(f"  - File URL: {file_data.get('file_url')}")
                print(f"  - Chunks Count: {file_data.get('chunks_count')}")
                print(f"  - Fact Key: {file_data.get('fact_key')}")
                print(f"  - Fact Label: {file_data.get('fact_label')}")
        else:
            print(f"\n❌ Error: {response.text}")
    
    finally:
        # Clean up test file
        if os.path.exists(test_file_path):
            os.remove(test_file_path)
            print(f"\n🗑️ Cleaned up test file")

def test_save_info():
    """Test 4: Lưu thông tin"""
    print("\n" + "="*70)
    print("TEST 4: Save Info - Lưu thông tin user/pass của 10.1.2.200")
    print("="*70)
    
    payload = {
        "user_email": USER_EMAIL,
        "message": "lưu lại rằng user pass của 10.1.2.200 là user: administrator@caohung.local, pass: P@ssw0rd!@#2504 có dấu chấm than",
        "mode": "AGENT"
    }
    
    response = requests.post(API_URL, json=payload)
    
    print(f"\n📊 Status Code: {response.status_code}")
    
    if response.ok:
        result = response.json()
        print(f"\n✅ Success: {result.get('success')}")
        print(f"\n💬 Response:\n{result.get('response')}")
        print(f"\n🔧 Tool Used: {result.get('tool_used')}")
    else:
        print(f"\n❌ Error: {response.text}")

def test_product_search():
    """Test 5: Tìm kiếm sản phẩm"""
    print("\n" + "="*70)
    print("TEST 5: Product Search - 'tìm sản phẩm máy cắt'")
    print("="*70)
    
    payload = {
        "user_email": USER_EMAIL,
        "message": "tìm sản phẩm máy cắt cỏ",
        "mode": "SELL"
    }
    
    response = requests.post(API_URL, json=payload)
    
    print(f"\n📊 Status Code: {response.status_code}")
    
    if response.ok:
        result = response.json()
        print(f"\n✅ Success: {result.get('success')}")
        print(f"\n💬 Response:\n{result.get('response')}")
        print(f"\n🔧 Tool Used: {result.get('tool_used')}")
    else:
        print(f"\n❌ Error: {response.text}")

def test_full_json_response():
    """Test 6: Xem full JSON response"""
    print("\n" + "="*70)
    print("TEST 6: Full JSON Response")
    print("="*70)
    
    payload = {
        "user_email": USER_EMAIL,
        "message": "tôi thích ăn gì?",
        "user_name": "Test User",
        "is_admin": False,
        "mode": "AGENT"
    }
    
    response = requests.post(API_URL, json=payload)
    
    print(f"\n📊 Status Code: {response.status_code}")
    print(f"\n📄 Full JSON Response:")
    print(json.dumps(response.json(), indent=2, ensure_ascii=False))

def test_view_notes():
    """Test 7: Xem danh sách ghi chú"""
    print("\n" + "="*70)
    print("TEST 7: View Notes - 'xem danh sách ghi chú'")
    print("="*70)
    
    payload = {
        "user_email": USER_EMAIL,
        "message": "xem danh sách ghi chú của tôi",
        "mode": "AGENT"
    }
    
    response = requests.post(API_URL, json=payload)
    
    print(f"\n📊 Status Code: {response.status_code}")
    
    if response.ok:
        result = response.json()
        print(f"\n✅ Success: {result.get('success')}")
        print(f"\n💬 Response:\n{result.get('response')}")
        print(f"\n🔧 Tool Used: {result.get('tool_used')}")
        
        # Check if notes were found
        response_text = result.get('response', '')
        if 'Tìm thấy' in response_text:
            print("\n✅ Notes retrieved successfully")
        elif 'chưa có ghi chú' in response_text:
            print("\n⚠️ No notes found for this user")
        else:
            print("\n❓ Unexpected response format")
    else:
        print(f"\n❌ Error: {response.text}")


def test_create_note():
    """Test 8: Tạo ghi chú mới"""
    print("\n" + "="*70)
    print("TEST 8: Create Note - 'tạo ghi chú'")
    print("="*70)
    
    # Test với ghi chú đơn giản
    test_note_content = f"Test note created at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    
    payload = {
        "user_email": USER_EMAIL,
        "message": f"tạo ghi chú: {test_note_content}",
        "mode": "AGENT"
    }
    
    response = requests.post(API_URL, json=payload)
    
    print(f"\n📊 Status Code: {response.status_code}")
    
    if response.ok:
        result = response.json()
        print(f"\n✅ Success: {result.get('success')}")
        print(f"\n💬 Response:\n{result.get('response')}")
        print(f"\n🔧 Tool Used: {result.get('tool_used')}")
        
        # Check if note was created
        response_text = result.get('response', '')
        if 'Đã lưu ghi chú' in response_text:
            print("\n✅ Note created successfully")
            
            # Extract note_id if possible
            import re
            id_match = re.search(r'ID: ([a-f0-9-]+)', response_text)
            if id_match:
                note_id = id_match.group(1)
                print(f"📝 Note ID: {note_id}")
        else:
            print("\n❌ Failed to create note")
    else:
        print(f"\n❌ Error: {response.text}")


def test_delete_note():
    """Test 9: Xóa ghi chú"""
    print("\n" + "="*70)
    print("TEST 9: Delete Note - 'xóa ghi chú'")
    print("="*70)
    
    # First, get list of notes to find one to delete
    print("\n📋 Step 1: Get list of notes...")
    
    list_payload = {
        "user_email": USER_EMAIL,
        "message": "xem ghi chú",
        "mode": "AGENT"
    }
    
    list_response = requests.post(API_URL, json=list_payload)
    
    if list_response.ok:
        result = list_response.json()
        response_text = result.get('response', '')
        
        # Check if there are any notes
        if 'chưa có ghi chú' in response_text:
            print("\n⚠️ No notes to delete. Creating a test note first...")
            
            # Create a test note to delete
            create_payload = {
                "user_email": USER_EMAIL,
                "message": "tạo ghi chú: Test note for deletion",
                "mode": "AGENT"
            }
            create_response = requests.post(API_URL, json=create_payload)
            
            if not create_response.ok:
                print(f"\n❌ Failed to create test note: {create_response.text}")
                return
            
            print("\n✅ Test note created")
            time.sleep(1)  # Wait for indexing
        
        # Now try to delete
        print("\n🗑️ Step 2: Delete note...")
        
        delete_payload = {
            "user_email": USER_EMAIL,
            "message": "xóa ghi chú Test note",
            "mode": "AGENT"
        }
        
        delete_response = requests.post(API_URL, json=delete_payload)
        
        print(f"\n📊 Status Code: {delete_response.status_code}")
        
        if delete_response.ok:
            result = delete_response.json()
            print(f"\n✅ Success: {result.get('success')}")
            print(f"\n💬 Response:\n{result.get('response')}")
            print(f"\n🔧 Tool Used: {result.get('tool_used')}")
            
            # Check if note was deleted
            response_text = result.get('response', '')
            if 'Đã xóa ghi chú' in response_text:
                print("\n✅ Note deleted successfully")
            elif 'Không tìm thấy' in response_text:
                print("\n⚠️ Note not found")
        else:
            print(f"\n❌ Error: {delete_response.text}")
    else:
        print(f"\n❌ Failed to get note list: {list_response.text}")
    
    print("="*70)


def test_shared_data_save():
    """Test 10: Lưu data chung (shared data) - tất cả user có thể xem"""
    print("\n" + "="*70)
    print("TEST 10: Shared Data - Save shared note")
    print("="*70)
    
    payload = {
        "user_email": USER_EMAIL,
        "message": "Lưu data chung: Quy định công ty - Giờ làm việc từ 8h-17h30, nghỉ trưa 12h-13h30",
        "user_name": "Test User",
        "mode": "AGENT"
    }
    
    response = requests.post(API_URL, json=payload)
    
    print(f"\n📊 Status Code: {response.status_code}")
    if response.status_code == 200:
        data = response.json()
        print(f"✅ Response: {json.dumps(data, indent=2, ensure_ascii=False)}")
        
        # Verify có mark "shared" không
        message = data.get("message", "")
        if "📢" in message or "chung" in message.lower():
            print("✅ PASS: Note được đánh dấu là shared data")
        else:
            print("⚠️ WARNING: Note không có đánh dấu shared")
    else:
        print(f"❌ FAILED: {response.status_code} - {response.text}")


def test_shared_data_query():
    """Test 11: Query shared data - user khác cũng có thể xem"""
    print("\n" + "="*70)
    print("TEST 11: Shared Data - Query from different user")
    print("="*70)
    
    # Dùng user KHÁC để query (giả lập user khác)
    different_user = "test_user_2@oshima.vn"
    
    payload = {
        "user_email": different_user,  # User khác query
        "message": "Giờ làm việc công ty là mấy giờ?",
        "user_name": "Test User 2",
        "mode": "AGENT"
    }
    
    response = requests.post(API_URL, json=payload)
    
    print(f"\n📊 Status Code: {response.status_code}")
    if response.status_code == 200:
        data = response.json()
        print(f"✅ Response: {json.dumps(data, indent=2, ensure_ascii=False)}")
        
        # Verify có trả về thông tin shared data không
        message = data.get("message", "")
        if "8h" in message or "17h30" in message:
            print("✅ PASS: User khác truy cập được shared data")
        else:
            print("⚠️ WARNING: Không tìm thấy shared data trong kết quả")
    else:
        print(f"❌ FAILED: {response.status_code} - {response.text}")


# ============================================================================
# MAIN
# ============================================================================

def main():
    print("""
╔══════════════════════════════════════════════════════════════════╗
║                   TEST API CHAT ENDPOINT                         ║
║                                                                  ║
║  Endpoint: POST http://localhost:8001/api/chat                  ║
║  User: """ + USER_EMAIL + """                                    ║
╚══════════════════════════════════════════════════════════════════╝
    """)
    
    try:
        # Kiểm tra API server có chạy không (timeout 10s)
        test_payload = {"user_email": USER_EMAIL, "message": "test"}
        health_check = requests.post(API_URL, json=test_payload, timeout=10)
        print("✅ API Server đang chạy")
    except Exception as e:
        print(f"❌ API Server KHÔNG chạy! Vui lòng start api_server.py trước. Error: {e}")
        return
    
    # ✅ ĐÃ PASS - Tắt để tránh test lại
    # print("\n⚡ BƯỚC 1: Lưu thông tin MỚI vào database...")
    # test_save_info()
    # print("\n⏳ Chờ 2 giây để database kịp index...")
    # time.sleep(2)
    # print("\n⚡ BƯỚC 2: Query thông tin đã lưu...")
    # test_rag_query()
    # print("\n⚡ TEST: Task List Tool")
    # test_task_list()
    
    # 🧪 TEST: Task Management Tools (NEW)
    print("\n⚡ TEST 1: Create Task")
    test_create_task()
    
    print("\n⚡ TEST 2: Complete Task")
    test_complete_task()
    
    print("\n⚡ TEST 3: View Task List")
    test_task_list()
    
    print("\n⚡ TEST 4: Search File")
    test_search_file()
    
    print("\n⚡ TEST 5: Upload File")
    test_upload_file()
    
    print("\n⚡ TEST 6: Delete File")
    test_delete_file()
    
    print("\n⚡ TEST 7: View Notes")
    test_view_notes()
    
    print("\n⚡ TEST 8: Create Note")
    test_create_note()
    
    print("\n⏳ Chờ 2 giây để database kịp index note mới...")
    time.sleep(2)
    
    print("\n⚡ TEST 9: Delete Note")
    test_delete_note()
    
    print("\n⚡ TEST 10: Shared Data - Save shared note")
    test_shared_data_save()
    
    print("\n⏳ Chờ 2 giây để database kịp index...")
    time.sleep(2)
    
    print("\n⚡ TEST 11: Shared Data - Query shared data")
    test_shared_data_query()
    
    # 🔜 TODO: Test các tools khác
    # test_product_search()
    # test_full_json_response()
    
    print("\n" + "="*70)
    print("✅ HOÀN TẤT TEST FILE, NOTE & TASK OPERATIONS + SHARED DATA")
    print("="*70)

if __name__ == "__main__":
    main()
