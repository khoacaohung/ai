# -*- coding: utf-8 -*-
"""
DEMO: Upload file ds 2024 vào hệ thống
"""

import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

import requests
import os

UPLOAD_URL = "http://127.0.0.1:8001/api/upload-file"
USER_EMAIL = "onsm@oshima.vn"

def upload_file_example():
    """
    Demo upload file ds 2024
    
    Cách sử dụng:
    1. Tạo file test: echo "Test data 2024" > "ds 2024.txt"
    2. Chạy script này
    """
    
    # Tạo file test nếu chưa có
    test_file_path = "ds 2024.txt"
    
    if not os.path.exists(test_file_path):
        print(f"📝 Tạo file test: {test_file_path}")
        with open(test_file_path, 'w', encoding='utf-8') as f:
            f.write("Danh sách nhân viên 2024\n")
            f.write("1. Nguyễn Văn A - Developer\n")
            f.write("2. Trần Thị B - Designer\n")
            f.write("3. Lê Văn C - Tester\n")
    
    print("\n" + "="*70)
    print("📤 UPLOAD FILE: ds 2024.txt")
    print("="*70)
    
    try:
        # Upload file
        with open(test_file_path, 'rb') as f:
            files = {'file': (test_file_path, f, 'text/plain')}
            data = {
                'user_email': USER_EMAIL,
                'user_note': 'Danh sách nhân viên năm 2024',
                'process_content': 'true'
            }
            
            response = requests.post(UPLOAD_URL, files=files, data=data, timeout=30)
        
        if response.ok:
            result = response.json()
            print(f"\n✅ Upload Success: {result.get('success')}")
            print(f"\n💬 Message: {result.get('message')}")
            
            if 'file_data' in result:
                file_data = result['file_data']
                print(f"\n📁 File Data:")
                print(f"   - Original Name: {file_data.get('original_name')}")
                print(f"   - Saved Path: {file_data.get('saved_path')}")
                print(f"   - File URL: {file_data.get('file_url')}")
                print(f"   - Chunks: {file_data.get('chunks_count')}")
                print(f"   - Fact Label: {file_data.get('fact_label')}")
        else:
            print(f"\n❌ HTTP Error: {response.status_code}")
            print(f"Response: {response.text[:500]}")
            
    except requests.exceptions.ConnectionError:
        print("\n❌ CONNECTION ERROR: API server chưa chạy!")
        print("   Hãy start server trước: python api_server.py")
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    print("\n📤 DEMO UPLOAD FILE")
    print("="*70)
    print("Script này sẽ:")
    print("1. Tạo file test 'ds 2024.txt' nếu chưa có")
    print("2. Upload file lên server")
    print("3. Server sẽ process và index file")
    print("="*70)
    
    upload_file_example()
    
    print("\n" + "="*70)
    print("💡 SAU KHI UPLOAD, bạn có thể:")
    print("   - Tìm file: 'tìm file ds 2024'")
    print("   - Hỏi nội dung: 'trong file ds 2024 có ai?'")
    print("="*70 + "\n")
