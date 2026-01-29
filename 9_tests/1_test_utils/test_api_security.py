"""
Unit test untuk modul utils.api_security.

Menguji kelas APISecurity untuk generate dan verify token HMAC.
"""
import time
import pytest
from utils.api_security import APISecurity

def test_generate_and_verify_token_success():
    """
    Test bahwa token yang di-generate dapat di-verifikasi dengan benar.
    """
    secret = "my_secret_key_for_testing"
    apisec = APISecurity(secret)

    payload = {"user": "test_user", "role": "admin"}
    expires_in = 3600 # 1 jam

    token = apisec.generate_token(payload, expires_in)

    # Verifikasi token
    is_valid = apisec.verify_token(token)
    assert is_valid, "Token yang di-generate harus valid."

def test_verify_token_wrong_secret():
    """
    Test bahwa token yang di-generate dengan secret berbeda tidak valid
    saat diverifikasi dengan secret yang benar.
    """
    secret1 = "secret_key_1"
    secret2 = "secret_key_2"
    apisec1 = APISecurity(secret1)
    apisec2 = APISecurity(secret2)

    payload = {"user": "test_user"}
    token_from_secret1 = apisec1.generate_token(payload)

    # Token dari secret1 tidak boleh valid di secret2
    is_valid = apisec2.verify_token(token_from_secret1)
    assert not is_valid, "Token harus tidak valid jika secret berbeda."

def test_verify_token_expired():
    """
    Test bahwa token yang sudah kadaluarsa tidak valid.
    """
    secret = "another_test_secret"
    apisec = APISecurity(secret)

    payload = {"user": "test_user"}
    expires_in = 1 # 1 detik

    token = apisec.generate_token(payload, expires_in)

    # Tunggu lebih dari 1 detik
    time.sleep(2)

    # Verifikasi token seharusnya gagal
    is_valid = apisec.verify_token(token)
    assert not is_valid, "Token yang sudah kadaluarsa harus tidak valid."

def test_verify_token_invalid_format():
    """
    Test bahwa token dengan format tidak valid (jumlah bagian salah) tidak valid.
    """
    secret = "test_secret_for_format"
    apisec = APISecurity(secret)

    invalid_token = "invalid.token.format.with.wrong.parts"

    is_valid = apisec.verify_token(invalid_token)
    assert not is_valid, "Token dengan format tidak valid harus tidak valid."

def test_verify_token_invalid_signature():
    """
    Test bahwa token dengan signature yang dimanipulasi tidak valid.
    """
    secret = "test_secret_for_signature"
    apisec = APISecurity(secret)

    payload = {"user": "test_user"}
    token = apisec.generate_token(payload)

    parts = token.split('.')
    assert len(parts) == 3
    header, payload_enc, signature = parts

    # Manipulasi payload
    modified_payload_enc = payload_enc[:-1] + ('a' if payload_enc[-1] != 'a' else 'b')
    tampered_token = f"{header}.{modified_payload_enc}.{signature}"

    # Verifikasi token yang dimanipulasi harus gagal
    is_valid = apisec.verify_token(tampered_token)
    assert not is_valid, "Token dengan signature tidak valid (karena payload diubah) harus tidak valid."

def test_verify_token_invalid_payload_encoding():
    """
    Test bahwa token dengan payload yang tidak bisa di-decode tidak valid.
    """
    secret = "test_secret_for_payload"
    apisec = APISecurity(secret)

    payload = {"user": "test_user"}
    token = apisec.generate_token(payload)

    parts = token.split('.')
    assert len(parts) == 3
    header, payload_enc, signature = parts

    # Manipulasi payload_enc menjadi karakter acak
    tampered_payload_enc = "this_is_not_valid_base64_encoding"
    tampered_token = f"{header}.{tampered_payload_enc}.{signature}"

    # Verifikasi token yang dimanipulasi harus gagal
    is_valid = apisec.verify_token(tampered_token)
    assert not is_valid, "Token dengan payload encoding tidak valid harus tidak valid."

def test_verify_token_missing_expiration():
    """
    Test bahwa token tanpa claim 'exp' tidak valid.
    """
    import json
    import base64
    import hmac
    import hashlib
    secret = "test_secret_no_exp"
    apisec = APISecurity(secret)

    # Buat payload tanpa 'exp' secara manual
    header = {"typ": "JWT", "alg": "HS256"}
    payload_no_exp = {"user": "test_user"} # Tidak ada 'exp'

    header_encoded = base64.urlsafe_b64encode(json.dumps(header).encode()).decode().rstrip('=')
    payload_encoded = base64.urlsafe_b64encode(json.dumps(payload_no_exp).encode()).decode().rstrip('=')

    signing_input = f"{header_encoded}.{payload_encoded}"

    signature = hmac.new(
        apisec.secret_key,
        signing_input.encode(),
        hashlib.sha256
    ).digest()

    signature_encoded = base64.urlsafe_b64encode(signature).decode().rstrip('=')

    tampered_token = f"{signing_input}.{signature_encoded}"

    # Verifikasi token tanpa 'exp' harus gagal
    is_valid = apisec.verify_token(tampered_token)
    assert not is_valid, "Token tanpa claim 'exp' harus tidak valid."
