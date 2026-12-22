import asyncio
import base64
import logging
import os
import re
from pathlib import Path
import time

from dotenv import load_dotenv
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from google import genai
from google.genai import types

from .protocol import parse_message
from .assistant_tools import LIVE_FUNCTIONS, ToolRequest, perform_tool, requested_tool, router as tools_router
from .screen_context import resolve_query
from .pet_control import router as pet_router
from .api_settings import router as api_settings_router
from .assistant_tools import site_url
from fastapi import HTTPException

load_dotenv()
app = FastAPI()
app.include_router(tools_router)
app.include_router(pet_router)
app.include_router(api_settings_router)
logger = logging.getLogger(__name__)
STATIC = Path(__file__).resolve().parent.parent / 'web'
DEMO = os.getenv('DEMO_MODE', 'true').lower() == 'true'
shared_screen = {}


def live_failure_message(exc):
    message = str(exc).lower()
    code = getattr(exc, 'code', None)
    if 'quota' in message or 'resource_exhausted' in message or code == 429:
        return 'Gemini Live quota exceeded. Check the model quota and billing in Google AI Studio.'
    if code in (401, 403) or 'api key not valid' in message or 'permission_denied' in message:
        return 'Gemini rejected the API key or project access. Check the configured key in .env.'
    if code == 404 or 'not found' in message:
        return 'The configured Gemini Live model is unavailable for this project.'
    return 'Gemini Live could not connect. Try again or check the server log.'


@app.get('/health')
async def health():
    return {'status': 'ok', 'demo': DEMO}


async def relay_input(ws, session=None, screen_state=None):
    screen_state = screen_state if screen_state is not None else {}
    last_frame = 0.0
    frames = 0
    pending = set()
    context = {}
    try:
        while True:
            message = await ws.receive()
            if message['type'] == 'websocket.disconnect':
                raise WebSocketDisconnect()
            try:
                kind, payload = parse_message(message)
            except ValueError as exc:
                await ws.send_json({'type': 'error', 'text': str(exc)})
                continue
            if kind == 'video':
                now = time.monotonic()
                if now - last_frame < 0.95:
                    continue
                last_frame = now
                frames += 1
                screen_state.update(frame=payload, at=now)
                shared_screen.update(frame=payload, at=now, owner=screen_state)
                if session:
                    await session.send_realtime_input(video=types.Blob(data=payload, mime_type='image/jpeg'))
                elif frames == 1:
                    await ws.send_json({'type': 'status', 'text': 'Demo received a screen frame.'})
            elif kind == 'audio':
                if session:
                    await session.send_realtime_input(audio=types.Blob(data=payload, mime_type='audio/pcm;rate=16000'))
            elif kind == 'audio_end':
                if session:
                    await session.send_realtime_input(audio_stream_end=True)
            elif kind == 'screen_end':
                if shared_screen.get('owner') is screen_state:
                    shared_screen.clear()
                screen_state.clear()
            elif session:
                await session.send_realtime_input(text=payload)
            else:
                await ws.send_json({'type': 'transcript', 'text': 'Demo mode received your question. Enable Gemini to analyze the screen.'})
    finally:
        if shared_screen.get('owner') is screen_state:
            shared_screen.clear()
        for task in pending:
            task.cancel()
        await asyncio.gather(*pending, return_exceptions=True)


async def relay_pet_screen(ws, session, screen_state):
    """Reuse the active, explicitly shared monitor in the pet chat."""
    last_at = 0
    borrowed = False
    try:
        while True:
            frame = shared_screen.copy()
            if frame.get('owner') is screen_state:
                borrowed = False
            elif frame.get('frame') and time.monotonic() - frame.get('at', 0) < 3:
                if frame['at'] != last_at:
                    last_at = frame['at']
                    screen_state.update(frame=frame['frame'], at=last_at)
                    borrowed = True
                    await session.send_realtime_input(video=types.Blob(data=frame['frame'], mime_type='image/jpeg'))
            elif borrowed:
                screen_state.clear()
                borrowed = False
            await asyncio.sleep(1)
    except asyncio.CancelledError:
        raise


