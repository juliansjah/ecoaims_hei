"""
Modul manajemen model untuk ECO-AIMS HEI.

Menyediakan kelas ModelManager untuk menangani proses load, validasi,
pelatihan ulang, dan fallback ke metode heuristik jika model gagal dimuat.
Menggunakan ForecastCache untuk efisiensi.
"""
import logging
import joblib
import numpy as np
import pandas as pd
import traceback
from pathlib import Path
from datetime import datetime, timedelta
from typing import Tuple, Optional, Any

try:
    import tensorflow as tf
    from tensorflow.keras.models import load_model, save_model
    TF_AVAILABLE = True
except ImportError:
    TF_AVAILABLE = False
    tf = None
    logging.warning("⚠️ TensorFlow tidak tersedia. Fungsi pelatihan dan prediksi model akan dinonaktifkan.")

# Impor dari modul lain
from .preprocess import DataPreprocessor
from .lstm_forecaster import create_and_compile_lstm_model # Impor fungsi pembuatan model
from utils.logging_setup import get_logger # Ganti path jika struktur utils berbeda
from utils.validation import compute_error_metrics # Ganti path jika struktur utils berbeda
from .data_loader import load_historical_energy_data # Impor fungsi loader dari helper classes

logger = get_logger("ECO-AIMS.HEI.ModelManager")

class ForecastCache:
    """
    Cache untuk prediksi untuk mengurangi beban komputasi.
    """
    def __init__(self, ttl_hours: int = 1, max_size: int = 10):
        self.cache = {}
        self.ttl = timedelta(hours=ttl_hours)
        self.max_size = max_size

    def get_key(self, df_tail_values: np.ndarray, model_type: str = "lstm") -> str:
        """
        Generate cache key dari data input (numpy array dari beberapa baris terakhir).
        """
        import hashlib
        # Hash dari data numpy array
        data_bytes = df_tail_values.tobytes()
        data_hash = hashlib.md5(data_bytes).hexdigest()
        # Tambahkan model_type ke key
        return f"{model_type}_{data_hash}"

    def get(self, key: str) -> Optional[Tuple[list, list, list]]:
        """
        Mendapatkan hasil dari cache jika masih valid.
        """
        entry = self.cache.get(key)
        if entry:
            result, timestamp = entry
            if datetime.now() - timestamp < self.ttl:
                logger.debug(f"Cache hit for key: {key[:8]}...")
                return result
            else:
                # Hapus entry yang kadaluarsa
                del self.cache[key]
        return None

    def put(self, key: str, value: Tuple[list, list, list]):
        """
        Menyimpan hasil ke cache.
        """
        if len(self.cache) >= self.max_size:
            # Hapus item tertua jika cache penuh
            oldest_key = next(iter(self.cache))
            del self.cache[oldest_key]
        self.cache[key] = (value, datetime.now())


