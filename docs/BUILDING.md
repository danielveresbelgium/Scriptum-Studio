# Build and validate on Windows x64

Install Git, PowerShell, uv and CPython 3.13.13. Run these commands from the repository root in a fresh PowerShell session. The build script creates .build and synchronizes the pinned build dependencies. Network access is needed for uncached packages.

```powershell
./scripts/build.ps1 Standalone
./scripts/build.ps1 Native
$env:PYTHONPATH = "$PWD\src"
$env:SCRIPTUM_STUDIO_HOME = "$PWD\build\test-profile"
$env:QT_QPA_PLATFORM = "offscreen"
$py = ".build\Scripts\python.exe"
& $py -B -m unittest discover -s tests -v
& $py -B scripts/audit.py .
& $py -B scripts/validate.py Standalone
& $py -B scripts/validate.py Native
Get-Content dist/0.6.0-beta/*.zip.sha256 | Set-Content -Encoding ascii dist/0.6.0-beta/SHA256SUMS.txt
```

Stop on any failure. Validation needs an interactive Windows session. It extracts the ZIP into a temporary directory, checks hashes, launches the GUI five times, runs the self-test and exercises the packaged OCR helper with local fixtures. It does not run a real model.

PyInstaller creates one folder per edition under dist/0.6.0-beta. Keep the helper and all shared libraries together. The native worker scripts remain separate for execution by the selected interpreter. See [component notices](../THIRD_PARTY_NOTICES.md).

Product constants live in src/scriptum_studio/brand.py. Keep packaging metadata in sync. The legacy stable source updater is outside the portable release workflow. Install beta upgrades in a new directory.
