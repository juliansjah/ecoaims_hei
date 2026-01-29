"""
Modul validasi dan metrik evaluasi untuk ECO-AIMS HEI.

Menyediakan fungsi-fungsi untuk menghitung metrik evaluasi
prediksi model seperti RMSE, MAE, MAPE, NRMSE, dan bias.
"""
import numpy as np
import pandas as pd
from typing import Union, Tuple

# Impor logger jika struktur logging_setup telah dibuat
# from .logging_setup import get_logger
# logger = get_logger("ECO-AIMS.HEI.Validation")

# Jika belum, gunakan logging standar sementara
import logging
logger = logging.getLogger("ECO-AIMS.HEI.Validation")


def compute_error_metrics(actual: Union[np.ndarray, pd.Series], predicted: Union[np.ndarray, pd.Series]) -> dict:
    """
    Menghitung berbagai metrik kesalahan antara nilai aktual dan prediksi.

    Args:
        actual (Union[np.ndarray, pd.Series]): Nilai aktual.
        predicted (Union[np.ndarray, pd.Series]): Nilai prediksi.

    Returns:
        dict: Dictionary berisi nama metrik dan nilainya.
    """
    # Konversi ke numpy array untuk konsistensi
    actual = np.asarray(actual)
    predicted = np.asarray(predicted)

    # Validasi panjang array
    if len(actual) != len(predicted):
        raise ValueError(f"Panjang actual ({len(actual)}) dan predicted ({len(predicted)}) harus sama.")

    # Hitung error
    errors = predicted - actual
    abs_errors = np.abs(errors)
    squared_errors = errors ** 2

    # --- Perhitungan Metrik ---
    n = len(actual)

    # Mean Absolute Error (MAE)
    mae = np.mean(abs_errors)

    # Root Mean Squared Error (RMSE)
    rmse = np.sqrt(np.mean(squared_errors))

    # Mean Absolute Percentage Error (MAPE)
    # Hindari pembagian dengan nol pada actual
    non_zero_actual = actual != 0
    if np.any(non_zero_actual):
        mape_array = np.abs((actual[non_zero_actual] - predicted[non_zero_actual]) / actual[non_zero_actual]) * 100
        mape = np.mean(mape_array)
    else:
        mape = np.inf # Atau bisa di-set ke NaN atau 0, tergantung kebijakan

    # Normalized Root Mean Squared Error (NRMSE) - menggunakan range data aktual
    actual_range = np.max(actual) - np.min(actual)
    if actual_range != 0:
        nrmse = rmse / actual_range
    else:
        nrmse = 0.0 # Jika data aktual tidak bervariasi

    # Mean Bias Deviation (MBD) atau bias
    mbd = (np.mean(predicted) - np.mean(actual)) / np.mean(actual) * 100 if np.mean(actual) != 0 else 0.0

    # R-squared (R²)
    ss_res = np.sum(squared_errors)
    ss_tot = np.sum((actual - np.mean(actual)) ** 2)
    if ss_tot != 0:
        r_squared = 1 - (ss_res / ss_tot)
    else:
        r_squared = 0.0 # Jika actual tidak bervariasi, R^2 tidak terdefinisi dengan baik

    # Simpan hasil dalam dictionary
    metrics = {
        'mae': mae,
        'rmse': rmse,
        'mape': mape,
        'nrmse': nrmse,
        'mbd': mbd,
        'r_squared': r_squared,
        'count': n
    }

    return metrics


# --- Fungsi tambahan opsional untuk keperluan spesifik ---
def calculate_rmse(actual: np.ndarray, predicted: np.ndarray) -> float:
    """Fungsi helper untuk menghitung RMSE saja."""
    return np.sqrt(np.mean((predicted - actual) ** 2))

def calculate_mae(actual: np.ndarray, predicted: np.ndarray) -> float:
    """Fungsi helper untuk menghitung MAE saja."""
    return np.mean(np.abs(predicted - actual))

def calculate_mape(actual: np.ndarray, predicted: np.ndarray) -> float:
    """Fungsi helper untuk menghitung MAPE saja."""
    non_zero_actual = actual != 0
    if np.any(non_zero_actual):
        return np.mean(np.abs((actual[non_zero_actual] - predicted[non_zero_actual]) / actual[non_zero_actual])) * 100
    else:
        return np.inf

def calculate_nrmse(actual: np.ndarray, predicted: np.ndarray) -> float:
    """Fungsi helper untuk menghitung NRMSE saja (menggunakan range)."""
    rmse = calculate_rmse(actual, predicted)
    actual_range = np.max(actual) - np.min(actual)
    if actual_range != 0:
        return rmse / actual_range
    else:
        return 0.0

def calculate_bias(actual: np.ndarray, predicted: np.ndarray) -> float:
    """Fungsi helper untuk menghitung bias (MBD) saja."""
    mean_actual = np.mean(actual)
    mean_predicted = np.mean(predicted)
    if mean_actual != 0:
        return ((mean_predicted - mean_actual) / mean_actual) * 100
    else:
        return 0.0
