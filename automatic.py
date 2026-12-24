"""One-click studio worker. Runs in a separate process and private project."""
import json, os, shutil, subprocess, tempfile, wave
from pathlib import Path
import numpy as np
from studio import Studio
from reela.cli import main

def sound(root):
    rate = 24000
    def save(path, samples):
        with wave.open(str(path), 'wb') as f:
            f.setparams((1,2,rate,0,'NONE','NONE'))
            f.writeframes((np.clip(samples,-1,1)*30000).astype('<i2').tobytes())
    beat = rate*3//5
    song = np.zeros(beat*32)
    for i, chord in enumerate([(50,57,61,64),(47,54,57,62),(43,50,54,59),(45,52,57,61),
                                (47,54,57,62),(43,50,54,59),(50,57,61,64),(45,52,55,61)]):
        for j, k in enumerate([0,2,1,3,0,1,3,2]):
            start = (8*i+j)*beat//2
            t = np.arange(min(beat*2,len(song)-start))/rate
            phase = 2*np.pi*440*2**((chord[k]-69)/12)*t
            song[start:start+len(t)] += .36*np.sin(phase)*np.exp(-4*t)*np.minimum(1,t*90)*np.minimum(1,(len(t)/rate-t)*30)
    save(root/'bed.wav',song)
    for name,hz,slope in [('pop',350,1500),('ding',880,0),('drop',420,-700)]:
        t=np.arange(rate//3)/rate
        signal=.55*np.sin(2*np.pi*(hz*t+slope*t*t/2))*np.exp(-16*t)*np.minimum(1,t*200)
        subprocess.run(['ffmpeg','-v','error','-y','-f','f32le','-ar',str(rate),'-ac','1','-i','-',str(root/'assets/sfx'/f'{name}.mp3')],input=signal.astype('<f4').tobytes(),check=True)

def generate(base):
    cloned=(base/'my-voice.json').exists() and not (base/'use-system-voice').exists()
    if not cloned and not shutil.which('say'):
        raise RuntimeError('Automatic narration needs macOS say.')
    with tempfile.TemporaryDirectory(dir=base) as temp:
        root=Path(temp)
        (root/'assets').mkdir()
        (root/'assets/me').symlink_to(base/'assets/me',target_is_directory=True)
        Studio(root)
        os.environ['REELA_PROJECT_ROOT']=str(root)
        doc=json.loads((base/'automatic.json').read_text())
        print('Generating personal voiceover…' if cloned else f"Using Mac voice {doc.get('voice', 'Samantha')}…")
        text='\n'.join(s['text'] for s in doc['sentences'])
        if '[[' in text:
            raise ValueError('Remove embedded speech commands from the script.')
        speech=root/('speech.wav' if cloned else 'speech.aiff')
        if cloned:
            from voice_clone import synthesize
            synthesize(base,text,speech)
        else:
            subprocess.run(['say','-v',str(doc.get('voice','Samantha')),'-o',str(speech)],input=text.encode(),check=True,timeout=300)
        voice=root/'assets/voice'
        subprocess.run(['ffmpeg','-v','error','-i',str(speech),'-vn',str(voice/'voice.mp3')],check=True)
        sound(root)
        from reela.expressions import choose
        from reela.planner import semantics
        available={p.stem for p in (root/'assets/me').glob('*.png')}
        previous=None
        feedback=str(doc.get('feedback','')).lower(); company_assets=sorted((root/'assets/stickers').glob('company-*.png'))
        props={'pitching':'briefcase','worried':'warning-sign','confused':'question-marks',
               'thinking':'brain','celebrating':'trophy','shocked':'exclamation-marks',
               'podcast':'microphone','exams':'books','launch':'rocket','idea':'light-bulb',
               'frustrated':'error-window','travel':'arrows','smiling':'heart','debate':'microphone',
               'trophy-picking':'medal','money-counting':'money','crying':'tears','praying':'prayer-hands',
               'nervous-sweaty':'sweat-drop','writing-notes':'notebook','phone-call':'phone-call'}
        for i,s in enumerate(doc['sentences']):
            pose=choose(s['text'],available,i,previous)
            if 'trophy' in feedback and 'trophy-picking' in available and any(word in s['text'].lower() for word in ('won','award','achievement','dream','success')):
                pose='trophy-picking'
            previous=pose
            opts=[props.get(pose),*semantics(s['text']),pose,('stars','lightning','arrows')[i%3]]
            sticker_candidates=[]
            for candidate in opts:
                if candidate and candidate not in sticker_candidates and (root/'assets/stickers'/f'{candidate}.png').exists():
                    sticker_candidates.append(candidate)
            if company_assets and any(word in (s['text']+' '+feedback).lower() for word in ('company','brand','product','corporate','logo','business')): sticker_candidates.insert(0, company_assets[i % len(company_assets)].stem); s['stickers']=[] if 'no sticker' in feedback else sticker_candidates[:2 if 'more sticker' in feedback else 1]
            effect_map={'celebrating':'success-chime','trophy-picking':'level-complete','money-counting':'coin','frustrated':'error-buzz','shocked':'impact-cinematic-hit','crying':'sad-trombone','nervous-sweaty':'countdown-beeps','walking':'whoosh-fast','pointing-up':'uplifter'}
            wanted=effect_map.get(pose)
            available_sfx=[p.stem for p in (root/'assets/sfx').rglob('*') if p.is_file()]
            chosen_effect=next((name for name in available_sfx if name==wanted or name.endswith('-'+str(wanted))),None) if wanted else None
            s['sfx']=chosen_effect or ('ding' if pose in ('celebrating','idea','smiling') else 'drop' if pose in ('frustrated','worried','shocked') else 'pop')
        (voice/'voice.json').write_text(json.dumps(doc))
        print('Aligning narration and planning scenes…')
        if main(['--plan-only','--encoder','cpu','--sfx-volume','0.18']):
            raise RuntimeError('Planning failed. Check the alignment log.')
        path=root/'reel.json'
        plan=json.loads(path.read_text())
        music_dir=base/'assets/music'
        all_tracks=sorted(p for p in music_dir.rglob('*') if p.is_file() and p.suffix.lower() in ('.mp3','.wav','.m4a'))
        mood_words={'chill':('chill','lofi','calm','relax','ambient','peaceful'),'ambition':('ambition','dream','motivation','uplifting','inspire','epic'),'thrill':('thrill','action','energy','energetic','running','power'),'horror':('horror','dark','scary','haunted','suspense'),'emotional':('emotional','sad','piano','heart','melancholy'),'funny':('funny','comedy','quirky','playful','cute'),'romantic':('romantic','love','dreamy','soft'),'cinematic':('cinematic','trailer','orchestra','dramatic')}
        mood=str(doc.get('music_mood','auto')).lower()
        if mood == 'auto':
            direction=(text+' '+str(doc.get('music_feedback',''))+' '+str(doc.get('feedback',''))).lower()
            scores={name:sum(direction.count(word) for word in words) for name,words in mood_words.items()}
            mood=max(scores,key=scores.get) if max(scores.values(),default=0) else ('ambition' if any(x in direction for x in ('dream','goal','build','future','success')) else 'chill')
        tracks=[p for p in all_tracks if mood=='auto' or mood in p.parts or any(w in p.stem.lower() for w in mood_words.get(mood,()))]
        if not tracks: tracks=all_tracks
        selected=tracks[doc.get('music_index', 0) % len(tracks)] if tracks else None
        music_file=selected.relative_to(base/'assets').as_posix() if selected else None
        plan['audio']['music'].update(file=f'assets/{music_file}' if music_file else 'bed.wav',volume=.13)
        path.write_text(json.dumps(plan))
        print('Rendering Full HD with voice, music and effects…')
        if main(['--render-only','--encoder','cpu','--output',str(base/'output/automatic.mp4')]):
            raise RuntimeError('Video export failed.')

if __name__=='__main__':
    generate(Path(os.environ['REELA_PROJECT_ROOT']))
