from pathlib import Path
from zipfile import ZipFile
ROOT=Path(__file__).resolve().parent
def unpack():
    for p in sorted((ROOT/'packs').glob('*.zip')):
        with ZipFile(p) as z:
            for n in z.namelist():
                d=Path(n)
                if d.is_absolute() or '..' in d.parts or d.parts[0]!='assets':raise ValueError('Unexpected asset path')
                q=ROOT/d
                if not q.exists():
                    q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(z.read(n))
