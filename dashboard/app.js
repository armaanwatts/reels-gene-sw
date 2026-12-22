const $=id=>document.getElementById(id);
const poses=['portrait','standing','standing-casual','standing-confident','arms-crossed','sitting','sitting-on-chair','sitting-on-floor','coding-laptop','working-desktop','holding-laptop','holding-phone','thinking','confused','shocked','frustrated','facepalm','laughing','smiling','celebrating','pointing-left','pointing-right','pointing-up','explaining','presenting','walking','sleeping','tired','drinking-coffee','shrugging'];
for(const p of poses){const opt=document.createElement('option');opt.value=p;opt.textContent=p.replaceAll('-',' ');$('pose').append(opt)}
let current=null,first=true,dirty=false,lastVideo='',pending=false;
function toast(message,error=false){const t=$('toast');t.textContent=message;t.className=error?'error':'';t.hidden=false;clearTimeout(toast.timer);toast.timer=setTimeout(()=>t.hidden=true,6000)}
async function api(path,body){const opts=body===undefined?{}:{method:'POST',headers:{'X-Reela-Request':'1'},body:body instanceof FormData?body:JSON.stringify(body)};if(body!==undefined&&!(body instanceof FormData))opts.headers['Content-Type']='application/json';const r=await fetch(path,opts);const data=await r.json();if(!r.ok)throw new Error(typeof data.detail==='string'?data.detail:'Request could not be processed.');return data}
function character(){const node=$('characterPreview');node.replaceChildren();const pose=$('pose').value;if(current?.poses.includes(pose)){const image=document.createElement('img');image.src='/api/character/'+pose+'?v='+Date.now();image.alt=pose+' character cutout';node.append(image)}else{const div=document.createElement('div');div.className='placeholder';div.textContent='No cutout for this pose';node.append(div)}}
function addLink(label,url){const a=document.createElement('a');a.href=url;a.download='';a.textContent=label;$('downloads').append(a)}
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
$('characterFile').onchange=()=>action(async()=>{const file=$('characterFile').files[0];if(!file)return;const data=new FormData();data.append('upload',file);await api('/api/character/'+$('pose').value,data);toast('Character saved privately.');$('characterFile').value='';await refresh();character()});
$('audioFile').onchange=()=>action(async()=>{const file=$('audioFile').files[0];if(!file)return;const data=new FormData();data.append('upload',file);const res=await api('/api/audio',data);toast('Narration saved · '+res.duration.toFixed(1)+'s');$('audioFile').value=''});
$('saveScript').onclick=()=>action(async()=>{const result=await api('/api/script',{title:$('title').value,text:$('script').value,seed:Number($('seed').value),profile:$('profile').value});dirty=false;toast('Saved '+result.saved+' spoken beats.')});
for(const [id,mode] of [['planButton','plan'],['previewButton','preview'],['renderButton','render']])$(id).onclick=()=>action(async()=>{await api('/api/job',{mode,approximate:$('approximate').checked});toast(mode==='plan'?'Planning started. First-time alignment may download a model.':'Render started. Keep the engine running.')});
$('autoVideo').onclick=()=>action(async()=>{
 const text=$('script').value.trim();
 if(!text)throw new Error('Enter your script first.');
 await api('/api/automatic',{text,title:$('title').value.trim()||'My reel',profile:$('profile').value,seed:Number($('seed').value)});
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
