import {requestJSON} from './match-browser.js';

const $ = id => document.getElementById(id);
const size = 15;

export function init(showGame) {
  let kind, selected, offset, savedOffset, request, query;
  const tabs = $('views').querySelectorAll('button');

  function view(name) {
    request?.abort();
    tabs.forEach(tab => tab.setAttribute('aria-pressed', tab.dataset.view === name));
    $('game').hidden = name !== 'game';
    $('leaders').hidden = name === 'game';
    if (name === 'game') return;
    kind = name;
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

  function addRow(row) {
    const tr = $('results').insertRow();
    const button = document.createElement('button');
    button.textContent = selected ? (row.home ? row.team+' vs '+row.opponent : row.opponent+' vs '+row.team) : row.name;
    button.onclick = () => {
      if (selected) return openMatch(row);
      savedOffset = offset;
      selected = row;
      render(0);
    };
    tr.insertCell().append(button);
    for (const value of [selected ? row.played_on : row.matches, row.goals, row.shots,
      row.xg.toFixed(2), row.xg_per_shot?.toFixed(3),
      row.conversion_pct == null ? null : row.conversion_pct.toFixed(1)+'%']) {
      tr.insertCell().textContent = value ?? '—';
    }
  }

  async function render(start) {
    request?.abort();
    const current = request = new AbortController();
    offset = start;
    $('lookup').hidden = !!selected;
    $('back-list').hidden = !selected;
    $('list-title').textContent = selected?.name ?? (kind === 'players' ? 'Player rankings' : 'Team rankings');
    $('list-status').textContent = 'Loading…';
    $('leaders').scrollIntoView({block:'nearest'});
    $('results').replaceChildren();
    $('columns').replaceChildren();
    $('previous').disabled = $('next').disabled = true;
    const params = new URLSearchParams({offset, limit:size+1});
    if (!selected) {
      params.set('q', query);
      params.set('sort', $('order').value);
    }
    const path = selected ? `/${kind}/${selected.id}/matches` : '/'+kind;
    try {
      const rows = await requestJSON(path+'?'+params, current.signal);
      if (current.signal.aborted) return;
      const header = $('columns').insertRow();
      for (const label of [selected ? 'Fixture' : 'Name', selected ? 'Date' : 'Matches',
        'Goals','Shots','xG','xG / shot','Conversion']) {
        const th = document.createElement('th');
        th.textContent = label;
        header.append(th);
      }
      rows.slice(0,size).forEach(addRow);
      $('previous').disabled = !offset;
      $('next').disabled = rows.length <= size;
      $('list-status').textContent = rows.length
        ? `Showing ${start+1}–${start+Math.min(size,rows.length)}` + (selected ? ' · Select a fixture to open its shot map.' : '')
        : 'No results. Try another name.';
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
  $('order').onchange = () => $('lookup').requestSubmit();
  $('back-list').onclick = () => { selected = null; render(savedOffset); };
  $('previous').onclick = () => render(offset-size);
  $('next').onclick = () => render(offset+size);
  $('views').hidden = false;
}
