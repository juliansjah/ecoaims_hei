"""
Script Backtesting untuk ECO-AIMS HEI.

Menjalankan simulasi retrospektif dari sistem keseluruhan (fetch data -> predict -> optimize -> log metrics)
menggunakan data historis untuk mengevaluasi performa sistem seolah-olah berjalan di masa lalu.
"""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from datetime import datetime, timedelta
import sys
import os
from collections import deque

# --- Setup Path ---
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

import importlib.util
from pathlib import Path

# --- MAGIC IMPORT FIXER ---
# Maps standard package names to the existing numbered directories
PACKAGE_MAPPING = {
    "core": "1. core",
    "utils": "4. utils",
    "hardware_integration": "5. hardware_integration",
    "optimization": "6. optimization",
    "monitoring": "7. monitoring",
    "visualization": "8. visualization"
}

BASE_DIR = Path(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

def register_package(name, folder_name):
    folder_path = BASE_DIR / folder_name
    if not folder_path.exists():
        # Fallback if directories were renamed
        if (BASE_DIR / name).exists():
            folder_path = BASE_DIR / name
        else:
             return

    # Check if already imported
    if name in sys.modules:
        return

    # Create a module spec
    init_path = folder_path / "__init__.py"
    if init_path.exists():
        spec = importlib.util.spec_from_file_location(name, str(init_path))
        if spec and spec.loader:
            module = importlib.util.module_from_spec(spec)
            sys.modules[name] = module
            spec.loader.exec_module(module)

# Register all packages
for pkg_name, folder in PACKAGE_MAPPING.items():
    register_package(pkg_name, folder)
# --- END MAGIC IMPORT FIXER ---

# --- Impor dari modul utama ---
from core.config import EcoAimsConfig
from core.services import EnergyForecaster, OptimizerService
from core.models.management import ModelManager
from optimization.ga_mpc_optimizer import GAMPCOptimizer
from optimization.hvac_optimizer import HVACOptimizer
from utils.validation import compute_error_metrics
from utils.safety_monitor import SafetyMonitor
from visualization.plots import plot_timeseries
from visualization.exporters import export_csv_summary
from core.models.data_loader import load_historical_energy_data

def run_backtesting(config, start_date_str, end_date_str, forecast_horizon=24):
    """
    Menjalankan proses backtesting dari start_date hingga end_date.

    Args:
        config (EcoAimsConfig): Instance konfigurasi.
        start_date_str (str): Tanggal mulai dalam format 'YYYY-MM-DD'.
        end_date_str (str): Tanggal selesai dalam format 'YYYY-MM-DD'.
        forecast_horizon (int): Horizon untuk prediksi dan optimasi (default 24 jam).
    """
    print(f"🚀 Memulai Backtesting dari {start_date_str} hingga {end_date_str}")
    print(f"⏱️  Horizon: {forecast_horizon} jam\n")

    try:
        print("📊 Memuat data historis menggunakan loader pusat...")
        df_hist = load_historical_energy_data(config, days=None) # Load all data available
        
        if df_hist.empty:
            print("❌ Gagal memuat data historis.")
            return

        # Ensure datetime index
        if 'datetime' in df_hist.columns:
            df_hist['datetime'] = pd.to_datetime(df_hist['datetime'])
            df_hist.set_index('datetime', inplace=True)
            df_hist.sort_index(inplace=True)
        
        # Filter by date range
        start_date = pd.Timestamp(start_date_str)
        end_date = pd.Timestamp(end_date_str)
        
        df_hist = df_hist[(df_hist.index >= start_date) & (df_hist.index <= end_date)]
        
        if df_hist.empty:
             print(f"❌ Tidak ada data dalam rentang tanggal {start_date_str} - {end_date_str}")
             return
             
    except Exception as e:
        print(f"❌ Error loading data: {e}")
        return

    # Filter data berdasarkan rentang tanggal
    df_filtered = df_hist # Already filtered

    print(f"📈 Data tersedia dari {df_filtered.index.min()} hingga {df_filtered.index.max()}")
    print(f"📦 Jumlah titik data: {len(df_filtered)}\n")

    # --- Inisialisasi Komponen untuk Backtesting ---
    # Model Manager (untuk prediksi)
    model_manager = ModelManager(config)
    # Forecaster Service
    forecaster = EnergyForecaster(config)
    # Optimizer Service
    optimizer = OptimizerService(config)

    # Buffer untuk menyimpan hasil backtesting
    results_log = []

    # Asumsikan kita ingin optimasi setiap jam berdasarkan data historis 1 jam sebelumnya
    # dan forecast 24 jam ke depan
    rolling_window_hours = 24 # Jendela data historis yang digunakan untuk forecasting

    # Iterasi melalui data historis
    for current_time in df_filtered.index:
        print(f"🔄 Proses simulasi pada: {current_time.strftime('%Y-%m-%d %H:%M:%S')}")

        # 1. Ambil data historis terbaru untuk prediksi (window)
        # Data yang digunakan untuk forecasting adalah data sebelum current_time
        window_start = current_time - pd.Timedelta(hours=rolling_window_hours)
        df_window = df_filtered.loc[window_start:current_time].copy()

        if len(df_window) < rolling_window_hours:
             print(f"   ⚠️  Data window tidak cukup ({len(df_window)} < {rolling_window_hours}), dilewati.")
             continue # Lewati jika data tidak cukup

        # 2. Lakukan Prediksi (dengan model atau fallback)
        try:
            demand_pred, ghi_pred, t_out_pred = forecaster.predict(df_window)
            # Ambil nilai prediksi untuk 1 jam ke depan (indeks 0)
            current_demand_pred = demand_pred[0]
            current_ghi_pred = ghi_pred[0]
            current_t_out_pred = t_out_pred[0]
        except Exception as e:
            print(f"   ❌ Gagal melakukan prediksi: {e}")
            continue # Lewati iterasi jika prediksi gagal

        # 3. Validasi dengan data aktual (jika ada)
        next_hour = current_time + pd.Timedelta(hours=1)
        actual_vals = {}
        if next_hour in df_filtered.index:
            actual_vals['demand'] = df_filtered.loc[next_hour, 'demand']
            actual_vals['ghi'] = df_filtered.loc[next_hour, 'ghi']
            actual_vals['t_outdoor'] = df_filtered.loc[next_hour, 't_outdoor']
        
        # 4. Optimasi (Mockup Logic for now, mirroring EcoAimsController)
        if optimizer and getattr(optimizer, 'enabled', True):
            # Prepare forecast data for optimizer
            # Assuming optimizer expects a dictionary
            # Note: GHI is in W/m2, PV calc might need adjustment
            
            weather_forecast = {
                't_outdoor': t_out_pred,
                'ghi': ghi_pred
            }
            
            # Simple PV forecast estimate
            pv_forecast = [g * 0.0001 * 10.0 for g in ghi_pred]
            
            try:
                # Assuming optimize_energy_mix exists and takes weather and pv
                opt_result = optimizer.optimize_energy_mix(weather_forecast, pv_forecast)
                status = opt_result.get('status', 'unknown')
            except Exception as e:
                status = f"error: {e}"
        else:
            status = "optimizer_disabled"

        # Log Result
        log_entry = {
            'timestamp': current_time,
            'pred_demand': current_demand_pred,
            'pred_ghi': current_ghi_pred,
            'pred_t_out': current_t_out_pred,
            'opt_status': status
        }
        if actual_vals:
            log_entry.update({
                'actual_demand': actual_vals['demand'],
                'actual_ghi': actual_vals['ghi'] if 'ghi' in actual_vals else 0,
                'error_demand': abs(current_demand_pred - actual_vals['demand'])
            })
        
        results_log.append(log_entry)
        
    print("\n✅ Backtesting Selesai.")
    if results_log:
        df_res = pd.DataFrame(results_log)
        print(df_res.head())
        print(f"Mean Demand Error: {df_res['error_demand'].mean() if 'error_demand' in df_res else 'N/A'}")

if __name__ == "__main__":
    try:
        config = EcoAimsConfig()
        print("Running backtesting demo...")
        # Use a short period that likely exists in D_2006_2024.csv (2006-2024)
        # Running for 7 days to simulate a full week logic
        run_backtesting(config, "2024-01-01", "2024-01-08", forecast_horizon=24)
    except KeyboardInterrupt:
        print("\nBacktesting interrupted.")
    except Exception as e:
        print(f"An error occurred: {e}")
        import traceback
        traceback.print_exc()
