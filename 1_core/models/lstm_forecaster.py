"""
Modul prediksi LSTM Multivariat untuk ECO-AIMS HEI.

Melakukan prediksi 24-jam ke depan untuk Demand, GHI, dan Temperatur Luar.
Menggunakan model LSTM yang dilatih sebelumnya atau metode heuristik sebagai fallback.
"""

import logging
import numpy as np
import pandas as pd
from pathlib import Path

try:
    import tensorflow as tf
    from tensorflow.keras.models import load_model
    TF_AVAILABLE = True
except ImportError:
    TF_AVAILABLE = False
    tf = None

from utils.logging_setup import get_logger
from .preprocess import DataPreprocessor # Import dari modul yang sama

logger = get_logger("ECO-AIMS.HEI.LSTMForecaster")

class MultivariateLSTMForecaster:
    """
    Kelas untuk melakukan prediksi multivariat (Demand, GHI, T_outdoor) menggunakan model LSTM.
    Jika model tidak tersedia atau gagal dimuat, menggunakan metode heuristik.
    """

    def __init__(self, config):
        """
        Inisialisasi forecaster.

        Args:
            config: Instance dari kelas EcoAimsConfig.
        """
        self.config = config
        self.model_dir = config.base_dir / 'models'
        self.model_path = self.model_dir / 'lstm_energy.h5' # Nama file model
        self.scaler_path = self.model_dir / 'scaler.pkl'    # Nama file scaler
        self.preprocessor = DataPreprocessor(config) if TF_AVAILABLE else None
        self.model = None
        self.loaded = False

        if not TF_AVAILABLE:
            logger.warning("⚠️ TensorFlow tidak tersedia. Menggunakan prediksi heuristik.")
            self.loaded = False
            return

        self._load_model()

    def _load_model(self):
        """Memuat model dan scaler dari disk."""
        try:
            if self.model_path.exists():
                logger.info(f"🔍 Attempting to load model from {self.model_path}")
                self.model = load_model(self.model_path)
                logger.info(f"🔍 Attempting to load scaler from {self.scaler_path}")
                import joblib
                self.preprocessor.scaler_X = joblib.load(self.scaler_path)
                self.preprocessor.scaler_y = joblib.load(self.scaler_path) # Asumsikan scaler X dan y sama atau pisahkan
                self.loaded = True
                logger.info("✅ Model LSTM dan Scaler berhasil dimuat.")
            else:
                logger.warning(f"⚠️ File model '{self.model_path}' tidak ditemukan. Menggunakan prediksi heuristik.")
                self.loaded = False
        except Exception as e:
            logger.error(f"❌ Gagal memuat model LSTM: {e}")
            logger.error(traceback.format_exc())
            self.loaded = False # Pastikan flag tetap False jika gagal

    def predict(self, recent_df: pd.DataFrame):
        """
        Melakukan prediksi 24-jam ke depan.

        Args:
            recent_df (pd.DataFrame): DataFrame berisi data historis terbaru (demand, ghi, t_outdoor, datetime).

        Returns:
            tuple: (demand_pred_list, ghi_pred_list, t_outdoor_pred_list) atau hasil heuristik jika gagal.
        """
        if self.loaded and self.model is not None and self.preprocessor is not None:
            try:
                # Preprocessing input (X) saja
                X_input_scaled = self.preprocessor.fit_transform(recent_df, fit_scaler=False) # Hanya transform, jangan refit scaler
                # X_input_scaled sekarang memiliki bentuk (1, lookback, n_features)
                # Lakukan prediksi
                y_pred_scaled = self.model.predict(X_input_scaled, verbose=0)
                # y_pred_scaled sekarang memiliki bentuk (1, 24 * 3) -> reshape ke (24, 3)
                y_pred_scaled_reshaped = y_pred_scaled.reshape(24, 3)
                # Inverse transform ke skala asli
                y_pred_original = self.preprocessor.inverse_transform(y_pred_scaled_reshaped)
                # Pisahkan hasil
                demand_pred = np.maximum(y_pred_original[:, 0], 0.1).tolist() # Batasi minimum demand
                ghi_pred = np.maximum(y_pred_original[:, 1], 0.0).tolist() # Batasi minimum GHI
                t_out_pred = y_pred_original[:, 2].tolist()
                logger.debug(f"LSTM prediction shape: {np.array(demand_pred).shape}, {np.array(ghi_pred).shape}, {np.array(t_out_pred).shape}")
                return demand_pred, ghi_pred, t_out_pred
            except Exception as e:
                logger.error(f"❌ Kesalahan saat melakukan prediksi LSTM: {e}")
                logger.error(traceback.format_exc())
                # Fallback ke heuristik
        else:
            logger.debug("LSTM not loaded, using heuristic fallback.")

        return self._heuristic_predict(recent_df)


    def _heuristic_predict(self, recent_df: pd.DataFrame):
        """
        Metode fallback heuristik untuk prediksi.
        Contoh sederhana berdasarkan pola siklus harian.
        """
        logger.info("💡 Menggunakan prediksi heuristik (fallback).")
        # Contoh heuristik: Gunakan pola rata-rata harian dari data terbaru (jika cukup banyak)
        # atau gunakan pola umum (seperti sinusoidal).
        # Kita gunakan contoh sinusoidal sederhana di sini.
        hour = np.arange(24)
        # Demand: Puncak sekitar jam 12-14
        demand = 3.0 + 2.0 * np.sin(2 * np.pi * (hour - 8) / 24)
        # GHI: Puncak sekitar jam 12
        ghi = np.zeros(24)
        ghi[6:18] = 500 * np.sin(np.pi * (hour[6:18] - 6) / 12) # Kurva siang hari
        # T_outdoor: Puncak sekitar jam 14
        t_out = 25 + 5 * np.sin(2 * np.pi * (hour - 10) / 24)

        return np.maximum(demand, 1.0).tolist(), ghi.tolist(), t_out.tolist()

# --- Fungsi Utilitas ---
def create_and_compile_lstm_model(input_shape, horizon_hours=24, n_outputs=3):
    """
    Membuat dan mengompilasi model LSTM untuk prediksi multivariat.

    Args:
        input_shape (tuple): Bentuk input (lookback, n_features).
        horizon_hours (int): Jumlah timestep ke depan untuk diprediksi (default 24).
        n_outputs (int): Jumlah variabel output (Demand, GHI, T_outdoor -> 3).

    Returns:
        tf.keras.Model: Model yang siap dilatih.
    """
    if not TF_AVAILABLE:
        raise RuntimeError("TensorFlow tidak tersedia untuk membuat model.")

    model = tf.keras.Sequential([
        tf.keras.layers.LSTM(64, return_sequences=True, input_shape=input_shape),
        tf.keras.layers.Dropout(0.2),
        tf.keras.layers.LSTM(32),
        tf.keras.layers.Dropout(0.2),
        tf.keras.layers.Dense(horizon_hours * n_outputs) # Output untuk 24 jam x 3 variabel
    ])
    model.compile(optimizer='adam', loss='mse', metrics=['mae'])
    return model
