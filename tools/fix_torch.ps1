$dir = $PSScriptRoot
$log = Join-Path $dir 'torch_log.txt'
$py = Join-Path $dir 'yolo-env\Scripts\python.exe'
Set-Content -Path $log -Value "==== fix_torch $(Get-Date) ====" -Encoding UTF8
function L($t) { $t | Out-File -FilePath $log -Append -Encoding utf8 }

L ("MACHINE PATH now: " + [Environment]::GetEnvironmentVariable('Path', 'Machine'))
L ("USER PATH now: " + [Environment]::GetEnvironmentVariable('Path', 'User'))

Write-Host "Ставлю PyTorch для видеокарты только из официального CUDA-репозитория (~2.5 ГБ)..."
& $py -m pip uninstall -y torch torchvision 2>&1 | Out-File -FilePath $log -Append -Encoding utf8
& $py -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cu129 2>&1 | Out-File -FilePath $log -Append -Encoding utf8
L "pip exit: $LASTEXITCODE"
$check = & $py -c "import torch, torchvision; from ultralytics import YOLO; print('torch', torch.__version__, '| cuda', torch.cuda.is_available(), '|', torch.cuda.get_device_name(0) if torch.cuda.is_available() else '-')" 2>&1 | Out-String
L "CHECK: $check"
Write-Host $check
L "==== done ===="
Write-Host "Готово."
