"""Private, single-user Reela dashboard. It binds only to the loopback interface."""
from __future__ import annotations

import json
import wave
import os
import shutil
import subprocess
import sys
import threading
import uuid
from datetime import datetime, timezone
from collections import deque
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from PIL import Image
from pydantic import BaseModel, Field, ValidationError
from starlette.middleware.trustedhost import TrustedHostMiddleware
from reela.schemas import VoiceDocument

SOURCE = Path(__file__).resolve().parent
POSES = ('portrait', 'standing', 'standing-casual', 'standing-confident', 'arms-crossed', 'sitting', 'sitting-on-chair', 'sitting-on-floor', 'coding-laptop', 'working-desktop', 'holding-laptop', 'holding-phone', 'thinking', 'confused', 'shocked', 'frustrated', 'facepalm', 'laughing', 'smiling', 'celebrating', 'pointing-left', 'pointing-right', 'pointing-up', 'explaining', 'presenting', 'walking', 'sleeping', 'tired', 'drinking-coffee', 'shrugging', 'trophy-picking', 'typing-laptop', 'reading-book', 'writing-notes', 'phone-call', 'money-counting', 'praying', 'crying', 'angry-pointing', 'nervous-sweaty')
MAX_AUDIO = 30 * 1024**2
MAX_PNG = 12 * 1024**2

class ScriptInput(BaseModel):
    title: str = Field(min_length=1, max_length=150)
    text: str = Field(min_length=1, max_length=8000)
    seed: int = Field(default=42, ge=0, le=2**31-1)
    profile: str = 'personal_branding'
    voice: str = 'Samantha'
    music_index: int = Field(default=0, ge=0, le=999)
    music_mood: str = 'auto'
    music_feedback: str = ''
    feedback: str = ''

class JobInput(BaseModel):
    mode: str
    approximate: bool = False

