param([switch]$NoLaunch,[switch]$Train,[switch]$Test,[switch]$Refresh)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$env:OMP_NUM_THREADS="2"
$env:OPENBLAS_NUM_THREADS="2"
$env:PYTHONUTF8="1"
$env:UV_CACHE_DIR="$PWD\.local\uv"
$env:PIP_CACHE_DIR="$PWD\.local\pip"
$env:npm_config_cache="$PWD\.local\npm"
$env:PLAYWRIGHT_BROWSERS_PATH="$PWD\.local\browsers"
$env:OUTTURN_HOME="$PWD\.local"
New-Item -ItemType Directory -Force .local | Out-Null
function Invoke-Checked([string]$Program,[string[]]$Arguments){
    & $Program @Arguments
    if($LASTEXITCODE -ne 0){ throw "$Program failed ($LASTEXITCODE)" }
}
foreach($cmd in 'python','node','npm.cmd'){
    if(!(Get-Command $cmd -ErrorAction SilentlyContinue)){throw "Install $cmd first (see README)."}
}
Invoke-Checked node @('-e','const [a,b]=process.versions.node.split(".").map(Number); if(a<22 || a===22 && b<14) process.exit(1)')
$py="$PWD\.venv\Scripts\python.exe"
if(!(Test-Path $py)){
    Invoke-Checked python @('-c','import sys; assert sys.version_info[:2]==(3,14), "Use Python 3.14"')
    Invoke-Checked python @('-m','venv','.venv')
}
$env:PATH="$PWD\.venv\Scripts;$env:PATH"
function Get-Stamp([string]$pattern) {
    return ((Get-ChildItem -Path $pattern -File -Recurse | Sort-Object FullName | Get-FileHash).Hash -join '-')
}
$deps=(Get-FileHash requirements.txt).Hash
if($Refresh -or !(Test-Path .local/python.stamp) -or (Get-Content .local/python.stamp) -ne $deps){
    if(Get-Command uv -ErrorAction SilentlyContinue){
        Invoke-Checked uv @('pip','install','--python',$py,'-r','requirements.txt')
    } else {
        Invoke-Checked $py @('-m','pip','install','-r','requirements.txt')
    }
    Set-Content .local/python.stamp $deps
}
$packages=(Get-FileHash web/package-lock.json).Hash
if($Refresh -or !(Test-Path web/node_modules) -or !(Test-Path .local/npm.stamp) -or (Get-Content .local/npm.stamp) -ne $packages){
    Invoke-Checked npm.cmd @('--prefix','web','ci','--no-audit','--no-fund')
    Set-Content .local/npm.stamp $packages
}
$src=(Get-Stamp 'web/src')+$packages+(Get-FileHash web/index.html).Hash+(Get-Stamp 'web/public')
if($Refresh -or !(Test-Path web/dist/index.html) -or !(Test-Path .local/ui.stamp) -or (Get-Content .local/ui.stamp) -ne $src){
    Invoke-Checked npm.cmd @('--prefix','web','run','build')
    Set-Content .local/ui.stamp $src
}
Invoke-Checked $py @('-m','outturn.setup')
if($Train){Invoke-Checked $py @('-m','outturn.train')}
if($Test){
    Invoke-Checked ruff @('check','outturn','tests')
    Invoke-Checked $py @('-m','pytest','-q')
    Invoke-Checked npm.cmd @('--prefix','web','run','lint')
    Invoke-Checked npm.cmd @('--prefix','web','test')
    Invoke-Checked "$PWD\web\node_modules\.bin\playwright.cmd" @('install','chromium','--only-shell')
    Invoke-Checked npm.cmd @('--prefix','web','run','e2e')
}
if(!$NoLaunch){
    Write-Host 'Open http://127.0.0.1:8476  (Ctrl+C to stop)'
    Invoke-Checked $py @('-m','uvicorn','outturn.api:app','--host','127.0.0.1','--port','8476','--no-access-log')
}
