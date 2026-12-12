$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$AppDir = Join-Path $env:LOCALAPPDATA "Programs\Antigravity"
$ResourcesDir = Join-Path $AppDir "resources"
$TargetAsar = Join-Path $ResourcesDir "app.asar"
$ExePath = Join-Path $AppDir "Antigravity.exe"
$PatchedAsar = Join-Path $ScriptDir "dist\app.asar.zh"
$ManifestPath = Join-Path $ScriptDir "dist\patch_manifest.json"
$BuilderScript = Join-Path $ScriptDir "patch_electron.py"

if (-not (Test-Path $TargetAsar)) {
    Write-Error "未找到 Antigravity 安装文件: $TargetAsar"
    exit 1
}

$CurrentHash = (Get-FileHash -Path $TargetAsar -Algorithm SHA256).Hash.ToLowerInvariant()

# Rebuild patched ASAR automatically if missing or if Antigravity updated to a new app.asar
$NeedBuild = -not (Test-Path $PatchedAsar) -or -not (Test-Path $ManifestPath)
$Manifest = $null
if (-not $NeedBuild) {
    $Manifest = Get-Content $ManifestPath -Raw -Encoding UTF8 | ConvertFrom-Json
    $PatchedHash = ($Manifest.patched_sha256 + "").ToLowerInvariant()
    $SourceHash = ($Manifest.source_sha256 + "").ToLowerInvariant()
    if ($CurrentHash -ne $PatchedHash -and $CurrentHash -ne $SourceHash) {
        Write-Host "[INFO] 检测到 Antigravity 已更新为新版本，正在为新版本现场重新生成汉化补丁..." -ForegroundColor Cyan
        $NeedBuild = $true
    }
}

if ($NeedBuild) {
    Write-Host "[1/4] 正在为当前版本构建简体中文汉化补丁..." -ForegroundColor Cyan
    & python3 $BuilderScript
    if ($LASTEXITCODE -ne 0) {
        Write-Error "生成汉化补丁失败，请检查 Python 输出。"
        exit 1
    }
    $Manifest = Get-Content $ManifestPath -Raw -Encoding UTF8 | ConvertFrom-Json
}

$AppVer = $Manifest.app_version
$SrcShort = ($Manifest.source_sha256 + "").Substring(0, 8)
$BackupAsar = Join-Path $ResourcesDir ("app.asar.orig." + $AppVer + "." + $SrcShort + ".bak")
$PatchedHash = ($Manifest.patched_sha256 + "").ToLowerInvariant()

Write-Host "[2/4] 正在关闭运行中的 Antigravity 进程以释放文件锁..." -ForegroundColor Yellow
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

# Wait up to 10 seconds for app.asar file lock to release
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
    Write-Error "无法获取 app.asar 写入锁，请先完全退出 Antigravity（包括系统托盘图标）后重试。"
    exit 1
}

if (-not (Test-Path $BackupAsar) -and $CurrentHash -ne $PatchedHash) {
    Write-Host "[3/4] 备份当前版本官方原版 app.asar -> $BackupAsar" -ForegroundColor Green
    Copy-Item -Path $TargetAsar -Destination $BackupAsar -Force
} else {
    Write-Host "[3/4] 官方原版备份已就绪: $BackupAsar" -ForegroundColor Gray
}

Write-Host "[4/4] 正在应用 Antigravity $AppVer 简体中文汉化补丁并重新启动..." -ForegroundColor Green
Copy-Item -Path $PatchedAsar -Destination $TargetAsar -Force

Start-Process -FilePath $ExePath
Write-Host ""
Write-Host "汉化应用成功（Antigravity $AppVer）！正在启动..." -ForegroundColor Green
Write-Host "提示：按 Ctrl+Alt+L 或 Alt+Shift+L 可随时一键切换 中文 / English 原版。" -ForegroundColor Cyan
