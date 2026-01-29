
import joblib
import sys
from pathlib import Path
import traceback

# inspect_scaler.py is in ecoaims_hei root
BASE_DIR = Path(__file__).resolve().parent
sys.path.append(str(BASE_DIR))

# Path based on logs: /.../ecoaims_hei/models/scaler.pkl
scaler_path = BASE_DIR / "models/scaler.pkl"

print(f"Inspecting {scaler_path}...")

if not scaler_path.exists():
    print(f"Error: {scaler_path} does not exist!")
    # Check if it is in core/models?
    alt_path = BASE_DIR / "1. core/models/scaler.pkl" # unlikely based on logs
    if alt_path.exists():
        print(f"Found at {alt_path}")
        scaler_path = alt_path
    else:
        sys.exit(1)

try:
    obj = joblib.load(scaler_path)
    print(f"Type of loaded object: {type(obj)}")
    # print(f"Content: {obj}") # Might be too large
    
    if hasattr(obj, 'scaler_X'):
        print("Object has 'scaler_X' attribute.")
        print(f"Type of scaler_X: {type(obj.scaler_X)}")
    else:
        print("Object does NOT have 'scaler_X' attribute.")

    if hasattr(obj, 'scaler_y'):
        print("Object has 'scaler_y' attribute.")
        
    # Check if it's a DataPreprocessor instance
    if 'DataPreprocessor' in str(type(obj)):
        print("It is a DataPreprocessor instance!")
        
except Exception as e:
    print(f"Error loading scaler: {e}")
    traceback.print_exc()
