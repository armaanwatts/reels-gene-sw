from __future__ import annotations
import argparse,json,hashlib,subprocess
from pathlib import Path
from PIL import Image
def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--output",default="assets/manifest.json"); ap.add_argument("--root",type=Path,default=Path(__file__).parents[1]); a=ap.parse_args(); root=a.root.resolve(); assets=[]
    def add(p,cat,tags=(),availability="available",**kw):
        rel=p.relative_to(root).as_posix(); x={"id":"asset_"+hashlib.sha1(rel.encode()).hexdigest()[:12],"relative_path":rel,"category":cat,"tags":list(tags),"availability":availability,"license":"Original procedural asset" if cat in ("background","sticker","meme") else "User-provided / not redistributed","source":"generated locally" if cat in ("background","sticker","meme") else "not supplied"}
        if p.exists() and p.suffix.lower()==".png":
            with Image.open(p) as im: x.update(dimensions=list(im.size),alpha_channel=("A" in im.getbands()))
        x.update(kw); assets.append(x)
    from studio_papers import ensure_papers
    ensure_papers(root/"assets/background")
    for p in sorted((root/"assets/background").glob("*.png")): add(p,"background",("paper","scrapbook"),recommended_animation_presets=["pan","subtle-zoom"],compatible_caption_colors=["navy","black","white"])
    for p in sorted((root/"assets/stickers").glob("*.png")): add(p,"sticker",p.stem.split("-"),recommended_animation_presets=["pop","wiggle"],recommended_sound_effect="assets/sfx/pop.mp3")
    for p in sorted((root/"assets/memes").glob("*.png")): add(p,"meme",p.stem.split("-"),recommended_animation_presets=["zoom","wiggle"])
    defaults = ["standing","standing-casual","standing-confident","arms-crossed","sitting","sitting-on-chair","sitting-on-floor","coding-laptop","working-desktop","holding-laptop","holding-phone","thinking","confused","shocked","frustrated","facepalm","laughing","smiling","celebrating","pointing-left","pointing-right","pointing-up","explaining","presenting","walking","sleeping","tired","drinking-coffee","shrugging","portrait"]
    extra = sorted(p.stem for p in (root/'assets/me').glob('*.png') if p.stem not in defaults and p.stem.replace('-', '').isalpha())
    for name in defaults + extra:
        cp=root/f"assets/me/{name}.png"; add(cp,"character",("character",name),"available" if cp.exists() else "unavailable",pose=name,emotion=name if name in ["thinking","confused","shocked","frustrated","laughing","smiling","celebrating","tired"] else None,source="local character cutout" if cp.exists() else "not supplied")
    for p in sorted(x for x in (root/"assets/sfx").rglob("*") if x.is_file() and x.suffix.lower() in (".mp3", ".wav", ".m4a")):
        meta=json.loads((root/"assets/audio_metadata.json").read_text()) if (root/"assets/audio_metadata.json").exists() else {}; add(p,"sfx",(p.stem,),audio=meta.get(p.relative_to(root).as_posix(),{}),recommended_animation_presets=["cue"])
    music_files=sorted(p for p in (root/"assets/music").rglob("*") if p.is_file() and p.suffix.lower() in (".mp3", ".wav", ".m4a"))
    for music in music_files:
        add(music,"music",("background-music","ncs-ready"),"available",audio=(json.loads((root/"assets/audio_metadata.json").read_text()).get(music.relative_to(root).as_posix(),{}) if (root/"assets/audio_metadata.json").exists() else {}))
    if not music_files:
        add(root/"assets/music/music.mp3","music",("background-music","ncs-ready"),"unavailable")
    for font in ["Libre-Baskerville","Caveat","Patrick-Hand","Fredoka","Inter","JetBrains-Mono"]:
        add(root/f"assets/fonts/{font}.ttf","font",(font,),"unavailable",license="not downloaded; source permission required",source="not supplied")
    out=root/a.output; out.parent.mkdir(parents=True,exist_ok=True); out.write_text(json.dumps({"schema_version":1,"assets":assets},indent=2),encoding="utf-8"); print(f"assets={len(assets)}")
if __name__=="__main__": main()
