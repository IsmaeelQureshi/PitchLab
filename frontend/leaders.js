import {getCompetitions, requestJSON} from './match-browser.js';

const $ = id => document.getElementById(id);
const size = 15;

export function init(showGame) {
  let kind, selected, offset, savedOffset, request, query;
  const tabs = $('views').querySelectorAll('button');

  const fields = ['matches','goals','shots','xg','xg_per_shot','conversion_pct'];
  const titles = ['Matches','Goals','Shots','xG','xG / Shot','Conversion'];
  let direction='desc', catalog=[];
  const picks = new Map();
  const league=$('league'), year=$('year');
  const values=row=>[row.matches,row.goals,row.shots,row.xg.toFixed(2),
    row.xg_per_shot?.toFixed(3)??'—',row.conversion_pct==null?'—':row.conversion_pct.toFixed(1)+'%'];

  function comparison(){
    const panel=$('compare');
    panel.replaceChildren();
    panel.hidden=!picks.size||!!selected;
    const [left,right]=picks.values();
    if(selected) return;
    if(!left){
      document.querySelectorAll('#results input').forEach(input=>{input.checked=false;input.disabled=false;});
      return;
    }
    const clear=document.createElement('button');
    clear.textContent='Clear Comparison';
    clear.onclick=()=>{picks.clear();comparison();};
    panel.append(clear);
    if(!right) panel.append(left.name+' selected. Choose one more.');
    else {
      const table=document.createElement('table');
      const add=(a,b,c)=>{
        const tr=table.insertRow();
        for(const v of [a,b,c]) tr.insertCell().textContent=v;
      };
      add(left.name,'vs',right.name);
      titles.forEach((title,i)=>add(values(left)[i],title,values(right)[i]));
      panel.append(table);
    }
    document.querySelectorAll('#results input').forEach(input=>{
      input.checked=picks.has(Number(input.value));
      input.disabled=picks.size===2&&!input.checked;
    });
  }

  function headers(){
    const header=$('columns').insertRow();
    const labels=selected?['Fixture','Date',...titles.slice(1)]:['#','Name',...titles,'Compare'];
    labels.forEach((label,i)=>{
      const th=document.createElement('th');
      const key=selected?null:fields[i-2];
      if(key){
        const b=document.createElement('button');
        const active=$('order').value===key;
        if(active) th.setAttribute('aria-sort',direction==='desc'?'descending':'ascending');
        b.textContent=label+(active?(direction==='desc'?' ↓':' ↑'):'');
        b.onclick=()=>{
          direction=active&&direction==='desc'?'asc':'desc';
          $('order').value=key;
          $('lookup').requestSubmit();
        };
        th.append(b);
      }else th.textContent=label;
      header.append(th);
    });
  }

  function seasonOptions(){
    year.replaceChildren(new Option('All seasons',''));
    const seasons=catalog.filter(r=>String(r.competition_id)===league.value);
    seasons.sort((a,b)=>b.season_name.localeCompare(a.season_name,undefined,{numeric:true}));
    for(const row of seasons) year.add(new Option(row.season_name,row.season_id));
    year.disabled=!seasons.length;
  }
  function configure(items){
    catalog=items;
    league.options[0].text='All competitions';
    const options=new Map(items.map(r=>[r.competition_id,[r.country_name,r.competition_name,r.competition_gender].join(' / ')]));
    for(const [id,name] of [...options].sort((a,b)=>a[1].localeCompare(b[1]))) league.add(new Option(name,id));
  }
  league.onchange=()=>{seasonOptions(); picks.clear(); $('lookup').requestSubmit();};
  year.onchange=()=>{picks.clear(); $('lookup').requestSubmit();};

  function view(name) {
    if(kind!==name) picks.clear();
    request?.abort();
    tabs.forEach(tab => tab.setAttribute('aria-pressed', tab.dataset.view === name));
    $('game').hidden = name !== 'game';
    $('leaders').hidden = name === 'game';
    if (name === 'game') return;
    kind = name;
    if(!catalog.length && !league.disabled){
      league.disabled=true;
      getCompetitions().then(configure).catch(()=>{
        league.options[0].text='Competition filters unavailable';
      }).finally(()=>league.disabled=false);
    }
    query = $('search-name').value = '';
    $('search-name').placeholder = name === 'players' ? 'Search players' : 'Search teams';
    selected = null;
    render(0);
  }

  async function openMatch(row) {
    request?.abort();
    const current = request = new AbortController();
    $('list-status').textContent = 'Loading shots…';
    try {
      const data = await requestJSON(`/matches/${row.match_id}/shots`, current.signal);
      if (current !== request || current.signal.aborted) return;
      showGame({...data, date: row.played_on || 'Date unavailable'});
      view('game');
      $('fixture').scrollIntoView();
    } catch (error) {
      if (!current.signal.aborted) $('list-status').textContent = 'Match unavailable. Select it again to retry.';
    }
  }

  function addRow(row,index) {
    const tr = $('results').insertRow();
    if(!selected) tr.insertCell().textContent=offset+index+1;
    const button = document.createElement('button');
    button.textContent = selected ? (row.home ? row.team+' vs '+row.opponent : row.opponent+' vs '+row.team) : row.name;
    button.onclick = () => {
      if (selected) return openMatch(row);
      savedOffset = offset;
      selected = row;
      render(0);
    };
    tr.insertCell().append(button);
    const cells=values(row);
    if(selected) cells[0]=row.played_on??'—';
    cells.forEach((v,i)=>{
      const cell=tr.insertCell();
      cell.textContent=v;
      if(!selected&&fields[i]===$('order').value) cell.className='sorted';
    });
    if(!selected){
      const input=document.createElement('input');
      input.type='checkbox';
      input.value=row.id;
      input.setAttribute('aria-label','Compare '+row.name);
      input.onchange=()=>{
        if(input.checked) picks.set(row.id,row);
        else picks.delete(row.id);
        comparison();
      };
      tr.insertCell().append(input);
    }
  }

  async function render(start) {
    request?.abort();
    const current = request = new AbortController();
    offset = start;
    $('lookup').hidden = !!selected;
    $('compare').hidden=true;
    $('scope-label').textContent=[league.selectedOptions[0].text,year.selectedOptions[0].text].join(' / ');
    $('back-list').hidden = !selected;
    $('list-title').textContent = selected?.name ?? (kind === 'players' ? 'Player Rankings' : 'Team Rankings');
    $('list-status').textContent = 'Loading…';
    $('leaders').scrollIntoView({block:'nearest'});
    $('results').replaceChildren();
    $('columns').replaceChildren();
    $('previous').disabled = $('next').disabled = true;
    const params = new URLSearchParams({offset, limit:size+1});
    if(league.value) params.set('competition_id',league.value);
    if(year.value) params.set('season_id',year.value);
    if (!selected) {
      params.set('direction',direction);
      params.set('q', query);
      params.set('sort', $('order').value);
    }
    const path = selected ? `/${kind}/${selected.id}/matches` : '/'+kind;
    try {
      const rows = await requestJSON(path+'?'+params, current.signal);
      if (current.signal.aborted) return;
      headers();
      rows.slice(0,size).forEach(addRow);
      comparison();
      $('previous').disabled = !offset;
      $('next').disabled = rows.length <= size;
      $('list-status').textContent = rows.length
        ? `Showing ${start+1}–${start+Math.min(size,rows.length)}`
        : 'No results for these filters.';
    } catch (error) {
      if (current.signal.aborted) return;
      const retry = document.createElement('button');
      retry.textContent = 'Retry';
      retry.onclick = () => render(start);
      $('list-status').replaceChildren('Could not load statistics. ',retry);
    }
  }

  tabs.forEach(tab => tab.onclick = () => view(tab.dataset.view));
  $('lookup').onsubmit = event => {
    event.preventDefault();
    query = $('search-name').value.trim();
    render(0);
  };
  $('order').onchange = () => { direction='desc'; $('lookup').requestSubmit(); };
  $('back-list').onclick = () => { selected = null; render(savedOffset); };
  $('previous').onclick = () => render(offset-size);
  $('next').onclick = () => render(offset+size);
  $('views').hidden = false;
}
