import asyncio
import base64
import logging
import json
import os
import re
from typing import Literal
from urllib.parse import urlsplit

import httpx
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

from .web_research import google_research, read_page, research_documents, summarize

router = APIRouter(prefix='/api/tools')
logger = logging.getLogger(__name__)


class ToolRequest(BaseModel):
    mode: Literal['image', 'research', 'site']
    prompt: str = Field(min_length=1, max_length=4000)
    language: str = Field(default='auto', max_length=60)


def site_url(prompt: str) -> str | None:
    match = re.search(r"https?://[^\s<>\"']+", prompt, re.I)
    if not match:
        return None
    url = match.group().rstrip('.,;:!?)')
    try:
        parsed = urlsplit(url)
        return url if parsed.scheme in ('http', 'https') and parsed.hostname else None
    except ValueError:
        return None


def requested_tool(text: str) -> str | None:
    if re.search(r'\b(?:google|search the web)\b|கூகுள்|தேடிப் பார்|தேடி பாரு|தேடிட்டு வா|தேடிப் பாரு', text, re.I):
        return 'research'
    if re.search(r'\b(?:documentation|docs)\b', text, re.I) and re.search(
        r'\b(?:read|check|explain|summari[sz]e|learn)\b|படிச்சு|படிக்க|சொல்லு|விளக்கு', text, re.I
    ):
        return 'research'
    if re.match(r'\s*(?:how (?:do|can|to)|what (?:is|are)|explain how)\b', text, re.I):
        return None
    if re.search(r'\b(?:generate|create|make|draw|design)\s+(?:(?:me|an?|the)\s+){0,2}(?:image|picture|illustration|art|photo|logo)\b', text, re.I):
        return 'image'
    if site_url(text) and re.search(r'\b(?:check|read|review|summari[sz]e|analy[sz]e|explain|visit|open|website|page)\b', text, re.I):
        return 'site'
    if re.search(r'\b(?:research|search (?:the )?(?:web|internet|online)|look up|browse (?:the )?(?:web|internet)|find (?:the )?latest)\b', text, re.I):
        return 'research'
    return None


async def run_tool(mode: str, prompt: str, key: str, on_delta=None, language='auto') -> dict:
    client = genai.Client(api_key=key, http_options={
        'api_version': 'v1beta', 'timeout': 110000 if mode == 'image' else 20000,
        'retry_options': {'attempts': 1}
    })
    try:
        if mode == 'image':
            result = await client.aio.models.generate_content(
                model=os.getenv('GEMINI_IMAGE_MODEL', 'gemini-3.1-flash-image'),
                contents=prompt, config=types.GenerateContentConfig(response_modalities=['TEXT', 'IMAGE']),
            )
            text = []
            image = None
            for part in result.parts or []:
                if part.text and not part.thought:
                    text.append(part.text)
                if part.inline_data and part.inline_data.data:
                    image = part.inline_data
            if not image:
                raise ValueError('No image returned')
            return {'mode': mode, 'image': base64.b64encode(image.data).decode('ascii'),
                    'mime': image.mime_type or 'image/png', 'text': ''.join(text)}
        if mode == 'site':
            url = site_url(prompt)
            if not url:
                raise HTTPException(422, 'Include a full public URL beginning with https:// or http://.')
            documents = await read_page(url)
        else:
            model = os.getenv('GEMINI_RESEARCH_MODEL', 'gemini-3.5-flash-lite')
            grounded = await google_research(client, model, prompt, language)
            if grounded:
                if on_delta:
                    await on_delta({'type': 'sources', 'provider': grounded['provider'],
                                    'sources': grounded['sources']})
                    await on_delta(grounded['text'])
                return grounded
            documents = await research_documents(client, os.getenv('GEMINI_RESEARCH_MODEL', 'gemini-3.5-flash-lite'), prompt)
        provider = ('Web page reading' if mode == 'site' else
                    documents[0]['provider'] if documents[0].get('provider') else
                    'Documentation and web pages' if all(doc.get('page_read') for doc in documents)
                    else 'Web search')
        if on_delta:
            await on_delta({'type': 'sources', 'provider': provider,
                            'sources': [{'title': doc['title'], 'url': doc['url']} for doc in documents]})
            await on_delta('Page loaded. Summarizing…\n' if mode == 'site'
                           else f'Found {len(documents)} web sources. Summarizing…\n')
        text = await summarize(client, os.getenv('GEMINI_RESEARCH_MODEL', 'gemini-3.5-flash-lite'),
                               prompt, documents, on_delta, language)
        return {'mode': mode, 'text': text,
                'sources': [{'title': doc['title'], 'url': doc['url']} for doc in documents],
                'provider': provider,
                'search_notice': ('Google Search unavailable. Used ' + provider + '.')
                if mode == 'research' else ''}
    finally:
        await client.aio.aclose()


