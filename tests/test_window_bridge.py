"""Run the packaged PowerShell traversal against synthetic accessibility nodes."""
import os
from pathlib import Path
import threading

import pytest

from app import window_agent as agent
from app.agent_contracts import ExecutionMode
from app.safety_policy import AuthorizationContext, Permission


@pytest.mark.skipif(os.name != "nt", reason="Windows UI Automation types")
def test_bound_control_and_secure_exclusion(monkeypatch):
    script = Path(agent.__file__).with_name("window_access.ps1").read_text()
    fake = r'''
$window = [pscustomobject]@{root=$true}
$owner = Get-Process -Id $PID
$owner = [pscustomobject]@{Id=42; StartTime=@{Ticks=1}; ProcessName='Fake'}
$walker = [pscustomobject]@{}
$walker | Add-Member ScriptMethod GetFirstChild {
    param($parent)
    if (!$parent.root) { return }
    $node = [pscustomobject]@{Current=@{
        ProcessId=42; IsPassword=$true; IsEnabled=$true; IsOffscreen=$false
        ControlType=@{ProgrammaticName='ControlType.Button'}
        Name='Private'; BoundingRectangle=@{X=10;Y=20;Width=30;Height=40;IsEmpty=$false}
    }}
    $node | Add-Member ScriptMethod GetRuntimeId { return @(1,2) }
    $node | Add-Member ScriptMethod TryGetCurrentPattern {
        param($type,$result)
        $result.Value = [pscustomobject]@{}
        $result.Value | Add-Member ScriptMethod Invoke { return }
        return $true
    }
    return $node
}
$walker | Add-Member ScriptMethod GetNextSibling {
    param($node)
    if ($node.Current.IsPassword) {
        $node.Current.IsPassword = $false
        $node.Current.Name = 'Add'
        return $node
    }
}
'''
    source = script[:script.index("$window =")] + fake + script[script.index("$identity ="):]
    source = source.replace("$walker = [Windows.Automation.TreeWalker]::ControlViewWalker", "")
    monkeypatch.setattr(Path, "read_text", lambda *args, **kw: source)
    stop = threading.Event()
    context = AuthorizationContext(ExecutionMode.BACKGROUND, set(Permission), confirmed=True, bound_control=True)
    snapshot = agent.access(3, stop, context=context)
    assert snapshot["controls"] == [{"id":"1.2", "kind":"click", "label":"Add", "rect":[10,20,30,40]}]
    step = agent.propose("0", context.mode, snapshot, False).steps[0]
    agent.access(3, stop, snapshot=snapshot, step=step, context=context)
    snapshot["controls"][0]["rect"][0] += 1
    with pytest.raises(InterruptedError):
        agent.access(3, stop, snapshot=snapshot, step=step, context=context)
