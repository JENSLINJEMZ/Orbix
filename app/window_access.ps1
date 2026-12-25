$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$request = [Console]::ReadLine() | ConvertFrom-Json
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
$window = [Windows.Automation.AutomationElement]::FromHandle([IntPtr]([long]$request.handle))
$owner = Get-Process -Id $window.Current.ProcessId
$identity = "$($owner.Id)/$($owner.StartTime.Ticks)/$($request.handle)"
if ($request.identity -and $identity -cne $request.identity) { throw 'Window changed' }
$walker = [Windows.Automation.TreeWalker]::ControlViewWalker
$queue = [Collections.Queue]::new()
$queue.Enqueue($window)
$controls = @()
$visited = 0
$private = $false
while ($queue.Count -and $visited -lt 600) {
    $node = $walker.GetFirstChild($queue.Dequeue())
    while ($null -ne $node -and $visited -lt 600) {
        $visited++
        $info = $node.Current
        if ($info.IsPassword -or $info.ProcessId -ne $owner.Id) { $private = $true }
        if (!$info.IsPassword -and $info.ProcessId -eq $owner.Id) {
            $kind = $info.ControlType.ProgrammaticName
            if ($kind -ne 'ControlType.Edit') { $queue.Enqueue($node) }
            $pattern = $null
            $action = ''
            if ($info.IsEnabled -and !$info.IsOffscreen) {
                if ($kind -eq 'ControlType.Edit' -and $node.TryGetCurrentPattern([Windows.Automation.ValuePattern]::Pattern, [ref]$pattern) -and !$pattern.Current.IsReadOnly) {
                    $action = 'type_text'
                } elseif ($kind -in 'ControlType.Button','ControlType.Hyperlink','ControlType.MenuItem' -and $node.TryGetCurrentPattern([Windows.Automation.InvokePattern]::Pattern, [ref]$pattern)) {
                    $action = 'click'
                }
            }
            if ($action) {
                $box = $info.BoundingRectangle
                $label = if ($action -eq 'type_text') { 'Edit field' } else { $info.Name }
                if ($label -and $label.Length -le 120 -and !$box.IsEmpty) {
                    $item = [ordered]@{
                        id = ($node.GetRuntimeId() -join '.')
                        label = $label
                        kind = $action
                        rect = @([int]$box.X,[int]$box.Y,[int]$box.Width,[int]$box.Height)
                    }
                    if ($request.target -and $item.id -ceq $request.target.id) {
                        if ($item.kind -cne $request.target.kind -or $label -cne $request.target.label -or
                            ($item.rect -join ',') -ne ($request.target.rect -join ',') -or $node.Current.IsPassword) { throw 'Control changed' }
                        if ($request.execute) {
                            [Console]::WriteLine('READY')
                            if ([Console]::ReadLine() -cne 'GO') { throw 'Cancelled' }
                            if ($action -eq 'click') { $pattern.Invoke() }
                            else { $pattern.SetValue([string]$request.text) }
                            [Console]::WriteLine('OK')
                            exit
                        }
                    }
                    $controls += $item
                }
            }
        }
        $node = $walker.GetNextSibling($node)
    }
}
if ($request.execute) { throw 'Missing control' }
[Console]::WriteLine((@{identity=$identity; app=$owner.ProcessName; controls=$controls; private=($private -or $visited -ge 600)} | ConvertTo-Json -Compress -Depth 5))