async def perform_tool(request: ToolRequest, on_delta=None):
    prompt = request.prompt.strip()
    if not prompt:
        raise HTTPException(422, 'Enter a request first.')
    if request.mode == 'site' and not site_url(prompt):
        raise HTTPException(422, 'Include a full public URL beginning with https:// or http://.')
    key = os.getenv('GEMINI_API_KEY', '')
    if os.getenv('DEMO_MODE', 'true').lower() == 'true' or not key:
        raise HTTPException(503, 'Enable live mode and configure GEMINI_API_KEY to use these tools.')
    try:
        if request.language != 'auto':
            operation = run_tool(request.mode, prompt, key, on_delta, request.language)
        else:
            operation = run_tool(request.mode, prompt, key, on_delta) if on_delta else run_tool(request.mode, prompt, key)
        return await asyncio.wait_for(operation, timeout=120 if request.mode == 'image' else 60)
    except HTTPException:
        raise
    except TimeoutError:
        raise HTTPException(504, 'The service took too long to respond. Please try again.')
    except httpx.HTTPError:
        raise HTTPException(502, 'The web provider could not load the results or page.')
    except Exception as exc:
        logger.warning('Assistant tool failed (%s)', type(exc).__name__)
        if 'RateLimit' in type(exc).__name__ or getattr(exc, 'code', None) == 429:
            raise HTTPException(429, 'Gemini quota reached. Check your API quota or try again later.') from exc
        raise HTTPException(502, 'Gemini could not complete this request. Check your model access and API quota.') from exc


@router.post('/run')
async def execute_tool(request: ToolRequest):
    return await perform_tool(request)


@router.post('/stream')
async def stream_tool(request: ToolRequest):
    async def events():
        queue = asyncio.Queue()

        async def delta(text):
            await queue.put(text if isinstance(text, dict) else {'type': 'progress', 'text': text})

        async def work():
            try:
                result = await perform_tool(request, delta)
                await queue.put({'type': 'result', **result})
            except HTTPException as exc:
                await queue.put({'type': 'error', 'text': str(exc.detail)})
            except Exception:
                await queue.put({'type': 'error', 'text': 'The request could not complete.'})
            finally:
                await queue.put(None)

        task = asyncio.create_task(work())
        try:
            yield json.dumps({'type': 'pending', 'mode': request.mode}) + '\n'
            while True:
                item = await queue.get()
                if item is None:
                    break
                yield json.dumps(item) + '\n'
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    return StreamingResponse(events(), media_type='application/x-ndjson')


LIVE_FUNCTIONS = [{
    'function_declarations': [
        {'name': name, 'description': description, 'behavior': 'NON_BLOCKING', 'parameters': {
            'type': 'OBJECT', 'properties': {
                'prompt': {'type': 'STRING', 'description': 'Self-contained request including visible names and task details'},
                'language': {'type': 'STRING', 'description': 'Language the user is speaking, such as Tamil or English'}
            },
            'required': ['prompt']
        }}
        for name, description in (
            ('generate_image', 'Generate an image when the user explicitly requests one.'),
            ('research_web', 'Research a question using current web sources when requested.'),
            ('check_website', 'Read and summarize a public webpage. Include its full URL in the prompt.')
        )
    ]
}]
