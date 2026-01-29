#!/usr/bin/env python3
"""
ECO-AIMS Advanced - HYBRID ENERGY INTEGRATION (HEI)
Main Entry Point
by Juliansyah
"""
import logging
import signal
import sys
import threading
import time
import traceback
import os
from pathlib import Path

# --- 0. Setup Environment Variables ---
# Fix Matplotlib writable directory issue
os.environ['MPLCONFIGDIR'] = str(Path(__file__).parent / 'mpl_config')
# Suppress TensorFlow logging
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '2'

import warnings
# Suppress do_mpc ONNX/opcua warnings
warnings.filterwarnings("ignore", category=UserWarning, module="do_mpc")
# Suppress Keras np.object FutureWarning
warnings.filterwarnings("ignore", category=FutureWarning, module="keras")

# --- 1. Setup Logging Dasar ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(name)s: %(message)s')
logger = logging.getLogger("ECO-AIMS-HEI-main")

# --- 2. Variabel Global untuk Shutdown ---
shutdown_event = threading.Event()

def run_performance_monitor(controller):
    """Background thread untuk export metrics secara periodik."""
    logger.info("📊 Performance monitoring loop started.")
    while not shutdown_event.is_set():
        try:
            # Sleep in small chunks to allow faster shutdown
            for _ in range(300): # 5 minutes
                if shutdown_event.is_set(): break
                time.sleep(1)
            
            if shutdown_event.is_set(): break

            if hasattr(controller, 'update_metrics'):
                controller.update_metrics()
                logger.debug("Metrics updated.")
        except Exception as e:
            logger.error(f"Error in performance monitor: {e}")

def handle_signal(signum, frame):
    """Handle termination signals gracefully."""
    sig_name = signal.Signals(signum).name
    logger.info(f"🛑 Received signal {sig_name}, initiating shutdown...")
    shutdown_event.set()
    
    # Stop controller if initialized
    try:
        if 'controller' in globals() and controller and hasattr(controller, 'stop'):
            logger.info("Stopping controller...")
            controller.stop()
    except Exception as e:
        logger.error(f"Error stopping controller: {e}")

    # Exit process
    sys.exit(0)

def main():
    global shutdown_event, controller

    # Register signal handlers
    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)

    logger.info("🚀 Starting ECO-AIMS Advanced - Hybrid Energy Integration (HEI) v3.0")
    logger.info("⏳ Initializing core system (this may take a few minutes if model training is required)...")

    # --- 3. Impor Konfigurasi dan Controller ---
    try:
        # Mengimpor modul utama 'ecoaims_adv'
        # Kita mengimpor instance 'config', 'controller', dan 'app' yang sudah diinisialisasi di modul tersebut.
        # Hal ini memastikan konsistensi antara background thread dan Flask app (routes).
        from ecoaims_adv import config, controller, app
    except ImportError as e:
        logger.error(f"❌ Gagal mengimpor modul utama 'ecoaims_adv'. Pastikan file berada di direktori yang sama.")
        logger.error(f"Detail Error: {e}")
        logger.error(traceback.format_exc())
        sys.exit(1)

    # Verifikasi Konfigurasi
    try:
        logger.info(f"✅ Configuration loaded.")
        logger.info(f"   - Server Port: {config.server_port}")
        logger.info(f"   - PV Capacity: {config.pv_capacity_kwp} kWp")
        
        # Log Battery Config
        bat_cap = getattr(config, 'battery_capacity_kwh', 'N/A')
        bat_pwr = getattr(config, 'battery_max_power_kw', 'N/A')
        logger.info(f"   - Battery: Capacity={bat_cap} kWh, Max Power={bat_pwr} kW")

        # Log Wind Config
        wind_cap = getattr(config, 'wind_capacity_kw', 'N/A')
        wind_spd = getattr(config, 'wind_rated_speed_ms', 'N/A')
        logger.info(f"   - Wind Turbine: Capacity={wind_cap} kW, Rated Speed={wind_spd} m/s")

    except Exception as e:
        logger.error(f"❌ Failed to read configuration: {e}")
        sys.exit(1)

    # Verifikasi Controller
    if controller is None:
        logger.error("❌ Controller instance is None.")
        sys.exit(1)
    logger.info("✅ Main controller initialized.")

    # Mulai Thread Optimisasi (Background)
    logger.info("🧵 Starting optimization thread...")
    try:
        # Menjalankan thread optimisasi menggunakan instance controller yang sama dengan Flask app
        optimization_thread = threading.Thread(target=controller.run_forecast_thread, daemon=True, name="OptimizationThread")
        optimization_thread.start()
        logger.info("✅ Daily optimization thread started (daemon).")
    except Exception as e:
        logger.error(f"❌ Failed to start optimization thread: {e}")
        logger.error(traceback.format_exc())
        sys.exit(1)

    # Mulai Thread Monitoring Performa (Opsional)
    perf_mon_thread = threading.Thread(target=run_performance_monitor, args=(controller,), daemon=True, name="PerfMonThread")
    perf_mon_thread.start()

    logger.info(f"✅ All core services initialized.")

    try:
        logger.info(f"🌐 Starting Flask API server on port {config.server_port}...")
        # Jalankan Flask app
        # Host 0.0.0.0 agar bisa diakses dari luar container/mesin
        # Port diambil dari konfigurasi
        # Note: app.run() blocks here. 
        # Ctrl+C will raise KeyboardInterrupt.
        app.run(host=config.server_host, port=config.server_port, threaded=True, debug=False)
    except Exception as e:
        logger.error(f"❌ Flask server encountered an error: {e}")
        logger.error(traceback.format_exc())
    finally:
        logger.info("🛑 Initiating shutdown sequence...")
        shutdown_event.set()

        # Stop controller gracefully
        if hasattr(controller, 'stop'):
            logger.info("Stopping controller...")
            controller.stop()
        
        # Wait for optimization thread to finish (with timeout)
        if optimization_thread.is_alive():
            optimization_thread.join(timeout=2)
            if optimization_thread.is_alive():
                 logger.warning("Optimization thread did not stop gracefully within timeout.")
        
        logger.info("🛑 ECO-AIMS HEI v3.0 shutdown complete.")

if __name__ == "__main__":
    main()
