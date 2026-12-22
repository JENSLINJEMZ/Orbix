from fastapi.testclient import TestClient
from app import main


def test_demo_flow(monkeypatch):
    monkeypatch.setattr(main, 'DEMO', True)
    with TestClient(main.app) as client:
        assert client.get('/health').json() == {'status': 'ok', 'demo': True}
        assert client.get('/').status_code == 200
        with client.websocket_connect('/ws') as ws:
            assert ws.receive_json() == {'type': 'ready', 'demo': True}
            ws.send_bytes(b'\x01\xff\xd8example')
            assert ws.receive_json()['type'] == 'status'
            ws.send_json({'type': 'text', 'text': 'What is visible?'})
            assert ws.receive_json()['type'] == 'transcript'
            ws.send_bytes(b'\x03invalid')
            assert ws.receive_json()['type'] == 'error'
