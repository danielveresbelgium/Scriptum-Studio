import os, sys
from pathlib import Path

AUTHOR = "Daniel Vinck"
APP = "Scriptum Studio"
VERSION = "0.6.0-beta"
APP_ID = "ScriptumStudio.Portable"
ICON = Path(__file__).with_name("studio.ico")
FROZEN = getattr(sys, "frozen", False)
NATIVE = (
    getattr(sys, "studio_native", False)
    if FROZEN
    else os.getenv("STUDIO_EDITION", "Native") == "Native"
)
EDITION = "Native" if NATIVE else "Standalone"
