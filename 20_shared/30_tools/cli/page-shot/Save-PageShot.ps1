#requires -Version 7
# 用途：headless Edge 截頁面 PNG（本機 HTML 或 http 網址），經 browser-driver 的 Playwright；預設截視窗 1 張，-FullPage 截整頁並依 -SegmentHeight 切段
# 用法：pwsh -NoProfile -File Save-PageShot.ps1 -Page <絕對路徑|http(s) 網址> -Out <png 絕對路徑> [-Width 1280] [-Height 900] [-WaitSelector <css>] [-WaitGone <css>] [-WaitMs 0] [-FullPage [-SegmentHeight 1600] [-Overlap 80] [-MaxSegments 20]] [-Force]
# 結束碼：0 成｜1 拒，未動檔｜2 中途失敗
param(
    [Parameter(Mandatory)][string]$Page,
    [Parameter(Mandatory)][string]$Out,
    [int]$Width = 1280,
    [int]$Height = 900,
    [switch]$FullPage,
    [int]$SegmentHeight = 1600,
    [int]$Overlap = 80,
    [int]$MaxSegments = 20,
    [int]$TimeoutSec = 60,
    [string]$WaitSelector = '',
    [string]$WaitGone = '',
    [int]$WaitMs = 0,
    [string]$EdgePath = '',
    [switch]$Force
)
$ErrorActionPreference = 'Stop'

$Tool = 'page-shot'
$MinSize = 200
$MaxSize = 8000
$MinSegment = 400
$MaxSegment = 4000
$MaxSegmentCount = 50
$Core = Join-Path $PSScriptRoot 'page-shot.mjs'
# F139 (L####): default Edge location per platform; -EdgePath overrides
$EdgeDefaults = @{
    Windows = 'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
    MacOS   = '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge'
    Linux   = '/usr/bin/microsoft-edge'
}
if (-not $EdgePath) {
    $EdgePath = if ($IsMacOS) { $EdgeDefaults.MacOS } elseif ($IsLinux) { $EdgeDefaults.Linux } else { $EdgeDefaults.Windows }
}

function Out-Msg([string]$Level, [string]$Msg) { Write-Output "[$Tool] $Level $Msg" }

$dir = $PSScriptRoot
while ($dir -and -not ((Test-Path -LiteralPath (Join-Path $dir '10_rulebook') -PathType Container) -and (Test-Path -LiteralPath (Join-Path $dir '20_shared') -PathType Container))) { $dir = Split-Path $dir -Parent }
if (-not $dir) { Out-Msg 'STOP' '找不到根目錄（同時有 10_rulebook 與 20_shared 的夾）'; exit 1 }
$Scratch = Join-Path $dir '20_shared\20_work\scratch\page-shot'
# F026 (L####): log goes to usage/logs/page-shot per co-13; scratch keeps only half-finished files
$LogDir = Join-Path $dir '20_shared/20_work/usage/logs/page-shot'
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
$LogFile = Join-Path $LogDir ((Get-Date -Format 'yyyyMMdd') + '.log')