class Studio:
    def __init__(self, data: Path):
        self.root = data.resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        for name in ('me','voice','music','sfx'):
            (self.root/'assets'/name).mkdir(parents=True, exist_ok=True)
        for name in ('background','stickers','memes','fonts'):
            target = self.root/'assets'/name
            if not target.exists():
                target.symlink_to(SOURCE/'assets'/name, target_is_directory=True)
        for name in ('config.json','typography.json'):
            target = self.root/name
            if not target.exists():
                shutil.copy2(SOURCE/name, target)
        (self.root/'output').mkdir(exist_ok=True)
        (self.root/'library').mkdir(exist_ok=True)
        if (self.root/'output'/'automatic.mp4').is_file() and not any((self.root/'library').glob('*/project.json')):
            self.archive_video('automatic')
        (self.root/'backups').mkdir(exist_ok=True)
        self.lock = threading.RLock()
        self.log = deque(maxlen=100)
        self.job = {'status':'idle','mode':None,'message':'Ready when you are.'}
        self.refresh_manifest()

    def command(self, *args: str) -> list[str]:
        return [sys.executable, '-u', str(SOURCE/'main.py'), *args]

    @property
    def poses(self):
        return tuple(dict.fromkeys([*POSES, *sorted(p.stem for p in (self.root/'assets/me').glob('*.png') if p.stem.replace('-', '').isalpha())]))

    def refresh_manifest(self):
        subprocess.run([sys.executable, str(SOURCE/'scripts/build_manifest.py'), '--root', str(self.root)], check=True, capture_output=True, text=True)

    def check_idle(self):
        if self.job['status'] == 'running':
            raise HTTPException(409, 'A job is running. Wait for it to finish before changing inputs.')

    def backup(self, path: Path):
        if path.exists():
            shutil.copy2(path, self.root/'backups'/f'{uuid.uuid4().hex}-{path.name}')

    def replace(self, temporary: Path, target: Path):
        self.backup(target)
        os.replace(temporary, target)
        self.invalidate()

    def invalidate(self):
        plan = self.root/'reel.json'
        if plan.exists():
            self.backup(plan)
            plan.unlink()
        for name in ('preview.mp4','reel.mp4'):
            path = self.root/'output'/name
            if path.exists():
                self.backup(path)
                path.unlink()

    def archive_video(self, mode: str):
        source=self.root/'output'/('automatic.mp4' if mode=='automatic' else 'reel.mp4')
        if not source.is_file():
            return None
        raw=self.root/'automatic.json' if mode=='automatic' else self.root/'assets/voice/voice.json'
        data=json.loads(raw.read_text()) if raw.is_file() else {}
        title=str(data.get('title') or 'Untitled reel').strip()[:120]
        stamp=datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')
        item_id=f'{stamp}-{uuid.uuid4().hex[:8]}'
        folder=self.root/'library'/item_id
        folder.mkdir(parents=True,exist_ok=False)
        shutil.copy2(source,folder/'video.mp4')
        metadata={'id':item_id,'title':title,'created_at':datetime.now(timezone.utc).isoformat(),'video':'video.mp4','mode':mode,'script':data.get('sentences',[]),'profile':data.get('profile','personal_branding'),'feedback':data.get('feedback',data.get('music_feedback','')),'music_mood':data.get('music_mood','auto')}
        (folder/'project.json').write_text(json.dumps(metadata,indent=2),encoding='utf-8')
        return metadata

    def library_items(self):
        items=[]
        for project in sorted(self.root/'library').glob('*/project.json',reverse=True):
            try:
                item=json.loads(project.read_text())
                item['video_url']=f"/api/library/{item['id']}/video"
                items.append(item)
            except (OSError,ValueError,KeyError):
                continue
        return items

    def state(self):
        with self.lock:
            voice = self.root/'assets/voice/voice.json'
            script = json.loads(voice.read_text()) if voice.is_file() else None
            plan = self.root/'reel.json'
            plan_info = None
            if plan.is_file():
                bp = json.loads(plan.read_text())
                plan_info = {'scenes': len(bp['scenes']), 'duration':bp['video']['duration'], 'alignment':bp.get('alignment',{}).get('mode','unknown'), 'seed':bp.get('seed')}
            audio = self.root/'assets/voice/voice.mp3'
            return {'automatic':(self.root/'output/automatic.mp4').is_file(), 'job': dict(self.job), 'logs':list(self.log), 'poses':[p for p in self.poses if (self.root/'assets/me'/f'{p}.png').exists()], 'audio': audio.is_file(), 'script':script, 'plan':plan_info, 'preview':(self.root/'output/preview.mp4').is_file(), 'render':(self.root/'output/reel.mp4').is_file(), 'ffmpeg':bool(shutil.which('ffmpeg') and shutil.which('ffprobe'))}

    def start_job(self, data: JobInput):
        with self.lock:
            self.check_idle()
            if data.mode not in ('plan','preview','render'):
                raise HTTPException(400,'Unknown job type.')
            state = self.state()
            if not state['ffmpeg']:
                raise HTTPException(400,'Install FFmpeg and FFprobe first.')
            if data.mode == 'plan':
                if not state['poses'] or not state['audio'] or not state['script']:
                    raise HTTPException(400,'Upload a character, narration and save your matching script first.')
                self.invalidate()
                steps = [self.command('--plan-only', '--approximate-timing' if data.approximate else '--strict-alignment', '--encoder','cpu','--no-music','--no-sfx'), self.command('--validate-reel')]
            else:
                if not state['plan']:
                    raise HTTPException(400,'Create a valid plan first.')
                args = ['--render-only','--encoder','cpu','--no-music','--no-sfx','--output','output/preview.mp4' if data.mode=='preview' else 'output/reel.mp4']
                if data.mode == 'preview': args.append('--preview')
                steps = [self.command('--validate-reel'), self.command(*args)]
            self.log.clear()
            self.job = {'status':'running','mode':data.mode,'message':f'{data.mode.capitalize()} in progress.'}
            threading.Thread(target=self.run_job, args=(data.mode, steps), daemon=True).start()
            return {'started': True}

    def run_job(self, mode, steps):
        try:
            env = {**os.environ, 'REELA_PROJECT_ROOT':str(self.root), 'HF_HOME':str(self.root/'cache/models'), 'PYTHONUNBUFFERED':'1'}
            for command in steps:
                with subprocess.Popen(command, cwd=self.root, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors='replace') as process:
                    assert process.stdout is not None
                    for line in process.stdout:
                        with self.lock: self.log.append(line.rstrip()[:2000])
                    code=process.wait()
                    if code: raise RuntimeError(f'Engine returned exit code {code}. See log for details.')
            archived=self.archive_video(mode) if mode in ('automatic','render') else None
            with self.lock:
                self.job={'status':'done','mode':mode,'message':f'{mode.capitalize()} finished.'}
                if archived: self.log.append(f"Saved to Created reels: {archived['title']}")
        except Exception as exc:
            with self.lock:
                if mode=='plan': self.invalidate()
                self.job={'status':'error','mode':mode,'message':str(exc)}

