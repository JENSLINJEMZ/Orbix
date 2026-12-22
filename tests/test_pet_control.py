import os
from types import SimpleNamespace

import pytest

from app import pet_control


@pytest.mark.skipif(os.name != "nt", reason="Windows process tree")
def test_stop_pet_ends_launcher_and_children(monkeypatch):
    calls = []
    process = SimpleNamespace(pid=1234, poll=lambda: None, wait=lambda timeout: 0)
    monkeypatch.setattr(pet_control, "_pet", process)
    monkeypatch.setattr(pet_control.subprocess, "run",
                        lambda args, **kwargs: calls.append(args) or SimpleNamespace(returncode=0))
    assert pet_control.stop_pet() == {"running": False}
    assert calls[0][1:] == ["/PID", "1234", "/T", "/F"]
