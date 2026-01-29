"""
Modul plotting untuk ECO-AIMS HEI.

Menyediakan fungsi-fungsi untuk membuat grafik validasi, timeseries, dll.
"""
import matplotlib.pyplot as plt
import pandas as pd
import numpy as np
from datetime import datetime
import logging
from typing import Dict, Any, List, Optional

# Impor dari modul lain
from utils.logging_setup import get_logger # Ganti path jika struktur utils berbeda

logger = get_logger("ECO-AIMS.HEI.Plots")

def plot_timeseries(
    df: pd.DataFrame,
    columns: List[str],
    title: str = "Time Series Plot",
    figsize: tuple = (12, 6),
    save_path: Optional[str] = None,
    date_col: str = 'datetime'
):
    """
    Membuat plot timeseries sederhana.

    Args:
        df (pd.DataFrame): DataFrame yang berisi data.
        columns (List[str]): Nama kolom yang akan diplot.
        title (str): Judul plot.
        figsize (tuple): Ukuran figur (width, height).
        save_path (Optional[str]): Path untuk menyimpan plot. Jika None, plot hanya ditampilkan.
        date_col (str): Nama kolom tanggal/waktu.
    """
    plt.figure(figsize=figsize)
    for col in columns:
        if col in df.columns:
            plt.plot(df[date_col], df[col], label=col)
        else:
            logger.warning(f"Kolom '{col}' tidak ditemukan di DataFrame untuk plotting.")

    plt.title(title)
    plt.xlabel("Tanggal/Waktu")
    plt.ylabel("Nilai")
    plt.legend()
    plt.grid(True)
    plt.xticks(rotation=45)
    plt.tight_layout()

    if save_path:
        plt.savefig(save_path)
        logger.info(f"Grafik timeseries disimpan ke: {save_path}")
    else:
        plt.show()

def plot_validation_results(
    actual: np.ndarray,
    predicted: np.ndarray,
    metric_name: str = "Prediction vs Actual",
    title: str = "Scatter Plot: Actual vs Predicted",
    figsize: tuple = (8, 8),
    save_path: Optional[str] = None
):
    """
    Membuat scatter plot untuk memvalidasi hasil prediksi model.

    Args:
        actual (np.ndarray): Nilai aktual.
        predicted (np.ndarray): Nilai prediksi.
        metric_name (str): Nama metrik (digunakan untuk label).
        title (str): Judul plot.
        figsize (tuple): Ukuran figur.
        save_path (Optional[str]): Path untuk menyimpan plot.
    """
    fig, ax = plt.subplots(figsize=figsize)

    ax.scatter(actual, predicted, alpha=0.6)
    # Garis identitas (y=x)
    lims = [
        np.min([ax.get_xlim(), ax.get_ylim()]),
        np.max([ax.get_xlim(), ax.get_ylim()]),
    ]
    ax.plot(lims, lims, 'r--', alpha=0.75, zorder=0)
    ax.set_aspect('equal')
    ax.grid(True)

    ax.set_xlabel('Actual Values')
    ax.set_ylabel('Predicted Values')
    ax.set_title(title)

    if save_path:
        plt.savefig(save_path)
        logger.info(f"Grafik validasi disimpan ke: {save_path}")
    else:
        plt.show()

def plot_correlation(
    x: np.ndarray,
    y: np.ndarray,
    x_label: str,
    y_label: str,
    title: str = "Correlation Plot",
    figsize: tuple = (8, 6),
    save_path: Optional[str] = None
):
    """
    Membuat scatter plot untuk korelasi antara dua variabel.
    
    Args:
        x (np.ndarray): Data sumbu X.
        y (np.ndarray): Data sumbu Y.
        x_label (str): Label sumbu X.
        y_label (str): Label sumbu Y.
        title (str): Judul plot.
        figsize (tuple): Ukuran figur.
        save_path (Optional[str]): Path untuk menyimpan plot.
    """
    fig, ax = plt.subplots(figsize=figsize)
    
    ax.scatter(x, y, alpha=0.5, c='blue', edgecolors='none')
    ax.grid(True, alpha=0.3)
    
    ax.set_xlabel(x_label)
    ax.set_ylabel(y_label)
    ax.set_title(title)
    
    # Tambahkan trend line sederhana jika data cukup
    if len(x) > 1:
        try:
            z = np.polyfit(x, y, 1)
            p = np.poly1d(z)
            # Urutkan X agar garis plot rapi
            x_sorted = np.sort(x)
            ax.plot(x_sorted, p(x_sorted), "r--", alpha=0.8, label=f"Trend: y={z[0]:.2f}x+{z[1]:.2f}")
            ax.legend()
        except Exception as e:
            logger.warning(f"Gagal membuat trend line: {e}")
        
    plt.tight_layout()
    
    if save_path:
        plt.savefig(save_path)
        logger.info(f"Grafik korelasi disimpan ke: {save_path}")
    else:
        plt.show()

