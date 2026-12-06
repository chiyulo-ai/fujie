#requires -Version 7
# 用途：Save-PageShot.ps1 回歸（參數拒收＋實截 1 張自建頁＋整頁切段、段間重疊、長頁＋等資料載入）
# 用法：pwsh -NoProfile -File Save-PageShot.test.ps1 -Tmp <scratch 絕對路徑>
# 結束碼：0 全過｜1 有失敗
param([Parameter(Mandatory)][string]$Tmp)
$ErrorActionPreference = 'Stop'

$Script = Join-Path (Split-Path $PSScriptRoot -Parent) 'Save-PageShot.ps1'
$fail = 0
function Check([string]$Name, [bool]$Ok) {
    if ($Ok) { Write-Output "[page-shot.test] OK $Name" } else { Write-Output "[page-shot.test] FAIL $Name"; $script:fail++ }
}
function Run([string[]]$ArgList) {
    $o = & pwsh -NoProfile -File $Script @ArgList 2>&1
    [pscustomobject]@{ Code = $LASTEXITCODE; Text = ($o -join "`n") }
}

New-Item -ItemType Directory -Force -Path $Tmp | Out-Null
$page = Join-Path $Tmp 'p.html'
[IO.File]::WriteAllText($page, '<!doctype html><meta charset="utf-8"><body style="background:#fff"><h1>page-shot</h1>', [Text.UTF8Encoding]::new($false))
$png = Join-Path $Tmp 'p.png'
if (Test-Path -LiteralPath $png) { throw "fixture 已存在：$png（換新 -Tmp）" }

$r = Run @('-Page', 'rel.html', '-Out', $png);                         Check '相對頁路徑拒 1' ($r.Code -eq 1 -and $r.Text -match 'STOP')
$r = Run @('-Page', $page, '-Out', 'x.png');                           Check '相對 Out 拒 1' ($r.Code -eq 1)
$r = Run @('-Page', $page, '-Out', (Join-Path $Tmp 'p.jpg'));          Check '非 png 拒 1' ($r.Code -eq 1)
$r = Run @('-Page', $page, '-Out', $png, '-Width', '50');              Check '寬過小拒 1' ($r.Code -eq 1)
$r = Run @('-Page', $page, '-Out', $png, '-EdgePath', (Join-Path $Tmp 'no.exe')); Check '無 Edge 拒 1' ($r.Code -eq 1)
Check '拒後未產檔' (-not (Test-Path -LiteralPath $png))

# Same lookup as browser-driver/playwright-entry.mjs (env override, else bundled node_modules)
$pwEntry = if ($env:DSH_PLAYWRIGHT_ENTRY) { $env:DSH_PLAYWRIGHT_ENTRY } else {
    Join-Path (Split-Path (Split-Path (Split-Path $PSScriptRoot -Parent) -Parent) -Parent) 'components\browser-driver\node_modules\playwright\index.mjs'
}
if (-not (Test-Path -LiteralPath $pwEntry -PathType Leaf)) {
    Write-Output "[page-shot.test] SKIP 實截各項（browser-driver 未 npm install，找不到 $pwEntry）"
    exit ([int]($fail -gt 0))
}

$r = Run @('-Page', $page, '-Out', $png, '-Width', '640', '-Height', '480')
Check '實截 0' ($r.Code -eq 0 -and $r.Text -match '\[page-shot\] OK')
$ok = $false
if (Test-Path -LiteralPath $png) {
    $b = [IO.File]::ReadAllBytes($png)
    $ok = $b.Length -gt 24 -and $b[1] -eq 0x50 -and $b[2] -eq 0x4E -and $b[3] -eq 0x47
    $w = [BitConverter]::ToInt32([byte[]]($b[19], $b[18], $b[17], $b[16]), 0)
    Check '寬 640' ($w -eq 640)
}
Check 'PNG 檔頭' $ok
$root = $PSScriptRoot
while ($root -and -not ((Test-Path -LiteralPath (Join-Path $root '10_rulebook') -PathType Container) -and (Test-Path -LiteralPath (Join-Path $root '20_shared') -PathType Container))) { $root = Split-Path $root -Parent }
$scr = Join-Path $root '20_shared\20_work\scratch\page-shot'
Check '無殘留 .part' (-not (Get-ChildItem -LiteralPath $scr -Filter '*.part.png' -ErrorAction SilentlyContinue))
$r = Run @('-Page', $page, '-Out', $png);                              Check '已存在拒 1' ($r.Code -eq 1)

