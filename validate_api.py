
import requests
import sys
import time
import json

def check_api(port=5052):
    base_url = f"http://localhost:{port}"
    print(f"🔍 Checking API at {base_url}...")
    
    endpoints = [
        ("/", "Health Check"),
        ("/api/status", "System Status"),
        ("/api/optimization", "Optimization Results")
    ]
    
    all_ok = True
    
    for endpoint, desc in endpoints:
        url = f"{base_url}{endpoint}"
        try:
            response = requests.get(url, timeout=5)
            if response.status_code == 200:
                print(f"✅ [OK] {desc} ({endpoint}): {response.status_code}")
                # Try to parse JSON if applicable
                if "application/json" in response.headers.get("Content-Type", ""):
                    try:
                        data = response.json()
                        print(f"   Response keys: {list(data.keys())}")
                    except:
                        pass
            else:
                print(f"⚠️ [WARN] {desc} ({endpoint}): {response.status_code}")
                all_ok = False
        except requests.exceptions.ConnectionError:
            print(f"❌ [FAIL] {desc} ({endpoint}): Connection Refused")
            all_ok = False
        except Exception as e:
            print(f"❌ [FAIL] {desc} ({endpoint}): {e}")
            all_ok = False
            
    if all_ok:
        print("\n🎉 API Validation Passed! Server is responsive.")
        sys.exit(0)
    else:
        print("\n⚠️ API Validation Failed. Check server logs.")
        sys.exit(1)

if __name__ == "__main__":
    port = 5052
    if len(sys.argv) > 1:
        port = int(sys.argv[1])
    check_api(port)
