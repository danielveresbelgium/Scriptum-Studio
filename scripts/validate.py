"""Run from the development root. Check the ZIP with a clean search path."""
import os,sys,subprocess,tempfile,hashlib,zipfile,ctypes,time,json,statistics
from pathlib import Path
from ctypes import wintypes as W
edition=sys.argv[1] if len(sys.argv)>1 else "Standalone"
archive=next(Path("dist/0.6.0-beta").glob(f"*-0.6.0-beta-{edition}-Windows-x64.zip"))
assert hashlib.sha256(archive.read_bytes()).hexdigest()==archive.with_suffix(".zip.sha256").read_text().split()[0]
user=ctypes.windll.user32
callback=ctypes.WINFUNCTYPE(W.BOOL,W.HWND,W.LPARAM)
def window(pid):
    found=[]
    @callback
    def check(hwnd,param):
        owner=W.DWORD()
        user.GetWindowThreadProcessId(hwnd,ctypes.byref(owner))
        if owner.value==pid:
            title=ctypes.create_unicode_buffer(512)
            user.GetWindowTextW(hwnd,title,512)
            if edition in title.value and "Scriptum Studio" in title.value:
                found.append(hwnd)
        return True
    user.EnumWindows(check,0)
    return found
class Memory(ctypes.Structure):
    _fields_=[("size",W.DWORD),("faults",W.DWORD),("peak",ctypes.c_size_t),("working",ctypes.c_size_t),("other",ctypes.c_size_t*6)]
with tempfile.TemporaryDirectory(prefix="Studio é ") as tmp:
    with zipfile.ZipFile(archive) as z:
        z.extractall(tmp)
    root=Path(tmp)/edition
    for line in (root/"SHA256SUMS").read_text().splitlines():
        digest,name=line.split("  ",1)
        assert hashlib.sha256((root/name).read_bytes()).hexdigest()==digest,name
    env={k:v for k,v in os.environ.items() if k.upper() in ("SYSTEMROOT","WINDIR","TEMP","TMP","USERPROFILE","LOCALAPPDATA","APPDATA","SYSTEMDRIVE","COMSPEC")}
    env["PATH"]=os.environ["SystemRoot"]+r"\System32"
    env["SCRIPTUM_STUDIO_HOME"]=str(Path(tmp)/"preferences")
    startup=subprocess.STARTUPINFO()
    startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow=0
    exe=root/"ScriptumStudio.exe"
    times=[]
    ram=[]
    for i in range(5):
        start=time.perf_counter()
        p=subprocess.Popen([exe],cwd=root,env=env,startupinfo=startup)
        try:
            while time.perf_counter()-start<20 and p.poll() is None:
                handles=window(p.pid)
                if handles: break
                time.sleep(.01)
            else: raise RuntimeError(f"No {edition} main window, exit={p.poll()}")
            hwnd=W.HWND(handles[0])
            assert user.SendMessageTimeoutW(hwnd,0,0,0,2,5000,None)
            times.append(round(time.perf_counter()-start,3))
            time.sleep(1)
            counters=Memory()
            counters.size=ctypes.sizeof(counters)
            assert ctypes.windll.psapi.GetProcessMemoryInfo(W.HANDLE(p._handle),ctypes.byref(counters),counters.size)
            ram.append(round(counters.working/1048576,1))
            user.PostMessageW(hwnd,0x10,0,0)
            assert p.wait(8)==0
        finally:
            if p.poll() is None:p.kill();p.wait()
    assert (Path(env["SCRIPTUM_STUDIO_HOME"])/"settings.ini").exists()
    subprocess.run([exe,"--self-test"],cwd=Path.cwd(),env=env,startupinfo=startup,timeout=30,check=True)
    env2=dict(os.environ,TEST_HELPER=str(root/"OCRClient.exe"),QT_QPA_PLATFORM="offscreen",PYTHONPATH=str(Path("src").resolve()),SCRIPTUM_STUDIO_HOME=str(Path(tmp)/"test-profile"),STUDIO_EDITION=edition)
    subprocess.run([sys.executable,"-B","-m","unittest","discover","-s","tests","-p","test_portable.py","-v"],env=env2,timeout=70,check=True)
    values=dict(edition=edition,start=times,working_set=ram,bytes=sum(p.stat().st_size for p in root.rglob("*") if p.is_file()),zip=archive.stat().st_size,files=sum(p.is_file() for p in root.rglob("*")))
    print(values)
    Path(f"{edition}-validation.json").write_text(json.dumps(values,indent=2))
