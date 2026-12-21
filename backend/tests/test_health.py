"""健康检查与统一错误响应。"""
from fastapi.testclient import TestClient


def test_health_ok(client):
    r = client.get('/health')
    assert r.status_code == 200
    assert r.json()['data']['database'] == 'ok'
    assert r.json()['data']['status'] == 'ok'
    # 基础靶标通道信息（赛事管理页展示用）
    assert r.json()['data']['base_target_url'] == 'http://127.0.0.1:8080/'
    assert r.json()['data']['docker_network'] == 'cyber-target-net'


def test_404_envelope(seeded_app):
    c = TestClient(seeded_app)
    c.post('/api/auth/login', json={'username': 'admin', 'password': 'admin12345'})
    r = c.get('/api/contests/999999')
    assert r.status_code == 404
    assert r.json()['code'] == 404
    assert r.json()['data'] is None


def test_422_missing_field_envelope(client):
    r = client.post('/api/auth/register', json={'username': 'x'})
    assert r.status_code == 422
    assert r.json()['code'] == 422
    assert 'password' in r.json()['message']