# 整頁模式：內部捲動區頁＋文件長頁，切段、段寬、末段含尾標
function Get-PngSize([string]$Path) {
    $b = [IO.File]::ReadAllBytes($Path)
    [pscustomobject]@{
        W = [BitConverter]::ToInt32([byte[]]($b[19], $b[18], $b[17], $b[16]), 0)
        H = [BitConverter]::ToInt32([byte[]]($b[23], $b[22], $b[21], $b[20]), 0)
    }
}
$grid = Join-Path $Tmp 'grid.html'
[IO.File]::WriteAllText($grid, '<!doctype html><meta charset="utf-8"><style>html,body{height:100%;margin:0}body{display:grid;grid-template-rows:auto minmax(0,1fr) auto;height:100vh;overflow:hidden}main{overflow-y:auto}.b{height:2800px}</style><header style="height:40px">H</header><main><div class="b"></div><p>END</p></main><footer style="height:40px">F</footer>', [Text.UTF8Encoding]::new($false))
$doc = Join-Path $Tmp 'doc.html'
[IO.File]::WriteAllText($doc, '<!doctype html><meta charset="utf-8"><body style="margin:0"><div style="height:2500px"></div>', [Text.UTF8Encoding]::new($false))
$fp = Join-Path $Tmp 'fp.png'

$r = Run @('-Page', $grid, '-Out', $fp, '-FullPage', '-SegmentHeight', '100'); Check '段高過小拒 1' ($r.Code -eq 1 -and $r.Text -match 'SegmentHeight')
$r = Run @('-Page', $grid, '-Out', $fp, '-FullPage', '-MaxSegments', '0');     Check '段數 0 拒 1' ($r.Code -eq 1 -and $r.Text -match 'MaxSegments')

$r = Run @('-Page', $grid, '-Out', $fp, '-FullPage', '-SegmentHeight', '1000', '-Overlap', '501'); Check '重疊逾段高之半拒 1' ($r.Code -eq 1 -and $r.Text -match 'Overlap')
$r = Run @('-Page', $grid, '-Out', $fp, '-Width', '640', '-Height', '480', '-FullPage', '-SegmentHeight', '1000', '-Overlap', '0')
$segs = @(Get-ChildItem -LiteralPath $Tmp -Filter 'fp-??.png' | Sort-Object Name)
Check '整頁捲動區 0' ($r.Code -eq 0)
Check '整頁捲動區切 3 段' ($segs.Count -eq 3)
if ($segs.Count -eq 3) {
    $s1 = Get-PngSize $segs[0].FullName; $s3 = Get-PngSize $segs[2].FullName
    Check '段寬 640、首段高 1000' ($s1.W -eq 640 -and $s1.H -eq 1000)
    Check '末段高 1–1000' ($s3.H -gt 0 -and $s3.H -le 1000)
}
Check '未產 -Out 本名' (-not (Test-Path -LiteralPath $fp))
$r = Run @('-Page', $grid, '-Out', $fp, '-FullPage');                         Check '段檔已存在拒 1' ($r.Code -eq 1)

$dp = Join-Path $Tmp 'dp.png'
$r = Run @('-Page', $doc, '-Out', $dp, '-Width', '640', '-FullPage', '-SegmentHeight', '1000', '-MaxSegments', '2')
Check '逾上限 WARN 報參數名' ($r.Code -eq 0 -and $r.Text -match 'WARN' -and $r.Text -match 'MaxSegments')
Check '逾上限只產 2 段' (@(Get-ChildItem -LiteralPath $Tmp -Filter 'dp-??.png').Count -eq 2)
Check '無殘留段半成品' (-not (Get-ChildItem -LiteralPath $scr -Filter '*.part.png' -ErrorAction SilentlyContinue))

