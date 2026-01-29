"""
Modul monitor keamanan untuk ECO-AIMS HEI.

Menyediakan fungsi-fungsi utilitas untuk analisis keamanan,
seperti perhitungan titik embun.
"""
import numpy as np

# Impor logger jika struktur logging_setup telah dibuat
# from .logging_setup import get_logger
# logger = get_logger("ECO-AIMS.HEI.SafetyMonitor")

# Jika belum, gunakan logging standar sementara
import logging
logger = logging.getLogger("ECO-AIMS.HEI.SafetyMonitor")


class SafetyMonitor:
    """
    Kelas untuk fungsi-fungsi utilitas terkait keamanan operasional.
    Saat ini hanya berisi fungsi statis untuk menghitung titik embun.
    """

    @staticmethod
    def calculate_dew_point(T: float, RH: float) -> float:
        """
        Menghitung titik embun berdasarkan suhu udara (T) dan kelembaban relatif (RH).

        Menggunakan rumus Magnus untuk menghitung tekanan uap jenuh dan titik embun.
        Rumus ini merupakan pendekatan yang cukup akurat untuk kondisi atmosfer.

        Args:
            T (float): Suhu udara dalam derajat Celsius.
            RH (float): Kelembaban relatif dalam persen (0-100).

        Returns:
            float: Titik embun dalam derajat Celsius.
        """
        # Validasi input dasar
        RH_safe = max(float(RH), 1.0)  # Pastikan RH tidak nol atau negatif untuk log
        if RH_safe > 100:
            logger.warning(f"Kelembaban relatif > 100% ({RH_safe}%) mungkin menunjukkan data anomali.")

        # Konstanta Magnus untuk satuan Celsius
        a, b = 17.27, 237.7

        # Rumus Magnus
        # alpha = (a * T) / (b + T) + ln(RH / 100)
        alpha = (a * T) / (b + T) + np.log(RH_safe / 100.0)

        # Titik embun = (b * alpha) / (a - alpha)
        T_dew = (b * alpha) / (a - alpha)

        # Tambahan validasi sederhana
        if T_dew > T:
             # Ini secara fisik tidak mungkin, menunjukkan masalah pada input
             logger.warning(f"Perhitungan titik embun ({T_dew:.2f}°C) > suhu ({T:.2f}°C). Periksa input T dan RH.")
             # Biasanya, jika RH 100%, T_dew seharusnya ~sama dengan T
             # Kita bisa mengembalikan T sebagai fallback atau NaN
             # Tapi karena ini utilitas, kita biarkan hasilnya, tapi log peringatannya.
             # return T # Fallback
             pass # Lanjutkan dengan nilai yang dihitung

        return T_dew

    # Di masa depan, fungsi-fungsi keamanan lain bisa ditambahkan di sini
    # Contoh:
    # @staticmethod
    # def check_temperature_bounds(current_temp, min_safe, max_safe):
    #     return min_safe <= current_temp <= max_safe
    #
    # @staticmethod
    # def check_pressure_bounds(current_pressure, min_safe, max_safe):
    #     return min_safe <= current_pressure <= max_safe
