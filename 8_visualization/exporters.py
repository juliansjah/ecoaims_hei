"""
Modul eksport CSV untuk ECO-AIMS HEI.

Menyediakan fungsi-fungsi untuk mengekspor data ke file CSV
dalam format ringkasan, laporan, atau metrik.
"""
import pandas as pd
from datetime import datetime
import os
from pathlib import Path
import logging
from typing import Dict, Any, List, Optional

# Impor dari modul lain
from utils.logging_setup import get_logger # Ganti path jika struktur utils berbeda

logger = get_logger("ECO-AIMS.HEI.Exporters")

def export_csv_summary(
    schedule_arr: List[float],
    tz_history: List[float],
    q_hvac_history: List[float],
    risk_flags: List[int],
    demand_forecast: List[float],
    pv_forecast: List[float],
    t_outdoor_forecast: List[float],
    export_dir: str = "exports_profil",
    prefix: str = "summary"
):
    """
    Mengekspor ringkasan hasil optimasi (setpoint, suhu, konsumsi, risiko, forecast)
    ke dalam file CSV.

    Args:
        schedule_arr (List[float]): Jadwal setpoint HVAC.
        tz_history (List[float]): Histori suhu ruangan.
        q_hvac_history (List[float]): Histori konsumsi daya HVAC.
        risk_flags (List[int]): Flag risiko (misalnya embun).
        demand_forecast (List[float]): Forecast beban energi.
        pv_forecast (List[float]): Forecast pasokan PV.
        t_outdoor_forecast (List[float]): Forecast suhu luar ruangan.
        export_dir (str): Direktori untuk menyimpan file.
        prefix (str): Prefiks nama file.
    """
    # Buat direktori jika belum ada
    export_path = Path(export_dir)
    export_path.mkdir(parents=True, exist_ok=True)

    # Buat DataFrame dari data
    # Asumsikan semua list memiliki panjang 24 (untuk 24 jam)
    # Buat timestamp untuk 24 jam ke depan
    now = datetime.now()
    timestamps = pd.date_range(start=now.replace(minute=0, second=0, microsecond=0), periods=24, freq='H')

    df_summary = pd.DataFrame({
        'timestamp': timestamps,
        'hvac_setpoint_degC': schedule_arr,
        'zone_temperature_degC': tz_history,
        'hvac_power_consumption_kw': q_hvac_history,
        'risk_flag': risk_flags,
        'demand_forecast_kwh': demand_forecast[:24], # Potong jika lebih dari 24
        'pv_generation_forecast_kw': pv_forecast[:24],
        'outdoor_temperature_forecast_degC': t_outdoor_forecast[:24]
    })

    # Buat nama file dengan timestamp
    timestamp_str = now.strftime("%Y%m%d_%H%M%S")
    filename = f"{prefix}_profil_{timestamp_str}.csv"
    filepath = export_path / filename

    try:
        df_summary.to_csv(filepath, index=False)
        logger.info(f"Ringkasan CSV berhasil diekspor ke: {filepath}")
    except Exception as e:
        logger.error(f"Gagal mengekspor ringkasan CSV ke {filepath}: {e}")

