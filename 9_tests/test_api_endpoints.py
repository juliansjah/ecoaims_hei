import pytest
from ecoaims_adv_3 import app # Impor app Flask dari modul yang benar
from core.config import EcoAimsConfig

@pytest.fixture
def client():
    """Fixture untuk menginisialisasi test client Flask."""
    app.config.update({
        "TESTING": True,
    })
    with app.test_client() as client:
        # Anda mungkin perlu menginisialisasi servis di sini jika diperlukan sebelum request
        # Misalnya, dengan menempelkan instance servis ke app
        # app.eco_aims_services = get_all_services(EcoAimsConfig()) # Jika fungsi ini ada
        yield client

def test_health_endpoint(client):
    """Test endpoint /api/health."""
    rv = client.get('/api/health')
    assert rv.status_code == 200
    json_data = rv.get_json()
    assert "status" in json_data # Pastikan struktur respons benar
    # Tergantung pada implementasi sebenarnya di main.py

def test_status_endpoint(client):
    """Test endpoint /api/status."""
    rv = client.get('/api/status')
    assert rv.status_code == 200
    json_data = rv.get_json()
    assert "timestamp" in json_data # Pastikan struktur respons benar

# Anda bisa menambahkan lebih banyak test untuk endpoint lainnya
# seperti /api/forecast, /api/optimize, dll.
# Ingat bahwa endpoint ini mungkin memerlukan servis yang sudah diinisialisasi
# atau mock untuk berfungsi dengan benar dalam testing.