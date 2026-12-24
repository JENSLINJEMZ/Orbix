import pytest

from app.agent_contracts import (
    ActionKind,
    ActionRequest,
    AgentPlan,
    ExecutionMode,
    PlannedStep,
)
from app.safety_policy import (
    AuthorizationContext,
    Permission,
    authorize_action,
)


def action(kind: ActionKind) -> ActionRequest:
    return ActionRequest(action_id="action-1", kind=kind, target="Editor")


def test_plan_rejects_duplicate_action_ids():
    steps = (
        PlannedStep("step-1", "Inspect", action(ActionKind.GET_ACTIVE_WINDOW)),
        PlannedStep("step-2", "Inspect again", action(ActionKind.OBSERVE_SCREEN)),
    )
    with pytest.raises(ValueError, match="action IDs must be unique"):
        AgentPlan("task-1", "Inspect the desktop", ExecutionMode.DRY_RUN, steps)


def test_action_rejects_non_scalar_parameters():
    with pytest.raises(TypeError, match="scalar values"):
        ActionRequest("action-1", ActionKind.CLICK, parameters={"point": (4, 5)})


def test_action_parameters_are_copied_and_read_only():
    supplied = {"button": "left"}
    request = ActionRequest("action-1", ActionKind.CLICK, parameters=supplied)
    supplied["button"] = "right"
    assert request.parameters["button"] == "left"
    with pytest.raises(TypeError):
        request.parameters["button"] = "right"


def test_screen_observation_requires_explicit_permission():
    denied = authorize_action(
        action(ActionKind.OBSERVE_SCREEN),
        AuthorizationContext(ExecutionMode.DRY_RUN),
    )
    allowed = authorize_action(
        action(ActionKind.OBSERVE_SCREEN),
        AuthorizationContext(
            ExecutionMode.DRY_RUN,
            permissions=frozenset({Permission.SCREEN_CAPTURE}),
        ),
    )
    assert not denied.allowed
    assert allowed.allowed


def test_drive_input_requires_consent_and_control_permission():
    request = action(ActionKind.CLICK)
    no_consent = authorize_action(
        request,
        AuthorizationContext(
            ExecutionMode.DRIVE,
            permissions=frozenset({Permission.DESKTOP_CONTROL}),
        ),
    )
    no_permission = authorize_action(
        request,
        AuthorizationContext(ExecutionMode.DRIVE, drive_consent=True),
    )
    permitted = authorize_action(
        request,
        AuthorizationContext(
            ExecutionMode.DRIVE,
            permissions=frozenset({Permission.DESKTOP_CONTROL}),
            drive_consent=True,
        ),
    )
    assert not no_consent.allowed
    assert not no_permission.allowed
    assert permitted.allowed


@pytest.mark.parametrize(
    "kind",
    [ActionKind.FILE_CHANGE, ActionKind.SEND_MESSAGE, ActionKind.PURCHASE],
)
def test_high_impact_actions_need_confirmation(kind):
    context = AuthorizationContext(
        ExecutionMode.DRIVE,
        permissions=frozenset({Permission.DESKTOP_CONTROL}),
        drive_consent=True,
    )
    pending = authorize_action(action(kind), context)
    approved = authorize_action(
        action(kind),
        AuthorizationContext(
            ExecutionMode.DRIVE,
            permissions=context.permissions,
            drive_consent=True,
            confirmed=True,
        ),
    )
    assert not pending.allowed
    assert pending.requires_confirmation
    assert approved.allowed


@pytest.mark.parametrize("kind", [ActionKind.ENTER_CREDENTIALS, ActionKind.SHELL_COMMAND])
def test_sensitive_or_arbitrary_execution_is_denied(kind):
    result = authorize_action(
        action(kind),
        AuthorizationContext(
            ExecutionMode.DRIVE,
            permissions=frozenset({Permission.DESKTOP_CONTROL}),
            drive_consent=True,
            confirmed=True,
        ),
    )
    assert not result.allowed
    assert not result.requires_confirmation


def test_background_mode_is_read_only_for_now():
    result = authorize_action(
        action(ActionKind.CLICK),
        AuthorizationContext(
            ExecutionMode.BACKGROUND,
            permissions=frozenset({Permission.DESKTOP_CONTROL}),
            drive_consent=True,
        ),
    )
    assert not result.allowed
    assert "read-only" in result.reason
