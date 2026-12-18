from pathlib import Path
from scriptum_studio.brand import AUTHOR, APP, VERSION, EDITION
import tomllib

assert (
    tomllib.loads(Path("pyproject.toml").read_text())["project"]["version"] == VERSION
)
v = tuple(map(int, VERSION.partition("-")[0].split("."))) + (0,)
Path("build").mkdir(exist_ok=True)
Path(f"build/version-{EDITION}.txt").write_text(
    f"""VSVersionInfo(ffi=FixedFileInfo(filevers={v},prodvers={v},mask=63,flags=0,OS=262148,fileType=1,subtype=0,date=(0,0)),kids=[StringFileInfo([StringTable('040904b0',[StringStruct('CompanyName','{AUTHOR}'),StringStruct('LegalCopyright','Copyright 2026 {AUTHOR} and contributors'),StringStruct('ProductName','{APP}'),StringStruct('FileDescription','{APP} {EDITION}'),StringStruct('ProductVersion','{VERSION}'),StringStruct('FileVersion','{VERSION}')])]),VarFileInfo([VarStruct('Translation',[1033,1200])])])"""
)
