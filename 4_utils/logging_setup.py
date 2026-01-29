"""
Modul konfigurasi logging untuk ECO-AIMS HEI.

Menginisialisasi structlog dengan processor dan formatter yang sesuai.
"""
import logging
import sys

# Impor structlog
try:
    import structlog
    STRUCTLOG_AVAILABLE = True
except ImportError:
    STRUCTLOG_AVAILABLE = False
    # Definisikan placeholder sederhana jika structlog tidak ada
    class structlog:
        class PlaceholderLogger:
            def info(self, msg, **kwargs): print(f"INFO: {msg} {kwargs}")
            def warning(self, msg, **kwargs): print(f"WARN: {msg} {kwargs}")
            def error(self, msg, **kwargs): print(f"ERROR: {msg} {kwargs}")
            def critical(self, msg, **kwargs): print(f"CRITICAL: {msg} {kwargs}")
        
        @staticmethod
        def get_logger(name):
            return structlog.PlaceholderLogger()
        
        @staticmethod
        def configure(**kwargs):
            pass # Tidak melakukan apa-apa jika tidak tersedia

def configure_structlog():
    """
    Mengkonfigurasi structlog sesuai dengan kebutuhan ECO-AIMS HEI.
    """
    if not STRUCTLOG_AVAILABLE:
        print("Peringatan: structlog tidak terpasang. Menggunakan logging sederhana.")
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
        )
        return

    # Konfigurasi logging standar untuk output structlog
    logging.basicConfig(
        level=logging.INFO,
        format="%(message)s", # structlog akan memformat pesan
        handlers=[logging.StreamHandler(sys.stdout)] # Atau tambahkan FileHandler jika perlu
    )

    # Konfigurasi structlog
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars, # Gabungkan context vars jika digunakan
            structlog.processors.TimeStamper(fmt="iso"), # Tambahkan timestamp ISO
            structlog.stdlib.filter_by_level, # Filter berdasarkan level
            structlog.stdlib.add_logger_name, # Tambahkan nama logger
            structlog.stdlib.add_log_level, # Tambahkan level log
            structlog.stdlib.PositionalArgumentsFormatter(), # Format argumen posisional
            structlog.processors.StackInfoRenderer(), # Tambahkan stack info jika perlu
            structlog.processors.format_exc_info, # Tambahkan traceback jika exc_info=True
            structlog.processors.UnicodeDecoder(), # Decode unicode
            # Wrap processor terakhir untuk output ke logging standar
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        # Gunakan context class dict
        context_class=dict,
        # Gunakan LoggerFactory standar
        logger_factory=structlog.stdlib.LoggerFactory(),
        # Gunakan BoundLogger standar
        wrapper_class=structlog.stdlib.BoundLogger,
        # Cache logger untuk performa
        cache_logger_on_first_use=True,
    )


def get_logger(name: str):
    """
    Mendapatkan instance logger structlog.

    Args:
        name (str): Nama logger (misalnya, 'ECO-AIMS.HEI.Controller').

    Returns:
        structlog.BoundLogger: Instance logger yang telah dikonfigurasi.
    """
    return structlog.get_logger(name)

# Konfigurasi default saat modul diimpor
configure_structlog()

# Contoh penggunaan (opsional, bisa dihapus)
if __name__ == "__main__":
    logger = get_logger("ECO-AIMS-HEI-Test")
    logger.info("Logger berhasil dikonfigurasi dan diinisialisasi.")
    logger.warning("Ini adalah pesan peringatan.", extra_field="value")
    try:
        1 / 0
    except ZeroDivisionError:
        logger.error("Ini adalah pesan error dengan traceback.", exec_info=True)