# 段間重疊（卡 742）：紅帶 y 970–1030 跨 1000 邊界；預設重疊 80，次段自 920 起，紅帶在次段 50–110 完整
# F143 (L####): System.Drawing is Windows-only from .NET 7; pixel checks SKIP elsewhere
$CanPixel = $IsWindows -or ($PSVersionTable.PSEdition -eq 'Desktop')
if ($CanPixel) { Add-Type -AssemblyName System.Drawing }
function CheckPx([string]$Name, [bool]$Ok) {
    if ($CanPixel) { Check $Name $Ok } else { Write-Output "[page-shot.test] SKIP $Name（非 Windows 沒有 System.Drawing）" }
}
function Test-Red([string]$Path, [int]$Y) {
    if (-not $CanPixel) { return $false }
    $bm = [Drawing.Bitmap]::new($Path)
    try { $c = $bm.GetPixel(10, $Y); $c.R -gt 200 -and $c.G -lt 60 -and $c.B -lt 60 } finally { $bm.Dispose() }
}
$band = Join-Path $Tmp 'band.html'
[IO.File]::WriteAllText($band, '<!doctype html><meta charset="utf-8"><body style="margin:0;background:#fff"><div style="height:970px"></div><div style="height:60px;background:#f00"></div><div style="height:900px"></div>', [Text.UTF8Encoding]::new($false))
$bp = Join-Path $Tmp 'bp.png'
$r = Run @('-Page', $band, '-Out', $bp, '-Width', '640', '-Height', '480', '-FullPage', '-SegmentHeight', '1000')
$bs = @(Get-ChildItem -LiteralPath $Tmp -Filter 'bp-??.png' | Sort-Object Name)
Check '重疊預設 0' ($r.Code -eq 0)
Check '重疊 1930 高切 3 段' ($bs.Count -eq 3)
if ($bs.Count -ge 2) {
    $b2 = Get-PngSize $bs[1].FullName
    Check '次段高 1000' ($b2.H -eq 1000)
    CheckPx '首段末行紅帶截斷' (Test-Red $bs[0].FullName 999)
    CheckPx '次段紅帶完整（上緣前白、50 與 109 紅、110 後白）' (-not (Test-Red $bs[1].FullName 49) -and (Test-Red $bs[1].FullName 50) -and (Test-Red $bs[1].FullName 109) -and -not (Test-Red $bs[1].FullName 110))
}

# 整頁長頁（卡 944）：6000 高，預設段高 1600、重疊 80 切 4 段；末段底紅帶 y 5950–6000
$long = Join-Path $Tmp 'long.html'
[IO.File]::WriteAllText($long, '<!doctype html><meta charset="utf-8"><body style="margin:0;background:#fff"><div style="height:5950px"></div><div style="height:50px;background:#f00"></div>', [Text.UTF8Encoding]::new($false))
$lp = Join-Path $Tmp 'lp.png'
$r = Run @('-Page', $long, '-Out', $lp, '-Width', '800', '-Height', '600', '-FullPage')
$ls = @(Get-ChildItem -LiteralPath $Tmp -Filter 'lp-??.png' | Sort-Object Name)
Check '長頁 0 切 4 段' ($r.Code -eq 0 -and $ls.Count -eq 4)
if ($ls.Count -eq 4) {
    $l1 = Get-PngSize $ls[0].FullName; $l4 = Get-PngSize $ls[3].FullName
    Check '長頁段寬 800、首段高 1600、末段高 1440' ($l1.W -eq 800 -and $l1.H -eq 1600 -and $l4.H -eq 1440)
    CheckPx '長頁末段底紅帶' ((Test-Red $ls[3].FullName ($l4.H - 1)) -and -not (Test-Red $ls[3].FullName ($l4.H - 51)))
}

