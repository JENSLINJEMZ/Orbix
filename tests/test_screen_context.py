import asyncio
import time
from types import SimpleNamespace as NS

from app import screen_context


def test_missing_screen_asks_for_target():
    result = asyncio.run(screen_context.resolve_query('Research this', 'research', {}, 'test'))
    assert result.clarification


def test_visible_page_resolution(monkeypatch):
    async def generate(**kwargs):
        assert kwargs['contents'][1].inline_data.data == b'frame'
        return NS(text='{"query":"Track Me Day 1 partner onboarding","language":"Tamil"}')

    async def close():
        pass

    client = NS(aio=NS(models=NS(generate_content=generate), aclose=close))
    monkeypatch.setattr(screen_context.genai, 'Client', lambda **kwargs: client)
    result = asyncio.run(screen_context.resolve_query(
        'Research this task', 'research', {'frame': b'frame', 'at': time.monotonic()}, 'test'))
    assert 'Track Me' in result.query
    assert result.language == 'Tamil'


def test_explicit_url_needs_no_screen():
    result = asyncio.run(screen_context.resolve_query('Check this page https://example.com', 'site', {}, 'test'))
    assert 'example.com' in result.query