class ModelManager:
    """
    Kelas untuk mengelola lifecycle model AI (LSTM) dan fallback.
    """

    def __init__(self, config):
        """
        Inisialisasi ModelManager.

        Args:
            config: Instance dari kelas EcoAimsConfig.
        """
        self.config = config
        self.model_dir = config.base_dir / 'models'
        self.model_dir.mkdir(exist_ok=True) # Buat direktori jika belum ada
        # Nama file model dan scaler diambil dari struktur yang dibersihkan
        self.model_path = self.model_dir / 'lstm_energy.h5'
        self.scaler_path = self.model_dir / 'scaler.pkl'

        self.preprocessor = DataPreprocessor(config) if TF_AVAILABLE else None
        self.model = None
        self.loaded = False
        self.cache = ForecastCache(ttl_hours=1) # TTL 1 jam

        # Muat model saat inisialisasi
        self._load_model()

        # Jika model tidak ditemu dan TensorFlow tersedia, coba latih dari data historis
        if not self.loaded and TF_AVAILABLE:
            logger.info("Model tidak ditemukan. Mencoba melatih dari data historis...")
            try:
                df = load_historical_energy_data(config)
                success, train_loss, val_loss = self.train_from_historical(df)
                if success:
                    logger.info(f"✅ Model berhasil dilatih ulang (train_loss: {train_loss:.4f}, val_loss: {val_loss:.4f})")
                    # Muat model yang baru saja disimpan
                    self._load_model()
                else:
                    logger.warning("Pelatihan model gagal atau dilewati.")
            except Exception as e:
                logger.error(f"❌ Gagal melatih model dari data historis: {e}")
                logger.error(traceback.format_exc())

    def _load_model(self):
        """
        Memuat model dan scaler dari disk.
        """
        if not TF_AVAILABLE:
            logger.warning("TensorFlow tidak tersedia, tidak dapat memuat model.")
            self.loaded = False
            return

        try:
            if self.model_path.exists():
                logger.info(f"🔍 Memuat model dari {self.model_path}")
                
                # Fix for Keras 3 loading issues with metrics
                custom_objects = {}
                try:
                    import keras.metrics
                    import keras.losses
                    custom_objects['mse'] = keras.metrics.MeanSquaredError
                    custom_objects['mean_squared_error'] = keras.metrics.MeanSquaredError
                    # Handle 'keras.metrics.mse' string specifically if needed
                except ImportError:
                    pass

                self.model = load_model(self.model_path, custom_objects=custom_objects, compile=False) # compile=False avoids optimizer loading issues
                
                logger.info(f"🔍 Attempting to load scaler from {self.scaler_path}")
                import joblib
                loaded_obj = joblib.load(self.scaler_path)
                
                # Check if loaded object is a DataPreprocessor (or has scaler_X)
                if hasattr(loaded_obj, 'scaler_X'):
                    logger.info("ℹ️ Loaded object appears to be a DataPreprocessor instance. Extracting scalers.")
                    self.preprocessor.scaler_X = loaded_obj.scaler_X
                    self.preprocessor.scaler_y = getattr(loaded_obj, 'scaler_y', loaded_obj.scaler_X)
                else:
                    # Assume it is the scaler itself
                    self.preprocessor.scaler_X = loaded_obj
                    self.preprocessor.scaler_y = loaded_obj

                self.preprocessor.fitted = True
                self.loaded = True
                logger.info("✅ Model LSTM dan Scaler berhasil dimuat.")
            else:
                logger.warning(f"⚠️ File model '{self.model_path}' tidak ditemukan.")
                self.loaded = False
        except Exception as e:
            logger.error(f"❌ Gagal memuat model: {e}")
            logger.error(traceback.format_exc())
            self.loaded = False

    def predict(self, recent_df: pd.DataFrame) -> Tuple[list, list, list]:
        """
        Melakukan prediksi 24-jam ke depan dengan caching.

        Args:
            recent_df (pd.DataFrame): DataFrame berisi data historis terbaru.

        Returns:
            tuple: (demand_pred_list, ghi_pred_list, t_outdoor_pred_list)
        """
        # Coba ambil dari cache terlebih dahulu
        cache_key = self.cache.get_key(recent_df[['demand', 'ghi', 't_outdoor']].tail(100).values, "lstm")
        cached_result = self.cache.get(cache_key)
        if cached_result:
            return cached_result

        # Jika tidak ada di cache, lakukan prediksi
        if self.loaded and self.model is not None and self.preprocessor is not None:
            try:
                logger.debug("Melakukan prediksi menggunakan model LSTM.")
                # Preprocessing input (X) saja
                X_input_scaled = self.preprocessor.transform_input_for_prediction(recent_df)
                # Lakukan prediksi
                y_pred_scaled = self.model.predict(X_input_scaled, verbose=0)
                # Reshape ke bentuk (24, 3)
                y_pred_scaled_reshaped = y_pred_scaled.reshape(24, 3)
                # Inverse transform ke skala asli
                y_pred_original = self.preprocessor.inverse_transform_output(y_pred_scaled_reshaped)
                # Pisahkan hasil
                demand_pred = np.maximum(y_pred_original[:, 0], 0.1).tolist() # Batasi minimum demand
                ghi_pred = np.maximum(y_pred_original[:, 1], 0.0).tolist() # Batasi minimum GHI
                t_out_pred = y_pred_original[:, 2].tolist()
                
                # Simpan ke cache
                self.cache.put(cache_key, (demand_pred, ghi_pred, t_out_pred))
                return demand_pred, ghi_pred, t_out_pred
            except Exception as e:
                logger.error(f"❌ Kesalahan saat melakukan prediksi LSTM: {e}")
                logger.error(traceback.format_exc())
        else:
            logger.debug("Model LSTM tidak dimuat, menggunakan prediksi heuristik.")

        # Fallback ke metode heuristik
        result = self._heuristic_predict()
        # Simpan ke cache juga (meskipun mungkin kurang berguna untuk heuristik)
        self.cache.put(cache_key, result)
        return result

    def _heuristic_predict(self) -> Tuple[list, list, list]:
        """
        Metode fallback heuristik untuk prediksi.
        Contoh sederhana berdasarkan pola siklus harian.
        """
        logger.info("💡 Menggunakan prediksi heuristik (fallback).")
        hour = np.arange(24)
        # Demand: Puncak sekitar jam 12-14
        demand = 3.0 + 2.0 * np.sin(2 * np.pi * (hour - 8) / 24)
        # GHI: Puncak sekitar jam 12, nol di luar jam 6-18
        ghi = np.zeros(24)
        ghi[6:18] = 500 * np.sin(np.pi * (hour[6:18] - 6) / 12) # Kurva siang hari
        # T_outdoor: Puncak sekitar jam 14
        t_out = 25 + 5 * np.sin(2 * np.pi * (hour - 10) / 24)

        return np.maximum(demand, 1.0).tolist(), ghi.tolist(), t_out.tolist()

    def train_from_historical(self, df: pd.DataFrame, force_retrain: bool = False) -> Tuple[bool, Optional[float], Optional[float]]:
        """
        Melatih model LSTM dari data historis.

        Args:
            df (pd.DataFrame): DataFrame berisi data historis lengkap.
            force_retrain (bool): Jika True, akan melatih ulang meskipun model sudah ada.

        Returns:
            tuple: (success: bool, train_loss: float, val_loss: float)
        """
        if not TF_AVAILABLE:
            logger.error("TensorFlow tidak tersedia, tidak dapat melatih model.")
            return False, None, None

        if self.model_path.exists() and not force_retrain:
            logger.info(f"File model '{self.model_path}' sudah ada. Lewati pelatihan (gunakan force_retrain=True untuk mengganti).")
            return False, None, None

        try:
            logger.info("Persiapan data untuk pelatihan...")
            X_seq, y_seq = self.preprocessor.fit_transform(df, fit_scaler=True)

            if X_seq.shape[0] < 50: # Minimal 50 sequence untuk pelatihan yang bermakna
                logger.error(f"Jumlah data sequence ({X_seq.shape[0]}) terlalu sedikit untuk pelatihan.")
                return False, None, None

            # Buat model
            input_shape = (X_seq.shape[1], X_seq.shape[2])
            model = create_and_compile_lstm_model(input_shape, horizon_hours=self.preprocessor.horizon)

            # Split data untuk training dan validation
            split_idx = int(0.8 * len(X_seq))
            X_train, X_val = X_seq[:split_idx], X_seq[split_idx:]
            y_train, y_val = y_seq[:split_idx], y_seq[split_idx:]

            # Callbacks
            es = tf.keras.callbacks.EarlyStopping(monitor="val_loss", patience=3, restore_best_weights=True)

            logger.info("Memulai pelatihan model LSTM...")
            history = model.fit(
                X_train,
                y_train.reshape(y_train.shape[0], -1), # Flatten output untuk Dense layer
                epochs=50, # Sesuaikan jumlah epoch
                batch_size=32,
                validation_data=(X_val, y_val.reshape(y_val.shape[0], -1)),
                shuffle=False,
                callbacks=[es],
                verbose=1, # Set ke 0 jika ingin lebih tenang
            )

            # Simpan model dan scaler
            logger.info(f"Menyimpan model ke {self.model_path}")
            save_model(model, self.model_path)
            logger.info(f"Menyimpan scaler ke {self.scaler_path}")
            joblib.dump(self.preprocessor, self.scaler_path)

            train_loss = float(history.history.get("loss", [None])[-1])
            val_loss = float(history.history.get("val_loss", [None])[-1]) if "val_loss" in history.history else None

            return True, train_loss, val_loss

        except Exception as e:
            logger.error(f"❌ Kesalahan saat melatih model: {e}")
            logger.error(traceback.format_exc())
            return False, None, None

    # Metode opsional untuk pelatihan inkremental jika diperlukan
    # def retrain_incremental(self, new_data_df: pd.DataFrame):
    #     """
    #     Melakukan pelatihan inkremental pada model yang ada.
    #     """
    #     # Implementasi pelatihan ulang dengan data baru
    #     pass
