"""Import the four Armaan packs into private studio storage while the server is stopped."""
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from PIL import Image
from studio import Studio, SOURCE
from reela.assets import AssetStore
import re

def main(downloads):
    root = Path(os.environ.get('REELA_DATA_DIR', SOURCE/'.reela-data')).resolve()
    dest = root/'assets/me'
    dest.mkdir(parents=True, exist_ok=True)
    names = set()
    with TemporaryDirectory(dir=root) as tmp:
        for pack, count in [('Studio',30),('Founder',25),('Creator',25),('Reactions',25)]:
            folder = 'Armaan-'+pack
            path = downloads/(folder+'.zip')
            before = len(names)
            if path.is_file():
                with ZipFile(path) as archive:
                    for info in archive.infolist():
                        if re.fullmatch(folder+r'/[a-z-]+\.png', info.filename):
                            if info.file_size > 12*1024**2:
                                raise ValueError(info.filename)
                            stage(Path(tmp), Path(info.filename).name, archive.read(info), names)
            else:
                for p in (downloads/folder).glob('*.png'):
                    if re.fullmatch(r'[a-z-]+\.png', p.name) and not p.is_symlink():
                        stage(Path(tmp), p.name, p.read_bytes(), names)
            if len(names)-before != count:
                sys.exit(f'Check {path} or extracted folder. Expected {count} PNGs. No poses changed.')
        added = 0
        for name in sorted(names):
            try:
                os.link(Path(tmp)/name, dest/name)
                added += 1
            except FileExistsError:
                pass
    studio = Studio(root)
    available = {p.name for p in AssetStore(root).paths('character')}
    if not names <= available:
        sys.exit('Missing poses: '+str(names-available))
    print(f'105 poses available. Added {added}, kept {105-added} existing files.')

def stage(tmp, name, data, names):
    if name in names:
        raise ValueError('Duplicate pose: '+name)
    p = tmp/name
    p.write_bytes(data)
    with Image.open(p) as im:
        if im.format != 'PNG' or im.width*im.height > 16000000 or 'A' not in im.getbands():
            raise ValueError(name)
        low, high = im.getchannel('A').getextrema()
        if low == 255 or high == 0:
            raise ValueError(name)
    names.add(name)

if __name__ == '__main__':
    main(Path(sys.argv[1]).expanduser() if len(sys.argv)>1 else Path.home()/'Downloads')
