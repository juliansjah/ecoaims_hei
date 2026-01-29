"""
Unit test untuk modul utils.circuit_breaker.

Menguji kelas CircuitBreaker untuk state management dan logic.
"""
import time
import pytest
from unittest.mock import Mock
from utils.circuit_breaker import CircuitBreaker, CircuitBreakerException, State

def test_circuit_breaker_closed_to_open():
    """
    Test bahwa circuit breaker berpindah dari CLOSED ke OPEN
    setelah jumlah kegagalan melewati threshold.
    """
    cb = CircuitBreaker(failure_threshold=2, recovery_timeout=10)

    # Simulasikan dua kegagalan
    mock_func = Mock(side_effect=Exception("Simulated failure"))
    with pytest.raises(Exception):
        cb.call(mock_func)
    assert cb.state == State.CLOSED
    assert cb.failure_count == 1

    with pytest.raises(Exception):
        cb.call(mock_func)
    # Setelah kegagalan kedua, harusnya OPEN
    assert cb.state == State.OPEN
    assert cb.failure_count == 2

def test_circuit_breaker_open_blocks_calls():
    """
    Test bahwa circuit breaker dalam state OPEN
    akan langsung melempar CircuitBreakerException tanpa memanggil fungsi.
    """
    cb = CircuitBreaker(failure_threshold=1, recovery_timeout=10)

    # Buat state OPEN secara manual
    cb.state = State.OPEN
    cb.failure_count = 1
    cb.last_failure_time = time.time()

    mock_func = Mock(return_value="should_not_be_called")
    mock_func.__name__ = "mock_func"
    with pytest.raises(CircuitBreakerException):
        cb.call(mock_func)

    # Pastikan fungsi tidak dipanggil
    mock_func.assert_not_called()

def test_circuit_breaker_open_to_half_open_after_timeout():
    """
    Test bahwa circuit breaker berpindah dari OPEN ke HALF_OPEN
    setelah recovery timeout terlewati.
    """
    cb = CircuitBreaker(failure_threshold=1, recovery_timeout=1)

    # Buat state OPEN
    cb.state = State.OPEN
    cb.failure_count = 1
    cb.last_failure_time = time.time() - 2 # Lebih dari 1 detik yang lalu

    # Panggil fungsi yang berhasil (meskipun CB OPEN, karena timeout, dia akan coba HALF_OPEN)
    # Kita perlu memanggil CB dalam kondisi di mana timeout tercapai.
    # Agar test lebih deterministik, kita coba panggil fungsi yang seharusnya memicu percobaan reset.
    mock_func = Mock(return_value="success_after_timeout")
    # Karena timeout tercapai, CB seharusnya pindah ke HALF_OPEN dan mencoba fungsi
    # Tetapi dalam state HALF_OPEN, jika fungsi gagal, dia kembali ke OPEN.
    # Jika fungsi berhasil, dia kembali ke CLOSED.

    # Untuk memicu percobaan reset, kita panggil fungsi saat timeout tercapai.
    # Kita mock time.time untuk mengatur waktu.
    import utils.circuit_breaker as cb_mod
    original_time = time.time
    cb_mod.time.time = lambda: original_time() + 2 # Simulasikan waktu berjalan 2 detik

    with pytest.raises(Exception): # Asumsikan fungsi kita tetap gagal untuk test ini
        cb.call(Mock(side_effect=Exception("Still failing")))

    # Harusnya kembali ke OPEN karena percobaan di HALF_OPEN gagal
    assert cb.state == State.OPEN

    # Reset time.time
    cb_mod.time.time = original_time

    # Sekarang coba lagi, tapi kali ini fungsi berhasil di HALF_OPEN
    cb.state = State.OPEN
    cb.last_failure_time = original_time() - 2
    cb.failure_count = 1

    # Simulasikan waktu sekarang
    cb_mod.time.time = lambda: original_time() + 2
    result = cb.call(Mock(return_value="success_on_retry"))

    # Harusnya pindah ke HALF_OPEN, lalu karena sukses, pindah ke CLOSED
    assert cb.state == State.CLOSED
    assert cb.failure_count == 0
    assert result == "success_on_retry"

    # Reset time.time
    cb_mod.time.time = original_time

