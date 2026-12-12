$ErrorActionPreference = "Stop"

$AppDir = Join-Path $env:LOCALAPPDATA "Programs\Antigravity"
$ResourcesDir = Join-Path $AppDir "resources"
$TargetAsar = Join-Path $ResourcesDir "app.asar"
$ExePath = Join-Path $AppDir "Antigravity.exe"
$VersionFile = Join-Path $AppDir "version"

$CurrentVersion = if (Test-Path $VersionFile) { (Get-Content $VersionFile -Raw).Trim() } else { "unknown" }
$BackupAsar = Join-Path $ResourcesDir ("app.asar.orig." + $CurrentVersion + ".bak")

if (-not (Test-Path $BackupAsar)) {
    $Fallback = Get-ChildItem -Path $ResourcesDir -Filter "app.asar.orig.*.bak" -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if ($Fallback) {
        $BackupAsar = $Fallback.FullName
    } else {
        Write-Error "未找到官方原版备份文件（app.asar.orig.*.bak），可能尚未应用过汉化补丁。"
        exit 1
    }
}

Write-Host "[1/3] 正在关闭运行中的 Antigravity 进程..." -ForegroundColor Yellow
$Procs = Get-Process -Name "Antigravity" -ErrorAction SilentlyContinue
if ($Procs) {
    $Procs | ForEach-Object { $_.CloseMainWindow() | Out-Null }
    Start-Sleep -Seconds 2
    $Remaining = Get-Process -Name "Antigravity" -ErrorAction SilentlyContinue
    if ($Remaining) {
        $Remaining | Stop-Process -Force -ErrorAction SilentlyContinue
        Start-Sleep -Seconds 2
    }
}

$Unlocked = $false
for ($i = 0; $i -lt 20; $i++) {
    try {
        $Stream = [System.IO.File]::Open($TargetAsar, [System.IO.FileMode]::Open, [System.IO.FileAccess]::ReadWrite, [System.IO.FileShare]::None)
        $Stream.Close()
        $Unlocked = $true
        break
    } catch {
        Start-Sleep -Milliseconds 500
    }
}
if (-not $Unlocked) {
    Write-Error "无法获取 app.asar 写入锁，请先完全退出 Antigravity 后重试。"
    exit 1
}

Write-Host "[2/3] 正在从官方备份还原: $BackupAsar" -ForegroundColor Green
Copy-Item -Path $BackupAsar -Destination $TargetAsar -Force

Write-Host "[3/3] 正在重新启动官方原版 Antigravity..." -ForegroundColor Green
Start-Process -FilePath $ExePath
Write-Host "已成功还原为官方英文原版！" -ForegroundColor Green