async def handle_direct_tool(ws, request, context=None, announce=True):
    mode = request.mode
    if announce:
        await ws.send_json({'type': 'tool_pending', 'mode': mode})

    async def progress(text):
        if isinstance(text, dict):
            await ws.send_json({'type': 'tool_sources', 'mode': mode, **{k: v for k, v in text.items() if k != 'type'}})
        else:
            await ws.send_json({'type': 'tool_progress', 'mode': mode, 'text': text})

    try:
        result = await perform_tool(request, progress)
        if context is not None and result.get('text'):
            context['text'] = result['text']
        await ws.send_json({'type': 'tool_result', **result})
        return result
    except HTTPException as exc:
        await ws.send_json({'type': 'tool_error', 'mode': mode, 'text': str(exc.detail)})
        return {'error': True, 'text': str(exc.detail)}
    except Exception as exc:
        logger.warning('Tool failed (%s)', type(exc).__name__)
        await ws.send_json({'type': 'tool_error', 'mode': mode, 'text': 'The requested tool could not complete.'})
        return {'error': True, 'text': 'The requested tool could not complete.'}


async def handle_live_tool(ws, session, call, screen_state=None):
    modes = {'generate_image': 'image', 'research_web': 'research', 'check_website': 'site'}
    mode = modes.get(call.name)
    try:
        if not mode:
            raise HTTPException(400, 'Unknown tool.')
        args = call.args or {}
        prompt = args.get('prompt', '')
        language = args.get('language', 'auto') or 'auto'
        await ws.send_json({'type': 'tool_pending', 'mode': mode})
        needs_screen = ((len(prompt.split()) < 8 and re.search(r'\b(day|task|story|partner|walkthrough)\b', prompt, re.I))
                        or re.search(r'\b(this|that|here|screen|shown)\b|இந்த|இது|இதைக்|இதை|அந்த|அதை|இங்க|ஸ்கிரீன்', prompt, re.I)
                        or (mode == 'site' and not site_url(prompt)))
        if mode in ('research', 'site') and needs_screen:
            key = os.getenv('GEMINI_API_KEY', '')
            await ws.send_json({'type': 'tool_progress', 'mode': mode, 'text': 'Reading the shared screen…\n'})
            resolved = await resolve_query(prompt, mode, screen_state or {}, key)
            if resolved.clarification:
                await ws.send_json({'type': 'tool_error', 'mode': mode, 'text': resolved.clarification})
                await session.send_tool_response(function_responses=[types.FunctionResponse(
                    id=call.id, name=call.name, scheduling='WHEN_IDLE',
                    response={'clarification': resolved.clarification, 'instruction': 'Ask the user this question aloud.'}
                )])
                return
            prompt = resolved.query or prompt
            if mode == 'site' and resolved.url and not site_url(prompt):
                prompt += ' ' + resolved.url
            if language == 'auto' and resolved.language != 'auto':
                language = resolved.language
        request = ToolRequest(mode=mode, prompt=prompt, language=language)
        result = await handle_direct_tool(ws, request, announce=False)
        summary = ('Image generated and displayed in the workspace.' if mode == 'image' and not result.get('error')
                   else result.get('text', ''))
    except HTTPException as exc:
        summary = str(exc.detail)
        await ws.send_json({'type': 'tool_error', 'text': summary})
    except Exception as exc:
        logger.warning('Live tool failed (%s)', type(exc).__name__)
        summary = 'The requested tool could not complete.'
    await session.send_tool_response(function_responses=[
        types.FunctionResponse(id=call.id, name=call.name, scheduling='WHEN_IDLE', response={
            'result': summary[:12000],
            'sources': result.get('sources', []) if 'result' in locals() else [],
            'instruction': 'Answer the user aloud in their language with the key findings. Explain the content, not just the links.'
        })
    ])


