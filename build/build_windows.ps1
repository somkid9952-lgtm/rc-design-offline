# Build the portable StabiXGen folder on Windows (GitHub Actions windows-latest, or a Windows PC with PowerShell 7 + Python 3.13 on PATH)
#   dist\StabiXGen\StabiXGen.exe  python\ (embedded Python + packages)  app\  core\  bin\ (LibreDWG, Poppler, Tesseract)  VERSION
param([string]$PyVer = "3.13.3", [switch]$NoTools, [switch]$NoSmoke)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Dist = Join-Path $Root "dist\StabiXGen"
$Work = Join-Path $Root "build\work"
$Ver = (Get-Content (Join-Path $Root "VERSION")).Trim()
$H = @{ "User-Agent" = "stabixgen-build" }
if ($env:GITHUB_TOKEN) { $H["Authorization"] = "Bearer $env:GITHUB_TOKEN" }
Remove-Item -Recurse -Force $Dist, $Work -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $Dist, $Work | Out-Null

function Get-Url($url, $out) { Write-Host "download $url"; Invoke-WebRequest -Uri $url -OutFile $out -Headers $H -UseBasicParsing }
function Get-ReleaseAsset($repo, $pattern) {
  $r = Invoke-RestMethod -Uri "https://api.github.com/repos/$repo/releases?per_page=10" -Headers $H
  foreach ($rel in $r) { foreach ($a in $rel.assets) { if ($a.name -match $pattern) { return $a.browser_download_url } } }
  throw "no release asset $pattern in $repo"
}

# 1) embedded Python + packages
$py = Join-Path $Dist "python"
Get-Url "https://www.python.org/ftp/python/$PyVer/python-$PyVer-embed-amd64.zip" "$Work\py.zip"
Expand-Archive "$Work\py.zip" $py
$pth = Get-ChildItem $py -Filter "python*._pth" | Select-Object -First 1
(Get-Content $pth.FullName) -replace "^#\s*import site", "import site" | Set-Content $pth.FullName
Add-Content $pth.FullName "Lib\site-packages"
Add-Content $pth.FullName "..\core"                      # embedded Python ignores the script's own folder: the skill scripts import each other
Add-Content $pth.FullName "..\core\pdf_import"
Get-Url "https://bootstrap.pypa.io/get-pip.py" "$Work\get-pip.py"
& "$py\python.exe" "$Work\get-pip.py" --no-warn-script-location
if ($LASTEXITCODE) { throw "get-pip failed" }
& "$py\python.exe" -m pip install --no-warn-script-location -r (Join-Path $Root "requirements.txt")
if ($LASTEXITCODE) {
  Write-Host "pinned versions not available - installing the latest compatible ones"
  $pk = (Get-Content (Join-Path $Root "requirements.txt")) | ForEach-Object { ($_ -split "==")[0] }
  & "$py\python.exe" -m pip install --no-warn-script-location @pk
  if ($LASTEXITCODE) { throw "pip install failed" }
}
& "$py\python.exe" -m pip freeze | Set-Content (Join-Path $Dist "python-packages.txt")

# 2) program files
Copy-Item -Recurse (Join-Path $Root "app") (Join-Path $Dist "app")
Copy-Item -Recurse (Join-Path $Root "core") (Join-Path $Dist "core")
if (Test-Path (Join-Path $Root "examples")) { Copy-Item -Recurse (Join-Path $Root "examples") (Join-Path $Dist "examples") }   # computed example projects
Copy-Item (Join-Path $Root "VERSION") $Dist
Copy-Item (Join-Path $Root "README_TH.txt") $Dist -ErrorAction SilentlyContinue
Get-ChildItem $Dist -Recurse -Directory -Filter "__pycache__" | Remove-Item -Recurse -Force

# 3) outside tools (LibreDWG: DWG → DXF ; Poppler: PDF pages ; Tesseract: OCR) into bin\
if (-not $NoTools) {
  $bin = Join-Path $Dist "bin"; New-Item -ItemType Directory -Force $bin | Out-Null
  try {
    $u = Get-ReleaseAsset "LibreDWG/libredwg" "win64\.zip$"; Get-Url $u "$Work\dwg.zip"; Expand-Archive "$Work\dwg.zip" "$Work\dwg"
    $exe = Get-ChildItem "$Work\dwg" -Recurse -Filter "dwg2dxf.exe" | Select-Object -First 1
    New-Item -ItemType Directory -Force "$bin\libredwg" | Out-Null; Copy-Item "$($exe.DirectoryName)\*" "$bin\libredwg" -Recurse
    $lic = Get-ChildItem "$Work\dwg" -Recurse -Include "COPYING*", "LICENSE*" | Select-Object -First 1
    if ($lic) { Copy-Item $lic.FullName "$bin\libredwg\COPYING.txt" }
  } catch { Write-Warning "LibreDWG not bundled: $_" }
  try {
    $u = Get-ReleaseAsset "oschwartz10612/poppler-windows" "^Release-.*\.zip$"; Get-Url $u "$Work\pop.zip"; Expand-Archive "$Work\pop.zip" "$Work\pop"
    $exe = Get-ChildItem "$Work\pop" -Recurse -Filter "pdftoppm.exe" | Select-Object -First 1
    New-Item -ItemType Directory -Force "$bin\poppler" | Out-Null; Copy-Item "$($exe.DirectoryName)\*" "$bin\poppler" -Recurse
  } catch { Write-Warning "Poppler not bundled (PyMuPDF is used instead): $_" }
  try {
    choco install tesseract -y --no-progress | Out-Null
    $tdir = "C:\Program Files\Tesseract-OCR"
    if (Test-Path "$tdir\tesseract.exe") {
      Copy-Item $tdir "$bin\tesseract" -Recurse
      Get-Url "https://github.com/tesseract-ocr/tessdata_fast/raw/main/tha.traineddata" "$bin\tesseract\tessdata\tha.traineddata"
    }
  } catch { Write-Warning "Tesseract not bundled (OCR off): $_" }
}

