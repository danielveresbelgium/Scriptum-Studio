# Installation on Windows x64

1. Visit [Releases](https://github.com/danielveresbelgium/Scriptum-Studio/releases). Download the Standalone ZIP and SHA256SUMS.txt. The source archives do not include a Windows executable.
2. Run `Get-FileHash .\Scriptum-Studio-0.6.1-beta-Standalone-Windows-x64.zip -Algorithm SHA256` in PowerShell in your download folder. Compare every digit with the matching line. Stop if they differ.
3. Extract the entire folder into a writable location. Keep OCRClient.exe, Licenses and _internal together with ScriptumStudio.exe. Open ScriptumStudio.exe.
4. Open an image with Ctrl+O. Save a project before closing. Keep the original file at the same path.

## Profiles and upgrades

Extract each release into a fresh folder. Both editions share %LOCALAPPDATA%\ScriptumStudio.Portable. On first launch the application tries to copy preferences from the previous portable profile. Re-enter secrets and check all paths. Old recovery files stay in place. Save copies of existing projects before editing them. To revert, close the beta and reopen your previous installation with the original project.

## Native setup

Choose Native if you already maintain a compatible Python environment. Install [Churro OCR](https://github.com/stanford-oval/Churro) separately with its dependencies including CUDA-enabled PyTorch, Transformers and Hugging Face Hub. Use an NVIDIA GPU supporting BF16 and a compatible driver. Obtain the Stanford Churro-3B snapshot separately after reading the [terms](OCR-MODELS.md).

In Settings, select the environment's Python executable and local model directory or populated cache. Check the detected versions and device before loading the model. The worker uses offline mode. It cannot retrieve missing weights. Native OCR does not consume a server's GGUF file.

Continue with [external connections](AI-CONFIGURATION.md) or [troubleshooting](TROUBLESHOOTING.md).
