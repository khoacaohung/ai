"""
Script để clean fact_map và cache bị lỗi encoding
"""
import os
import json
import sys

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from core_logic.helpers import get_user_fact_dict_path, save_user_fact_dict

def clean_fact_map(user_id: str):
    """Xóa fact_map của user để bắt đầu lại từ đầu"""
    
    path = get_user_fact_dict_path(user_id)
    
    if os.path.exists(path):
        print(f"🗑️ Xóa fact_map cũ: {path}")
        
        # Backup trước
        backup_path = path + ".backup"
        with open(path, 'r', encoding='utf-8') as f:
            old_data = json.load(f)
        
        with open(backup_path, 'w', encoding='utf-8') as f:
            json.dump(old_data, f, ensure_ascii=False, indent=2)
        
        print(f"💾 Đã backup vào: {backup_path}")
        print(f"📊 Old data có {len(old_data)} entries:")
        for key, value in list(old_data.items())[:5]:
            print(f"  - {key}: {value}")
        
        # Xóa file cũ
        os.remove(path)
        print(f"✅ Đã xóa fact_map!")
        
        # Tạo file mới sạch
        save_user_fact_dict(user_id, {})
        print(f"✅ Đã tạo fact_map mới (trống)")
    else:
        print(f"⚠️ Không tìm thấy fact_map: {path}")

if __name__ == "__main__":
    # Clean for user
    user_id = "onsm@oshima.vn"
    clean_fact_map(user_id)
    
    print("\n" + "="*60)
    print("✅ HOÀN TẤT! Bây giờ:")
    print("1. Restart app (Ctrl+C và chạy lại)")
    print("2. Test lại với: 'lưu thông tin tôi thích ăn cá'")
    print("3. Sau đó test: 'lưu thông tin pass server là 123456'")
    print("4. Kiểm tra fact_map xem có phân loại đúng không")
    print("="*60)
