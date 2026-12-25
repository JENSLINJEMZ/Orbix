"""Typed contracts for the ORBits V2 agent boundary.

These types describe plans and requests only. They do not perform desktop I/O.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from types import MappingProxyType
from typing import Mapping


class ExecutionMode(str, Enum):
    DRY_RUN = "dry_run"
    GUIDE = "guide"
    BACKGROUND = "background"
    DRIVE = "drive"


class TaskStatus(str, Enum):
    QUEUED = "queued"
    PLANNING = "planning"
    WAITING_FOR_APPROVAL = "waiting_for_approval"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ActionKind(str, Enum):
    OBSERVE_SCREEN = "observe_screen"
    GET_ACTIVE_WINDOW = "get_active_window"
    HIGHLIGHT = "highlight"
    LAUNCH_APPLICATION = "launch_application"
    CLICK = "click"
    TYPE_TEXT = "type_text"
    SCROLL = "scroll"
    FILE_CHANGE = "file_change"
    SEND_MESSAGE = "send_message"
    PURCHASE = "purchase"
    ENTER_CREDENTIALS = "enter_credentials"
    SHELL_COMMAND = "shell_command"


@dataclass(frozen=True, slots=True)
class ActionRequest:
    """A proposed action with no executable command-string field."""

    action_id: str
    kind: ActionKind
    target: str = ""
    summary: str = ""
    parameters: Mapping[str, str | int | float | bool] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.kind, ActionKind):
            raise ValueError("Unknown action kind")
        object.__setattr__(self, "parameters", MappingProxyType(dict(self.parameters)))
        if not self.action_id.strip():
            raise ValueError("action_id must not be empty")
        if len(self.action_id) > 128:
            raise ValueError("action_id must be 128 characters or fewer")
        if len(self.target) > 512:
            raise ValueError("target must be 512 characters or fewer")
        if len(self.summary) > 2000:
            raise ValueError("summary must be 2000 characters or fewer")
        if len(self.parameters) > 32:
            raise ValueError("an action may have at most 32 parameters")
        for key, value in self.parameters.items():
            if not key or len(key) > 128:
                raise ValueError("parameter names must be 1 to 128 characters")
            if not isinstance(value, (str, int, float, bool)):
                raise TypeError("action parameters must be scalar values")
            if isinstance(value, str) and len(value) > 4000:
                raise ValueError("string action parameters must be 4000 characters or fewer")


@dataclass(frozen=True, slots=True)
class PlannedStep:
    step_id: str
    instruction: str
    action: ActionRequest

    def __post_init__(self) -> None:
        if not self.step_id.strip():
            raise ValueError("step_id must not be empty")
        if not self.instruction.strip():
            raise ValueError("instruction must not be empty")
        if len(self.instruction) > 2000:
            raise ValueError("instruction must be 2000 characters or fewer")


@dataclass(frozen=True, slots=True)
class AgentPlan:
    task_id: str
    objective: str
    mode: ExecutionMode
    steps: tuple[PlannedStep, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "steps", tuple(self.steps))
        if not self.task_id.strip():
            raise ValueError("task_id must not be empty")
        if not self.objective.strip():
            raise ValueError("objective must not be empty")
        if len(self.objective) > 4000:
            raise ValueError("objective must be 4000 characters or fewer")
        if len(self.steps) > 100:
            raise ValueError("a plan may have at most 100 steps")
        step_ids = [step.step_id for step in self.steps]
        action_ids = [step.action.action_id for step in self.steps]
        if len(step_ids) != len(set(step_ids)):
            raise ValueError("step IDs must be unique within a plan")
        if len(action_ids) != len(set(action_ids)):
            raise ValueError("action IDs must be unique within a plan")
