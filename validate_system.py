import requests
import time
import sys

BASE_URL = "http://localhost:5050"

def wait_for_server(timeout=300):
    start_time = time.time()
    print(f"⏳ Waiting for server up to {timeout} seconds...")
    while time.time() - start_time < timeout:
        try:
            resp = requests.get(f"{BASE_URL}/api/health", timeout=2)
            if resp.status_code == 200:
                print("✅ Server is up!")
                return True
        except requests.exceptions.ConnectionError:
            pass
        except Exception as e:
            pass # Suppress other errors to avoid spam
        
        # Print a dot every 5 seconds to show liveness
        if int(time.time() - start_time) % 5 == 0:
            sys.stdout.write(".")
            sys.stdout.flush()
        
        time.sleep(2)
    print("\n❌ Server timed out.")
    return False

def validate_system():
    print("🚀 Starting System Validation...")
    
    # 1. Check Health
    if not wait_for_server():
        sys.exit(1)

    # 2. Trigger Validation Endpoint
    print("\n🔍 Triggering Validation/Calibration...")
    try:
        resp = requests.get(f"{BASE_URL}/api/validate", timeout=60)
        if resp.status_code == 200:
            print("✅ Validation request successful.")
            print("Response:", resp.json())
        else:
            print(f"⚠️ Validation request returned status {resp.status_code}")
            print("Response:", resp.text)
    except Exception as e:
        print(f"❌ Validation request failed: {e}")

    # 3. Check Energy History (Data Loading)
    print("\n📊 Checking Energy History Data...")
    try:
        resp = requests.get(f"{BASE_URL}/api/energy_history?days=1", timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            if data.get('demand') and len(data['demand']) > 0:
                print(f"✅ Energy history loaded. {len(data['demand'])} data points found.")
            else:
                print("⚠️ Energy history response valid but empty data.")
        else:
            print(f"❌ Energy history request failed with status {resp.status_code}")
    except Exception as e:
        print(f"❌ Energy history check failed: {e}")

    # 4. Check RL Status
    print("\n🤖 Checking RL Agent Status...")
    try:
        resp = requests.get(f"{BASE_URL}/api/rl/status", timeout=5)
        if resp.status_code == 200:
            print("✅ RL Status:", resp.json())
        else:
            print(f"⚠️ RL Status check failed: {resp.status_code}")
    except Exception as e:
        print(f"❌ RL Status check failed: {e}")

if __name__ == "__main__":
    validate_system()
