from fastapi.testclient import TestClient
from app import main
from app import assistant_tools


def test_demo_flow(monkeypatch):
    monkeypatch.setenv('DEMO_MODE', 'true')
    monkeypatch.delenv('GEMINI_API_KEY', raising=False)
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


def test_tool_validation_and_demo(monkeypatch):
    monkeypatch.delenv('GEMINI_API_KEY', raising=False)
    monkeypatch.setenv('DEMO_MODE', 'true')
    with TestClient(main.app) as client:
        assert client.post('/api/tools/run', json={'mode': 'site', 'prompt': 'Read this'}).status_code == 422
        assert client.post('/api/tools/run', json={'mode': 'image', 'prompt': 'A mountain'}).status_code == 503
        assert client.post('/api/tools/run', json={'mode': 'unknown', 'prompt': 'Hello'}).status_code == 422


def test_tool_dispatch(monkeypatch):
    monkeypatch.setenv('DEMO_MODE', 'false')
    monkeypatch.setenv('GEMINI_API_KEY', 'test-key')

    async def fake_tool(mode, prompt, key):
        return {'mode': mode, 'text': 'Test answer', 'sources': [{'title': 'Example', 'url': 'https://example.com'}]}

    monkeypatch.setattr(assistant_tools, 'run_tool', fake_tool)
    with TestClient(main.app) as client:
        for mode in ('image', 'research', 'site'):
            response = client.post('/api/tools/run', json={'mode': mode, 'prompt': 'Read https://example.com'})
            assert response.status_code == 200
            assert response.json()['mode'] == mode


def test_site_url():
    assert assistant_tools.site_url('Read https://example.com/page.') == 'https://example.com/page'
    assert assistant_tools.site_url('Read https://[invalid') is None