def test_circuit_breaker_half_open_success_closes():
    """
    Test bahwa jika fungsi berhasil dipanggil saat HALF_OPEN,
    circuit breaker kembali ke CLOSED.
    """
    cb = CircuitBreaker(failure_threshold=1, recovery_timeout=1)

    # Buat state OPEN, lalu pastikan timeout tercapai untuk pindah ke HALF_OPEN
    cb.state = State.OPEN
    cb.failure_count = 1
    # Kita set last_failure_time sedemikian rupa agar _should_attempt_reset mengembalikan True
    cb.last_failure_time = time.time() - 2 # recovery_timeout = 1, jadi > 1 detik

    # Panggil fungsi yang berhasil saat state OPEN dan timeout -> HALF_OPEN -> SUCCESS -> CLOSED
    mock_func = Mock(return_value="success")
    result = cb.call(mock_func)

    # Karena timeout tercapai, CB akan pindah ke HALF_OPEN dan memanggil fungsi
    # Karena fungsi berhasil, CB harus pindah ke CLOSED
    assert cb.state == State.CLOSED
    assert cb.failure_count == 0
    assert result == "success"
    mock_func.assert_called_once()

def test_circuit_breaker_half_open_failure_opens():
    """
    Test bahwa jika fungsi gagal dipanggil saat HALF_OPEN,
    circuit breaker kembali ke OPEN.
    """
    cb = CircuitBreaker(failure_threshold=1, recovery_timeout=1)

    # Buat state OPEN, pastikan timeout
    cb.state = State.OPEN
    cb.failure_count = 1
    cb.last_failure_time = time.time() - 2 # > recovery_timeout

    # Panggil fungsi yang gagal saat HALF_OPEN
    mock_func = Mock(side_effect=Exception("Failed again"))
    with pytest.raises(Exception):
        cb.call(mock_func)

    # Harusnya pindah ke HALF_OPEN lalu gagal lagi ke OPEN
    assert cb.state == State.OPEN
    assert cb.failure_count == 2 # Failure count sebelumnya (1) + 1 failure di HALF_OPEN
    mock_func.assert_called_once()

def test_circuit_breaker_success_resets_count():
    """
    Test bahwa keberhasilan memanggil fungsi saat CLOSED
    mereset failure count.
    """
    cb = CircuitBreaker(failure_threshold=3, recovery_timeout=10)

    # Buat satu kegagalan
    mock_func_fail = Mock(side_effect=Exception("First fail"))
    with pytest.raises(Exception):
        cb.call(mock_func_fail)
    assert cb.failure_count == 1

    # Panggil fungsi yang berhasil
    mock_func_success = Mock(return_value="success")
    result = cb.call(mock_func_success)

    # Harusnya CLOSED dan count direset
    assert cb.state == State.CLOSED
    assert cb.failure_count == 0
    assert result == "success"
    mock_func_success.assert_called_once()

def test_circuit_breaker_expected_exception_only():
    """
    Test bahwa circuit breaker hanya menganggap exception
    yang ditentukan oleh 'expected_exception' sebagai kegagalan.
    """
    cb = CircuitBreaker(failure_threshold=2, recovery_timeout=10, expected_exception=ValueError)

    # Panggil fungsi yang melempar exception yang tidak diharapkan
    mock_func_unexpected = Mock(side_effect=TypeError("Not a ValueError"))
    with pytest.raises(TypeError): # Harus melempar TypeError aslinya
        cb.call(mock_func_unexpected)

    # Harusnya tetap CLOSED karena TypeError bukan ValueError
    assert cb.state == State.CLOSED
    assert cb.failure_count == 0

    # Panggil fungsi yang melempar ValueError
    mock_func_expected = Mock(side_effect=ValueError("This is a ValueError"))
    with pytest.raises(ValueError): # Harus melempar ValueError aslinya
        cb.call(mock_func_expected)

    # Harusnya masih CLOSED karena baru 1 kegagalan ValueError
    assert cb.state == State.CLOSED
    assert cb.failure_count == 1

    # Panggil lagi yang melempar ValueError
    with pytest.raises(ValueError):
        cb.call(mock_func_expected)

    # Harusnya sekarang OPEN karena 2 kegagalan ValueError
    assert cb.state == State.OPEN
    assert cb.failure_count == 2

def test_get_state_info():
    """
    Test bahwa fungsi get_state_info mengembalikan informasi yang benar.
    """
    cb = CircuitBreaker(failure_threshold=5, recovery_timeout=60)
    cb.state = State.OPEN
    cb.failure_count = 3
    cb.last_failure_time = time.time() - 30

    info = cb.get_state_info()

    assert info["state"] == "open"
    assert info["failure_count"] == 3
    assert info["is_open"]
    assert not info["is_closed"]
    assert not info["is_half_open"]
    assert info["failure_threshold"] == 5
    assert info["recovery_timeout"] == 60