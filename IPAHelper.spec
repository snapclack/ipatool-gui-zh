# Windows x64. One windowed EXE, with a console entry sharing the extracted Python runtime.
from pathlib import Path
import hashlib

root=Path(SPECPATH)
binary=root/'bin'/'ipatool-2.8.3-windows-amd64.exe'
if hashlib.sha256(binary.read_bytes()).hexdigest() != 'a6d41d1b53748af71bb31743d2c70ff06cdbf582a99ef2131fa8e5958162a864':
    raise ValueError("ipatool checksum mismatch")
helper=Analysis(['console_entry.py'],pathex=[str(root)],excludes=['tkinter'],optimize=0)
helper_pyz=PYZ(helper.pure)
terminal=EXE(helper_pyz,helper.scripts,[],name="IPAConsole",exclude_binaries=True,
             contents_directory=".",console=True,upx=False,strip=False,icon="NONE")
gui=Analysis(['assistant.pyw'],pathex=[str(root)],datas=[
    (str(binary),'bin'),('LICENSE','.'),('LICENSE-ipatool.txt','.'),('app.ico','.')],optimize=0)
gui_pyz=PYZ(gui.pure)
# The helper is an onedir entry, so private console input belongs to a single process.
assets=[('IPAConsole.exe',terminal.name,'DATA')]
extra=[x for x in helper.binaries+helper.datas if x[0] not in {item[0] for item in gui.binaries+gui.datas}]
bundle=EXE(gui_pyz,gui.scripts,gui.binaries,gui.datas,assets,extra,[],
           name='IPAHelper',console=False,upx=False,strip=False,icon='app.ico')
