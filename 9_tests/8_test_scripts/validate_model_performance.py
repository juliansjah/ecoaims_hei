"""
Script validasi manual untuk akurasi model.
"""
import sys
import importlib.util
from pathlib import Path

# --- MAGIC IMPORT FIXER (Copied from ecoaims_adv_3.py) ---
BASE_DIR = Path(__file__).resolve().parent.parent.parent
# Adjust if BASE_DIR is not pointing to 'ecoaims_hei' root
if BASE_DIR.name != 'ecoaims_hei':
    # Try to find ecoaims_hei in parents
    for p in BASE_DIR.parents:
        if p.name == 'ecoaims_hei':
            BASE_DIR = p
            break

sys.path.append(str(BASE_DIR))

PACKAGE_MAPPING = {
    "core": "1_core",
    "utils": "4_utils",
    "hardware_integration": "5_hardware_integration",
    "optimization": "6_optimization",
    "monitoring": "7_monitoring",
    "visualization": "8_visualization"
}

def register_package(name, folder_name):
    folder_path = BASE_DIR / folder_name
    if not folder_path.exists():
        if (BASE_DIR / name).exists():
            folder_path = BASE_DIR / name
        else:
            return

    if name in sys.modules:
        return

    init_path = folder_path / "__init__.py"
    if init_path.exists():
        spec = importlib.util.spec_from_file_location(name, str(init_path))
        if spec and spec.loader:
            module = importlib.util.module_from_spec(spec)
            sys.modules[name] = module
            spec.loader.exec_module(module)

for pkg_name, folder in PACKAGE_MAPPING.items():
    register_package(pkg_name, folder)
# --- END MAGIC IMPORT FIXER ---

from core.models.management import ModelManager
from core.config import EcoAimsConfig
import pandas as pd
from utils.validation import compute_error_metrics
from visualization.plots import plot_validation_results, plot_correlation
from visualization.exporters import export_validation_report

def main():
    config = EcoAimsConfig() # Load config utama
    model_manager = ModelManager(config)

    # Load data validasi menggunakan loader pusat
    from core.models.data_loader import load_historical_energy_data
    
    print("Loading historical data for validation...")
    df_val = load_historical_energy_data(config, days=30) # Ambil 30 hari terakhir
    
    if df_val.empty:
        print("❌ Error: Gagal memuat data validasi.")
        return

    # Ambil kolom aktual
    actual_demand = df_val['demand'].values
    actual_ghi = df_val['ghi'].values
    actual_t_out = df_val['t_outdoor'].values

    # Lakukan prediksi
    # Ambil window terakhir dari data historis untuk input prediksi
    # (Anda perlu menyesuaikan ini tergantung pada lookback window Anda)
    lookback_window = 24 # Misalnya
    
    # Logic yang benar: 
    # Kita butuh input data [T-24 : T] untuk memprediksi [T : T+24]
    # Dan membandingkannya dengan Actual [T : T+24]
    
    # Ambil titik potong T = 24 jam sebelum akhir data
    T_index = -24
    
    # Input: 24 jam sebelum T
    input_data = df_val.iloc[T_index-lookback_window : T_index]
    
    # Actual Target: 24 jam terakhir (dari T sampai selesai)
    actual_target_demand = df_val['demand'].iloc[T_index:].values
    actual_target_ghi = df_val['ghi'].iloc[T_index:].values
    actual_target_t_out = df_val['t_outdoor'].iloc[T_index:].values

    if len(input_data) < lookback_window or len(actual_target_demand) < 24:
        print("⚠️ Data tidak cukup untuk validasi sliding window.")
        return

    print(f"Predicting based on data from {input_data.index.min()} to {input_data.index.max()}")
    print(f"Comparing with actual data from {df_val.index[T_index]}")

    demand_pred, ghi_pred, t_out_pred = model_manager.predict(input_data)

    # Hitung metrik
    metrics_demand = compute_error_metrics(actual_target_demand, demand_pred) 
    metrics_ghi = compute_error_metrics(actual_target_ghi, ghi_pred)
    metrics_t_out = compute_error_metrics(actual_target_t_out, t_out_pred)

    print("--- Metrik Prediksi Demand ---")
    print(metrics_demand)
    print("\n--- Metrik Prediksi GHI ---")
    print(metrics_ghi)
    print("\n--- Metrik Prediksi T_Outdoor ---")
    print(metrics_t_out)

    # Plot dan Export (opsional)
    plot_validation_results(actual_target_demand, demand_pred, title="Validasi Demand")

    # Plot Korelasi: Temperature vs Estimated Energy
    # Menggunakan actual_target_t_out (Suhu Luar) dan demand_pred (Estimasi Energi)
    plot_correlation(
        x=actual_target_t_out,
        y=demand_pred,
        x_label="Temperature (°C)",
        y_label="Estimated Energy (kWh)",
        title="Correlation: Temperature vs Estimated Energy",
        save_path="correlation_plot.pdf"
    )
    print("Generated correlation_plot.pdf")

    export_validation_report(actual_target_demand, demand_pred, metrics_demand, prefix="validation_demand")

if __name__ == "__main__":
    main()