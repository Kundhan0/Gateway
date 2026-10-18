$startupPath = [System.Environment]::GetFolderPath('Startup')
$shortcutPath = Join-Path $startupPath 'ClaudeGateway.lnk'
$wsh = New-Object -ComObject WScript.Shell
$shortcut = $wsh.CreateShortcut($shortcutPath)
$shortcut.TargetPath = 'C:\Users\kundhan\.gemini\antigravity\scratch\gateway\start_gateway.bat'
$shortcut.WorkingDirectory = 'C:\Users\kundhan\.gemini\antigravity\scratch\gateway'
$shortcut.WindowStyle = 7
$shortcut.Description = 'Smart AI Gateway & Quota Manager'
$shortcut.Save()
Write-Host "Updated Startup shortcut at: $shortcutPath"