# 等資料載入（卡 L####）：頁面 1500ms 後移除 #ld、加 #done、底色轉紅；不等時截到白底
$late = Join-Path $Tmp 'late.html'
[IO.File]::WriteAllText($late, '<!doctype html><meta charset="utf-8"><body style="margin:0;background:#fff"><div id="ld">loading</div><script>setTimeout(()=>{document.getElementById("ld").remove();const d=document.createElement("div");d.id="done";document.body.appendChild(d);document.body.style.background="#f00"},1500)</script>', [Text.UTF8Encoding]::new($false))
$r = Run @('-Page', $late, '-Out', (Join-Path $Tmp 'w.png'), '-WaitMs', '-1');      Check 'WaitMs 負數拒 1' ($r.Code -eq 1 -and $r.Text -match 'WaitMs')
$r = Run @('-Page', $late, '-Out', (Join-Path $Tmp 'w.png'), '-WaitSelector', 'a"b'); Check 'WaitSelector 含雙引號拒 1' ($r.Code -eq 1 -and $r.Text -match 'WaitSelector')
$w0 = Join-Path $Tmp 'w0.png'
$r = Run @('-Page', $late, '-Out', $w0, '-Width', '320', '-Height', '240')
CheckPx '不帶等待參數截到載入前（白底）' ($r.Code -eq 0 -and (Test-Path -LiteralPath $w0) -and -not (Test-Red $w0 200))
foreach ($c in @(
        @('w1', 'WaitGone #ld', @('-WaitGone', '#ld')),
        @('w2', 'WaitSelector #done', @('-WaitSelector', '#done')),
        @('w3', 'WaitMs 2500', @('-WaitMs', '2500')))) {
    $o = Join-Path $Tmp "$($c[0]).png"
    $r = Run (@('-Page', $late, '-Out', $o, '-Width', '320', '-Height', '240') + $c[2])
    CheckPx "$($c[1]) 截到載入後（紅底）" ($r.Code -eq 0 -and (Test-Path -LiteralPath $o) -and (Test-Red $o 200))
}
$w4 = Join-Path $Tmp 'w4.png'
$r = Run @('-Page', $late, '-Out', $w4, '-WaitSelector', '#never', '-TimeoutSec', '8')
Check '等不到 2 且報條件' ($r.Code -eq 2 -and $r.Text -match '等待逾時' -and $r.Text -match '#never')
Check '等不到未產檔' (-not (Test-Path -LiteralPath $w4))
# 卡 L####：Edge 啟動慢 3.5 秒時，等待期限須扣掉啟動時間，仍報等待條件而非總逾時
$env:PAGE_SHOT_TEST_LAUNCH_DELAY_MS = '3500'
try { $r = Run @('-Page', $late, '-Out', (Join-Path $Tmp 'w5.png'), '-WaitSelector', '#never', '-TimeoutSec', '8') }
finally { Remove-Item Env:PAGE_SHOT_TEST_LAUNCH_DELAY_MS }
Check '啟動慢仍報等待條件' ($r.Code -eq 2 -and $r.Text -match '等待逾時' -and $r.Text -match '#never')
# 卡 L####：主控台 code page 非 UTF-8（例 950）時，node 的 UTF-8 輸出仍須正確解碼
if ($IsLinux -or $IsMacOS) {
    Write-Output '[page-shot.test] SKIP 950 主控台仍報中文等待條件（code page 只有 Windows）'
} else {
    $prevEnc = [Console]::OutputEncoding
    $set = $false
    try { [Console]::OutputEncoding = [Text.Encoding]::GetEncoding(950); $set = $true } catch {}
    if ($set) {
        try { $r = Run @('-Page', $late, '-Out', (Join-Path $Tmp 'w6.png'), '-WaitSelector', '#never', '-TimeoutSec', '8') }
        finally { [Console]::OutputEncoding = $prevEnc }
        Check '950 主控台仍報中文等待條件' ($r.Code -eq 2 -and $r.Text -match '等待逾時：-WaitSelector #never 沒出現')
    } else {
        Write-Output '[page-shot.test] SKIP 950 主控台仍報中文等待條件（無主控台可改 code page）'
    }
}

if ($IsLinux -or $IsMacOS) {
    Write-Output '[page-shot.test] SKIP 無殘留 Edge（Get-CimInstance 只有 Windows）'
} else {
    $left = Get-CimInstance Win32_Process -Filter "Name='msedge.exe'" | Where-Object { $_.CommandLine -like '*page-shot*edge-profile*' }
    Check '無殘留 Edge' (-not $left)
}

# F027, F139 (L####): per-platform Edge default and non-Windows process cleanup stay in the script
$src = Get-Content -Raw -LiteralPath $Script
# F026 (L####): log path follows co-13
Check 'log 在 usage/logs/page-shot' ($src.Contains("'20_shared/20_work/usage/logs/page-shot'") -and -not $src.Contains('Join-Path $Scratch ((Get-Date'))
Check 'Edge 預設分平台' ($src.Contains("'/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge'") -and $src.Contains("'/usr/bin/microsoft-edge'"))
Check '非 Windows 收 Edge 用 pkill -f' ($src -match '\$IsLinux -or \$IsMacOS\)\s*\{\s*try \{ & pkill -f -- \$ProfileDir')

exit ([int]($fail -gt 0))
