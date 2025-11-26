"""
Test imports của tool modules (BƯỚC 1)
"""

print("Testing tool module imports...")

try:
    from core_logic.tools import (
        execute_hoi_thong_tin,
        execute_luu_thong_tin,
        execute_xem_danh_sach_cong_viec,
        execute_tao_cong_viec,
        execute_danh_dau_hoan_thanh,
        execute_tim_kiem_file,
        execute_xoa_file,
        execute_luu_file,
        execute_xem_ghi_chu,
        execute_tao_ghi_chu,
        execute_xoa_ghi_chu,
    )
    
    print("✅ ALL IMPORTS SUCCESSFUL!")
    print("\n📦 Imported tools:")
    print("  RAG Tools (2):")
    print("    - execute_hoi_thong_tin")
    print("    - execute_luu_thong_tin")
    print("  Task Tools (3):")
    print("    - execute_xem_danh_sach_cong_viec")
    print("    - execute_tao_cong_viec")
    print("    - execute_danh_dau_hoan_thanh")
    print("  File Tools (3):")
    print("    - execute_tim_kiem_file")
    print("    - execute_xoa_file")
    print("    - execute_luu_file")
    print("  Note Tools (3):")
    print("    - execute_xem_ghi_chu")
    print("    - execute_tao_ghi_chu")
    print("    - execute_xoa_ghi_chu")
    print("\n✅ BƯỚC 1 HOÀN THÀNH - Tool modules ready!")
    
except ImportError as e:
    print(f"❌ Import failed: {e}")
    import traceback
    traceback.print_exc()
