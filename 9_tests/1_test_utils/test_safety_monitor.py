"""
Unit test untuk fungsi calculate_dew_point dalam modul utils.safety_monitor.
"""
import pytest
import numpy as np
from utils.safety_monitor import SafetyMonitor

def test_calculate_dew_point_typical_conditions():
    """
    Test perhitungan titik embun untuk kondisi umum.
    Nilai referensi diambil dari kalkulator dew point online atau rumus standar.
    """
    # Contoh 1: Suhu 25°C, RH 50%
    # Dew point sekitar 13.9°C
    t1, rh1 = 25.0, 50.0
    expected_dp1 = 13.88
    calculated_dp1 = SafetyMonitor.calculate_dew_point(t1, rh1)
    assert abs(calculated_dp1 - expected_dp1) < 0.1, f"Difference for T={t1}, RH={rh1} is too high: {abs(calculated_dp1 - expected_dp1)}"

    # Contoh 2: Suhu 30°C, RH 60%
    # Dew point sekitar 21.37°C (Magnus formula implementation)
    t2, rh2 = 30.0, 60.0
    expected_dp2 = 21.37
    calculated_dp2 = SafetyMonitor.calculate_dew_point(t2, rh2)
    assert abs(calculated_dp2 - expected_dp2) < 0.1, f"Difference for T={t2}, RH={rh2} is too high: {abs(calculated_dp2 - expected_dp2)}"

    # Contoh 3: Suhu 20°C, RH 80%
    # Dew point sekitar 16.44°C (Magnus formula implementation)
    t3, rh3 = 20.0, 80.0
    expected_dp3 = 16.44
    calculated_dp3 = SafetyMonitor.calculate_dew_point(t3, rh3)
    assert abs(calculated_dp3 - expected_dp3) < 0.1, f"Difference for T={t3}, RH={rh3} is too high: {abs(calculated_dp3 - expected_dp3)}"

def test_calculate_dew_point_extreme_conditions():
    """
    Test perhitungan titik embun untuk kondisi ekstrem (rendah/tinggi).
    """
    # Saturasi 100% -> Dew point seharusnya ~sama dengan suhu
    t_sat, rh_sat = 25.0, 100.0
    calculated_dp_sat = SafetyMonitor.calculate_dew_point(t_sat, rh_sat)
    assert abs(calculated_dp_sat - t_sat) < 0.1, f"At 100% RH, dew point should be close to temperature. Got {calculated_dp_sat}, expected ~{t_sat}"

    # Kelembaban sangat rendah
    t_dry, rh_dry = 30.0, 10.0
    expected_dp_dry_approx = -4.0 # Nilai aproksimasi dari kalkulator online
    calculated_dp_dry = SafetyMonitor.calculate_dew_point(t_dry, rh_dry)
    assert abs(calculated_dp_dry - expected_dp_dry_approx) < 1.0, f"Difference for dry conditions T={t_dry}, RH={rh_dry} is too high: {abs(calculated_dp_dry - expected_dp_dry_approx)}"

    # Suhu sangat rendah
    t_cold, rh_cold = -10.0, 50.0
    expected_dp_cold_approx = -18.0 # Nilai aproksimasi dari kalkulator online
    calculated_dp_cold = SafetyMonitor.calculate_dew_point(t_cold, rh_cold)
    assert abs(calculated_dp_cold - expected_dp_cold_approx) < 1.0, f"Difference for cold conditions T={t_cold}, RH={rh_cold} is too high: {abs(calculated_dp_cold - expected_dp_cold_approx)}"

def test_calculate_dew_point_edge_cases():
    """
    Test perhitungan untuk kasus tepi seperti RH = 0 atau RH > 100.
    """
    t, rh_zero = 25.0, 0.0
    # RH 0% secara teori menghasilkan dew point negatif tak hingga, fungsi kita mungkin menghasilkan nilai sangat rendah
    # Kita hanya ingin memastikan tidak ada error dan menghasilkan nilai finite.
    calculated_dp_zero = SafetyMonitor.calculate_dew_point(t, rh_zero)
    assert np.isfinite(calculated_dp_zero), f"Result for RH=0 should be finite, got {calculated_dp_zero}"

    # RH > 100% -> Fungsi kita seharusnya menanganinya (log warn)
    # Tapi tetap menghitung (dengan RH=100 atau nilai yang diberikan)
    # Tes ini memeriksa bahwa tidak ada error.
    t, rh_over = 25.0, 110.0
    calculated_dp_over = SafetyMonitor.calculate_dew_point(t, rh_over)
    # Hasilnya mungkin aneh, tapi harus finite dan tidak menyebabkan crash
    assert np.isfinite(calculated_dp_over), f"Result for RH>100 should be finite, got {calculated_dp_over}"

    # Suhu di bawah nol Celcius
    t_subzero, rh_sub = -5.0, 70.0
    # Dew point seharusnya lebih rendah dari -5
    calculated_dp_sub = SafetyMonitor.calculate_dew_point(t_subzero, rh_sub)
    assert np.isfinite(calculated_dp_sub), f"Result for subzero T should be finite, got {calculated_dp_sub}"
    # (Kita tidak bisa menguji nilai akurat tanpa kalkulator spesifik untuk range ini, tapi pastikan tidak error)

def test_calculate_dew_point_dew_greater_than_temp_warning():
    """
    Test bahwa peringatan dicatat (secara logika) jika DP > T (tidak fisikal).
    Ini lebih merupakan test logika fungsi, bukan output log langsung.
    """
    # DP > T secara fisik tidak mungkin kecuali ada kesalahan data.
    # Fungsi kita menghitung nilainya, tapi mencetak peringatan.
    # Kita bisa menguji bahwa perhitungan tidak error.
    t_impossible, rh_impossible = 20.0, 120.0 # RH > 100%, bisa menghasilkan DP > T
    # Kita tidak mengharapkan error, hanya ingin memastikan fungsi tetap berjalan
    calculated_dp_imp = SafetyMonitor.calculate_dew_point(t_impossible, rh_impossible)
    assert np.isfinite(calculated_dp_imp), f"Result for impossible cond should be finite, got {calculated_dp_imp}"
