import asyncio

from app import web_research as web


def test_documentation_page_text():
    parser = web.PageText()
    parser.feed('<title>Flask Documentation</title><nav>Menu</nav><h1>Flask</h1><p>Web framework</p><script>ignored</script>')
    assert ''.join(parser.title) == 'Flask Documentation'
    assert 'Web framework' in ''.join(parser.parts)
    assert 'Menu' not in ''.join(parser.parts)
    assert 'ignored' not in ''.join(parser.parts)


def test_official_page_used_before_search(monkeypatch):
    async def plan(*args):
        return web.ResearchPlan(topic='Flask', queries=['Flask docs'],
                                official_urls=['https://example.com/flask'])

    async def read(url, topic):
        assert topic == 'Flask'
        return {'title': 'Flask Documentation', 'url': url, 'excerpt': 'Flask web framework', 'page_read': True}

    async def search(*args):
        raise AssertionError('Search should not run when the official page was read')

    monkeypatch.setattr(web, 'research_queries', plan)
    monkeypatch.setattr(web, 'read_documentation', read)
    monkeypatch.setattr(web, 'search_web', search)
    result = asyncio.run(web.research_documents(None, 'model', 'Explain Flask'))
    assert result[0]['page_read'] is True


def test_search_fallback_when_page_unavailable(monkeypatch):
    async def plan(*args):
        return web.ResearchPlan(topic='Flask', queries=['Flask docs'],
                                official_urls=['https://example.com/flask'])

    async def fail(*args):
        raise ValueError('Unavailable')

    async def search(*args):
        return [{'title': 'Flask Documentation', 'url': 'https://example.com/docs', 'excerpt': 'Overview'}]

    monkeypatch.setattr(web, 'research_queries', plan)
    monkeypatch.setattr(web, 'read_documentation', fail)
    monkeypatch.setattr(web, 'read_page', fail)
    monkeypatch.setattr(web, 'search_web', search)
    result = asyncio.run(web.research_documents(None, 'model', 'Explain Flask'))
    assert result[0]['page_read'] is False
