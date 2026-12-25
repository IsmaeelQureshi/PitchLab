import {exportMatch} from './export.js';
import {expectedGoals,validateShots,summarize} from './analytics.js';
import {initMatchBrowser} from './match-browser.js';
import {matchData} from './match-data.js';
let activeMatch=matchData;
const demo=matchData.shots;
let sourceMessage='FIFA World Cup final, 18 December 2022';
const $=id=>document.getElementById(id);
let shots=demo.map(s=>({...s})),selected=null,imported=false;
let dataVersion=0;
const displayNames = new Map([
 ['Lionel Andrés Messi Cuccittini', 'Messi'],
 ['Ángel Fabián Di María Hernández', 'Di María'],
 ['Kylian Mbappé Lottin', 'Mbappé']
]);
const names=()=>imported?['Home','Away']:activeMatch.teams;
$('find').onclick = () => $('library').showModal();
$('library').addEventListener('close', () => cancelLoad());
const filtered=()=>shots.filter(s=>($('team').value==='all'||s.team===$('team').value)&&s.minute<=Number($('minute').value));
function escapeHTML(value){return String(value).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));}
function inspect(id){selected=id;render();const s=shots.find(s=>s.id===id);if(s)$('detail').textContent=`${s.minute}′  ${s.player} (${s.bodyPart}), ${s.goal?'Goal':'No goal'} / ${expectedGoals(s).toFixed(3)} xG / ${Math.hypot(105-s.x,34-s.y).toFixed(1)} m from goal`;}
function drawProgress(list, labels) {
 const svg = $('progress');
 const width = Math.max(300,svg.clientWidth);
 const end = Number($('minute').max);
 const minute = Math.min(end,Number($('minute').value));
 const series = ['home','away'].map((side,i)=>{
   let total=0;
   const points=list.filter(s=>s.team===side).sort((a,b)=>a.minute-b.minute)
     .map(s=>({...s,total:total+=expectedGoals(s)}));
   return {side,points,total,label:labels[i],color:i?'var(--b)':'var(--a)'};
 }).filter(line=>$('team').value==='all'||$('team').value===line.side);
 const max=Math.max(1, Math.ceil(Math.max(...series.map(s=>s.total))*2)/2);
 const x=m=>36+(width-62)*m/end;
 const y=v=>175-153*v/max;
 svg.setAttribute('viewBox',`0 0 ${width} 205`);
 const totals=series.map(s=>s.label+' '+s.total.toFixed(2)).join(' / ');
 $('progress-label').textContent=totals;
 svg.setAttribute('aria-label','Cumulative xG through minute '+minute+'. '+totals);
 let markup='';
 for(let i=0;i<=4;i++){
   const v=max*i/4;
   markup+=`<path d="M36 ${y(v)}H${x(end)}" stroke="var(--line)"/><text x="28" y="${y(v)+4}" text-anchor="end">${+v.toFixed(2)}</text>`;
 }
 for(let m=0;m<=end;m+=15){
   if(end-m>0 && end-m<10) continue;
   markup+=`<text x="${x(m)}" y="196" text-anchor="middle">${m}′</text>`;
 }
 if(end%15) markup+=`<text x="${x(end)}" y="196" text-anchor="middle">${end}′</text>`;
 if(minute<end) markup+=`<path stroke="#586860" stroke-dasharray="3 3" d="M${x(minute)} 12V175"/>`;
 for(const line of series){
   const steps=line.points.map(p=>'H'+x(p.minute)+'V'+y(p.total)).join('');
   markup+=`<path d="M36 175${steps}H${x(minute)}" fill="none" stroke="${line.color}" stroke-width="2.5"/>`;
   for(const point of line.points.filter(p=>p.goal)){
     markup+=`<circle cx="${x(point.minute)}" cy="${y(point.total)}" r="4.5" fill="${line.color}" stroke="white"><title>${escapeHTML(point.player)} ${point.minute}′</title></circle>`;
   }
 }
 svg.innerHTML=markup;
}
function attachTooltip(circle, shot) {
 const tip=$('tip');
 function show(){
   tip.textContent=`${shot.minute}′ ${shot.player} / ${expectedGoals(shot).toFixed(2)} xG / ${shot.goal?'Goal':'Miss'}`;
   tip.hidden=false;
   const box=circle.getBoundingClientRect(), field=tip.parentElement.getBoundingClientRect();
   tip.style.left=Math.max(0, Math.min(field.width-tip.offsetWidth,box.left-field.left-tip.offsetWidth/2))+'px';
   tip.style.top=(box.top-field.top>tip.offsetHeight+6?box.top-field.top-tip.offsetHeight-6:box.bottom-field.top+6)+'px';
 }
 circle.onmouseenter=circle.onfocus=show;
 circle.onmouseleave=circle.onblur=()=>tip.hidden=true;
}

