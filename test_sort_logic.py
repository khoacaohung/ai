"""Test logic sort theo timestamp"""
import asyncio
from test_compare_logic import init_context
from core_logic import CoreLogicEngine

async def main():
    print("=" * 60)
    print("TEST SORT LOGIC - Verify thông tin mới nhất")
    print("=" * 60)
    
    ctx = await init_context()
    engine = CoreLogicEngine(ctx)
    
    # Lưu 3 thông tin (theo thứ tự cũ → mới)
    print("\n1. Lưu: toi thich an com")
    r1 = await engine.process_message('luu toi thich an com')
    print(f"   → {r1.get('content', '')[:80]}")
    await asyncio.sleep(2)
    
    print("\n2. Lưu: toi chi thich an ca")
    r2 = await engine.process_message('luu toi chi thich an ca')
    print(f"   → {r2.get('content', '')[:80]}")
    await asyncio.sleep(2)
    
    print("\n3. Lưu: toi thich an banh")
    r3 = await engine.process_message('luu toi thich an banh')
    print(f"   → {r3.get('content', '')[:80]}")
    await asyncio.sleep(2)
    
    # Hỏi lại
    print("\n" + "=" * 60)
    print("HỎI: toi thich an gi")
    print("=" * 60)
    r4 = await engine.process_message('toi thich an gi')
    answer = r4.get('content', '')
    
    print(f"\nTRẢ LỜI: {answer}")
    print("\n" + "=" * 60)
    
    # Verify
    if 'banh' in answer.lower() or 'bánh' in answer.lower():
        print("✅ ĐÚNG! Trả về thông tin MỚI NHẤT (bánh)")
    elif 'ca' in answer.lower() or 'cá' in answer.lower():
        print("⚠️ SAI! Trả về thông tin GIỮA (cá) thay vì MỚI NHẤT (bánh)")
    elif 'com' in answer.lower() or 'cơm' in answer.lower():
        print("❌ SAI! Trả về thông tin CŨ NHẤT (cơm) thay vì MỚI NHẤT (bánh)")
    else:
        print(f"❓ KHÔNG RÕ! Câu trả lời: {answer}")
    
    print("=" * 60)

if __name__ == "__main__":
    asyncio.run(main())
