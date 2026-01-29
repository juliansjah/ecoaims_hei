import requests
import time
import sys

BASE_URL = "http://localhost:5053"

def test_endpoint(endpoint):
    url = f"{BASE_URL}{endpoint}"
    try:
        print(f"Testing {url}...")
        response = requests.get(url, timeout=10)
        print(f"Status Code: {response.status_code}")
        try:
            print(f"Response: {response.json()}")
        except:
            print(f"Response (text): {response.text[:200]}")
        
        if response.status_code == 200:
            return True
        else:
            return False
    except Exception as e:
        print(f"Error testing {url}: {e}")
        return False

def main():
    print("Waiting for server to be ready...")
    # Wait for up to 60 seconds
    for i in range(12):
        if test_endpoint("/api/status"):
            print("Server is ready!")
            break
        time.sleep(5)
    else:
        print("Server did not become ready in time.")
        # Try root endpoint anyway
        test_endpoint("/")
        return

    print("\n--- Verifying Endpoints ---")
    
    print("\n1. Root Endpoint (/)")
    test_endpoint("/")
    
    print("\n2. Status Endpoint (/api/status)")
    test_endpoint("/api/status")
    
    print("\n3. Optimization Endpoint (/api/optimization)")
    # This might take longer or return different status depending on system state
    test_endpoint("/api/optimization")

if __name__ == "__main__":
    main()
