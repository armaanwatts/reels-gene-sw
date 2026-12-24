const $=id=>document.getElementById(id);
const poses=['portrait','standing','standing-casual','standing-confident','arms-crossed','sitting','sitting-on-chair','sitting-on-floor','coding-laptop','working-desktop','holding-laptop','holding-phone','thinking','confused','shocked','frustrated','facepalm','laughing','smiling','celebrating','pointing-left','pointing-right','pointing-up','explaining','presenting','walking','sleeping','tired','drinking-coffee','shrugging','trophy-picking','typing-laptop','reading-book','writing-notes','phone-call','money-counting','praying','crying','angry-pointing','nervous-sweaty'];
for(const p of poses){const opt=document.createElement('option');opt.value=p;opt.textContent=p.replaceAll('-',' ');$('pose').append(opt)}
let current=null,first=true,dirty=false,lastVideo='',pending=false;
let recordedSample=null, recorder=null, recordChunks=[];
function toast(message,error=false){const t=$('toast');t.textContent=message;t.className=error?'error':'';t.hidden=false;clearTimeout(toast.timer);toast.timer=setTimeout(()=>t.hidden=true,6000)}
async function api(path,body){const opts=body===undefined?{}:{method:'POST',headers:{'X-Reela-Request':'1'},body:body instanceof FormData?body:JSON.stringify(body)};if(body!==undefined&&!(body instanceof FormData))opts.headers['Content-Type']='application/json';const r=await fetch(path,opts);const data=await r.json();if(!r.ok)throw new Error(typeof data.detail==='string'?data.detail:'Request could not be processed.');return data}
function character(){const node=$('characterPreview');node.replaceChildren();const pose=$('pose').value;if(current?.poses.includes(pose)){const image=document.createElement('img');image.src='/api/character/'+pose+'?v='+Date.now();image.alt=pose+' character cutout';node.append(image)}else{const div=document.createElement('div');div.className='placeholder';div.textContent='No cutout for this pose';node.append(div)}}
function addLink(label,url){const a=document.createElement('a');a.href=url;a.download='';a.textContent=label;$('downloads').append(a)}
function renderLibrary(items){
 if(!document.querySelector('.rail nav a[href="#libraryPanel"]')){const link=document.createElement('a');link.href='#libraryPanel';link.innerHTML='<span>▣</span> Created reels';document.querySelector('.rail nav').append(link)}
 let panel=$('libraryPanel');
 if(!panel){panel=document.createElement('section');panel.id='libraryPanel';panel.className='panel';panel.innerHTML='<div class="panel-header"><div class="step">04</div><div><h2>Created reels</h2><p>Reuse an earlier idea or create a variation.</p></div><span class="tag" id="libraryCount">0 saved</span></div><div class="library-grid" id="libraryGrid"></div>';document.querySelector('.controls').append(panel)}
 const grid=$('libraryGrid');grid.style.display='grid';grid.style.gridTemplateColumns='repeat(auto-fill,minmax(160px,1fr))';grid.style.gap='14px';grid.replaceChildren();$('libraryCount').textContent=`${items.length} ${items.length===1?'saved reel':'saved reels'}`;
 if(!items.length){grid.innerHTML='<p class="hint">Your finished reels will appear here after rendering.</p>';return}
 for(const item of items){const card=document.createElement('article');card.className='library-card';card.style.cssText='background:rgba(255,255,255,.72);border:1px solid rgba(15,23,42,.1);border-radius:16px;padding:10px;box-shadow:0 10px 25px rgba(28,74,130,.08)';const video=document.createElement('video');video.src=item.video_url;video.muted=true;video.preload='metadata';video.playsInline=true;video.style.cssText='width:100%;aspect-ratio:9/16;object-fit:cover;border-radius:11px;background:#dbeafe';const body=document.createElement('div');body.className='library-card-body';body.style.cssText='display:grid;gap:5px;padding-top:9px';const title=document.createElement('strong');title.textContent=item.title;const date=document.createElement('small');date.textContent=new Date(item.created_at).toLocaleString();const reuse=document.createElement('button');reuse.className='secondary';reuse.textContent='Reuse & edit';reuse.onclick=()=>{ $('title').value=item.title; $('script').value=(item.script||[]).map(x=>x.text||'').join('\n'); if($('musicFeedback'))$('musicFeedback').value=item.feedback||'';if($('musicMood'))$('musicMood').value=item.music_mood||'auto';dirty=true;window.scrollTo({top:document.getElementById('project').offsetTop-20,behavior:'smooth'});toast('Reel loaded for editing.')};body.append(title,date,reuse);card.append(video,body);grid.append(card)}
}
async function refreshLibrary(){try{renderLibrary(await api('/api/library'))}catch(error){}}
async function refresh(){try{const next=await api('/api/state');const changed=!current||JSON.stringify(next.poses)!==JSON.stringify(current.poses);current=next;
for(const pose of next.poses){
 if(!poses.includes(pose)){
   poses.push(pose);
   $('pose').add(new Option(pose.replaceAll('-',' '),pose));
 }
}
const busy=current.job.status==='running';$('systemStatus').textContent=current.ffmpeg?'Engine available':'FFmpeg missing';$('poseCount').textContent=`${current.poses.length} ${current.poses.length===1?'pose':'poses'}`;$('audioStatus').textContent=current.audio?'Narration uploaded':'No narration uploaded';if(first&&current.script){$('title').value=current.script.title;$('script').value=current.script.sentences.map(x=>x.text).join('\n');$('profile').value=current.script.profile;$('seed').value=current.script.seed??42;}first=false;if(changed){character();scheduleMatches()}$('jobStatus').textContent=current.job.message;$('jobStatus').style.color=current.job.status==='error'?'#eaa2a2':current.job.status==='done'?'#d2f28a':'';$('log').textContent=current.logs.join('\n')||'No activity yet.';$('planInfo').textContent=current.plan?`${current.plan.scenes} scenes · ${current.plan.duration.toFixed(1)} seconds · ${current.plan.alignment}`:'No plan generated';const enabled=current.ffmpeg&&!busy&&!pending;$('planButton').disabled=!enabled||!current.audio||!current.script||!current.poses.length||dirty;$('previewButton').disabled=!enabled||!current.plan||dirty;$('renderButton').disabled=!enabled||!current.plan||dirty;$('saveScript').disabled=busy||pending;for(const id of ['characterFile','audioFile'])$(id).disabled=busy||pending;$('autoVideo').disabled=busy||pending||!current.poses.length||!current.ffmpeg;
const kind=current.automatic&&(!current.job.mode||current.job.mode==='automatic')?'automatic':current.render?'render':current.preview?'preview':'';const videoKey=kind+(current.job.status==='done'?current.job.message:'');if(kind&&videoKey!==lastVideo){const video=document.createElement('video');video.controls=true;video.playsInline=true;video.src='/api/output/'+kind+'?v='+Date.now();$('videoFrame').replaceChildren(video);lastVideo=videoKey;}else if(!kind&&lastVideo){const text=document.createElement('div');text.className='preview-placeholder';text.textContent='Your reel appears here';$('videoFrame').replaceChildren(text);lastVideo='';}$('downloads').replaceChildren();if(current.automatic)addLink('Download latest automatic MP4','/api/output/automatic');if(current.plan)addLink('Download blueprint','/api/output/plan');if(current.preview)addLink('Download preview','/api/output/preview');if(current.render)addLink('Download HD reel','/api/output/render');}catch(error){$('systemStatus').textContent='Engine unreachable';}}
async function action(fn){if(pending)return;pending=true;await refresh();try{await fn()}catch(error){toast(error.message,true)}finally{pending=false;await refresh()}}
$('pose').onchange=character;
for(const id of ['title','script','profile','seed'])$(id).addEventListener('input',()=>{dirty=true;refresh()});
$('companyFile').onchange=()=>action(async()=>{const file=$('companyFile').files[0];if(!file)return;const data=new FormData();data.append('upload',file);const result=await api('/api/company',data);$('companyFile').value='';toast('Company cutout saved privately · '+result.saved)});$('characterFile').onchange=()=>action(async()=>{const file=$('characterFile').files[0];if(!file)return;const data=new FormData();data.append('upload',file);await api('/api/character/'+$('pose').value,data);toast('Character saved privately.');$('characterFile').value='';await refresh();character()});
$('audioFile').onchange=()=>action(async()=>{const file=$('audioFile').files[0];if(!file)return;const data=new FormData();data.append('upload',file);const res=await api('/api/audio',data);toast('Narration saved · '+res.duration.toFixed(1)+'s');$('audioFile').value=''});
$('saveScript').onclick=()=>action(async()=>{const result=await api('/api/script',{title:$('title').value,text:$('script').value,seed:Number($('seed').value),profile:$('profile').value});dirty=false;toast('Saved '+result.saved+' spoken beats.')});
for(const [id,mode] of [['planButton','plan'],['previewButton','preview'],['renderButton','render']])$(id).onclick=()=>action(async()=>{await api('/api/job',{mode,approximate:$('approximate').checked});toast(mode==='plan'?'Planning started. First-time alignment may download a model.':'Render started. Keep the engine running.')});
$('autoVideo').onclick=()=>action(async()=>{
 const text=$('script').value.trim();
 if(!text)throw new Error('Enter your script first.');
 await api('/api/automatic',{text,title:$('title').value.trim()||'My reel',profile:$('profile').value,seed:Number($('seed').value),voice:$('voiceChoice').value,music_mood:$('musicMood').value,music_feedback:$('musicFeedback').value,feedback:$('musicFeedback').value});
 toast('Started. See Activity for rendering details.');
});
let timer, revision=0;
function scheduleMatches(){
 const version=++revision, text=$('script').value, box=$('matches');
 clearTimeout(timer);
 box.replaceChildren();
 if(!text.trim())return;
 timer=setTimeout(async()=>{
  try{
   const lines=text.split(/\n+|(?<=[.!?])\s+/).map(x=>x.trim()).filter(Boolean);
   const picks=await api('/api/expressions',{title:'Preview',text});
   if(version!==revision)return;
   picks.forEach((pose,i)=>{
    const row=document.createElement('div'), label=document.createElement('b');
    label.textContent=pose?pose.replaceAll('-',' '):'Add a pose';
    row.append(lines[i],label);box.append(row);
   });
  }catch(e){if(version===revision)box.textContent=e.message}
 },300);
}
$('script').addEventListener('input',scheduleMatches);
refresh();setInterval(refresh,2000);
refreshLibrary();setInterval(refreshLibrary,5000);

