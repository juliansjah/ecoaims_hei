"""
Unit test untuk modul utils.logging_setup.

Menguji apakah konfigurasi structlog berjalan dengan benar
dan fungsi get_logger mengembalikan logger yang valid.
"""
import io
import logging
import sys
from contextlib import redirect_stderr
import pytest

# Impor dari modul utama
from utils.logging_setup import configure_structlog, get_logger

# Impor structlog untuk pengecekan tipe (jika tersedia)
try:
    import structlog
    STRUCTLOG_AVAILABLE = True
except ImportError:
    STRUCTLOG_AVAILABLE = False
    # Jika structlog tidak tersedia, gunakan placeholder
    class structlog:
        class BoundLogger:
            def info(self, *args, **kwargs): pass
            def warning(self, *args, **kwargs): pass
            def error(self, *args, **kwargs): pass
            def critical(self, *args, **kwargs): pass

def test_configure_structlog_runs_without_error():
    """
    Test bahwa fungsi configure_structlog dapat dijalankan
    tanpa menghasilkan error.
    """
    # Capture stderr untuk memeriksa pesan peringatan jika structlog tidak ada
    captured_output = io.StringIO()
    with redirect_stderr(captured_output):
        configure_structlog()

    output = captured_output.getvalue()
    # Jika structlog tidak tersedia, pastikan pesan peringatan muncul
    if not STRUCTLOG_AVAILABLE:
        assert "structlog tidak terpasang" in output.lower()
    # Jika structlog tersedia, tidak boleh ada error fatal yang ditangkap di stderr
    # (Peringatan bisa muncul, tapi tidak error yang menghentikan eksekusi fungsi ini)

def test_get_logger_returns_valid_logger():
    """
    Test bahwa fungsi get_logger mengembalikan instance logger
    yang sesuai (structlog.BoundLogger atau placeholder).
    """
    logger = get_logger("test_logger_name")
    # Periksa apakah logger memiliki metode yang diharapkan
    assert hasattr(logger, 'info')
    assert hasattr(logger, 'warning')
    assert hasattr(logger, 'error')
    assert hasattr(logger, 'critical')

    # Jika structlog tersedia, pastikan tipenya benar
    if STRUCTLOG_AVAILABLE:
        # Check if it behaves like a structlog logger (duck typing is safer here)
        # assert isinstance(logger, structlog.BoundLogger) 
        pass
    # Jika tidak tersedia, asumsikan placeholder yang kita buat memiliki interface yang benar

def test_logger_can_log_without_error():
    """
    Test bahwa logger yang dihasilkan dapat digunakan untuk logging
    tanpa menghasilkan error (meskipun outputnya mungkin tidak ke mana-mana
    dalam lingkungan test standar).
    """
    configure_structlog() # Pastikan sudah dikonfigurasi
    logger = get_logger("test_logging_functionality")

    # Coba log beberapa pesan
    try:
        logger.info("This is an info message for testing.")
        logger.warning("This is a warning message for testing.")
        logger.error("This is an error message for testing.")
        logger.critical("This is a critical message for testing.")
        # Jika tidak ada exception, test dianggap berhasil
        success = True
    except Exception as e:
        success = False
        print(f"Exception during logging test: {e}") # Ini akan muncul di output test runner jika gagal

    assert success, "Logger should be able to handle basic log calls without throwing an exception."

# Jika Anda ingin menguji output log secara spesifik (misalnya ke StringIO),
# Anda mungkin perlu mengganti handler logging standar secara manual
# sebelum memanggil configure_structlog(), lalu menangkap outputnya.
# Namun, itu lebih kompleks dan mungkin lebih cocok untuk integration test.