def plot_energy_mix(
    demand: List[float],
    pv_supply: List[float],
    grid_usage: List[float],
    battery_charge_discharge: List[float],
    timestamps: List[datetime],
    title: str = "Energy Mix Schedule",
    figsize: tuple = (12, 6),
    save_path: Optional[str] = None
):
    """
    Membuat stacked area chart untuk campuran energi.

    Args:
        demand (List[float]): Beban energi.
        pv_supply (List[float]): Pasokan dari PV.
        grid_usage (List[float]): Penggunaan dari grid (positif).
        battery_charge_discharge (List[float]): Aliran baterai (positif = discharge, negatif = charge).
        timestamps (List[datetime]): Timestamp untuk sumbu x.
        title (str): Judul plot.
        figsize (tuple): Ukuran figur.
        save_path (Optional[str]): Path untuk menyimpan plot.
    """
    fig, ax = plt.subplots(figsize=figsize)

    # Konversi ke numpy array untuk kemudahan plotting
    demand_np = np.array(demand)
    pv_np = np.array(pv_supply)
    grid_np = np.array(grid_usage)
    batt_np = np.array(battery_charge_discharge)

    # Stacked area: Dimulai dari 0, lalu tambahkan area satu per satu
    # Misalnya: Area 1 = PV, Area 2 = PV + Grid (jika penggunaan > PV)
    # Dan overlay discharge baterai
    bottom = np.zeros(len(timestamps))

    ax.fill_between(timestamps, bottom, pv_np, label='PV Supply', color='gold', alpha=0.7)
    bottom_pv = pv_np
    ax.fill_between(timestamps, bottom_pv, pv_np + grid_np, label='Grid Usage', color='lightblue', alpha=0.7)

    # Overlay baterai (charge/discharge)
    ax.fill_between(timestamps, pv_np, pv_np + batt_np, label='Battery (Discharge)', color='orange', alpha=0.5, where=(batt_np>0), interpolate=True)
    ax.fill_between(timestamps, pv_np, pv_np + batt_np, label='Battery (Charge)', color='green', alpha=0.5, where=(batt_np<0), interpolate=True)

    # Plot garis beban
    ax.plot(timestamps, demand_np, label='Demand', color='red', linewidth=2)

    ax.set_title(title)
    ax.set_xlabel("Time")
    ax.set_ylabel("Power (kW)")
    ax.legend()
    ax.grid(True)
    plt.xticks(rotation=45)
    plt.tight_layout()

    if save_path:
        plt.savefig(save_path)
        logger.info(f"Grafik campuran energi disimpan ke: {save_path}")
    else:
        plt.show()

def plot_hvac_schedule(
    setpoint_schedule: List[float],
    zone_temp_history: List[float],
    timestamps: List[datetime],
    title: str = "HVAC Schedule and Zone Temperature",
    figsize: tuple = (12, 6),
    save_path: Optional[str] = None
):
    """
    Membuat plot jadwal setpoint HVAC dan suhu ruangan.

    Args:
        setpoint_schedule (List[float]): Jadwal setpoint suhu HVAC.
        zone_temp_history (List[float]): Histori suhu ruangan.
        timestamps (List[datetime]): Timestamp untuk sumbu x.
        title (str): Judul plot.
        figsize (tuple): Ukuran figur.
        save_path (Optional[str]): Path untuk menyimpan plot.
    """
    fig, ax1 = plt.subplots(figsize=figsize)

    color1 = 'tab:red'
    ax1.set_xlabel('Time')
    ax1.set_ylabel('Temperature (°C)', color=color1)
    ax1.plot(timestamps, setpoint_schedule, label='HVAC Setpoint', color=color1, linestyle='--', marker='o')
    ax1.tick_params(axis='y', labelcolor=color1)
    ax1.grid(True, axis='x')

    ax2 = ax1.twinx()  # instantiate a second axes that shares the same x-axis
    color2 = 'tab:blue'
    ax2.set_ylabel('Zone Temperature (°C)', color=color2, labelpad=15)
    ax2.plot(timestamps, zone_temp_history, label='Zone Temperature', color=color2, linewidth=2)
    ax2.tick_params(axis='y', labelcolor=color2)

    fig.tight_layout()  # otherwise the right y-label is slightly clipped
    ax1.set_title(title)
    # Gabungkan legenda dari kedua axis
    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc='upper left')

    plt.xticks(rotation=45)
    if save_path:
        plt.savefig(save_path)
        logger.info(f"Grafik jadwal HVAC disimpan ke: {save_path}")
    else:
        plt.show()

# Fungsi plotting lainnya bisa ditambahkan di sini sesuai kebutuhan
# Misalnya, plot untuk alert history, plot PMV, dll.