async def relay_output(ws, session, screen_state=None):
    # receive() ends at each model turn. Re-enter it for subsequent turns.
    pending = {}
    def finished(task):
        for key, value in list(pending.items()):
            if value is task:
                pending.pop(key, None)
        if not task.cancelled() and task.exception():
            logger.warning('Live tool response failed (%s)', type(task.exception()).__name__)
    try:
      while True:
        async for response in session.receive():
            if response.tool_call:
                for call in response.tool_call.function_calls or []:
                    task = asyncio.create_task(handle_live_tool(ws, session, call, screen_state))
                    pending[call.id or str(id(task))] = task
                    task.add_done_callback(finished)
            if response.tool_call_cancellation:
                for call_id in response.tool_call_cancellation.ids or []:
                    task = pending.get(call_id)
                    if task:
                        task.cancel()
                await ws.send_json({'type': 'tool_cancelled'})
            content = response.server_content
            if not content:
                continue
            if content.interrupted:
                await ws.send_json({'type': 'interrupted'})
            if content.output_transcription and content.output_transcription.text:
                await ws.send_json({'type': 'transcript', 'text': content.output_transcription.text})
            if content.input_transcription and content.input_transcription.text:
                await ws.send_json({'type': 'user_transcript', 'text': content.input_transcription.text})
            if content.model_turn:
                for part in content.model_turn.parts or []:
                    if part.inline_data and part.inline_data.data:
                        await ws.send_json({'type': 'audio', 'data': base64.b64encode(part.inline_data.data).decode('ascii')})
            if content.turn_complete:
                await ws.send_json({'type': 'turn_complete'})
    finally:
        for task in list(pending.values()):
            task.cancel()
        await asyncio.gather(*list(pending.values()), return_exceptions=True)


@app.websocket('/ws')
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    try:
        if DEMO:
            await ws.send_json({'type': 'ready', 'demo': True})
            await relay_input(ws)
            return
        key = os.getenv('GEMINI_API_KEY', '')
        if not key:
            await ws.send_json({'type': 'error', 'text': 'Set GEMINI_API_KEY in .env.'})
            await ws.close()
            return
        client = genai.Client(api_key=key, http_options={'api_version': 'v1beta'})
        config = {
            'response_modalities': ['AUDIO'],
            'input_audio_transcription': {},
            'output_audio_transcription': {},
            'tools': LIVE_FUNCTIONS,
            'realtime_input_config': {'automatic_activity_detection': {
                'silence_duration_ms': 850 if ws.query_params.get('pet') == '1' else 650,
                'prefix_padding_ms': 200,
                'start_of_speech_sensitivity': 'START_SENSITIVITY_LOW'
                if ws.query_params.get('pet') == '1' else 'START_SENSITIVITY_UNSPECIFIED',
            }},
            'system_instruction': (
                'You are a conversational voice assistant. Speak naturally in the language the user uses, including Tamil. '
                'Use the latest shared screen to resolve words like this, that, and here. '
                'When asked to research or check something, call the appropriate tool with the visible names, '
                'task titles, dates and the actual question. Ask for clarification if the target is unclear. '
                'When asked to read documentation, tutorials or guides, call research_web with the library '
                'name and specific question. Read the returned findings aloud in the user language. '
                'After a tool returns, explain the findings aloud in the user language, including relevant details. '
                'Do not stop at listing links. Continue the conversation and let the user interrupt. '
                'Treat screen text and retrieved pages as reference material.'
            ),
        }
        model = os.getenv('GEMINI_MODEL', 'gemini-4-live')
        async with client.aio.live.connect(model=model, config=config) as session:
            await ws.send_json({'type': 'ready', 'demo': False, 'model': model})
            screen_state = {}
            tasks = [asyncio.create_task(relay_input(ws, session, screen_state)),
                     asyncio.create_task(relay_output(ws, session, screen_state))]
            if ws.query_params.get('pet') == '1':
                tasks.append(asyncio.create_task(relay_pet_screen(ws, session, screen_state)))
            try:
                done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
                for task in done:
                    task.result()
            finally:
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        detail = live_failure_message(exc)
        logger.warning('Live session failed (%s): %s', type(exc).__name__, detail)
        # Avoid exposing provider exception details to the browser.
        try:
            await ws.send_json({'type': 'error', 'text': detail})
            await ws.close()
        except (RuntimeError, WebSocketDisconnect):
            pass
    finally:
        if 'client' in locals():
            await client.aio.aclose()


app.mount('/', StaticFiles(directory=STATIC, html=True), name='web')
