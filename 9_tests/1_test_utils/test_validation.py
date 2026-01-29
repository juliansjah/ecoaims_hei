import numpy as np
import pytest
from utils.validation import compute_error_metrics

def test_compute_error_metrics_basic():
    """Test perhitungan metrik dasar."""
    actual = np.array([1.0, 2.0, 3.0])
    predicted = np.array([1.1, 1.9, 3.2])
    
    metrics = compute_error_metrics(actual, predicted)
    
    assert 'mae' in metrics
    assert 'rmse' in metrics
    assert 'mape' in metrics
    assert 'nrmse' in metrics
    assert 'mbd' in metrics
    assert 'r_squared' in metrics
    assert metrics['count'] == 3

    # Periksa nilai-nilai spesifik (dengan toleransi floating point)
    assert abs(metrics['mae'] - 0.133333) < 1e-5
    # RMSE = sqrt(((1.1-1.0)^2 + (1.9-2.0)^2 + (3.2-3.0)^2) / 3) = sqrt((0.01 + 0.01 + 0.04) / 3) = sqrt(0.02) = 0.141421356
    assert abs(metrics['rmse'] - 0.141421) < 1e-5
    # MAPE perlu dihitung manual untuk array ini
    expected_mape = (abs((1.0-1.1)/1.0) + abs((2.0-1.9)/2.0) + abs((3.0-3.2)/3.0)) / 3 * 100
    assert abs(metrics['mape'] - expected_mape) < 1e-5

def test_compute_error_metrics_with_zeros():
    """Test penanganan pembagian dengan nol."""
    actual = np.array([0.0, 2.0, 3.0])
    predicted = np.array([0.0, 2.1, 3.1])
    
    metrics = compute_error_metrics(actual, predicted)
    
    # MAPE untuk elemen pertama harus ditangani
    # Karena actual[0] = 0, maka MAPE untuk pasangan itu tidak dihitung
    # MAPE akhir adalah rata-rata dari elemen yang valid
    expected_mape = (abs((2.0-2.1)/2.0) + abs((3.0-3.1)/3.0)) / 2 * 100
    assert abs(metrics['mape'] - expected_mape) < 1e-5

    # NRMSE jika range actual = 0
    actual_const = np.array([2.0, 2.0, 2.0])
    predicted_const = np.array([2.1, 2.1, 2.1])
    metrics_const = compute_error_metrics(actual_const, predicted_const)
    assert metrics_const['nrmse'] == 0.0 # Karena range = 0

    # R-squared jika actual konstan
    assert metrics_const['r_squared'] == 0.0 # Karena SS_tot = 0, R^2 tidak terdefinisi secara unik, kita set ke 0
