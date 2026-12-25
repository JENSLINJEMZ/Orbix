from threading import Event
from unittest.mock import Mock

from app.task_window import TaskWindow
from app.window_agent import ExecutionMode, propose


def test_dictation_only_uses_user_speech():
    panel = Mock(listening=True, owns_mic=True)
    panel.pet.voice = True
    TaskWindow.voice_event(panel, "transcript", "assistant")
    TaskWindow.voice_event(panel, "user_transcript", "தமிழ்")
    panel.goal.insert.assert_called_once_with("end", "தமிழ்")
    TaskWindow.end_dictation(panel)
    panel.pet.set_voice.assert_called_once_with(False)
    assert not panel.listening


def test_dictation_preserves_existing_voice_session():
    panel = Mock(listening=True, owns_mic=False)
    TaskWindow.end_dictation(panel)
    panel.pet.set_voice.assert_not_called()


def test_each_approval_consumed_once_and_old_callbacks_ignored():
    panel = Mock()
    panel.plan = propose("0\n0", ExecutionMode.BACKGROUND, {"controls": [
        {"id": "calc", "kind": "click", "label": "Add"}]}, False)
    panel.index = 0
    panel.paused = False
    panel.stop_event = Event()
    pending = panel.approved = tuple(step.action.action_id for step in panel.plan.steps)
    TaskWindow.advance(panel)
    panel.dispatch.assert_called_once_with(panel.plan.steps[0], ExecutionMode.BACKGROUND)
    assert panel.approved == pending[1:]
    TaskWindow.continue_sequence(panel, panel.stop_event, pending)
    panel.advance.assert_not_called()
    panel.index = 1
    TaskWindow.continue_sequence(panel, panel.stop_event, panel.approved)
    panel.advance.assert_called_once()
    panel.advance.reset_mock()
    TaskWindow.toggle(panel)
    assert panel.paused and not panel.approved
    TaskWindow.toggle(panel)
    TaskWindow.continue_sequence(panel, panel.stop_event, pending[1:])
    panel.advance.assert_not_called()
    panel.stop_event.set()
    TaskWindow.advance(panel)
    assert panel.dispatch.call_count == 1


def test_wrong_action_id_stops_before_dispatch():
    panel = Mock(paused=False, index=0, approved=("different",), stop_event=Event())
    panel.plan = propose("0", ExecutionMode.BACKGROUND, {"controls": [
        {"id": "button", "kind": "click", "label": "Add"}]}, False)
    TaskWindow.advance(panel)
    panel.stop.assert_called_once()
    panel.dispatch.assert_not_called()