async function voiceStatus(){
 const v=await api('/api/voice');
 $('voiceChoice').replaceChildren(...v.voices.map(name=>new Option(name,name)));
 $('voiceStatus').textContent=v.enabled?'My voice · Default':'Mac system voice · Set up my voice';
 $('switchVoice').textContent=v.enabled?'Use system voice':'Use my voice';
 $('switchVoice').dataset.mode=v.enabled?'system':'clone';
 for(const id of ['switchVoice','removeVoice','hear'])$(id).hidden=!v.saved;
 $('player').pause();$('player').hidden=true;
 if($('player').src)URL.revokeObjectURL($('player').src);
 $('player').removeAttribute('src');
}
$('saveVoice').onclick=()=>action(async()=>{
 const data=new FormData();
 const sample=recordedSample||$('sample').files[0];
 if(!sample||!$('words').value.trim())throw Error('Record or choose a sample and enter its exact transcript first.');
 data.append('upload',sample,sample.name||'voice-sample.webm');data.append('transcript',$('words').value);
 await api('/api/voice',data);$('sample').value='';recordedSample=null;$('words').value='';
 await voiceStatus();toast('Saved as default. Try Preview voice.');
});
$('recordVoice').onclick=async()=>{
 if(recorder?.state==='recording'){recorder.stop();return}
 try{
  const stream=await navigator.mediaDevices.getUserMedia({audio:true});recordChunks=[];
  recorder=new MediaRecorder(stream);recorder.ondataavailable=e=>{if(e.data.size)recordChunks.push(e.data)};
  recorder.onstop=()=>{stream.getTracks().forEach(track=>track.stop());recordedSample=new File([new Blob(recordChunks,{type:recorder.mimeType||'audio/webm'})],'voice-sample.webm',{type:recorder.mimeType||'audio/webm'});$('recordVoice').textContent='Record voice sample';$('recordStatus').textContent='Sample recorded. Enter its transcript and save it.'};
  recorder.start();$('recordVoice').textContent='Stop recording';$('recordStatus').textContent='Recording… speak clearly for 10–20 seconds.';
 }catch(error){toast('Microphone access was unavailable. You can upload an audio file instead.',true)}
};
$('switchVoice').onclick=()=>action(async()=>{await api('/api/voice/'+$('switchVoice').dataset.mode,{});await voiceStatus()});
$('removeVoice').onclick=()=>action(async()=>{if(confirm('Delete your local reference and transcript?')){await api('/api/voice/remove',{});await voiceStatus()}});
$('hear').onclick=()=>action(async()=>{
 const r=await fetch('/api/preview-voice',{method:'POST',headers:{'X-Reela-Request':'1','Content-Type':'application/json'},body:JSON.stringify({title:'Preview',text:$('script').value.trim().split('\n')[0]||'As a kid, I had three very simple dreams.'})});
 if(!r.ok)throw Error((await r.json()).detail);
 const player=$('player');if(player.src)URL.revokeObjectURL(player.src);
 player.src=URL.createObjectURL(await r.blob());player.hidden=false;
});
voiceStatus();
