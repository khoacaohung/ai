#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Test script cho API tạo ghi chú
Chạy: python test_note_api.py
"""

import requests
import json

# Cấu hình
API_BASE_URL = "http://localhost:8001"
API_ENDPOINT = f"{API_BASE_URL}/api/notes/create"

def test_create_note_auto_classify():
    """Test tạo ghi chú với phân loại tự động"""
    print("=" * 60)
    print("TEST 1: Tạo ghi chú với phân loại tự động")
    print("=" * 60)
    
    payload = {
        "content": "Nhớ mua sữa tươi cho bé vào chiều nay",
        "user_email": "test@example.com",
        "is_shared": False,
        "auto_classify": True
    }
    
    print(f"\n📤 Gửi request:")
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    
    try:
        response = requests.post(API_ENDPOINT, json=payload)
        print(f"\n📥 Response (Status {response.status_code}):")
        print(json.dumps(response.json(), ensure_ascii=False, indent=2))
        
        if response.status_code == 200:
            data = response.json()
            if data.get("success"):
                print(f"\n✅ Thành công!")
                print(f"   - Note ID: {data.get('note_id')}")
                print(f"   - Phân loại: {data.get('fact_label')} ({data.get('fact_key')})")
            else:
                print(f"\n❌ Thất bại: {data.get('message')}")
        else:
            print(f"\n❌ HTTP Error: {response.status_code}")
            
    except Exception as e:
        print(f"\n❌ Lỗi kết nối: {e}")


def test_create_note_manual_classify():
    """Test tạo ghi chú với phân loại thủ công"""
    print("\n\n" + "=" * 60)
    print("TEST 2: Tạo ghi chú với phân loại thủ công")
    print("=" * 60)
    
    payload = {
        "content": "Họp team vào 14h00 ngày mai",
        "user_email": "test@example.com",
        "is_shared": False,
        "auto_classify": False,
        "fact_key": "cong_viec",
        "fact_label": "Công Việc"
    }
    
    print(f"\n📤 Gửi request:")
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    
    try:
        response = requests.post(API_ENDPOINT, json=payload)
        print(f"\n📥 Response (Status {response.status_code}):")
        print(json.dumps(response.json(), ensure_ascii=False, indent=2))
        
        if response.status_code == 200:
            data = response.json()
            if data.get("success"):
                print(f"\n✅ Thành công!")
                print(f"   - Note ID: {data.get('note_id')}")
                print(f"   - Phân loại: {data.get('fact_label')} ({data.get('fact_key')})")
            else:
                print(f"\n❌ Thất bại: {data.get('message')}")
        else:
            print(f"\n❌ HTTP Error: {response.status_code}")
            
    except Exception as e:
        print(f"\n❌ Lỗi kết nối: {e}")


def test_create_shared_note():
    """Test tạo ghi chú dùng chung"""
    print("\n\n" + "=" * 60)
    print("TEST 3: Tạo ghi chú dùng chung (shared)")
    print("=" * 60)
    
    payload = {
        "content": "Thông báo: Văn phòng đóng cửa ngày 15/12",
        "user_email": "admin@example.com",
        "is_shared": True,
        "auto_classify": True
    }
    
    print(f"\n📤 Gửi request:")
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    
    try:
        response = requests.post(API_ENDPOINT, json=payload)
        print(f"\n📥 Response (Status {response.status_code}):")
        print(json.dumps(response.json(), ensure_ascii=False, indent=2))
        
        if response.status_code == 200:
            data = response.json()
            if data.get("success"):
                print(f"\n✅ Thành công!")
                print(f"   - Note ID: {data.get('note_id')}")
                print(f"   - Phân loại: {data.get('fact_label')} ({data.get('fact_key')})")
            else:
                print(f"\n❌ Thất bại: {data.get('message')}")
        else:
            print(f"\n❌ HTTP Error: {response.status_code}")
            
    except Exception as e:
        print(f"\n❌ Lỗi kết nối: {e}")


def test_health_check():
    """Test health check endpoint"""
    print("\n\n" + "=" * 60)
    print("TEST 0: Health Check")
    print("=" * 60)
    
    try:
        response = requests.get(f"{API_BASE_URL}/health")
        print(f"\n📥 Response (Status {response.status_code}):")
        print(json.dumps(response.json(), ensure_ascii=False, indent=2))
        
        if response.status_code == 200:
            data = response.json()
            if data.get("status") == "healthy":
                print(f"\n✅ API Server đang hoạt động!")
            else:
                print(f"\n⚠️ API Server không ổn định")
        else:
            print(f"\n❌ HTTP Error: {response.status_code}")
            
    except Exception as e:
        print(f"\n❌ Lỗi kết nối: {e}")
        print(f"   Hãy đảm bảo API Server đang chạy tại {API_BASE_URL}")


if __name__ == "__main__":
    print("\n🚀 BẮT ĐẦU KIỂM TRA API GHI CHÚ")
    print("=" * 60)
    print(f"API URL: {API_ENDPOINT}")
    print("=" * 60)
    
    # Chạy các test
    test_health_check()
    test_create_note_auto_classify()
    test_create_note_manual_classify()
    test_create_shared_note()
    
    print("\n\n" + "=" * 60)
    print("✅ HOÀN THÀNH KIỂM TRA")
    print("=" * 60)
