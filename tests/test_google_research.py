import asyncio
from types import SimpleNamespace as NS

from app import web_research as web


def test_google_search_returns_only_grounded_sources(monkeypatch):
    monkeypatch.setattr(web, '_google_retry_after', 0)
    async def generate(**kwargs):
        assert kwargs['config'].tools
        metadata = NS(grounding_chunks=[NS(web=NS(uri='https://example.com/page', title='Example'))],
                      search_entry_point=NS(rendered_content='<p>Search</p>'))
        return NS(text='A sourced answer', candidates=[NS(grounding_metadata=metadata)])
    client = NS(aio=NS(models=NS(generate_content=generate)))
    result = asyncio.run(web.google_research(client, 'model', 'Find example'))
    assert result['provider'] == 'Google Search'
    assert result['sources'][0]['url'] == 'https://example.com/page'
    assert result['search_suggestions']


def test_google_answer_without_grounding_is_not_labelled_search(monkeypatch):
    monkeypatch.setattr(web, '_google_retry_after', 0)
    async def generate(**kwargs):
        return NS(text='Unsourced answer', candidates=[NS(grounding_metadata=None)])
    client = NS(aio=NS(models=NS(generate_content=generate)))
    assert asyncio.run(web.google_research(client, 'model', 'Find example')) is None
