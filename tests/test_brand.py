"""Check first-run import in an isolated simulated Windows profile."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class Branding(unittest.TestCase):
    def test_import_only_once(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            old = root / "ChurroDocumentStudio.Portable" / "settings.ini"
            old.parent.mkdir()
            original = b"[General]\nlanguage=NL\napi_key=fixture\n"
            old.write_bytes(original)
            env = dict(os.environ, LOCALAPPDATA=temp)
            env.pop("SCRIPTUM_STUDIO_HOME", None)
            for language in ("NL", "EN"):
                subprocess.run([sys.executable, "-B", "-c",
                    "from scriptum_studio.storage import PREF, ROOT; "
                    "assert ROOT.name == 'ScriptumStudio.Portable'; "
                    f"assert PREF.value('language') == '{language}'; "
                    "assert not PREF.contains('api_key'); "
                    "PREF.setValue('language','EN'); PREF.sync()"],
                    check=True, env=env)
                self.assertEqual(old.read_bytes(), original)
