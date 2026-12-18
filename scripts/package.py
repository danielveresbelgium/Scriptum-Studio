from pathlib import Path
import hashlib, shutil, sys, zipfile, importlib.metadata as md, re, os
from scriptum_studio.brand import APP, VERSION, EDITION

root = Path("dist") / VERSION / EDITION
licenses = root / "Licenses"
licenses.mkdir(exist_ok=True)
for name in (
    "numpy","reportlab","charset-normalizer",
    "opencv-python-headless",
    "pillow",
    "pypdfium2",
    "pyside6-essentials",
    "shiboken6",
    "pyinstaller",
):
    dist = md.distribution(name)
    for f in dist.files:
        if not any(
            x.lower().startswith(("license", "copying", "notice", "bitstream-vera-license")) for x in f.parts
        ):
            continue
        if ".." in f.parts:
            continue
        dest = licenses / name / str(f)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(f.locate(), dest)
shutil.copyfile(Path(sys.base_prefix) / "LICENSE.txt", licenses / "Python.txt")
shutil.copyfile("LICENSE", licenses / "Studio.txt")
for n in ("GPL-3.0-only", "LGPL-3.0-only", "OpenSSL"):
    shutil.copyfile("docs/" + n + ".txt", licenses / (n + ".txt"))
notice = Path("THIRD_PARTY_NOTICES.md").read_text(encoding="utf8")
(root / "Notices.md").write_text(
    f"# {APP} {EDITION} {VERSION}\n\nBeta release. ReportLab (BSD) and charset-normalizer (MIT) are included for PDF export. Qt and PySide are separate replaceable libraries. See Licenses for component terms. Includes OpenSSL 3.5.6 (Apache-2.0, Copyright The OpenSSL Project Authors). Native dependencies and weights are not included.\n\n"
    + notice,
    encoding="utf8",
)
shutil.copyfile("requirements-build.txt", root / "Build-versions.txt")
shutil.copyfile("docs/Portable.md", root / "Readme.md")


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


files = sorted(p for p in root.rglob("*") if p.is_file() and p != root / "SHA256SUMS")
for p in files:
    assert p.suffix.lower() not in (
        ".gguf",
        ".pt",
        ".pth",
        ".safetensors",
        ".onnx",
        ".pem",
        ".ini",
        ".key",
        ".env",
        ".ckpt",
        ".bin",
    ), p
    assert not re.search(
        r"(?i)^(?:torch|cuda|cudnn|nvcuda|transformers|churro_ocr|bitsandbytes)", p.name
    ), p
    data = p.read_bytes()
    for path in (str(Path.cwd()), str(Path.home())):
        for enc in ("utf8", "utf-16le"):
            assert path.encode(enc) not in data, (p, path)
    assert not re.search(
        rb"(?:sk-[A-Za-z0-9_-]{32,}|hf_[A-Za-z0-9]{32,}|-----BEGIN PRIVATE KEY-----\s+[A-Za-z0-9+/]{40,})",
        data,
    ), p
if EDITION == "Standalone":
    assert not (root / "_internal/native").exists()
if EDITION == "Native":
    for name in ("fast", "engine", "profiles"):
        assert digest(root / "_internal/native" / (name + ".py")) == digest(
            Path("src/scriptum_studio") / (name + ".py")
        )
(root / "SHA256SUMS").write_text(
    "".join(f"{digest(p)}  {p.relative_to(root).as_posix()}\n" for p in files),
    encoding="utf8",
)
archive = root.parent / f"Scriptum-Studio-{VERSION}-{EDITION}-Windows-x64.zip"
with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
    for p in files + [root / "SHA256SUMS"]:
        z.write(p, p.relative_to(root.parent))
archive.with_suffix(".zip.sha256").write_text(f"{digest(archive)}  {archive.name}\n")
print(
    archive,
    archive.stat().st_size,
    sum(p.stat().st_size for p in root.rglob("*") if p.is_file()),
)


