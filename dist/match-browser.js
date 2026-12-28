// FastAPI serves the dashboard directly. Static deployments proxy /api to it.
export async function requestJSON(path, signal) {
 const prefix = document.body?.dataset.api === 'true' ? '' : '/api';
 const response = await fetch(prefix + path, {signal});
 if (!response.ok) throw Error(`Could not load data (${response.status}).`);
 return response.json();
}

// Share pending and completed requests for this page. Neither view owns cancellation.
let catalogPromise;
export function getCompetitions() {
 catalogPromise ??= requestJSON('/competitions').then(rows => {
   if (!Array.isArray(rows) || !rows.length || rows.some(row =>
     row?.competition_id == null || row.season_id == null ||
     typeof row.season_name !== 'string' || typeof row.competition_name !== 'string'
   )) throw Error('Invalid or empty competition list.');
   return rows;
 }).catch(error => {
   catalogPromise = undefined;
   throw error;
 });
 return catalogPromise;
}

export function initMatchBrowser(onLoad){
 const $=id=>document.getElementById(id);
 const competition=$('competition'),season=$('season'),match=$('match'),load=$('load-match'),retry=$('retry-catalog'),status=$('catalog-status');
 let catalog=[],matches=[],matchRequest,eventRequest;
 function options(select,items,placeholder){
  select.replaceChildren(new Option(placeholder,''),...items.map(([value,label])=>new Option(label,String(value))));
  select.disabled=!items.length;
 }
 function cancelLoad(){eventRequest?.abort();eventRequest=null;load.disabled=!match.value;}
 function clearMatches(){matchRequest?.abort();cancelLoad();matches=[];options(match,[],'Choose a season');load.disabled=true;}
 function failure(error){if(error.name!=='AbortError'){status.textContent=`${error.message} Your current analysis is unchanged. Try again.`;retry.hidden=false;}}
 async function catalogLoad(){
  retry.hidden=true;
  status.textContent='Loading competitions…';competition.disabled=true;season.disabled=true;clearMatches();
  try{
   catalog=await getCompetitions();
   const unique=new Map(catalog.map(c=>[c.competition_id,`${c.country_name} / ${c.competition_name} (${c.competition_gender})`]));
   options(competition,[...unique].sort((a,b)=>a[1].localeCompare(b[1])),'Choose a competition');
   options(season,[],'Choose a competition');status.textContent='';
  }catch(error){failure(error);}
 }
 competition.onchange=()=>{
  clearMatches();retry.hidden=true;
  const seasons=catalog.filter(c=>String(c.competition_id)===competition.value).sort((a,b)=>b.season_name.localeCompare(a.season_name,undefined,{numeric:true}));
  options(season,seasons.map(c=>[c.season_id,c.season_name]),'Choose a season');
  status.textContent='';
 };
 async function seasonLoad(){
  clearMatches();retry.hidden=true;if(!season.value)return;
  const request=matchRequest=new AbortController();status.textContent='Loading matches…';
  try{
   const result=await requestJSON(`/competitions/${competition.value}/seasons/${season.value}/matches`,request.signal);
   if(request!==matchRequest || request.signal.aborted)return;
   matches=result.sort((a,b)=>b.match_date.localeCompare(a.match_date)||b.match_id-a.match_id);
   options(match,matches.map(m=>[m.match_id,`${m.match_date}  /  ${m.home_team.home_team_name} vs ${m.away_team.away_team_name}`]),'Choose a match');
   status.textContent=matches.length?`${matches.length} matches`:'No matches available for this season.';
  }catch(error){failure(error);}
 }
 season.onchange=seasonLoad;
 match.onchange=()=>{cancelLoad();retry.hidden=true;status.textContent='';};
 load.onclick=async()=>{
  cancelLoad();const selected=matches.find(m=>String(m.match_id)===match.value);if(!selected)return;
  const request=eventRequest=new AbortController();load.disabled=true;retry.hidden=true;status.textContent='Loading match events…';
  try{
   const data=await requestJSON(`/matches/${selected.match_id}/shots`,request.signal);
   if(eventRequest!==request)return;
   onLoad({...data,date:selected.match_date,competition:selected.competition?.competition_name || data.competition});
   status.textContent=`Loaded ${data.teams.join(' vs ')} with ${data.shots.length} shots. Shootout excluded.`;
  }catch(error){failure(error);}
  finally{if(eventRequest===request){eventRequest=null;load.disabled=!match.value;}}
 };
 retry.onclick=()=>{if(!catalog.length)catalogLoad();else if(!matches.length&&season.value)seasonLoad();else if(match.value)load.onclick();else catalogLoad();};
 catalogLoad();return ()=>{cancelLoad();status.textContent='';};
}
