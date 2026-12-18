import os, sys
from pathlib import Path
from PySide6.QtCore import QDir
from .storage import ROOT, PREF, protected
from .brand import FROZEN

ENGINE = (
    Path(sys._MEIPASS) / "native/engine.py"
    if FROZEN
    else Path(__file__).with_name("engine.py")
)
KEYS = ("root", "python", "model", "cache")


def defaults(root):
    root = Path(root)
    candidates = [
        root / p
        for p in (
            ".venv/Scripts/python.exe",
            "venv/Scripts/python.exe",
            "Scripts/python.exe",
            "python.exe",
        )
    ]
    exe = next((p for p in candidates if p.is_file()), candidates[0])
    home = root / "models"
    if not home.is_dir():
        home = Path(os.getenv("HF_HOME") or Path.home() / ".cache/huggingface")
    return [str(root), str(exe), "", str(home)]


def detect():
    roots = [
        os.getenv("CHURRO_HOME"),
        Path.home() / "Churro",
        *(Path(d.absolutePath()) / "Churro" for d in QDir.drives()),
        os.getenv("VIRTUAL_ENV"),
        os.getenv("CONDA_PREFIX"),
    ]
    for root in filter(None, roots):
        values = defaults(root)
        exe = Path(values[1])
        prefix = (
            exe.parent.parent if exe.parent.name.lower() == "scripts" else exe.parent
        )
        if exe.is_file() and (prefix / "Lib/site-packages/churro_ocr").is_dir():
            return values
    return [""] * 4


def current():
    return [PREF.value("backend/" + k, "") for k in KEYS]


def command(values, mode):
    _, exe, model, cache = values
    return exe, ["-I", "-B", "-X", "utf8", str(ENGINE), mode, model, cache]


def launch(process, exe, args):
    if not FROZEN:
        process.start(exe, args)
        return
    import ctypes

    dll = ctypes.windll.kernel32.SetDllDirectoryW
    dll(None)
    try:
        process.start(exe, args)
        process.waitForStarted(2000)
    finally:
        dll(sys._MEIPASS)
