"""
Script validasi manual untuk hasil optimasi dari ECO-AIMS HEI.

Menilai efektivitas skema optimasi (HVAC, Campuran Energi) terhadap data historis
atau skenario simulasi.
"""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from datetime import datetime, timedelta
import sys
import os

# --- Setup Path ---
# Pastikan skrip ini bisa menemukan modul-modul utama Anda
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

# --- Impor dari modul utama ---
from core.config import EcoAimsConfig
from core.services import OptimizerService, EnergyForecaster
from optimization.ga_mpc_optimizer import GAMPCOptimizer
from optimization.hvac_optimizer import HVACOptimizer
from optimization.multi_objective_opt import MultiObjectiveOptimizer
from utils.validation import compute_error_metrics
from utils.safety_monitor import SafetyMonitor
from visualization.plots import plot_hvac_schedule, plot_energy_mix
from visualization.exporters import export_csv_summary

def simulate_energy_balance(demand_schedule, supply_pv_schedule, hvac_power_schedule, battery_capacity_kwh, battery_max_power_kw):
    """
    Simulasi sederhana keseimbangan energi dan status baterai.

    Args:
        demand_schedule (list): Beban total (termasuk HVAC).
        supply_pv_schedule (list): Pasokan dari PV.
        hvac_power_schedule (list): Konsumsi daya HVAC.
        battery_capacity_kwh (float): Kapasitas baterai.
        battery_max_power_kw (float): Daya maksimum charge/discharge baterai.

    Returns:
        dict: Histori SOC baterai, penggunaan grid, aliran baterai.
    """
    soc_history = [battery_capacity_kwh * 0.5] # Mulai dari 50% SOC
    grid_usage_history = []
    battery_flow_history = [] # Positif = discharge, Negatif = charge

    for i in range(len(demand_schedule)):
        net_demand = demand_schedule[i] + hvac_power_schedule[i] # Beban total
        pv_supply = supply_pv_schedule[i]

        # Hitung surplus/defisit
        energy_gap = pv_supply - net_demand

        # Ambil batas kapasitas baterai
        current_soc = soc_history[-1]
        max_discharge = min(battery_max_power_kw, current_soc) # Tidak bisa discharge lebih dari kapasitas
        max_charge = min(battery_max_power_kw, battery_capacity_kwh - current_soc) # Tidak bisa charge lebih dari kapasitas

        # Aliran baterai
        if energy_gap > 0: # Surplus
            # Charge baterai, sisanya ke grid (jika ada)
            batt_flow = -min(energy_gap, max_charge) # Negatif untuk charging
        elif energy_gap < 0: # Defisit
            # Discharge baterai, sisanya dari grid
            batt_flow = min(-energy_gap, max_discharge) # Positif untuk discharging
        else: # Seimbang
            batt_flow = 0.0

        # Update SOC
        new_soc = current_soc + (-batt_flow) # -batt_flow karena charging negatif
        soc_history.append(new_soc)

        # Hitung penggunaan grid
        grid_use = max(0, net_demand - pv_supply - batt_flow) # Pastikan tidak negatif
        grid_usage_history.append(grid_use)
        battery_flow_history.append(batt_flow)

    # Hapus SOC awal agar panjangnya sesuai
    soc_history.pop(0)
    return {
        'soc_history': soc_history,
        'grid_usage_history': grid_usage_history,
        'battery_flow_history': battery_flow_history
    }

def validate_hvac_optimization(config, historical_data_path):
    """
    Validasi hasil optimasi HVAC terhadap data historis.

    Args:
        config (EcoAimsConfig): Instance konfigurasi.
        historical_data_path (str): Path ke file data historis (demand, t_out, t_zone, q_hvac).
    """
    print("--- Validasi Optimasi HVAC ---")
    try:
        df_hist = pd.read_csv(historical_data_path)
        df_hist['datetime'] = pd.to_datetime(df_hist['datetime'])
        # Asumsikan kolom: datetime, demand, ghi, t_outdoor, t_zone_measured, q_hvac_measured
    except FileNotFoundError:
        print(f"❌ File data historis '{historical_data_path}' tidak ditemukan.")
        return

    # Ambil forecast untuk periode yang sama (ini simulasi, dalam praktiknya forecast diambil sebelum waktunya)
    # Untuk validasi, kita bisa menggunakan nilai historis sebagai "forecast" yang sempurna
    # atau menambahkan noise untuk simulasi realistis
    t_out_historical = df_hist['t_outdoor'].values
    demand_historical = df_hist['demand'].values
    ghi_historical = df_hist['ghi'].values
    t_zone_measured = df_hist['t_zone_measured'].values
    q_hvac_measured = df_hist['q_hvac_measured'].values

    # Inisialisasi optimizer
    # Ganti dengan GAMPCOptimizer jika ingin menguji yang utama
    # optimizer = GAMPCOptimizer(config)
    optimizer = HVACOptimizer(config) # Gunakan fallback untuk validasi

    # Optimalkan jadwal berdasarkan forecast historis
    results = optimizer.optimize_setpoint_schedule(t_out_historical.tolist(), ghi_historical.tolist())
    schedule_optimized = results['schedule_arr']
    tz_simulated = results['tz_history'] # Dari simulasi internal optimizer
    q_hvac_simulated = results['q_hvac_history'] # Dari simulasi internal optimizer

    # --- Evaluasi ---
    # 1. Bandingkan suhu ruangan hasil simulasi dengan suhu yang diukur
    metrics_temp = compute_error_metrics(t_zone_measured, tz_simulated)
    print(f"   - Metrik Suhu Ruangan (Sim vs Meas): {metrics_temp}")

    # 2. Bandingkan konsumsi HVAC hasil simulasi dengan yang diukur
    metrics_power = compute_error_metrics(q_hvac_measured, q_hvac_simulated)
    print(f"   - Metrik Konsumsi HVAC (Sim vs Meas): {metrics_power}")

    # 3. Evaluasi kenyamanan berdasarkan jadwal hasil optimasi
    comfort_violations = 0
    for t_z in tz_simulated:
        if not (config.t_min <= t_z <= config.t_max):
            comfort_violations += 1
    print(f"   - Pelanggaran Kenyamanan (T ruang di luar [{config.t_min}, {config.t_max}]): {comfort_violations} dari 24 jam")

    # 4. Evaluasi risiko embun
    dew_risk_instances = sum(results['risk_flags'])
    print(f"   - Instansi Risiko Embun (berdasarkan jadwal): {dew_risk_instances} dari 24 jam")

    # 5. Plot hasil
    timestamps = df_hist['datetime'].tolist()
    plot_hvac_schedule(schedule_optimized, tz_simulated, timestamps, title="Validasi Jadwal HVAC: Opt vs Simulated Temp")
    # Jika Anda memiliki data t_zone_measured, Anda bisa membandingkannya juga
    # plot_hvac_schedule(schedule_optimized, t_zone_measured, timestamps, title="Validasi HVAC: Opt vs Measured Temp")

