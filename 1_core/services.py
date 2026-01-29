"""
Modul layanan inti untuk ECO-AIMS HEI.

Menyediakan wrapper dan abstraksi untuk layanan-layanan utama seperti prediksi,
optimasi, dan validasi.
"""

import logging
import pandas as pd
from typing import Tuple, Dict, Any

# Asumsikan kelas-kelas ini telah didefinisikan di modul-modulnya masing-masing
# Misalnya:
# - MultivariateLSTMForecaster di core.models.lstm_forecaster
# - GAMPCOptimizer di optimization.ga_mpc_optimizer
# - HVACOptimizer di optimization.hvac_optimizer
# - ValidationService di monitoring.validation

from .models.lstm_forecaster import MultivariateLSTMForecaster
from optimization.ga_mpc_optimizer import GAMPCOptimizer
from optimization.hvac_optimizer import HVACOptimizer
from monitoring.validation import ValidationService # Ganti path jika nama file berbeda
from .models.management import ModelManager # Asumsikan ModelManager menyediakan prediksi

logger = logging.getLogger("ECO-AIMS.HEI.Services")


class EnergyForecaster:
    """
    Layanan untuk melakukan prediksi beban energi, GHI, dan suhu luar ruangan.
    Menggunakan LSTM atau metode heuristik sebagai fallback.
    """
    def __init__(self, config):
        self.config = config
        # Gunakan ModelManager sebagai interface utama ke prediktor
        self.model_manager = ModelManager(config)

    def predict(self, recent_data_df: pd.DataFrame) -> Tuple[list, list, list]:
        """
        Melakukan prediksi 24-jam ke depan.

        Args:
            recent_data_df (pd.DataFrame): Data historis terbaru.

        Returns:
            Tuple[list, list, list]: (demand_pred, ghi_pred, t_out_pred)
        """
        logger.debug("Service: EnergyForecaster - Calling model manager for prediction.")
        return self.model_manager.predict(recent_data_df)


class OptimizerService:
    """
    Layanan untuk mengelola proses optimasi energi dan setpoint HVAC.
    Menggunakan GA-MPC atau HVACOptimizer konvensional sebagai fallback.
    """
    def __init__(self, config):
        self.config = config
        self.ga_mpc_optimizer = GAMPCOptimizer(config)
        self.hvac_optimizer = HVACOptimizer(config) # Fallback
        # ... inisialisasi lainnya ...

    @property
    def enabled(self):
        return self.ga_mpc_optimizer.enabled or self.hvac_optimizer.enabled

    def optimize_energy_mix(self, demand_forecast: list, supply_forecast: list, wind_forecast: list = None, soc_init: float = None):
        """
        Mengoptimalkan campuran sumber energi (PV, Baterai, Grid, Angin).
        """
        # Gunakan optimizer utama
        return self.ga_mpc_optimizer.optimize_energy_mix(demand_forecast, supply_forecast, wind_forecast=wind_forecast, soc_init=soc_init)

    def optimize_setpoint_schedule(self, t_outdoor_forecast: list, supply_forecast: list, use_rl: bool = False):
        """
        Mengoptimalkan jadwal setpoint HVAC.
        """
        # Coba RL dulu jika diaktifkan, lalu GA-MPC, lalu fallback ke konvensional
        if use_rl and hasattr(self, 'rl_optimizer') and self.config.enable_rl:
            logger.debug("Service: OptimizerService - Using RL optimizer for setpoints.")
            # Asumsikan RLHVACOptimizer diinisialisasi
            # return self.rl_optimizer.optimize_setpoint_schedule(...)
            pass # Implementasi RL belum di-import di sini

        try:
            logger.debug("Service: OptimizerService - Using GA-MPC optimizer for setpoints.")
            return self.ga_mpc_optimizer.optimize_setpoint_schedule(t_outdoor_forecast, supply_forecast)
        except Exception as e:
            logger.warning(f"GA-MPC optimizer failed ({e}), falling back to conventional optimizer.")
            logger.debug("Service: OptimizerService - Using HVACOptimizer (fallback) for setpoints.")
            return self.hvac_optimizer.optimize_setpoint_schedule(t_outdoor_forecast, supply_forecast)


class ValidationServiceWrapper:
    """
    Wrapper untuk layanan validasi model dan kalibrasi.
    """
    def __init__(self, config):
        self.config = config
        self.validator = ValidationService(config) # Asumsikan inisialisasi ValidationService

    def validate_calibration(self, controller_instance):
        """
        Melakukan validasi kalibrasi model berdasarkan controller.
        """
        return self.validator.validate_calibration(controller_instance)

    def export_validation_report(self):
        """
        Mengekspor laporan validasi.
        """
        return self.validator.export_validation_results()


# --- Fungsi Utilitas ---
def get_all_services(config) -> Dict[str, Any]:
    """
    Helper function untuk mendapatkan instance semua layanan utama.
    Berguna untuk inisialisasi di main.py atau controller utama.
    """
    forecaster = EnergyForecaster(config)
    optimizer = OptimizerService(config)
    validator = ValidationServiceWrapper(config)

    return {
        'forecaster': forecaster,
        'optimizer': optimizer,
        'validator': validator
    }
