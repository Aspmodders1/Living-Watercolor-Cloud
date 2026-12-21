from pathlib import Path
from zipfile import ZipFile
ROOT=Path(__file__).resolve().parent
def unpack():
    for package in sorted((ROOT/'packs').glob('painted-*.zip')):
        with ZipFile(package) as z:
            for name in z.namelist():
                p=Path(name)
                if p.is_absolute() or '..' in p.parts or p.parts[:2] not in [('assets','cast'),('assets','faces')]:
                    raise ValueError('Unexpected asset path')
                dest=ROOT/p
                if not dest.exists():
                    dest.parent.mkdir(exist_ok=True,parents=True);dest.write_bytes(z.read(name))
if __name__=='__main__':unpack()
