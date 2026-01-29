"""
Modul Alert Manager untuk ECO-AIMS HEI.

Menyediakan kelas AlertManager untuk mengelola trigger dan notifikasi alert.
"""
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field

# Impor dari modul lain
from utils.logging_setup import get_logger # Ganti path jika struktur utils berbeda
from utils.safety_monitor import SafetyMonitor # Ganti path jika struktur utils berbeda

logger = get_logger("ECO-AIMS.HEI.AlertManager")

@dataclass
class Alert:
    """Representasi sederhana dari sebuah alert."""
    id: str
    level: str  # 'info', 'warning', 'critical'
    message: str
    timestamp: datetime
    source: str  # 'system', 'hardware', 'model', 'optimizer', dll.
    acknowledged: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict) # Info tambahan terkait alert

class AlertManager:
    """
    Kelas untuk mengelola trigger dan notifikasi alert.
    """
    def __init__(self, config):
        """
        Inisialisasi AlertManager.

        Args:
            config: Instance dari kelas EcoAimsConfig.
        """
        self.config = config
        # Ambil ambang batas dari konfigurasi
        thresholds = config.alerts.get('thresholds', {})
        self.temp_high_thresh = thresholds.get('temperature_high', 28.0)
        self.temp_low_thresh = thresholds.get('temperature_low', 20.0)
        self.humidity_high_thresh = thresholds.get('humidity_high', 80.0)
        self.dew_risk_thresh = thresholds.get('dew_point_risk', 2.0) # Margin minimum dari setpoint ke titik embun

        self.active_alerts: List[Alert] = []
        self.archived_alerts: List[Alert] = []
        self.last_notification_times: Dict[str, datetime] = {} # Untuk rate limiting
        self.notification_cooldown_seconds = 300 # 5 menit cooldown antar notifikasi jenis yang sama

    def check_and_trigger_alerts(self, metrics: Dict[str, Any], sensor_data: Dict[str, Any] = None):
        """
        Memeriksa metrik dan data sensor, lalu memicu alert jika ambang batas terlampaui.

        Args:
            metrics (Dict[str, Any]): Metrik dari sistem (misalnya, suhu ruangan, konsumsi energi).
            sensor_data (Dict[str, Any], optional): Data dari sensor langsung (temperature, humidity, CO2).
        """
        current_time = datetime.now()

        # 1. Periksa suhu dari metrik (misalnya hasil simulasi MPC)
        tz_current = metrics.get('tz_current')
        if tz_current is not None:
            if tz_current > self.temp_high_thresh:
                self._trigger_alert('critical', f"Suhu ruangan ({tz_current:.2f}°C) melebihi ambang batas tinggi ({self.temp_high_thresh}°C).", 'system', {'current_temp': tz_current})
            elif tz_current < self.temp_low_thresh:
                self._trigger_alert('warning', f"Suhu ruangan ({tz_current:.2f}°C) di bawah ambang batas rendah ({self.temp_low_thresh}°C).", 'system', {'current_temp': tz_current})

        # 2. Periksa data sensor langsung jika tersedia
        if sensor_data:
            t_sensor = sensor_data.get('temperature')
            rh_sensor = sensor_data.get('humidity')

            if t_sensor is not None:
                if t_sensor > self.temp_high_thresh:
                    self._trigger_alert('warning', f"Suhu sensor ({t_sensor:.2f}°C) tinggi.", 'hardware', {'sensor_temp': t_sensor})
                elif t_sensor < self.temp_low_thresh:
                    self._trigger_alert('warning', f"Suhu sensor ({t_sensor:.2f}°C) rendah.", 'hardware', {'sensor_temp': t_sensor})

            if rh_sensor is not None and rh_sensor > self.humidity_high_thresh:
                self._trigger_alert('warning', f"Kelembaban sensor ({rh_sensor:.2f}%) tinggi.", 'hardware', {'sensor_humidity': rh_sensor})

            # 3. Periksa risiko embun berdasarkan data sensor
            if t_sensor is not None and rh_sensor is not None:
                dp = SafetyMonitor.calculate_dew_point(t_sensor, rh_sensor)
                # Ambil setpoint HVAC dari metrics atau tempat lain
                t_setpoint = metrics.get('t_setpoint_hvac')
                if t_setpoint is not None:
                    margin_to_dew = t_setpoint - dp
                    if margin_to_dew < self.dew_risk_thresh:
                        self._trigger_alert('warning', f"Risiko embun! Setpoint AC ({t_setpoint:.2f}°C) terlalu dekat dengan titik embun ({dp:.2f}°C, margin: {margin_to_dew:.2f}°C < {self.dew_risk_thresh}°C).", 'system', {'dew_point': dp, 'setpoint': t_setpoint, 'margin': margin_to_dew})

        # 4. Periksa flag risiko dari hasil optimasi
        risk_flags = metrics.get('risk_flags', [])
        if any(risk_flags):
            risk_count = sum(risk_flags)
            self._trigger_alert('warning', f"Hasil optimasi menunjukkan {risk_count} periode dengan potensi risiko (misalnya, embun).", 'optimizer', {'risk_period_count': risk_count})

        # 5. Periksa status kesehatan sistem
        health_status = metrics.get('system_health', {})
        if health_status.get('overall') == 'degraded':
            self._trigger_alert('warning', f"Status kesehatan sistem: {health_status.get('overall')}. Detail: {health_status.get('summary', {})}", 'system', health_status)

    def _trigger_alert(self, level: str, message: str, source: str, metadata: Dict[str, Any] = None):
        """
        Internal function untuk membuat dan menyimpan alert.

        Args:
            level (str): Level alert ('info', 'warning', 'critical').
            message (str): Pesan alert.
            source (str): Sumber alert.
            metadata (Dict[str, Any], optional): Metadata tambahan.
        """
        alert_id = f"{source}_{level}_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}"
        alert = Alert(
            id=alert_id,
            level=level,
            message=message,
            timestamp=datetime.now(),
            source=source,
            metadata=metadata or {}
        )

        # Cek rate limiting berdasarkan level dan source
        rate_limit_key = f"{level}_{source}"
        last_notif_time = self.last_notification_times.get(rate_limit_key)
        current_time = datetime.now()

        if last_notif_time is None or (current_time - last_notif_time).total_seconds() >= self.notification_cooldown_seconds:
            self.active_alerts.append(alert)
            self.last_notification_times[rate_limit_key] = current_time
            self._notify(alert)
        else:
            logger.debug(f"Alert '{alert.message}' dibatalkan karena rate limiting (cooldown).")

    def _notify(self, alert: Alert):
        """
        Internal function untuk mengirim notifikasi alert.
        Implementasi bisa berupa log, email, SMS, Slack, etc.

        Args:
            alert (Alert): Instance Alert yang akan dinotifikasi.
        """
        # Contoh: Notifikasi ke log
        log_func = getattr(logger, alert.level.lower(), logger.info)
        log_func(f"[ALERT - {alert.level.upper()}] [{alert.source}] {alert.message} | Metadata: {alert.metadata}")

        # Contoh: Notifikasi via email (memerlukan konfigurasi SMTP)
        # self._send_email(alert)

        # Contoh: Notifikasi via webhook (Slack, Discord, etc.)
        # self._send_webhook(alert)

    def acknowledge_alert(self, alert_id: str):
        """
        Menandai alert tertentu sebagai telah diakui.

        Args:
            alert_id (str): ID alert yang akan diakui.
        """
        for alert in self.active_alerts:
            if alert.id == alert_id:
                alert.acknowledged = True
                self.archived_alerts.append(alert)
                self.active_alerts.remove(alert)
                logger.info(f"Alert '{alert_id}' diakui dan dipindahkan ke arsip.")
                return True
        logger.warning(f"Alert dengan ID '{alert_id}' tidak ditemukan di daftar aktif.")
        return False

    def get_active_alerts(self) -> List[Alert]:
        """
        Mendapatkan daftar alert aktif.

        Returns:
            List[Alert]: Daftar alert yang belum diakui.
        """
        return self.active_alerts

    def get_archived_alerts(self, limit: int = 100) -> List[Alert]:
        """
        Mendapatkan daftar alert yang telah diarsipkan (termasuk yang diakui).

        Args:
            limit (int): Jumlah maksimum alert untuk dikembalikan (baru-baru ini).

        Returns:
            List[Alert]: Daftar alert terakhir yang diarsipkan.
        """
        return self.archived_alerts[-limit:] if self.archived_alerts else []

    def clear_acknowledged_alerts(self):
        """
        Menghapus semua alert yang telah diakui dari daftar arsip.
        """
        self.archived_alerts = [alert for alert in self.archived_alerts if not alert.acknowledged]
        logger.info("Daftar arsip alert telah dibersihkan dari alert yang telah diakui.")
