# Removes Python 3.10 entries from the USER Path (registry), keeps a backup.
$log = Join-Path $PSScriptRoot 'setup_log.txt'
$key = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey('Environment', $true)
$raw = $key.GetValue('Path', '', [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames)
Set-Content -Path (Join-Path $PSScriptRoot 'path_backup_user.txt') -Value $raw -Encoding UTF8
$parts = $raw -split ';' | Where-Object { $_ -ne '' }
$keep = $parts | Where-Object { $_ -notmatch 'Python310' }
$removed = $parts | Where-Object { $_ -match 'Python310' }
$key.SetValue('Path', ($keep -join ';'), [Microsoft.Win32.RegistryValueKind]::ExpandString)
$key.Close()
# notify Windows that environment changed
[Environment]::SetEnvironmentVariable('BSBOT_TMP', '1', 'User')
[Environment]::SetEnvironmentVariable('BSBOT_TMP', $null, 'User')
Add-Content $log "USER PATH removed: $($removed -join ' | ')"
Add-Content $log "USER PATH now: $($keep -join ' | ')"
$machine = [Environment]::GetEnvironmentVariable('Path', 'Machine')
$m310 = ($machine -split ';') | Where-Object { $_ -match 'Python310' }
if ($m310) { Add-Content $log "MACHINE_PATH_HAS_310 (needs admin): $($m310 -join ' | ')" }
else { Add-Content $log "Machine PATH has no Python310" }
