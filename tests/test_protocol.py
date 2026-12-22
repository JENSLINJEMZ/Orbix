import pytest

from app.protocol import MAX_AUDIO, MAX_FRAME, parse_message


def test_video_and_audio():
    assert parse_message({'bytes': b'\x01\xff\xd8jpeg'}) == ('video', b'\xff\xd8jpeg')
    assert parse_message({'bytes': b'\x02\x00\x01'}) == ('audio', b'\x00\x01')


def test_text():
    assert parse_message({'text': '{"type":"text","text":" hello "}'}) == ('text', 'hello')
    assert parse_message({'text': '{"type":"audio_end"}'}) == ('audio_end', '')


@pytest.mark.parametrize('message', [
    {'bytes': b''}, {'bytes': b'\x01not-jpeg'}, {'bytes': b'\x02\x00'},
    {'bytes': b'\x03xx'}, {'bytes': b'\x01\xff\xd8' + b'x' * MAX_FRAME},
    {'bytes': b'\x02' + b'x' * (MAX_AUDIO + 2)}, {'text': '[]'},
    {'text': '{'}, {'text': '{"type":"text","text":" "}'},
    {'text': '{"type":"text","text":4}'},
])
def test_reject_invalid(message):
    with pytest.raises(ValueError):
        parse_message(message)
