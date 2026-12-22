from app.audio_playback import PlaybackBuffer


def test_prebuffer_preserves_chunks():
    audio = PlaybackBuffer(prebuffer=8)
    audio.push(b"abcd")
    assert audio.read(4) == bytes(4)
    audio.push(b"efgh")
    assert audio.read(4) == b"abcd"
    assert audio.read(4) == b"efgh"
    assert audio.active


def test_short_tail_and_interrupt():
    audio = PlaybackBuffer(prebuffer=8)
    audio.push(b"abc")
    audio.finish()
    assert audio.read(4) == b"abc\0"
    audio.push(b"more audio")
    audio.clear()
    assert not audio.active
    assert audio.read(4) == bytes(4)
