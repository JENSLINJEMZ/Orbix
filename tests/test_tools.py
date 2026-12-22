import asyncio
from types import SimpleNamespace as NS

from app import assistant_tools as tools


def test_requested_tool():
    assert tools.requested_tool('Can you generate an image of a city?') == 'image'
    assert tools.requested_tool('Please research solar energy') == 'research'
    assert tools.requested_tool('Explain https://example.com') == 'site'
    assert tools.requested_tool('How do I generate an image?') is None
    assert tools.requested_tool('Tell me a joke') is None


def test_research_stream(monkeypatch):
    async def stream():
        for text in ('First ', 'answer'):
            yield NS(candidates=[NS(content=NS(parts=[NS(text=text, thought=False)]),
                grounding_metadata=NS(grounding_chunks=[NS(web=NS(uri='https://example.com', title='Example'))]))])

    async def generate(**kwargs):
        return stream()

    async def close():
        pass

    client = NS(aio=NS(models=NS(generate_content_stream=generate), aclose=close))
    monkeypatch.setattr(tools.genai, 'Client', lambda **kwargs: client)
    async def search(client, model, query):
        return [{'title': 'Example', 'url': 'https://example.com', 'excerpt': 'Example text'}]
    monkeypatch.setattr(tools, 'research_documents', search)
    chunks = []

    async def delta(text):
        chunks.append(text)

    result = asyncio.run(tools.run_tool('research', 'Research a topic', 'test', delta))
    assert chunks[0]['type'] == 'sources'
    assert chunks[1].startswith('Found 1 web sources.')
    assert chunks[2:] == ['First ', 'answer']
    assert result['text'] == 'First answer'
    assert len(result['sources']) == 1
