from pathlib import Path
import os,sys,runpy
root=Path(SPECPATH).parent
src=root/'src'/'scriptum_studio'
brand=runpy.run_path(str(src/'brand.py'))
edition=os.environ.get('STUDIO_EDITION','Standalone')
assert edition in ('Standalone','Native')
icon=str(brand['ICON'])
files=[(icon,'scriptum_studio')]
exclude=['torch','transformers','churro_ocr','huggingface_hub','torchvision','tkinter','pytest','matplotlib','scipy','IPython']
if edition=='Native':
    files.extend((str(src/(n+'.py')),'native') for n in ('engine','profiles','fast'))
else:
    exclude.extend('scriptum_studio.'+n for n in ('settings','backend','engine','fast','profiles'))
a=Analysis([str(root/'scripts/desktop.py')],pathex=[str(root/'src')],datas=files,excludes=exclude,runtime_hooks=[str(root/"scripts/native_hook.py")] if edition=="Native" else [])
pyz=PYZ(a.pure)
def build(name,console):
    return EXE(pyz,a.scripts,[],exclude_binaries=True,name=name,console=console,icon=icon,upx=False,version=str(root/f'build/version-{edition}.txt'))
gui=build('ScriptumStudio',False)
helper=build('OCRClient',True)
coll=COLLECT(gui,helper,a.binaries,a.datas,strip=False,upx=False,name=edition)
