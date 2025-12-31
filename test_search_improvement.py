#!/usr/bin/env python3
"""
Test script for improved user search logic
"""
import unidecode

def test_search_logic(query, users):
    """
    Test the improved search logic that requires ALL words to match
    """
    query_norm = unidecode.unidecode(query).lower()
    query_words = query_norm.split()
    
    print(f"\n🔍 Tìm kiếm: '{query}'")
    print(f"   Query words: {query_words}")
    print(f"   Number of words: {len(query_words)}")
    print("=" * 60)
    
    matches = []
    
    for user in users:
        name = user.get("name", "")
        email = user.get("email", "")
        name_norm = unidecode.unidecode(name).lower()
        email_norm = unidecode.unidecode(email).lower()
        name_tokens = name_norm.split()
        email_username = email_norm.split('@')[0]
        
        score = 0
        reason = []
        
        # Multi-word query - require ALL words to match
        if len(query_words) > 1:
            all_words_found = all(
                any(qword in token for token in name_tokens) or
                qword in email_username
                for qword in query_words
            )
            
            if not all_words_found:
                print(f"❌ SKIPPED: {name} - Not all words found")
                continue
            
            exact_word_matches = sum(1 for qword in query_words if qword in name_tokens)
            score += exact_word_matches * 8
            reason.append(f"exact_word_matches={exact_word_matches} (+{exact_word_matches*8})")
            
            if query_norm in name_norm:
                score += 15
                reason.append("phrase_match (+15)")
        else:
            # Single word query
            if query_norm == name_norm or query_norm == email_norm:
                score += 10
                reason.append("exact_match (+10)")
            
            if query_norm in name_norm:
                score += 5
                reason.append("contains_name (+5)")
            
            if query_norm in email_norm:
                score += 4
                reason.append("contains_email (+4)")
            
            if name_norm.startswith(query_norm):
                score += 3
                reason.append("starts_with (+3)")
            
            for token in name_tokens:
                if token == query_norm:
                    score += 6
                    reason.append("token_exact (+6)")
                elif token.startswith(query_norm):
                    score += 4
                    reason.append("token_starts (+4)")
                elif query_norm in token:
                    score += 2
                    reason.append("token_contains (+2)")
            
            if query_norm == email_username:
                score += 5
                reason.append("email_exact (+5)")
            elif query_norm in email_username:
                score += 3
                reason.append("email_contains (+3)")
        
        if score > 0:
            matches.append((score, name, reason))
            print(f"✅ MATCH: {name:30s} | Score: {score:3d} | Reasons: {', '.join(reason)}")
    
    # Sort by score
    matches.sort(key=lambda x: -x[0])
    
    print("\n" + "=" * 60)
    print(f"📊 KẾT QUẢ: Tìm thấy {len(matches)} người")
    if matches:
        print("\nTop 5:")
        for i, (score, name, reasons) in enumerate(matches[:5], 1):
            print(f"  {i}. {name} (score: {score})")


if __name__ == "__main__":
    # Test data
    test_users = [
        {"name": "Nguyễn Nhựt Duy", "email": "its4@oshima.vn"},
        {"name": "Trần Duy Khoa", "email": "mads@oshima.vn"},
        {"name": "Dương Thị Duy Mai", "email": "wsal10@oshima.vn"},
        {"name": "Bùi Phương Đại", "email": "sale@oshima.vn"},
        {"name": "Điệp Tú Hùng", "email": "whol3@oshima.vn"},
        {"name": "Dương Thị Thu Trang", "email": "eho-00249@oshima.vn"},
    ]
    
    # Test cases
    print("\n" + "🧪 TEST 1: Tìm 'duy' (1 từ) - Sẽ tìm thấy: Duy, Duy Khoa, Duy Mai")
    test_search_logic("duy", test_users)
    
    print("\n" + "🧪 TEST 2: Tìm 'duy khoa' (2 từ) - CHỈ tìm thấy: Duy Khoa")
    test_search_logic("duy khoa", test_users)
    
    print("\n" + "🧪 TEST 3: Tìm 'duy mai' (2 từ) - CHỈ tìm thấy: Duy Mai")
    test_search_logic("duy mai", test_users)
    
    print("\n" + "🧪 TEST 4: Tìm 'khoa' (1 từ) - Sẽ tìm thấy: Duy Khoa")
    test_search_logic("khoa", test_users)
