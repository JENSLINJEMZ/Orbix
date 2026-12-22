import json

MAX_FRAME = 2_000_000
MAX_AUDIO = 32_000


def parse_message(message: dict) -> tuple[str, bytes | str]:
    data = message.get('bytes')
    if data is not None:
        if len(data) < 2:
            raise ValueError('Empty binary message')
        kind, payload = data[0], data[1:]
        if kind == 1 and len(payload) <= MAX_FRAME and payload.startswith(b'\xff\xd8'):
            return 'video', payload
        if kind == 2 and len(payload) <= MAX_AUDIO and len(payload) % 2 == 0:
            return 'audio', payload
        raise ValueError('Invalid media message')
    raw = message.get('text')
    if raw is None or len(raw) > 8000:
        raise ValueError('Invalid text message')
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError('Invalid JSON') from exc
    if isinstance(value, dict) and value.get('type') == 'audio_end':
        return 'audio_end', ''
    if isinstance(value, dict) and value.get('type') == 'screen_end':
        return 'screen_end', ''
    if not isinstance(value, dict) or value.get('type') != 'text':
        raise ValueError('Expected a text message')
    prompt = value.get('text')
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 4000:
        raise ValueError('Invalid prompt')
    return 'text', prompt.strip()