def export_validation_report(
    actual: List[float],
    predicted: List[float],
    metrics: Dict[str, float], # Misalnya dari utils.validation.compute_error_metrics
    export_dir: str = "exports_profil",
    prefix: str = "validation"
):
    """
    Mengekspor laporan validasi model (actual vs predicted, metrik) ke CSV.

    Args:
        actual (List[float]): Nilai aktual.
        predicted (List[float]): Nilai prediksi.
        metrics (Dict[str, float]): Dictionary metrik evaluasi.
        export_dir (str): Direktori untuk menyimpan file.
        prefix (str): Prefiks nama file.
    """
    export_path = Path(export_dir)
    export_path.mkdir(parents=True, exist_ok=True)

    # Buat DataFrame dari actual dan predicted
    df_validation = pd.DataFrame({
        'actual': actual,
        'predicted': predicted
    })

    # Tambahkan metrik sebagai baris tambahan atau file terpisah
    # Contoh: Simpan metrik dalam file terpisah
    metrics_filename = f"{prefix}_metrics_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    metrics_filepath = export_path / metrics_filename
    try:
        # Konversi metrics ke DataFrame (1 baris)
        df_metrics = pd.DataFrame([metrics])
        df_metrics.to_csv(metrics_filepath, index=False)
        logger.info(f"Laporan metrik validasi CSV berhasil diekspor ke: {metrics_filepath}")
    except Exception as e:
        logger.error(f"Gagal mengekspor laporan metrik CSV ke {metrics_filepath}: {e}")

    # Simpan data actual vs predicted
    validation_data_filename = f"{prefix}_data_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    validation_data_filepath = export_path / validation_data_filename
    try:
        df_validation.to_csv(validation_data_filepath, index=False)
        logger.info(f"Laporan data validasi CSV berhasil diekspor ke: {validation_data_filepath}")
    except Exception as e:
        logger.error(f"Gagal mengekspor laporan data validasi CSV ke {validation_data_filepath}: {e}")

def export_energy_balance(
    demand: List[float],
    supply_pv: List[float],
    supply_grid: List[float],
    battery_flow: List[float], # Positif = discharge, Negatif = charge
    timestamps: List[datetime],
    export_dir: str = "exports_profil",
    prefix: str = "energy_balance"
):
    """
    Mengekspor keseimbangan energi (demand, supply, storage flow) ke CSV.

    Args:
        demand (List[float]): Beban energi.
        supply_pv (List[float]): Pasokan dari PV.
        supply_grid (List[float]): Pasokan dari grid.
        battery_flow (List[float]): Aliran baterai (discharge/charge).
        timestamps (List[datetime]): Timestamp untuk data.
        export_dir (str): Direktori untuk menyimpan file.
        prefix (str): Prefiks nama file.
    """
    export_path = Path(export_dir)
    export_path.mkdir(parents=True, exist_ok=True)

    df_balance = pd.DataFrame({
        'timestamp': timestamps,
        'demand_kwh': demand,
        'supply_pv_kw': supply_pv,
        'supply_grid_kw': supply_grid,
        'battery_flow_kw': battery_flow
    })

    filename = f"{prefix}_profil_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    filepath = export_path / filename

    try:
        df_balance.to_csv(filepath, index=False)
        logger.info(f"Keseimbangan energi CSV berhasil diekspor ke: {filepath}")
    except Exception as e:
        logger.error(f"Gagal mengekspor keseimbangan energi CSV ke {filepath}: {e}")

def export_alert_log(
    alerts: List[Dict[str, Any]], # Misalnya dari AlertManager.get_active_alerts()
    export_dir: str = "exports_profil",
    prefix: str = "alert_log"
):
    """
    Mengekspor log alert ke CSV.

    Args:
        alerts (List[Dict[str, Any]]): Daftar alert (bisa dari AlertManager).
        export_dir (str): Direktori untuk menyimpan file.
        prefix (str): Prefiks nama file.
    """
    export_path = Path(export_dir)
    export_path.mkdir(parents=True, exist_ok=True)

    if not alerts:
        logger.info("Tidak ada alert untuk diekspor.")
        return

    # Konversi list of dicts ke DataFrame
    df_alerts = pd.DataFrame(alerts)

    # Konversi kolom timestamp jika ada
    if 'timestamp' in df_alerts.columns:
        df_alerts['timestamp'] = pd.to_datetime(df_alerts['timestamp'])

    filename = f"{prefix}_profil_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    filepath = export_path / filename

    try:
        df_alerts.to_csv(filepath, index=False)
        logger.info(f"Log alert CSV berhasil diekspor ke: {filepath}")
    except Exception as e:
        logger.error(f"Gagal mengekspor log alert CSV ke {filepath}: {e}")

# Fungsi eksport lainnya bisa ditambahkan di sini sesuai kebutuhan
# Misalnya, export_performance_metrics, export_optimizer_state, dll.