#!/usr/bin/env python3
# test_ui_connection.py
# Script để test kết nối giữa UI và API

import requests
import json
import time

API_URL = "http://localhost:8000"
UI_URL = "http://localhost:8001"

def check_api_server():
    """Check if API server is running"""
    print("=" * 60)
    print("🔍 Checking API Server")
    print("=" * 60)
    
    try:
        response = requests.get(f"{API_URL}/health", timeout=5)
        if response.ok:
            print("✅ API Server is running")
            print(f"   URL: {API_URL}")
            return True
        else:
            print(f"❌ API Server returned error: {response.status_code}")
            return False
    except requests.exceptions.ConnectionError:
        print("❌ Cannot connect to API Server")
        print(f"   URL: {API_URL}")
        print("   💡 Make sure to run: python api_server.py")
        return False
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def check_ui_server():
    """Check if UI server is running"""
    print("\n" + "=" * 60)
    print("🔍 Checking UI Server")
    print("=" * 60)
    
    try:
        response = requests.get(UI_URL, timeout=5)
        if response.ok or response.status_code == 404:  # Chainlit might return 404 for root
            print("✅ UI Server is running")
            print(f"   URL: {UI_URL}")
            return True
        else:
            print(f"⚠️  UI Server returned: {response.status_code}")
            return True  # Still consider it running
    except requests.exceptions.ConnectionError:
        print("❌ Cannot connect to UI Server")
        print(f"   URL: {UI_URL}")
        print("   💡 Make sure to run: chainlit run ui_chainlit.py --port 8001")
        return False
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def test_ui_to_api_flow():
    """Test the complete flow from UI perspective"""
    print("\n" + "=" * 60)
    print("🔄 Testing UI → API Flow")
    print("=" * 60)
    
    # Simulate what UI does
    payload = {
        "message": "Test connection from UI",
        "session_id": "test_ui_connection",
        "user_email": "test@example.com",
        "stream": True,
        "mode": "AGENT",
        "history": []
    }
    
    print("📤 Simulating UI request to API...")
    print(f"   Endpoint: {API_URL}/chat")
    print(f"   Stream: {payload['stream']}")
    
    try:
        start_time = time.time()
        
        with requests.post(
            f"{API_URL}/chat",
            json=payload,
            stream=True,
            timeout=30
        ) as response:
            
            if not response.ok:
                print(f"❌ Request failed: {response.status_code}")
                return False
            
            print("✅ Streaming started")
            print("📥 Response tokens: ", end="", flush=True)
            
            token_count = 0
            for line in response.iter_lines(decode_unicode=True):
                if not line or not line.startswith("data: "):
                    continue
                
                try:
                    data = json.loads(line[6:])
                    if data.get("token"):
                        print(".", end="", flush=True)
                        token_count += 1
                    
                    if data.get("done"):
                        break
                except:
                    continue
        
        elapsed = time.time() - start_time
        print(f"\n✅ Flow completed in {elapsed:.2f}s")
        print(f"📊 Tokens received: {token_count}")
        return True
    
    except Exception as e:
        print(f"\n❌ Error: {e}")
        return False

def main():
    print("\n")
    print("╔" + "═" * 58 + "╗")
    print("║" + " " * 12 + "🔗 UI-API CONNECTION TEST" + " " * 17 + "║")
    print("╚" + "═" * 58 + "╝")
    print("\n")
    
    api_ok = check_api_server()
    ui_ok = check_ui_server()
    
    if api_ok and ui_ok:
        flow_ok = test_ui_to_api_flow()
    else:
        flow_ok = False
    
    # Summary
    print("\n" + "=" * 60)
    print("📊 SUMMARY")
    print("=" * 60)
    
    print(f"{'✅' if api_ok else '❌'} API Server (port 8000)")
    print(f"{'✅' if ui_ok else '❌'} UI Server (port 8001)")
    print(f"{'✅' if flow_ok else '❌'} UI → API Flow")
    
    print("-" * 60)
    
    if api_ok and ui_ok and flow_ok:
        print("🎉 All systems operational!")
        print("\n💡 You can now open http://localhost:8001 in your browser")
    else:
        print("⚠️  Some systems are not ready")
        if not api_ok:
            print("\n📝 To start API server:")
            print("   python api_server.py")
        if not ui_ok:
            print("\n📝 To start UI server:")
            print("   chainlit run ui_chainlit.py --port 8001")
    
    print("=" * 60)
    print("\n")

if __name__ == "__main__":
    main()

