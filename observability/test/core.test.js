import { test } from 'node:test'; import assert from 'node:assert';
import { AGENTS, validateRecord, aggregate, evaluateAlerts, authenticate, sha256, estimateCost, isAllowedHealthUrl } from '../lib/core.js';

test('registry: AI agents only, no Pi apps', ()=>{
  const ids=AGENTS.map(a=>a.id);
  for(const pi of ['grocery-merge','champz-arena','retro-pixel-fighter','vendora','palace-of-goodz']) assert(!ids.includes(pi),pi);
  for(const id of ['sentenial-x','rattrap','x-vector-pro','revenue-rescue','mendmydata']) assert(ids.includes(id),id);
});
test('auth: per-agent key hash', ()=>{
  const hashes={'sentenial-x':sha256('secret-key-1'),'rattrap':sha256('secret-key-2')};
  assert.equal(authenticate('secret-key-1',hashes),'sentenial-x');
  assert.equal(authenticate('wrong',hashes),null);
  assert.equal(authenticate('',hashes),null);
});
test('validation: span normalization + cost', ()=>{
  const {record}=validateRecord({type:'span',model:'claude-sonnet-4-5',inputTokens:1e6,outputTokens:1e6,latencyMs:900},'sentenial-x');
  assert.equal(record.costUsd,18); assert.equal(record.status,'ok');
  assert.equal(estimateCost('unknown-model',100,100),null);
});
test('validation: rejects bad type/ts/metric', ()=>{
  assert(validateRecord({type:'nope'},'x').error);
  assert(validateRecord({type:'span',ts:Date.now()+3600e3},'x').error);
  assert(validateRecord({type:'metric'},'x').error);
  assert(validateRecord({type:'event',kind:'pi_payment'},'x').record.kind==='custom'); // Pi kinds not first-class
});
test('aggregate + alerts: error rate, p95, cost, findings', ()=>{
  const now=Date.now(); const recs=[];
  for(let i=0;i<20;i++) recs.push(validateRecord({type:'span',model:'gpt-4o',inputTokens:1000,outputTokens:1000,latencyMs:9000,status:i<10?'error':'ok'},'x-vector-pro',now).record);
  recs.push(validateRecord({type:'event',kind:'security_finding',severity:'critical',finding:'open admin'},'sentenial-x',now).record);
  const {totals,byAgent}=aggregate(recs,now);
  assert.equal(totals.spans,20); assert.equal(totals.errorRate,0.5); assert.equal(totals.findings,1);
  const alerts=evaluateAlerts(recs,now);
  assert(alerts.some(a=>a.rule==='error_rate')); assert(alerts.some(a=>a.rule==='p95_latency'));
  assert(alerts.some(a=>a.rule==='security_finding'));
});
test('health allowlist SSRF-safe', ()=>{
  assert(isAllowedHealthUrl('https://sentenial-x-live.vercel.app/health'));
  assert(!isAllowedHealthUrl('http://169.254.169.254/latest/meta-data'));
  assert(!isAllowedHealthUrl('https://example.com'));
});

import { gatewayConfig, summarizeIncident, DEFAULT_MODEL } from '../lib/gateway.js';
test('gateway: exact default model, env override, no-key fallback', async ()=>{
  assert.equal(DEFAULT_MODEL,'deepseek/deepseek-v4.1-flash-1214');
  assert.equal(gatewayConfig({}).model,DEFAULT_MODEL);
  assert.equal(gatewayConfig({AI_GATEWAY_MODEL:'x/y'}).model,'x/y');
  const out=await summarizeIncident({},{});
  assert.equal(out.state,'setup_pending'); assert.equal(out.model,DEFAULT_MODEL);
  const ok=await summarizeIncident({a:1},{AI_GATEWAY_API_KEY:'k'},async(url,opts)=>{
    assert(url.endsWith('/chat/completions'));
    assert.equal(JSON.parse(opts.body).model,DEFAULT_MODEL);
    return {ok:true,json:async()=>({model:DEFAULT_MODEL,choices:[{message:{content:'all clear'}}],usage:{total_tokens:9}})};
  });
  assert.equal(ok.state,'ok'); assert.equal(ok.summary,'all clear');
});