# 4) StabiXGen.exe launcher
python -m pip install --quiet pyinstaller
python -m PyInstaller --onefile --noconsole --name StabiXGen --icon (Join-Path $Root "build\assets\StabiXGen.ico") --distpath $Dist --workpath "$Work\pyi" --specpath "$Work" (Join-Path $Root "build\launcher.py")
if ($LASTEXITCODE) { throw "pyinstaller failed" }
Set-Content (Join-Path $Dist "StabiXGen_console.bat") "@echo off`r`ncd /d %~dp0`r`npython\python.exe -X utf8 app\main.py %*`r`npause"

# 5) smoke test: sample drawing → project → full run (PDF by Microsoft Edge)
if (-not $NoSmoke) {
  $data = Join-Path $Work "data"; $env:RC_DATA = $data
  & "$py\python.exe" -X utf8 (Join-Path $Root "build\make_sample.py") "$Work\sample.dxf"
  $srv = Start-Process -FilePath "$py\python.exe" -ArgumentList "-X", "utf8", "$Dist\app\main.py", "--no-window", "--port", "8799" -PassThru -NoNewWindow `
         -RedirectStandardOutput "$Work\srv.out" -RedirectStandardError "$Work\srv.err"
  Start-Sleep 4
  Invoke-RestMethod "http://127.0.0.1:8799/api/info" | ConvertTo-Json | Write-Host
  $ex = @(Invoke-RestMethod "http://127.0.0.1:8799/api/projects") | Where-Object { $_.example }      # example added on first launch, opens without a run
  if (Test-Path (Join-Path $Root "examples")) {
    if (-not $ex -or -not $ex[0].has_model) { throw "smoke test: example project missing" }
    $pg = Invoke-WebRequest "http://127.0.0.1:8799/p/$($ex[0].id)/" -UseBasicParsing; if ($pg.Content -notmatch "shim.js") { throw "smoke test: example page" }
    Invoke-RestMethod -Uri "http://127.0.0.1:8799/p/$($ex[0].id)/run" -Method Post -Body '{"mode":"fast"}' | Out-Null
    for ($i = 0; $i -lt 60; $i++) { Start-Sleep 5; $j = Invoke-RestMethod "http://127.0.0.1:8799/api/projects/$($ex[0].id)/job"; if ($j.state -ne "running") { break } }
    if ($j.state -ne "done") { Write-Host $j.error; throw "smoke test: example fast run failed" }
    Write-Host "example project OK"
  }
  $r = Invoke-RestMethod -Uri "http://127.0.0.1:8799/api/projects" -Method Post -Form @{ name = "smoke"; mode = "single"; full = "1"; files = Get-Item "$Work\sample.dxf" }
  $id = $r.id; $ok = $false
  for ($i = 0; $i -lt 120; $i++) {
    Start-Sleep 5; $j = Invoke-RestMethod "http://127.0.0.1:8799/api/projects/$id/job"; Write-Host "$($j.pct)% $($j.step)"
    if ($j.state -eq "done") { $ok = $true; break }
    if ($j.state -eq "error") { Write-Host $j.error; break }
  }
  Get-Content "$data\projects\$id\rcdesign_log.txt" -ErrorAction SilentlyContinue | Select-Object -Last 30 | Write-Host
  Stop-Process -Id $srv.Id -Force
  if (-not $ok) { Get-Content "$Work\srv.err" | Write-Host; throw "smoke test failed" }
  foreach ($f in "Engineering_Calculation_Report.pdf", "BOQ_and_QTO_Backup_Sheet.xlsx", "CAD_SketchUp_Files.zip", "Structural_Model_3D.html") {
    if (-not (Test-Path "$data\projects\$id\out\$f")) { throw "smoke test: $f missing" }
  }
  Copy-Item "$data\projects\$id\out\Engineering_Calculation_Report.pdf" (Join-Path $Root "dist\smoke_report.pdf")
  Remove-Item Env:\RC_DATA
  Write-Host "smoke test OK"
}

# 6) zip
$zip = Join-Path $Root "dist\StabiXGen-win64-v$Ver.zip"
Compress-Archive -Path $Dist -DestinationPath $zip -CompressionLevel Optimal
Write-Host "built $zip ($([math]::Round((Get-Item $zip).Length / 1MB)) MB)"