def validate_energy_mix_optimization(config, historical_data_path):
    """
    Validasi simulasi campuran energi berdasarkan skenario optimasi dan forecast.

    Args:
        config (EcoAimsConfig): Instance konfigurasi.
        historical_data_path (str): Path ke file data historis.
    """
    print("\n--- Validasi Simulasi Campuran Energi ---")
    try:
        df_hist = pd.read_csv(historical_data_path)
        df_hist['datetime'] = pd.to_datetime(df_hist['datetime'])
        # Asumsikan kolom: datetime, demand, ghi, t_outdoor
    except FileNotFoundError:
        print(f"❌ File data historis '{historical_data_path}' tidak ditemukan.")
        return

    # Ambil data historis sebagai forecast (untuk simulasi ini)
    demand_historical = df_hist['demand'].values
    ghi_historical = df_hist['ghi'].values
    t_out_historical = df_hist['t_outdoor'].values

    # Asumsikan kita punya jadwal HVAC dari validasi sebelumnya atau skenario default
    # Misalnya, dari hasil validasi HVAC di atas
    # optimizer_hvac = HVACOptimizer(config)
    # hvac_results = optimizer_hvac.optimize_setpoint_schedule(t_out_historical.tolist(), ghi_historical.tolist())
    # q_hvac_schedule = hvac_results['q_hvac_history']
    # Untuk contoh, gunakan nilai historis HVAC atau nilai default
    # q_hvac_schedule = df_hist['q_hvac_measured'].values # Jika tersedia
    q_hvac_schedule = [2.0] * 24 # Jadwal contoh 24 jam

    # Simulasi keseimbangan energi
    energy_balance = simulate_energy_balance(
        demand_historical,
        ghi_historical,
        q_hvac_schedule,
        config.battery_capacity_kwh,
        config.battery_max_power_kw
    )

    # Plot hasil simulasi campuran energi
    timestamps = df_hist['datetime'].tolist()
    plot_energy_mix(
        demand_historical,
        ghi_historical,
        energy_balance['grid_usage_history'],
        energy_balance['battery_flow_history'],
        timestamps,
        title="Validasi Simulasi Campuran Energi"
    )

    # Analisis hasil
    avg_soc = np.mean(energy_balance['soc_history'])
    total_grid_import = sum(energy_balance['grid_usage_history'])
    total_battery_cycles = sum(np.abs(np.diff(energy_balance['battery_flow_history']))) # Jumlah aliran

    print(f"   - Rata-rata SOC Baterai: {avg_soc:.2f} kWh")
    print(f"   - Total Impor dari Grid: {total_grid_import:.2f} kWh")
    print(f"   - Estimasi Siklus Baterai (delta flow): {total_battery_cycles:.2f} kW")

    # Export ringkasan simulasi
    export_csv_summary(
        schedule_arr=[24.0]*24, # Placeholder jika tidak ada jadwal HVAC nyata
        tz_history=[25.0]*24, # Placeholder
        q_hvac_history=q_hvac_schedule,
        risk_flags=[0]*24, # Placeholder
        demand_forecast=demand_historical.tolist(),
        pv_forecast=ghi_historical.tolist(), # Ini adalah GHI, bukan generation. Harus dikonversi untuk real PV gen.
        t_outdoor_forecast=t_out_historical.tolist(),
        export_dir=config.profil_export_dir,
        prefix="validation_energy_mix"
    )

def main():
    # 1. Muat Konfigurasi
    config = EcoAimsConfig()
    print(f"📁 Menggunakan konfigurasi dari: {config.config_file_path}")

    # 2. Tentukan path data historis untuk validasi
    # Anda perlu menyiapkan file ini berisi data historis yang relevan
    # Kolom yang mungkin diperlukan: datetime, demand, ghi, t_outdoor, t_zone_measured, q_hvac_measured
    historical_data_path = config.energy_data_dir / "validation_historical_data.csv" # Ganti nama file sesuai kebutuhan

    # 3. Jalankan validasi
    validate_hvac_optimization(config, historical_data_path)
    validate_energy_mix_optimization(config, historical_data_path)

    print("\n✅ Proses validasi selesai.")

if __name__ == "__main__":
    main()