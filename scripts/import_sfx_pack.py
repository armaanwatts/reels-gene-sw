"""Import a downloaded WAV/MP3 SFX pack into the private local workspace."""
from __future__ import annotations
import argparse, re, shutil, zipfile
from pathlib import Path

def clean(value: str) -> str:
    return re.sub(r'[^a-z0-9-]+', '-', value.lower()).strip('-')

def main():
    parser=argparse.ArgumentParser(); parser.add_argument('archive',type=Path); parser.add_argument('--root',type=Path,default=Path(__file__).parents[1]); args=parser.parse_args()
    target=args.root/'assets'/'sfx'; target.mkdir(parents=True,exist_ok=True); imported=0
    with zipfile.ZipFile(args.archive) as archive:
        for info in archive.infolist():
            source=Path(info.filename)
            if info.is_dir() or source.suffix.lower() not in ('.wav','.mp3','.m4a'): continue
            parts=[clean(part) for part in source.parts[:-1] if clean(part) and clean(part) not in ('editclips-sfx-all-packs','editclips-sfx-all')]
            name=clean(source.stem)
            prefix='-'.join(parts[-1:])
            destination=target/f'{prefix}-{name}{source.suffix.lower()}' if prefix else target/f'{name}{source.suffix.lower()}'
            with archive.open(info) as source_stream, destination.open('wb') as output: shutil.copyfileobj(source_stream,output)
            imported+=1
    print(f'imported={imported} destination={target}')

if __name__=='__main__': main()
