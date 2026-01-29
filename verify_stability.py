import subprocess
import time
import requests
import sys
import os
import signal

def run_iteration(i):
    print(f"--- Iteration {i+1}/10 ---")
    # Redirect output to prevent buffer filling, unless we want to debug
    process = subprocess.Popen(
        [sys.executable, "main.py"], 
        stdout=subprocess.PIPE, 
        stderr=subprocess.PIPE, 
        text=True
    )
    
    start_time = time.time()
    server_up = False
    
    # Poll for status
    while time.time() - start_time < 60: # 60 seconds timeout for startup (might be slow due to model loading)
        try:
            response = requests.get("http://localhost:5053/api/status")
            if response.status_code == 200:
                print("Server is up and running.")
                status_data = response.json()
                print(f"System Status: {status_data.get('status')}")
                server_up = True
                break
        except requests.exceptions.ConnectionError:
            time.sleep(2)
        except Exception as e:
            print(f"Error checking status: {e}")
            time.sleep(2)
            
    if not server_up:
        print("Server failed to start within timeout.")
        process.kill()
        stdout, stderr = process.communicate()
        print("STDOUT tail:")
        print('\n'.join(stdout.splitlines()[-20:]))
        print("STDERR tail:")
        print('\n'.join(stderr.splitlines()[-20:]))
        return False
        
    # Let it run for a bit to ensure stability
    time.sleep(5)
    
    # Stop server
    print("Stopping server...")
    process.terminate()
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        print("Server did not stop gracefully, killing...")
        process.kill()
        
    print(f"Iteration {i+1} completed successfully.")
    return True

def main():
    print("Starting Stability Check (10 Iterations)...")
    for i in range(10):
        success = run_iteration(i)
        if not success:
            print("Stability check failed.")
            sys.exit(1)
        time.sleep(2) # Cooldown between runs
        
    print("All 10 iterations completed successfully.")

if __name__ == "__main__":
    main()