# 參數驗
if ($Page -match '^https?://') { $url = $Page }
elseif ([IO.Path]::IsPathFullyQualified($Page) -and (Test-Path -LiteralPath $Page -PathType Leaf)) { $url = ([Uri]$Page).AbsoluteUri }
else { Out-Msg 'STOP' "-Page 須為存在的絕對路徑或 http(s) 網址：$Page"; exit 1 }
if (-not [IO.Path]::IsPathFullyQualified($Out) -or $Out -notmatch '\.png$') { Out-Msg 'STOP' "-Out 須為 .png 絕對路徑：$Out"; exit 1 }
$outDir = Split-Path $Out -Parent
if (-not (Test-Path -LiteralPath $outDir -PathType Container)) { Out-Msg 'STOP' "-Out 所在夾不存在：$Out"; exit 1 }
if (Test-Path -LiteralPath $Out -PathType Container) { Out-Msg 'STOP' "-Out 是資料夾：$Out"; exit 1 }
foreach ($p in ,@('Width', $Width) + ,@('Height', $Height)) {
    if ($p[1] -lt $MinSize -or $p[1] -gt $MaxSize) { Out-Msg 'STOP' "-$($p[0]) 限 $MinSize–$MaxSize：$($p[1])"; exit 1 }
}
if ($SegmentHeight -lt $MinSegment -or $SegmentHeight -gt $MaxSegment) { Out-Msg 'STOP' "-SegmentHeight 限 $MinSegment–$MaxSegment：$SegmentHeight"; exit 1 }
if ($Overlap -lt 0 -or $Overlap -gt [int]($SegmentHeight / 2)) { Out-Msg 'STOP' "-Overlap 限 0–$([int]($SegmentHeight / 2))（-SegmentHeight 之半）：$Overlap"; exit 1 }
if ($MaxSegments -lt 1 -or $MaxSegments -gt $MaxSegmentCount) { Out-Msg 'STOP' "-MaxSegments 限 1–$MaxSegmentCount：$MaxSegments"; exit 1 }
if ($TimeoutSec -lt 5 -or $TimeoutSec -gt 600) { Out-Msg 'STOP' "-TimeoutSec 限 5–600：$TimeoutSec"; exit 1 }
if ($WaitMs -lt 0 -or $WaitMs -gt 60000) { Out-Msg 'STOP' "-WaitMs 限 0–60000：$WaitMs"; exit 1 }
if ($WaitMs -ge $TimeoutSec * 1000) { Out-Msg 'STOP' "-WaitMs 須小於 -TimeoutSec×1000：$WaitMs"; exit 1 }
if ($Page -match '"') { Out-Msg 'STOP' '-Page 不得含雙引號'; exit 1 }
foreach ($p in ,@('WaitSelector', $WaitSelector) + ,@('WaitGone', $WaitGone)) {
    if ($p[1] -match '"') { Out-Msg 'STOP' "-$($p[0]) 不得含雙引號"; exit 1 }
}
if (-not (Test-Path -LiteralPath $EdgePath -PathType Leaf)) { Out-Msg 'STOP' "找不到 Edge：$EdgePath"; exit 1 }
if (-not (Get-Command node -ErrorAction SilentlyContinue)) { Out-Msg 'STOP' '找不到 node'; exit 1 }

# 整頁模式輸出 <名>-01.png、<名>-02.png…；任一已存在即拒
$outBase = Join-Path $outDir ([IO.Path]::GetFileNameWithoutExtension($Out))
$oldSegs = @()
if ($FullPage) {
    $oldSegs = @(Get-ChildItem -LiteralPath $outDir -File | Where-Object { $_.Name -match ('^' + [regex]::Escape([IO.Path]::GetFileNameWithoutExtension($Out)) + '-\d{2}\.png$') })
    if ($oldSegs -and -not $Force) { Out-Msg 'STOP' "段檔已存在，加 -Force 覆寫：$($oldSegs[0].FullName)"; exit 1 }
}
elseif ((Test-Path -LiteralPath $Out) -and -not $Force) { Out-Msg 'STOP' "-Out 已存在，加 -Force 覆寫：$Out"; exit 1 }

function Stop-ProfileEdge([string]$ProfileDir) {
    # F027 (L####): Get-CimInstance exists only on Windows; elsewhere match the command line with pkill -f
    if ($IsLinux -or $IsMacOS) {
        try { & pkill -f -- $ProfileDir 2>$null | Out-Null } catch {}
        return
    }
    Get-CimInstance Win32_Process -Filter "Name='msedge.exe'" |
        Where-Object { $_.CommandLine -and $_.CommandLine.Contains($ProfileDir) } |
        ForEach-Object { try { Stop-Process -Id $_.ProcessId -Force -ErrorAction Stop } catch {} }
}

