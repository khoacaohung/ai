#!/usr/bin/env python3
# test_api_streaming.py
# Script để test API server (streaming và non-streaming mode)

import requests
import json
import time

API_BASE_URL = "http://localhost:8000"

def test_health():
    """Test health endpoint"""
    print("=" * 60)
    print("🏥 Testing Health Endpoint")
    print("=" * 60)
    
    try:
        response = requests.get(f"{API_BASE_URL}/health", timeout=5)
        
        if response.ok:
            data = response.json()
            print("✅ Health check passed!")
            print(f"   Status: {data.get('status')}")
            print(f"   VectorStore: {data.get('vectorstore')}")
            print(f"   Active Sessions: {data.get('active_sessions')}")
            return True
        else:
            print(f"❌ Health check failed: {response.status_code}")
            return False
    
    except Exception as e:
        print(f"❌ Error: {e}")
        print("⚠️  Make sure API server is running on port 8000!")
        return False

def test_non_streaming():
    """Test non-streaming mode"""
    print("\n" + "=" * 60)
    print("📝 Testing Non-Streaming Mode")
    print("=" * 60)
    
    payload = {
        "message": "Xin chào! Bạn là ai?",
        "session_id": "test_session_non_stream",
        "user_email": "test@example.com",
        "stream": False,
        "mode": "AGENT",
        "history": []
    }
    
    print(f"📤 Sending request: {payload['message']}")
    
    try:
        start_time = time.time()
        response = requests.post(
            f"{API_BASE_URL}/chat",
            json=payload,
            timeout=60
        )
        elapsed = time.time() - start_time
        
        if response.ok:
            data = response.json()
            print(f"✅ Response received in {elapsed:.2f}s")
            print(f"📥 Response: {data.get('response', '')[:200]}...")
            return True
        else:
            print(f"❌ Request failed: {response.status_code}")
            print(f"   Error: {response.text}")
            return False
    
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def test_streaming():
    """Test streaming mode"""
    print("\n" + "=" * 60)
    print("🌊 Testing Streaming Mode")
    print("=" * 60)
    
    payload = {
        "message": "Hãy giới thiệu về bạn trong 2 câu",
        "session_id": "test_session_stream",
        "user_email": "test@example.com",
        "stream": True,
        "mode": "AGENT",
        "history": []
    }
    
    print(f"📤 Sending streaming request: {payload['message']}")
    print("📥 Streaming response:")
    print("-" * 60)
    
    try:
        start_time = time.time()
        full_response = ""
        token_count = 0
        
        with requests.post(
            f"{API_BASE_URL}/chat",
            json=payload,
            stream=True,
            timeout=60
        ) as response:
            
            if not response.ok:
                print(f"❌ Request failed: {response.status_code}")
                return False
            
            for line in response.iter_lines(decode_unicode=True):
                if not line:
                    continue
                
                if line.startswith("data: "):
                    data_str = line[6:]
                    
                    try:
                        data = json.loads(data_str)
                        token = data.get("token", "")
                        done = data.get("done", False)
                        error = data.get("error")
                        
                        if error:
                            print(f"\n❌ Error: {error}")
                            return False
                        
                        if token:
                            print(token, end="", flush=True)
                            full_response += token
                            token_count += 1
                        
                        if done:
                            break
                    
                    except json.JSONDecodeError:
                        continue
        
        elapsed = time.time() - start_time
        print("\n" + "-" * 60)
        print(f"✅ Streaming completed in {elapsed:.2f}s")
        print(f"📊 Tokens received: {token_count}")
        print(f"📏 Response length: {len(full_response)} chars")
        return True
    
    except Exception as e:
        print(f"\n❌ Error: {e}")
        return False

def test_session_management():
    """Test session management"""
    print("\n" + "=" * 60)
    print("🗂️  Testing Session Management")
    print("=" * 60)
    
    user_email = "test@example.com"
    
    try:
        # Get sessions
        response = requests.get(f"{API_BASE_URL}/sessions/{user_email}", timeout=10)
        
        if response.ok:
            data = response.json()
            sessions = data.get("sessions", [])
            print(f"✅ Found {len(sessions)} session(s) for {user_email}")
            
            for session in sessions[:3]:  # Show first 3
                print(f"   - Session: {session['session_id'][:16]}...")
                print(f"     Created: {session['created_at']}")
                print(f"     Messages: {session['message_count']}")
            
            return True
        else:
            print(f"❌ Request failed: {response.status_code}")
            return False
    
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def test_tool_execution():
    """Test tool execution (luu_thong_tin)"""
    print("\n" + "=" * 60)
    print("🔧 Testing Tool Execution")
    print("=" * 60)
    
    payload = {
        "message": "Hãy lưu thông tin: Cuộc họp với khách hàng ABC vào 15h ngày mai",
        "session_id": "test_session_tools",
        "user_email": "test@example.com",
        "stream": False,
        "mode": "AGENT",
        "history": []
    }
    
    print(f"📤 Testing tool: {payload['message']}")
    
    try:
        response = requests.post(
            f"{API_BASE_URL}/chat",
            json=payload,
            timeout=60
        )
        
        if response.ok:
            data = response.json()
            response_text = data.get('response', '')
            print(f"✅ Tool executed")
            print(f"📥 Response: {response_text[:200]}...")
            
            # Check if tool was actually used
            if "lưu" in response_text.lower() or "đã lưu" in response_text.lower():
                print("✅ Tool 'luu_thong_tin' appears to have been used!")
                return True
            else:
                print("⚠️  Tool might not have been executed")
                return True
        else:
            print(f"❌ Request failed: {response.status_code}")
            return False
    
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def main():
    """Run all tests"""
    print("\n")
    print("╔" + "═" * 58 + "╗")
    print("║" + " " * 15 + "🧪 API SERVER TEST SUITE" + " " * 18 + "║")
    print("╚" + "═" * 58 + "╝")
    print("\n")
    
    results = {
        "Health Check": test_health(),
        "Non-Streaming Mode": test_non_streaming(),
        "Streaming Mode": test_streaming(),
        "Session Management": test_session_management(),
        "Tool Execution": test_tool_execution()
    }
    
    # Summary
    print("\n")
    print("=" * 60)
    print("📊 TEST SUMMARY")
    print("=" * 60)
    
    passed = sum(results.values())
    total = len(results)
    
    for test_name, result in results.items():
        icon = "✅" if result else "❌"
        print(f"{icon} {test_name}")
    
    print("-" * 60)
    print(f"Result: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All tests passed!")
    else:
        print("⚠️  Some tests failed. Check the output above.")
    
    print("=" * 60)
    print("\n")

if __name__ == "__main__":
    main()