async def receive(upload: UploadFile, target: Path, max_bytes: int):
    count=0
    try:
        with target.open('wb') as stream:
            while chunk := await upload.read(1024*1024):
                count+=len(chunk)
                if count>max_bytes: raise HTTPException(413,'File exceeds upload size limit.')
                stream.write(chunk)
        if not count: raise HTTPException(400,'Empty file.')
    finally:
        await upload.close()


def create_app(data_dir: Path | None = None, *, testing: bool = False):
    studio = Studio(data_dir or Path(os.environ.get('REELA_DATA_DIR', SOURCE/'.reela-data')))
    app = FastAPI(title='Reels by Armaan', docs_url=None, redoc_url=None, openapi_url=None)
    app.state.studio=studio
    app.add_middleware(TrustedHostMiddleware,allowed_hosts=['127.0.0.1','localhost']+(['testserver'] if testing else []))

    @app.middleware('http')
    async def private_requests(request: Request, call_next):
        if request.method not in ('GET','HEAD','OPTIONS') and request.headers.get('X-Reela-Request') != '1':
            return JSONResponse({'detail':'Use the local dashboard to modify data.'}, status_code=403)
        size=request.headers.get('content-length')
        if size:
            try:
                if int(size)>MAX_AUDIO+1024**2: return JSONResponse({'detail':'Upload is too large.'},status_code=413)
            except ValueError: return JSONResponse({'detail':'Invalid request length.'},status_code=400)
        response=await call_next(request)
        response.headers['Cache-Control']='no-store'
        response.headers['X-Content-Type-Options']='nosniff'
        response.headers['X-Frame-Options']='DENY'
        return response

    @app.get('/')
    def index(): return FileResponse(SOURCE/'dashboard/index.html')
    @app.get('/style.css')
    def style(): return FileResponse(SOURCE/'dashboard/style.css',media_type='text/css')
    @app.get('/app.js')
    def script(): return FileResponse(SOURCE/'dashboard/app.js',media_type='text/javascript')
    @app.get('/api/state')
    def state(): return studio.state()

    @app.post('/api/character/{pose}')
    async def character(pose: str, upload: UploadFile=File(...)):
        if pose not in studio.poses: raise HTTPException(400,'Unknown character pose.')
        temporary=studio.root/'assets/me'/f'.{uuid.uuid4().hex}.tmp'
        try:
            await receive(upload,temporary,MAX_PNG)
            try:
                with Image.open(temporary) as im:
                    if im.format!='PNG' or im.width*im.height>16_000_000 or 'A' not in im.getbands(): raise ValueError('Use a transparent RGBA PNG, no larger than 16 megapixels.')
                    lo,hi=im.getchannel('A').getextrema()
                    if lo==255 or hi==0: raise ValueError('A visible character and a transparent background are required.')
                    im.load()
            except (ValueError,OSError,Image.DecompressionBombError) as exc: raise HTTPException(400,str(exc)) from exc
            with studio.lock:
                studio.check_idle(); studio.replace(temporary,studio.root/'assets/me'/f'{pose}.png'); studio.refresh_manifest()
            return {'saved':pose}
        finally: temporary.unlink(missing_ok=True)

    @app.post('/api/company')
    async def company(upload: UploadFile=File(...)):
        original=Path(upload.filename or 'company-cutout.png')
        if original.suffix.lower()!='.png': raise HTTPException(400,'Company cutouts must be transparent PNG files.')
        slug=re.sub(r'[^a-z0-9]+','-',original.stem.lower()).strip('-') or 'company'
        target=studio.root/'assets/stickers'/f'company-{slug}.png'
        temporary=target.with_name('.'+uuid.uuid4().hex+'.png')
        try:
            await receive(upload,temporary,MAX_PNG)
            try:
                with Image.open(temporary) as im:
                    if im.format!='PNG' or 'A' not in im.getbands() or im.width*im.height>16_000_000: raise ValueError('Use a transparent RGBA PNG, no larger than 16 megapixels.')
                    if im.getchannel('A').getextrema()[1]==0: raise ValueError('The company cutout is empty.')
                    im.load()
            except (ValueError,OSError,Image.DecompressionBombError) as exc: raise HTTPException(400,str(exc)) from exc
            with studio.lock:
                studio.check_idle(); studio.replace(temporary,target); studio.refresh_manifest()
            return {'saved':target.name}
        finally: temporary.unlink(missing_ok=True)
    @app.post('/api/audio')
    async def audio(upload: UploadFile=File(...)):
        temporary=studio.root/'assets/voice'/f'.{uuid.uuid4().hex}.mp3'
        try:
            await receive(upload,temporary,MAX_AUDIO)
            ffprobe=shutil.which('ffprobe')
            if not ffprobe: raise HTTPException(400,'FFprobe must be installed.')
            try:
                probe=subprocess.run([ffprobe,'-v','error','-show_entries','format=duration,format_name:stream=codec_type,codec_name','-of','json',str(temporary)],capture_output=True,text=True,check=True,timeout=15)
                info=json.loads(probe.stdout)
                duration=float(info['format']['duration'])
                if info['format']['format_name']!='mp3' or not any(x['codec_type']=='audio' and x['codec_name']=='mp3' for x in info['streams']) or not 0<duration<=180: raise ValueError
            except (subprocess.SubprocessError,ValueError,KeyError) as exc: raise HTTPException(400,'Upload a valid MP3 narration of up to 3 minutes.') from exc
            with studio.lock:
                studio.check_idle(); studio.replace(temporary,studio.root/'assets/voice/voice.mp3')
            return {'duration':duration}
        finally: temporary.unlink(missing_ok=True)

    @app.post('/api/expressions')
    def expressions(data: ScriptInput):
        from reela.expressions import choose
        import re
        lines = [line.strip() for line in re.split(r'\n+|(?<=[.!?])\s+',data.text) if line.strip()]
        if len(lines)>120:
            raise HTTPException(400,'Use at most 120 lines.')
        available = set(studio.state()['poses'])
        result = []
        for i, line in enumerate(lines):
            result.append(choose(line, available, i, result[-1] if result else None))
        return result

    @app.post('/api/script')
    def save_script(data: ScriptInput):
        lines=[line.strip() for line in data.text.splitlines() if line.strip()]
        if not lines or len(lines)>120: raise HTTPException(400,'Enter 1–120 lines, one spoken beat per line.')
        try: doc=VoiceDocument.model_validate({'title':data.title.strip(),'sentences':[{'text':line} for line in lines],'seed':data.seed,'profile':data.profile})
        except ValidationError as exc: raise HTTPException(400,'Script or profile is invalid.') from exc
        with studio.lock:
            studio.check_idle()
            target=studio.root/'assets/voice/voice.json'
            temp=target.with_suffix('.tmp')
            temp.write_text(doc.model_dump_json(exclude_none=True,indent=2),encoding='utf-8')
            studio.replace(temp,target)
        return {'saved':len(lines)}

    @app.post('/api/automatic')
    def automatic(data: ScriptInput):
        import re
        lines = [line.strip() for line in re.split(r'\n+|(?<=[.!?])\s+',data.text) if line.strip()]
        if not 1 <= len(lines) <= 120:
            raise HTTPException(400,'Use 1–120 sentences.')
        with studio.lock:
            studio.check_idle()
            if not studio.state()['poses']:
                raise HTTPException(400,'Import at least one character first.')
            doc = VoiceDocument(title=data.title,seed=data.seed,profile=data.profile,
                                sentences=[{'text':line} for line in lines])
            payload=doc.model_dump(exclude_none=True)
            payload.update(voice=data.voice,music_index=data.music_index,music_mood=data.music_mood,music_feedback=data.music_feedback,feedback=data.feedback)
            (studio.root/'automatic.json').write_text(json.dumps(payload))
            studio.log.clear()
            studio.job={'status':'running','mode':'automatic','message':'Generating your video…'}
            cmd=[sys.executable,'-u',str(SOURCE/'automatic.py')]
            threading.Thread(target=studio.run_job,args=('automatic',[cmd]),daemon=True).start()
        return {'started':True}

    @app.post('/api/job')
    def job(data: JobInput): return studio.start_job(data)

    @app.get('/api/character/{pose}')
    def character_preview(pose:str):
        if pose not in studio.poses: raise HTTPException(404)
        p=studio.root/'assets/me'/f'{pose}.png'
        if not p.is_file(): raise HTTPException(404)
        return FileResponse(p,media_type='image/png')

    @app.get('/api/output/{kind}')
    def output(kind:str):
        names={'automatic':'output/automatic.mp4','preview':'output/preview.mp4','render':'output/reel.mp4','plan':'reel.json'}
        if kind not in names: raise HTTPException(404)
        p=studio.root/names[kind]
        if not p.is_file(): raise HTTPException(404,'Output not generated yet.')
        return FileResponse(p,media_type='application/json' if kind=='plan' else 'video/mp4',filename=p.name,content_disposition_type='inline')

    @app.get('/api/library')
    def library():
        return studio.library_items()

    @app.get('/api/library/{item_id}')
    def library_item(item_id: str):
        if Path(item_id).name!=item_id: raise HTTPException(400,'Invalid reel id.')
        project=studio.root/'library'/item_id/'project.json'
        if not project.is_file(): raise HTTPException(404,'Created reel not found.')
        return json.loads(project.read_text())

    @app.get('/api/library/{item_id}/video')
    def library_video(item_id: str):
        if Path(item_id).name!=item_id: raise HTTPException(400,'Invalid reel id.')
        video=studio.root/'library'/item_id/'video.mp4'
        if not video.is_file(): raise HTTPException(404,'Created reel video not found.')
        return FileResponse(video,media_type='video/mp4',filename=f'{item_id}.mp4',content_disposition_type='inline')
    from voice_clone import synthesize
    import base64, tempfile
    from fastapi import Form
    from fastapi.responses import Response
    profile=studio.root/'my-voice.json'
    muted=studio.root/'use-system-voice'

    @app.get('/api/voice')
    def voice_status():
        voices=[]
        if shutil.which('say'):
            try:
                raw=subprocess.check_output(['say','-v','?'],text=True,stderr=subprocess.DEVNULL)
                voices=[line.split()[0] for line in raw.splitlines() if line.strip()]
            except (OSError,subprocess.SubprocessError): pass
        return {'saved':profile.exists(),'enabled':profile.exists() and not muted.exists(),'voices':voices or ['Samantha','Ava','Daniel','Karen','Moira']}

    @app.get('/api/music')
    def music_status():
        return [{'name':p.name,'size':p.stat().st_size} for p in sorted((studio.root/'assets/music').glob('*')) if p.suffix.lower() in ('.mp3','.wav','.m4a')]

    @app.post('/api/music')
    async def upload_music(upload: UploadFile=File(...)):
        if Path(upload.filename or '').suffix.lower() not in ('.mp3','.wav','.m4a'):
            raise HTTPException(400,'Upload an MP3, WAV or M4A track.')
        name=' '.join(Path(upload.filename).name.split())
        target=studio.root/'assets/music'/name
        temporary=target.with_name('.'+uuid.uuid4().hex+target.suffix)
        await receive(upload,temporary,MAX_AUDIO)
        with studio.lock:
            studio.check_idle(); studio.replace(temporary,target); studio.refresh_manifest()
        return {'saved':name}

    @app.post('/api/voice')
    async def create_voice(upload: UploadFile=File(...), transcript: str=Form(...)):
        transcript=transcript.strip()
        if not 1<=len(transcript)<=600:
            raise HTTPException(400,'Enter the exact words of your recording.')
        with tempfile.TemporaryDirectory(dir=studio.root) as folder:
            src=Path(folder)/'input'
            await receive(upload,src,MAX_AUDIO)
            wav=Path(folder)/'reference.wav'
            try:
                subprocess.run(['ffmpeg','-v','error','-protocol_whitelist','file','-i',str(src),
                                '-vn','-ac','1','-ar','24000','-t','31',str(wav)],check=True,timeout=30)
                with wave.open(str(wav)) as audio:
                    duration=audio.getnframes()/audio.getframerate()
            except (subprocess.SubprocessError,OSError,wave.Error) as exc:
                raise HTTPException(400,'Use a clear WAV, MP3 or M4A recording.') from exc
            if not 3<=duration<=30:
                raise HTTPException(400,'Record between 3 and 30 seconds.')
            tmp=Path(folder)/'profile'
            tmp.write_text(json.dumps(dict(transcript=transcript,audio=base64.b64encode(wav.read_bytes()).decode())))
            tmp.chmod(0o600)
            with studio.lock:
                studio.check_idle()
                tmp.replace(profile)
                muted.unlink(missing_ok=True)
        return voice_status()

    @app.post('/api/voice/{mode}')
    def change_voice(mode:str):
        with studio.lock:
            studio.check_idle()
            if mode=='remove':
                profile.unlink(missing_ok=True)
                muted.unlink(missing_ok=True)
            elif mode=='system':
                muted.touch()
            elif mode=='clone' and profile.exists():
                muted.unlink(missing_ok=True)
            else:
                raise HTTPException(400,'Save a reference first.')
            return voice_status()

    @app.post('/api/preview-voice')
    def preview_voice(data:ScriptInput):
        with studio.lock:
            studio.check_idle()
            if not profile.exists():
                raise HTTPException(400,'Save a reference first.')
            studio.job={'status':'running','mode':'voice','message':'Generating voice preview…'}
        try:
            with tempfile.TemporaryDirectory(dir=studio.root) as folder:
                output=Path(folder)/'preview.wav'
                synthesize(studio.root,data.text[:180],output)
                return Response(output.read_bytes(),media_type='audio/wav')
        except (RuntimeError,subprocess.SubprocessError,OSError) as exc:
            raise HTTPException(400,'Voice preview failed. Check the voice installation and Terminal log.') from exc
        finally:
            with studio.lock:
                studio.job={'status':'idle','mode':None,'message':'Ready when you are.'}

    return app

if __name__=='__main__':
    import uvicorn
    uvicorn.run(create_app(), host='127.0.0.1',port=8765,log_level='warning')
