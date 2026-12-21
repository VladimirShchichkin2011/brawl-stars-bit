# Ярлык «BS Bot» на рабочем столе (с логотипом)
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$desk = [Environment]::GetFolderPath('Desktop')
$sh = New-Object -ComObject WScript.Shell
$lnk = $sh.CreateShortcut((Join-Path $desk 'BS Bot.lnk'))
$lnk.TargetPath = Join-Path $root 'yolo-env\Scripts\pythonw.exe'
$lnk.Arguments = '"' + (Join-Path $root 'app_server.py') + '"'
$lnk.WorkingDirectory = $root
$lnk.IconLocation = (Join-Path $root 'logo.ico')
$lnk.Save()
Write-Host "Ярлык создан: $desk\BS Bot.lnk"
