import subprocess
import time
import requests
import sys
import os

def run_iteration(i):
    print(f"\n========== CYCLE {i+1}/10 ==========")
    
    # 1. Run Model Validation & Plot Generation
    print(f"[Cycle {i+1}] Running Model Validation & Plotting...")
    val_cmd = [sys.executable, "9_tests/8_test_scripts/validate_model_performance.py"]
    val_proc = subprocess.run(val_cmd, capture_output=True, text=True)
    
    if val_proc.returncode != 0:
        print(f"❌ Validation failed in cycle {i+1}")
        print(val_proc.stderr)
        return False
    else:
        print(f"✅ Validation passed.")
        # Check if plot was mentioned in output
        if "Generated correlation_plot.pdf" in val_proc.stdout:
             print("✅ Correlation plot generated.")
        else:
             print("⚠️ Correlation plot confirmation missing in output.")

    # 2. Run System Stability (Start/Stop Main App)
    print(f"[Cycle {i+1}] Verifying System Stability (Start/Stop)...")
    server_proc = subprocess.Popen(
        [sys.executable, "main.py"], 
        stdout=subprocess.PIPE, 
        stderr=subprocess.PIPE, 
        text=True
    )
    
    start_time = time.time()
    server_up = False
    
    # Poll for status
    while time.time() - start_time < 60:
        try:
            response = requests.get("http://localhost:5053/api/status") 
            if response.status_code == 200:
                status = response.json().get('status')
                print(f"✅ Server is UP. Status: {status}")
                if status == "error":
                     print("❌ Server reports error status!")
                     server_up = False
                     break
                server_up = True
                break
        except:
            time.sleep(2)
            
    if not server_up:
        print("❌ Server failed to start or is unresponsive.")
        server_proc.kill()
        stdout, stderr = server_proc.communicate()
        print("STDOUT:", stdout[-500:])
        print("STDERR:", stderr[-500:])
        return False
        
    # Let it run briefly to check for crash after start
    time.sleep(5)
    if server_proc.poll() is not None:
         print("❌ Server crashed shortly after start.")
         return False
    
    # Shutdown
    print(f"[Cycle {i+1}] Shutting down server...")
    server_proc.terminate()
    try:
        server_proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        print("⚠️ Force killing server...")
        server_proc.kill()
        
    print(f"✅ Cycle {i+1} Completed Successfully.")
    return True

def main():
    import argparse
    parser = argparse.ArgumentParser(description="ECO-AIMS HEI Full Cycle Verification")
    parser.add_argument("--cycles", type=int, default=10, help="Number of validation cycles to run")
    args = parser.parse_args()

    cycles = args.cycles
    print(f"🚀 Starting {cycles}-Cycle Full Validation Suite")
    print("Tasks per cycle:")
    print("1. validate_model_performance.py (Model Logic & Plotting)")
    print("2. main.py (System Startup, Health Check, Shutdown)")
    
    start_total = time.time()
    for i in range(cycles):
        if not run_iteration(i):
            print("\n❌ Suite Failed.")
            sys.exit(1)
        time.sleep(1)
        
    duration = time.time() - start_total
    print(f"\n🎉 ALL {cycles} CYCLES COMPLETED SUCCESSFULLY! System is Stable.")
    print(f"Total time: {duration:.2f} seconds")

if __name__ == "__main__":
    main()