function render(){
 $('tip').hidden=true;
 const last=Math.max(activeMatch===matchData&&!imported?120:90,...shots.map(s=>Math.ceil(s.minute)));
 if(Number($('minute').max)!==last){
   const atEnd=$('minute').value===$('minute').max;
   $('minute').max=last;
   if(atEnd) $('minute').value=last;
 }
 $('earlier').disabled=Number($('minute').value)===0;
 $('later').disabled=$('minute').value===$('minute').max;
 const list=filtered(),{teams,probabilities}=summarize(list),labels=names();
 drawProgress(list,labels);
 $('fixture').setAttribute('aria-label', labels.join(' vs '));
 const averages=teams.map(team=>team.shots?(team.xg/team.shots).toFixed(3):null);
 $('comparison').textContent=list.length
   ? 'xG per shot: '+averages.map((value,i)=>value===null?null:labels[i]+' '+value).filter(Boolean).join(' / ')
   : 'No shots match the current filters.';
 $('minute-label').textContent=$('minute').value===$('minute').max?'Full time':$('minute').value+'′';$('score').textContent=teams.map(t=>t.goals).join('–');$('count').textContent=`${list.length} shots`;
 $('metrics').innerHTML=[['Expected goals',...teams.map(t=>t.xg.toFixed(2))],['Shots',...teams.map(t=>t.shots)],['Goals',...teams.map(t=>t.goals)]].map(([label,a,b])=>`<div class="metric"><div class="metric-top"><strong>${a}</strong><span>${label}</span><strong>${b}</strong></div><div class="bar"><span style="width:${Number(a)+Number(b)?100*Number(a)/(Number(a)+Number(b)):50}%"></span></div></div>`).join('');
 $('probabilities').innerHTML=`<div class="odds" aria-hidden="true"><i style="width:${100*probabilities.homeWin}%"></i><i style="width:${100*probabilities.draw}%"></i></div>`+[[labels[0],probabilities.homeWin],['Draw',probabilities.draw],[labels[1],probabilities.awayWin]].map(([label,p])=>`<div class="prob-row"><span>${escapeHTML(label)}</span><strong>${(p*100).toFixed(1)}%</strong></div>`).join('');
 $('shots').replaceChildren();$('events').replaceChildren();
 list.forEach(s=>{
  const c=document.createElementNS('http://www.w3.org/2000/svg','circle');const color=s.team==='home'?'var(--a)':'var(--b)';
  Object.entries({cx:s.x,cy:s.y,r:1+expectedGoals(s)*3.5,fill:s.goal?color:'var(--grass)',stroke:color,tabindex:0,role:'button','aria-label':`${s.minute} minutes, ${s.player}, ${s.goal?'goal':'miss'}, ${expectedGoals(s).toFixed(2)} expected goals`,class:`shot ${selected===s.id?'selected':''}`}).forEach(([k,v])=>c.setAttribute(k,v));
  attachTooltip(c,s);
  c.addEventListener('click',()=>inspect(s.id));c.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();inspect(s.id);}});$('shots').append(c);
 });
 [...list].sort((a,b)=>a.minute-b.minute).forEach(s=>{const tr=document.createElement('tr');if(s.id===selected)tr.className='active';[`${s.minute}′`,s.player,labels[s.team==='home'?0:1],s.bodyPart,expectedGoals(s).toFixed(2),s.goal?'Goal':'No goal'].forEach((v,i)=>{const td=document.createElement('td');if(i===1){const b=document.createElement('button');b.textContent=v;b.onclick=()=>inspect(s.id);td.append(b);}else td.textContent=v;if(i===5&&s.goal)td.className='goal';tr.append(td);});$('events').append(tr);});
 if(!list.length){const tr=document.createElement('tr'),td=document.createElement('td');td.colSpan=6;td.textContent='No shots in this selection. Change the team or minute filter.';tr.append(td);$('events').append(tr);}
 if(!list.some(s=>s.id===selected)){$('detail').textContent='Select a shot for details';selected=null;}
 const full = $('team').value === 'all' && list.length===shots.length;
 $('score-caption').textContent = full ? (imported ? 'All shots' : 'Shootout excluded') : 'Filtered score';
 document.querySelectorAll('.scorers').forEach((el,i)=>{
   const goals = new Map();
   for (const shot of list) {
     if (!shot.goal || shot.team !== teams[i].team) continue;
     if (!goals.has(shot.player)) goals.set(shot.player, []);
     goals.get(shot.player).push(shot.minute);
   }
   el.textContent = [...goals].map(([name,mins]) =>
     (displayNames.get(name) || name) + '\u00a0' + mins.sort((a,b)=>a-b).map(m=>m+'′').join(', ')
   ).join(' / ');
 });
 document.querySelectorAll('.team h2').forEach((el,i)=>el.textContent=labels[i]);$('team').options[1].text=labels[0];$('team').options[2].text=labels[1];
 document.querySelector('.legend').innerHTML=`<i></i> ${escapeHTML(labels[0])} <i class="away-dot"></i> ${escapeHTML(labels[1])}`;
}
function setTime(minute){
 $('minute').value=minute;
 render();
}
$('earlier').onclick=()=>setTime(Number($('minute').value)-1);
$('later').onclick=()=>setTime(Number($('minute').value)+1);
document.querySelectorAll('[data-minute]').forEach(b=>b.onclick=()=>setTime(b.dataset.minute));
$('progress').onclick=e=>{
 const width=$('progress').clientWidth;
 const end=Number($('minute').max);
 setTime(Math.round((e.clientX-$('progress').getBoundingClientRect().left-36)*end/(width-62)));
};
new ResizeObserver(()=>drawProgress(filtered(),names())).observe($('progress'));
document.addEventListener('click',e=>{
 if(!e.target.closest('#files')||e.target.id==='export') $('files').open=false;
});
$('team').onchange=render;$('minute').oninput=render;
$('reset').onclick=()=>{dataVersion++;cancelLoad();selected=null;$('team').value='all';$('minute').value=130;render();};
$('import').onchange=async e=>{const file=e.target.files[0];if(!file)return;const version=++dataVersion;cancelLoad();try{if(file.size>2_000_000)throw Error('File exceeds the 2 MB limit.');const next=validateShots(JSON.parse(await file.text()));if(version!==dataVersion)return;shots=next;imported=true;selected=null;$('team').value='all';$('minute').value=130;$('message').textContent=`Imported ${shots.length} shots locally. Missing xG values are estimated.`;render();}catch(error){if(version!==dataVersion)return;$('message').textContent=`Import failed: ${error.message} Your current match was preserved.`;}finally{e.target.value='';}};
$('export').onclick=()=>exportMatch(shots);
$('minute').value=130;$('message').textContent=sourceMessage;
render();

function showGame(data){
 if ($('library').open) $('library').close();
 dataVersion++;activeMatch=data;shots=data.shots.map(s=>({...s}));imported=false;selected=null;
 sourceMessage=`${[data.competition,data.date].filter(Boolean).join(', ')}`;
 $('team').value='all';$('minute').value=130;$('message').textContent=sourceMessage;render();
}
const api = document.body.dataset.api === 'true'
  || location.hostname.endsWith('.vercel.app');
const cancelLoad = initMatchBrowser(showGame, api);
if (api) {
 import('./leaders.js').then(({init}) => init(data => {
   cancelLoad();
   showGame(data);
 }));
}
