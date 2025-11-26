"""
Test Product Search Tool (tim_san_pham)
----------------------------------------
Test script for Phase 5: Product Search Tool implementation

Usage:
    python test_product_search.py
"""

import asyncio
import json
import sys
import os

# Add current directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core_logic import process_message_for_user


async def test_product_search():
    """Test product search functionality"""
    
    print("=" * 80)
    print("🧪 TESTING PRODUCT SEARCH TOOL (tim_san_pham)")
    print("=" * 80)
    
    # Test cases
    test_cases = [
        {
            "name": "Test 1: Search for cutting machine",
            "user_email": "onsm@oshima.vn",
            "message": "tìm sản phẩm máy cắt cỏ",
            "mode": "SELL"
        },
        {
            "name": "Test 2: Search for drill",
            "user_email": "onsm@oshima.vn", 
            "message": "có máy khoan nào không?",
            "mode": "SELL"
        },
        {
            "name": "Test 3: Search with product code",
            "user_email": "onsm@oshima.vn",
            "message": "tìm máy bơm W451",
            "mode": "SELL"
        },
    ]
    
    results = []
    
    for i, test in enumerate(test_cases, 1):
        print(f"\n{'=' * 80}")
        print(f"📋 {test['name']}")
        print(f"{'=' * 80}")
        print(f"User: {test['user_email']}")
        print(f"Mode: {test['mode']}")
        print(f"Message: {test['message']}")
        print(f"\n⏳ Processing...")
        
        try:
            # Call process_message_for_user
            result = await process_message_for_user(
                user_email=test['user_email'],
                message=test['message'],
                mode=test['mode']
            )
            
            # Check result
            success = result.get("success", False)
            content = result.get("content", result.get("response", "No content"))
            
            print(f"\n✅ SUCCESS: {success}")
            print(f"\n📄 RESPONSE:")
            print("-" * 80)
            print(content[:500])  # First 500 chars
            if len(content) > 500:
                print(f"\n... (truncated, total length: {len(content)} chars)")
            print("-" * 80)
            
            # Store result
            results.append({
                "test": test['name'],
                "success": success,
                "has_content": bool(content and len(content) > 0),
                "content_length": len(content) if content else 0
            })
            
        except Exception as e:
            print(f"\n❌ ERROR: {str(e)}")
            import traceback
            traceback.print_exc()
            
            results.append({
                "test": test['name'],
                "success": False,
                "error": str(e)
            })
    
    # Summary
    print(f"\n{'=' * 80}")
    print("📊 TEST SUMMARY")
    print(f"{'=' * 80}")
    
    passed = sum(1 for r in results if r.get("success", False))
    total = len(results)
    
    for result in results:
        status = "✅ PASS" if result.get("success") else "❌ FAIL"
        test_name = result["test"]
        
        if "error" in result:
            print(f"{status} - {test_name}")
            print(f"    Error: {result['error']}")
        else:
            print(f"{status} - {test_name}")
            print(f"    Has content: {result.get('has_content', False)}")
            print(f"    Content length: {result.get('content_length', 0)} chars")
    
    print(f"\n🎯 RESULT: {passed}/{total} tests passed ({passed*100//total if total > 0 else 0}%)")
    print("=" * 80)
    
    return passed == total


if __name__ == "__main__":
    success = asyncio.run(test_product_search())
    sys.exit(0 if success else 1)