# 半成品寫 scratch，成功才搬到 -Out；Edge 設定夾每次獨用，結束只收該夾的行程
$runId = [guid]::NewGuid().ToString('N').Substring(0, 8)
$EdgeProfile = Join-Path $Scratch "edge-profile\$runId"
$prefix = Join-Path $Scratch $runId
$parts = @()
try {
    New-Item -ItemType Directory -Force -Path $EdgeProfile | Out-Null
    $nodeArgs = @(
        $Core, "--url=$url", "--edge=$EdgePath", "--profile=$EdgeProfile", "--prefix=$prefix",
        "--width=$Width", "--height=$Height", "--timeout-ms=$($TimeoutSec * 1000)"
    )
    if ($WaitSelector) { $nodeArgs += "--wait-selector=$WaitSelector" }
    if ($WaitGone) { $nodeArgs += "--wait-gone=$WaitGone" }
    if ($WaitMs -gt 0) { $nodeArgs += "--wait-ms=$WaitMs" }
    if ($FullPage) { $nodeArgs += @('--full-page', "--segment-height=$SegmentHeight", "--overlap=$Overlap", "--max-segments=$MaxSegments") }
    # L####: node writes UTF-8; pwsh decodes native output with the console code page (e.g. 950)
    $prevEnc = [Console]::OutputEncoding
    try { [Console]::OutputEncoding = [Text.UTF8Encoding]::new($false) } catch {}
    try { $raw = @(& node @nodeArgs 2>&1 | ForEach-Object { "$_" }); $code = $LASTEXITCODE }
    finally { try { [Console]::OutputEncoding = $prevEnc } catch {} }
    $res = $null
    try { $res = ($raw | Where-Object { $_.StartsWith('{') } | Select-Object -Last 1) | ConvertFrom-Json } catch {}
    if ($res -and $res.PSObject.Properties['parts']) { $parts = @($res.parts) }
    if ($code -ne 0 -or -not $res -or -not $parts) {
        $err = if ($res -and $res.PSObject.Properties['error']) { $res.error } else { ($raw | Select-Object -Last 3) -join ' ' }
        if ($err -eq 'timeout') { Out-Msg 'FAIL' "逾時 $TimeoutSec 秒（-TimeoutSec 可調）" } else { Out-Msg 'FAIL' "截圖失敗（結束碼 $code）：$err" }
        exit 2
    }
    foreach ($x in $parts) {
        if (-not (Test-Path -LiteralPath $x) -or (Get-Item -LiteralPath $x).Length -eq 0) { Out-Msg 'FAIL' "未產出截圖：$x"; exit 2 }
    }

    if (-not $FullPage) {
        Move-Item -LiteralPath $parts[0] -Destination $Out -Force
        $line = "$(Get-Date -Format 'HH:mm:ss')`t$url`t$Out`t${Width}x$Height"
        [IO.File]::AppendAllText($LogFile, "$line`n", [Text.UTF8Encoding]::new($false))
        Out-Msg 'OK' $Out
        exit 0
    }

    $n = $parts.Count
    $outs = @()
    for ($i = 0; $i -lt $n; $i++) {
        $dest = "$outBase-{0:D2}.png" -f ($i + 1)
        Move-Item -LiteralPath $parts[$i] -Destination $dest -Force
        $outs += $dest
    }
    $stale = @($oldSegs | Where-Object { $outs -notcontains $_.FullName })
    $line = "$(Get-Date -Format 'HH:mm:ss')`t$url`t$outBase-NN.png`t${Width}x$($res.total)`t$n"
    [IO.File]::AppendAllText($LogFile, "$line`n", [Text.UTF8Encoding]::new($false))
    if ($res.warn) { Out-Msg 'WARN' $res.warn }
    foreach ($s in $stale) { Out-Msg 'WARN' "舊段檔未覆寫，非本次產出：$($s.FullName)" }
    foreach ($o in $outs) { Out-Msg 'OK' $o }
    exit 0
}
catch {
    Out-Msg 'FAIL' $_.Exception.Message
    exit 2
}
finally {
    Stop-ProfileEdge $EdgeProfile
    # 只清本次自建的 scratch 半成品與設定夾
    $leftovers = @($EdgeProfile) + @(Get-ChildItem -LiteralPath $Scratch -Filter "$runId*.part.png" -ErrorAction SilentlyContinue | ForEach-Object FullName)
    foreach ($x in $leftovers) {
        if (Test-Path -LiteralPath $x) {
            for ($k = 0; $k -lt 5; $k++) { try { Remove-Item -LiteralPath $x -Recurse -Force -ErrorAction Stop; break } catch { Start-Sleep -Milliseconds 300 } }
        }
    }
}
