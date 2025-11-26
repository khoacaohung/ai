"""Kiểm tra user_id trong notes"""
import os
import sys
from data_layer_postgres import get_vectorstore

# Get vectorstore
vectorstore = get_vectorstore()

# Query tất cả notes (entry_type = "note")
try:
    results = vectorstore.get(
        where={"entry_type": "note"},
        include=["metadatas", "documents", "ids"],
        limit=5  # Lấy 5 notes mới nhất
    )
    
    print("=" * 70)
    print("📝 RECENT NOTES - USER_ID CHECK")
    print("=" * 70)
    
    if results and results.get("ids"):
        for i, doc_id in enumerate(results["ids"]):
            metadata = results["metadatas"][i] if i < len(results["metadatas"]) else {}
            content = results["documents"][i] if i < len(results["documents"]) else ""
            
            user_id = metadata.get("user_id", "❌ MISSING")
            fact_label = metadata.get("fact_label", "N/A")
            
            print(f"\n{i+1}. ID: {doc_id[:12]}...")
            print(f"   Content: {content[:60]}...")
            print(f"   User ID: {user_id}")
            print(f"   Fact Label: {fact_label}")
    else:
        print("\n⚠️ Không tìm thấy notes nào")
        
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()
