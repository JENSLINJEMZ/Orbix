import os
import threading
from pathlib import Path

import pytest

from app import window_agent as agent
from app.agent_contracts import ExecutionMode as Mode
from app.safety_policy import AuthorizationContext, Permission

SCREEN = {"identity": "1/2/3", "controls": [
    {"id": "a", "label": "Edit field", "kind": "type_text", "rect": [2,3,4,5]},
    {"id": "b", "label": "Calculate", "kind": "click", "rect": [3,4,5,6]},
]}


def test_local_plan_and_stale_targets():
    plan = agent.propose("0 Hello world\n1", Mode.GUIDE, SCREEN, False)
    assert len(plan.steps) == 2
    step = plan.steps[0]
    assert step.action.parameters["text"] == "Hello world"
    assert agent.check_target(SCREEN, step, SCREEN)["id"] == "a"
    for changed in (dict(SCREEN, identity="new"), dict(SCREEN, controls=[]),
                    dict(SCREEN, controls=[dict(SCREEN["controls"][0], label="New")])):
        with pytest.raises(ValueError):
            agent.check_target(SCREEN, step, changed)


@pytest.mark.parametrize("choice", [
    {"control": -1}, {"control": True}, {"control": 4}, {"control": 0, "text": "invented"},
    {"control": 1, "text": "Hello"}, {"control": 1, "command": "bad"},
])
def test_reject_invalid_plan(choice):
    with pytest.raises((ValueError, IndexError)):
        agent.make_plan("Hello", Mode.DRIVE, SCREEN, [choice])


@pytest.mark.parametrize("mode", list(Mode))
def test_no_implicit_execution(mode):
    step = agent.propose("1", mode, SCREEN, False).steps[0]
    with pytest.raises(PermissionError):
        agent.access(3, threading.Event(), snapshot=SCREEN, step=step, context=AuthorizationContext(mode))


@pytest.mark.skipif(os.name != "nt", reason="Windows bridge")
def test_windows_handshake_without_desktop(monkeypatch):
    script = Path(agent.__file__).with_name("window_access.ps1").read_text()
    fake = script.split("$window =")[0] + r'''
if ($request.execute) {
    [Console]::WriteLine('READY')
    if ([Console]::ReadLine() -ceq 'GO' -and $request.text -ceq 'hello "test"') {
        [Console]::WriteLine('OK')
    }
} else { [Console]::WriteLine('{"controls":[]}') }
'''
    monkeypatch.setattr(Path, "read_text", lambda *args, **kw: fake)
    stop = threading.Event()
    context = AuthorizationContext(Mode.BACKGROUND, set(Permission), confirmed=True, bound_control=True)
    assert agent.access(3, stop, context=context) == {"controls": []}
    step = agent.propose('0 hello "test"', Mode.BACKGROUND, SCREEN, False).steps[0]
    agent.access(3, stop, snapshot=SCREEN, step=step, context=context)
    stop.set()
    with pytest.raises(InterruptedError):
        agent.access(3, stop, snapshot=SCREEN, step=step, context=context)
    stop.clear()
    monkeypatch.setattr(agent, "foreground", lambda: 99)
    drive = AuthorizationContext(Mode.DRIVE, set(Permission), True, True, True)
    with pytest.raises(PermissionError):
        agent.access(3, stop, snapshot=SCREEN, step=step, context=drive)
    monkeypatch.setattr(agent, "foreground", lambda: 3)
    positions = iter([(0, 0), (1, 0)])
    monkeypatch.setattr(agent, "cursor", lambda: next(positions))
    with pytest.raises(PermissionError, match="takeover"):
        agent.access(3, stop, snapshot=SCREEN, step=step, context=drive)
