"""
Modul preprocessing untuk ECO-AIMS HEI.

Menyediakan kelas DataPreprocessor untuk membersihkan data,
melakukan scaling, dan membuat sequences untuk model ML.
Digunakan oleh forecaster dan trainer.
"""
import logging
import numpy as np
import pandas as pd
from pathlib import Path

try:
    from sklearn.preprocessing import MinMaxScaler
    SKLEARN_AVAILABLE = True
except ImportError:
    SKLEARN_AVAILABLE = False
    MinMaxScaler = None # type: ignore
    logging.warning("⚠️ scikit-learn not installed. Preprocessing features will be limited.")


# Impor logger jika struktur logging_setup telah dibuat
# from ...utils.logging_setup import get_logger
# logger = get_logger("ECO-AIMS.HEI.Preprocessor")

# Jika belum, gunakan logging standar sementara
logger = logging.getLogger("ECO-AIMS.HEI.Preprocessor")

class DataPreprocessor:
    """
    Kelas untuk preprocessing data multivariat (demand, ghi, t_outdoor).
    Melakukan cleaning, scaling, dan pembuatan sequences.
    """

    def __init__(self, config=None, lookback_hours: int = 24, horizon_hours: int = 24):
        """
        Inisialisasi preprocessor.

        Args:
            config: Instance EcoAimsConfig (opsional, bisa digunakan untuk default).
            lookback_hours (int): Jumlah timestep historis untuk input sequence.
            horizon_hours (int): Jumlah timestep ke depan untuk output sequence.
        """
        self.lookback = lookback_hours
        self.horizon = horizon_hours
        self.fitted = False

        # Inisialisasi scaler jika sklearn tersedia
        if SKLEARN_AVAILABLE:
            # Kita asumsikan 3 fitur: demand, ghi, t_outdoor
            # Scaler bisa digunakan untuk X (input) dan y (output)
            # Jika input dan output memiliki skala yang sangat berbeda,
            # Anda mungkin ingin dua scaler terpisah.
            # Contoh ini menggunakan satu scaler untuk keduanya.
            self.scaler_X = MinMaxScaler()
            self.scaler_y = MinMaxScaler() # Bisa sama atau berbeda
        else:
            self.scaler_X = None
            self.scaler_y = None
            logger.warning("DataPreprocessor diinisialisasi tanpa sklearn. Fungsi scaling akan dinonaktifkan.")

    def clean_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Membersihkan data: mengisi NaN dengan forward/backward fill.

        Args:
            df (pd.DataFrame): Input DataFrame.

        Returns:
            pd.DataFrame: DataFrame yang telah dibersihkan.
        """
        df_clean = df.copy()
        # Iterasi kolom numerik dan isi NaN
        numeric_cols = df_clean.select_dtypes(include=[np.number]).columns
        for col in numeric_cols:
            df_clean[col] = df_clean[col].ffill().bfill()
        return df_clean

    def fit_transform(self, df: pd.DataFrame, fit_scaler: bool = True):
        """
        Melakukan cleaning, scaling (jika tersedia), dan membuat sequences.
        Cocok untuk digunakan saat pelatihan (fit_scaler=True).

        Args:
            df (pd.DataFrame): Input DataFrame dengan kolom ['datetime', 'demand', 'ghi', 't_outdoor'].
            fit_scaler (bool): Jika True, scaler akan di-fit terhadap data ini.

        Returns:
            tuple: (X_seq_scaled, y_seq_scaled) array numpy siap untuk model.
        """
        df_clean = self.clean_data(df)

        # Kolom yang digunakan untuk input (X) dan output (y)
        # Asumsikan kolomnya adalah ['demand', 'ghi', 't_outdoor']
        feature_cols = ['demand', 'ghi', 't_outdoor']
        X_raw = df_clean[feature_cols].values

        # Untuk output (y), kita bisa memprediksi ketiga variabel tersebut untuk 24 jam ke depan
        # Jadi y_raw juga akan berisi ['demand', 'ghi', 't_outdoor']
        y_raw = df_clean[feature_cols].values

        if SKLEARN_AVAILABLE and fit_scaler:
            logger.debug("Fitting scalers and transforming data.")
            X_scaled = self.scaler_X.fit_transform(X_raw)
            y_scaled = self.scaler_y.fit_transform(y_raw)
            self.fitted = True
        elif SKLEARN_AVAILABLE and not self.fitted:
             raise ValueError("Preprocessor belum di-fit dan fit_scaler=False. Panggil fit_transform dengan fit_scaler=True atau load scaler terlebih dahulu.")
        elif SKLEARN_AVAILABLE: # Sudah fitted, hanya transform
            logger.debug("Transforming data using fitted scalers.")
            X_scaled = self.scaler_X.transform(X_raw)
            y_scaled = self.scaler_y.transform(y_raw)
        else: # SKLearn tidak tersedia
            logger.warning("Scaling skipped, using raw values. This might affect model performance.")
            X_scaled = X_raw
            y_scaled = y_raw
            self.fitted = True # Anggap fitted jika tidak ada scaler

        X_seq, y_seq = self.create_sequences(X_scaled, y_scaled)
        return X_seq, y_seq

    def transform_input_for_prediction(self, df_recent: pd.DataFrame):
        """
        Melakukan cleaning dan scaling (jika tersedia) pada data terbaru
        untuk digunakan sebagai input prediksi tunggal (1 sequence).
        Cocok untuk digunakan saat inference.

        Args:
            df_recent (pd.DataFrame): DataFrame dengan data terbaru, minimal lookback rows.

        Returns:
            np.ndarray: Array 3D siap untuk input model (1, lookback, n_features).
        """
        if not self.fitted:
            raise ValueError("Preprocessor must be fitted before calling transform_input_for_prediction.")

        df_clean = self.clean_data(df_recent)
        feature_cols = ['demand', 'ghi', 't_outdoor']

        # Ambil lookback baris terakhir
        X_raw_recent = df_clean[feature_cols].tail(self.lookback).values

        if len(X_raw_recent) < self.lookback:
            raise ValueError(f"Not enough data for prediction. Need at least {self.lookback} rows, got {len(X_raw_recent)}.")

        if SKLEARN_AVAILABLE:
            X_scaled_recent = self.scaler_X.transform(X_raw_recent)
        else:
            X_scaled_recent = X_raw_recent # Gunakan raw jika tidak ada scaler

        # Tambahkan dimensi batch (1,)
        X_input_for_model = np.expand_dims(X_scaled_recent, axis=0)
        return X_input_for_model

    def inverse_transform_output(self, y_pred_scaled: np.ndarray) -> np.ndarray:
        """
        Melakukan inverse scaling pada output prediksi model.

        Args:
            y_pred_scaled (np.ndarray): Output model yang telah di-scale.

        Returns:
            np.ndarray: Output dalam skala asli.
        """
        if not self.fitted:
            raise ValueError("Preprocessor must be fitted before calling inverse_transform_output.")

        if SKLEARN_AVAILABLE:
            return self.scaler_y.inverse_transform(y_pred_scaled)
        else:
            logger.warning("Inverse scaling skipped, returning scaled values.")
            return y_pred_scaled

    def create_sequences(self, X: np.ndarray, y: np.ndarray = None):
        """
        Membuat sequences untuk input (X) dan output (y) model.

        Args:
            X (np.ndarray): Array data input (rows, n_features).
            y (np.ndarray, optional): Array data output (rows, n_features).

        Returns:
            tuple: (X_seq, y_seq) array sequences.
        """
        Xs, ys = [], []
        target_length = self.lookback + self.horizon

        for i in range(len(X) - target_length + 1):
            Xs.append(X[i : (i + self.lookback)])
            if y is not None:
                # Ambil horizon baris mulai dari akhir lookback window
                ys.append(y[(i + self.lookback) : (i + target_length)])

        X_seq = np.array(Xs)
        y_seq = np.array(ys) if y is not None else None
        return X_seq, y_seq
