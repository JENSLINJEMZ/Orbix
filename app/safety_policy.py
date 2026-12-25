"""Pure V2 action authorization policy. This module never performs actions."""

from dataclasses import dataclass
from enum import Enum

from .agent_contracts import ActionKind, ActionRequest, ExecutionMode


class Permission(str, Enum):
    SCREEN_CAPTURE = "screen_capture"
    DESKTOP_CONTROL = "desktop_control"


@dataclass(frozen=True, slots=True)
class AuthorizationContext:
    mode: ExecutionMode
    permissions: frozenset[Permission] = frozenset()
    drive_consent: bool = False
    confirmed: bool = False
    bound_control: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.mode, ExecutionMode) or any(
            type(flag) is not bool for flag in (self.drive_consent, self.confirmed, self.bound_control)
        ):
            raise ValueError("Invalid authorization context")
        object.__setattr__(self, "permissions", frozenset(self.permissions))


@dataclass(frozen=True, slots=True)
class AuthorizationDecision:
    allowed: bool
    requires_confirmation: bool
    reason: str


_HIGH_IMPACT_ACTIONS = frozenset({
    ActionKind.FILE_CHANGE,
    ActionKind.SEND_MESSAGE,
    ActionKind.PURCHASE,
})
_ALWAYS_DENIED = frozenset({
    ActionKind.ENTER_CREDENTIALS,
    ActionKind.SHELL_COMMAND,
})


def authorize_action(
    action: ActionRequest,
    context: AuthorizationContext,
) -> AuthorizationDecision:
    """Decide whether a proposed action may proceed under current consent.

    BACKGROUND requires a bound accessibility control. DRIVE requires a granted permission
    and an explicit per-session opt-in. A caller must still verify target
    freshness and obtain an execution acknowledgment before acting.
    """

    if action.kind in _ALWAYS_DENIED:
        return AuthorizationDecision(False, False, "This action type is disabled by V2 policy.")

    if action.kind == ActionKind.OBSERVE_SCREEN:
        if Permission.SCREEN_CAPTURE not in context.permissions:
            return AuthorizationDecision(False, False, "Screen capture permission is not granted.")
        return AuthorizationDecision(True, False, "Screen capture is permitted.")

    if action.kind == ActionKind.GET_ACTIVE_WINDOW:
        return AuthorizationDecision(True, False, "Active-window metadata is read-only.")

    if context.mode == ExecutionMode.DRY_RUN:
        return AuthorizationDecision(False, False, "Dry-run mode does not execute actions.")

    if context.mode == ExecutionMode.GUIDE:
        if action.kind == ActionKind.HIGHLIGHT:
            return AuthorizationDecision(True, False, "Guide mode may display local annotations.")
        return AuthorizationDecision(False, False, "Guide mode never injects desktop input.")

    if context.mode == ExecutionMode.BACKGROUND:
        if (context.bound_control and action.target and action.kind in {ActionKind.CLICK, ActionKind.TYPE_TEXT}
                and Permission.DESKTOP_CONTROL in context.permissions):
            return AuthorizationDecision(context.confirmed, not context.confirmed,
                                         "A bound control requires individual approval.")
        return AuthorizationDecision(False, False, "Background mode is read-only until a safe target adapter is available.")

    if context.mode != ExecutionMode.DRIVE:
        return AuthorizationDecision(False, False, "Unknown execution mode.")
    if not context.drive_consent:
        return AuthorizationDecision(False, False, "Drive mode needs explicit session consent.")
    if Permission.DESKTOP_CONTROL not in context.permissions:
        return AuthorizationDecision(False, False, "Desktop-control permission is not granted.")

    if action.kind in _HIGH_IMPACT_ACTIONS and not context.confirmed:
        return AuthorizationDecision(False, True, "This action needs a separate user confirmation.")

    if action.kind in {
        ActionKind.LAUNCH_APPLICATION,
        ActionKind.CLICK,
        ActionKind.TYPE_TEXT,
        ActionKind.SCROLL,
        ActionKind.FILE_CHANGE,
        ActionKind.SEND_MESSAGE,
        ActionKind.PURCHASE,
    }:
        return AuthorizationDecision(True, False, "Drive consent and desktop-control permission are present.")

    return AuthorizationDecision(False, False, "The action is not supported by this policy.")
