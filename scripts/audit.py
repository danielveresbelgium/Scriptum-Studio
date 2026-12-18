from PyInstaller.archive.readers import CArchiveReader
from pathlib import Path
import re,sys
for edition in ("Standalone","Native"):
    for exe in ("ScriptumStudio.exe","OCRClient.exe"):
        bundle=CArchiveReader(str(Path("dist/0.6.1-beta")/edition/exe))
        pyz=bundle.open_embedded_archive("PYZ.pyz")
        forbidden=["torch","transformers","churro_ocr","bitsandbytes","huggingface_hub","accelerate","safetensors"]
        if edition=="Standalone":
            forbidden+=["scriptum_studio."+n for n in ("engine","backend","settings","fast","profiles")]
        for name in pyz.toc:
            assert not any(name==n or name.startswith(n+".") for n in forbidden),name
            payload=pyz.extract(name,raw=True)
            if not payload:continue
            for path in (str(Path.cwd()),str(Path.home())):
                assert path.encode().lower() not in payload.lower(),name
            assert not re.search(rb"(sk-[a-zA-Z0-9_-]{32,}|hf_[A-Za-z0-9]{32,})",payload),name
        print(edition,exe,len(pyz.toc),"modules OK")
for n in ("engine","fast","profiles"):
    assert (Path(sys.argv[1])/"src/scriptum_studio"/(n+".py")).read_bytes()==(Path("dist/0.6.1-beta/Native/_internal/native")/(n+".py")).read_bytes()
print("Original native worker files identical")
