param([ValidateSet("Standalone","Native")]$Edition="Standalone")
$ErrorActionPreference="Stop"
Set-Location "$PSScriptRoot\.."
$env:STUDIO_EDITION=$Edition
$env:PYTHONPATH="$PWD\src"
$env:PYTHONNOUSERSITE="1"
$py=".build\Scripts\python.exe"
if(!(Test-Path $py)){uv venv --python 3.13.13 .build}
uv pip sync --python $py requirements-build.txt
if($LASTEXITCODE){throw "dependencies"}
& $py -B scripts/version.py
if($LASTEXITCODE){throw "version"}
$version=& $py -B -c "from scriptum_studio.brand import VERSION;print(VERSION)"
if($version -notmatch '^\d+\.\d+\.\d+(-beta)?$'){throw "invalid version"}
$dest=Join-Path $PWD "dist\$version"
$locked=Get-Process ScriptumStudio,OCRClient -ErrorAction SilentlyContinue | Where-Object {$_.Path -like "$dest\$Edition\*"}
if($locked){throw "Close the target build before rebuilding"}
& $py -B -m PyInstaller --distpath "$dest" --noconfirm --workpath "build/$Edition" scripts/portable.spec
if($LASTEXITCODE){throw "freeze"}
& $py -B scripts/package.py
if($LASTEXITCODE){throw "package"}
