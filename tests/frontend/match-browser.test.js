import test from 'node:test';
import assert from 'node:assert/strict';
import {getCompetitions,requestJSON} from '../../frontend/match-browser.js';

const records=[{competition_id:1,season_id:2,season_name:'2024',competition_name:'Cup'}];
const reply=data=>({ok:true,json:async()=>data});

test('catalog shares pending and completed requests and retries failures',async t=>{
 globalThis.document={body:{dataset:{api:'true'}}};
 t.after(()=>delete globalThis.document);
 const responses=[{ok:false,status:503},reply({}),reply([]),reply([null]),reply(records)];
 const mock=t.mock.method(globalThis,'fetch',async url=>{
   assert.equal(url,'/competitions');
   return responses.shift();
 });
 await assert.rejects(getCompetitions(),/503/);
 for(let i=0;i<3;i++)await assert.rejects(getCompetitions(),/Invalid/);
 const first=getCompetitions();
 assert.equal(getCompetitions(),first);
 assert.deepEqual(await first,records);
 assert.deepEqual(await getCompetitions(),records);
 assert.equal(mock.mock.callCount(),5);
});

test('individual API requests keep their cancellation signal',async t=>{
 globalThis.document={body:{dataset:{}}};
 t.after(()=>delete globalThis.document);
 const controller=new AbortController();
 t.mock.method(globalThis,'fetch',async(url,options)=>{
   assert.equal(url,'/api/teams');
   assert.equal(options.signal,controller.signal);
   return reply([]);
 });
 await requestJSON('/teams',controller.signal);
});

test('failed event download preserves analysis and retry loads the match',async t=>{
 const {initMatchBrowser}=await import('../../frontend/match-browser.js?picker');
 const elements=new Map();
 for(const id of ['competition','season','match','load-match','retry-catalog','catalog-status'])elements.set(id,{value:'',replaceChildren(...items){this.items=items;this.value='';}});
 globalThis.document={body:{dataset:{}},getElementById:id=>elements.get(id)};
 t.after(()=>{delete globalThis.document;delete globalThis.Option;});
 globalThis.Option=function(label,value){this.text=label;this.value=value;};
 const match={match_id:1,match_date:'2024-01-01',home_team:{home_team_name:'A'},away_team:{away_team_name:'B'}};
 let fail=true,loaded;
 const paths=[];
 t.mock.method(globalThis,'fetch',async url=>{
   paths.push(url);
   if(url==='/api/competitions')return reply(records);
   if(url==='/api/competitions/1/seasons/2/matches')return reply([match]);
   assert.equal(url,'/api/matches/1/shots');
   return fail?{ok:false,status:503}:reply({teams:['A','B'],shots:[]});
 });
 initMatchBrowser(data=>loaded=data);
 await new Promise(resolve=>setImmediate(resolve));
 elements.get('competition').value='1';elements.get('competition').onchange();
 elements.get('season').value='2';await elements.get('season').onchange();
 elements.get('match').value='1';elements.get('match').onchange();
 await elements.get('load-match').onclick();
 assert.equal(loaded,undefined);
 assert.match(elements.get('catalog-status').textContent,/unchanged/);
 assert.equal(elements.get('retry-catalog').hidden,false);
 fail=false;elements.get('retry-catalog').onclick();
 await new Promise(resolve=>setImmediate(resolve));
 assert.equal(loaded.date,match.match_date);
 assert.deepEqual(paths,['/api/competitions','/api/competitions/1/seasons/2/matches','/api/matches/1/shots','/api/matches/1/shots']);
 assert.match(elements.get('catalog-status').textContent,/Loaded A vs B/);
});
