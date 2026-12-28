import {writeFileSync} from 'node:fs';
import assert from 'node:assert/strict';
import {goalDistribution} from '../frontend/analytics.js';

// Visit every binary outcome once, sharing prefix products but never merging states.
function enumerate(shots) {
  const pmf = Array(shots.length + 1).fill(0);
  function visit(i, goals, mass) {
    if (i === shots.length) {
      pmf[goals] += mass;
      return;
    }
    visit(i+1, goals, mass*(1-shots[i]));
    visit(i+1, goals+1, mass*shots[i]);
  }
  visit(0,0,1);
  return pmf;
}

let seed = 42;
const shots = Array.from({length:22}, () => {
  seed = (Math.imul(1664525,seed)+1013904223) >>> 0;
  return seed / 2**32;
});
let sink = 0;
function measure(fn, data, calls) {
  const start = performance.now();
  for (let i=0; i<calls; i++) sink += fn(data)[data.length >> 1];
  return (performance.now()-start)/calls;
}
const rows = [];
for (const n of [4,8,12,16,20,22]) {
  const data = shots.slice(0,n);
  const dp = goalDistribution(data);
  const brute = enumerate(data);
  const error = Math.max(...dp.map((p,i)=>Math.abs(p-brute[i])));
  assert(error < 1e-10);
  for (const dist of [dp,brute]) assert(Math.abs(dist.reduce((a,b)=>a+b,0)-1)<1e-10);
  const timing = {dp:goalDistribution,brute:enumerate};
  const calls = {};
  for (const [key,fn] of Object.entries(timing)) {
    calls[key]=1;
    while (measure(fn,data,calls[key])*calls[key]<12) calls[key]*=2;
  }
  for(let rep=1; rep<=11; rep++){
    for(const key of rep%2?['dp','brute']:['brute','dp']){
      rows.push({n,rep,algorithm:key,calls:calls[key],error,ms:measure(timing[key],data,calls[key])});
    }
  }
}
assert(Number.isFinite(sink));
writeFileSync(new URL('results/dp.json',import.meta.url), JSON.stringify({shots,rows},null,2));
