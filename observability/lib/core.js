// Pure core: registry, validation, cost, aggregation, alerts. No I/O.
import { createHash, timingSafeEqual } from 'node:crypto';

export const AGENTS = [
  { id:'sentenial-x', name:'Sentenial-X', kind:'security-agent', healthUrl:'https://sentenial-x-live.vercel.app/health', repo:'erikg713/Sentenial-X' },
  { id:'sentenial-x-console', name:'Sentenial-X Console', kind:'web', healthUrl:'https://sentenial-x-app.vercel.app', repo:null },
  { id:'rattrap', name:'RatTrap', kind:'security-agent', healthUrl:'https://rattrap-dashboard-dev713.vercel.app', repo:'erikg713/RatTrap1.0' },
  { id:'x-vector-pro', name:'X-Vector Pro', kind:'pentest', healthUrl:'https://x-vector-pro-ai.vercel.app', repo:'erikg713/X-Vector-Pro' },
  { id:'revenue-rescue', name:'Revenue Rescue', kind:'saas', healthUrl:'https://revenue-rescue-gray.vercel.app/privacy.html', repo:null },
  { id:'mendmydata', name:'MendMyData', kind:'saas', healthUrl:null, repo:null },
  { id:'porkelon-bot', name:'Porkelon Bot', kind:'telegram-bot', healthUrl:null, repo:'Devteam713/Porkelon-Ecosystem' },
  { id:'gogettaz-bot', name:'GoGettaz Bot', kind:'telegram-bot', healthUrl:null, repo:null },
  { id:'trading-desk', name:'Trading Desk (paper)', kind:'trading', healthUrl:null, repo:null },
  { id:'meme-desk', name:'Meme Desk (paper)', kind:'trading', healthUrl:null, repo:null },
  { id:'ai-ecosystem', name:'AI Ecosystem', kind:'platform', healthUrl:null, repo:'Devteam713/ai-ecosystem' },
];
export const agentById = id => AGENTS.find(a => a.id === id) || null;

// USD per 1M tokens [input, output]. Unknown model => cost null (honest).
export const MODEL_PRICES = {
  'claude-sonnet-4-5':[3,15],'claude-opus-4-5':[15,75],'claude-haiku-4-5':[1,5],
  'gpt-5':[1.25,10],'gpt-5-mini':[0.25,2],'gpt-4o':[2.5,10],'gpt-4o-mini':[0.15,0.6],
  'gemini-2.5-flash':[0.3,2.5],'gemini-2.5-pro':[1.25,10],
};
export function estimateCost(model, inTok=0, outTok=0){
  const p = MODEL_PRICES[String(model||'').toLowerCase()];
  if(!p) return null;
  return (inTok*p[0] + outTok*p[1]) / 1e6;
}

export const sha256 = s => createHash('sha256').update(String(s)).digest('hex');
export function keyValid(presented, storedHashHex){
  if(!presented || !storedHashHex) return false;
  const a = Buffer.from(sha256(presented),'hex'), b = Buffer.from(storedHashHex,'hex');
  return a.length===b.length && timingSafeEqual(a,b);
}
// Authenticate: key must match the claimed agent's hash. Returns agentId or null.
export function authenticate(key, hashes){
  if(!key || !hashes) return null;
  for(const [agent,hash] of Object.entries(hashes)) if(keyValid(key,hash)) return agent;
  return null;
}

const TYPES = new Set(['span','metric','log','event']);
const EVENT_KINDS = new Set(['security_finding','deploy','ci','trade','custom']);
const str=(v,max=200)=> typeof v==='string' ? v.slice(0,max) : undefined;
const num=v=> (typeof v==='number' && Number.isFinite(v)) ? v : undefined;

// Validate+normalize one record for agentId. Returns {record} or {error}.
export function validateRecord(raw, agentId, now=Date.now()){
  if(!raw || typeof raw!=='object') return {error:'record must be an object'};
  if(!TYPES.has(raw.type)) return {error:`type must be one of ${[...TYPES].join('|')}`};
  const ts = num(raw.ts) ?? now;
  if(ts > now + 5*60e3 || ts < now - 7*86400e3) return {error:'ts out of accepted window (7d past, 5m future)'};
  const r = { type:raw.type, agent:agentId, ts, name:str(raw.name,120)||raw.type };
  if(raw.type==='span'){
    r.model = str(raw.model,80); r.provider = str(raw.provider,40);
    r.inputTokens = Math.max(0, Math.floor(num(raw.inputTokens)??0));
    r.outputTokens = Math.max(0, Math.floor(num(raw.outputTokens)??0));
    r.latencyMs = num(raw.latencyMs); if(r.latencyMs!=null && (r.latencyMs<0||r.latencyMs>3600e3)) return {error:'latencyMs out of range'};
    r.status = raw.status==='error' ? 'error' : 'ok';
    r.traceId = str(raw.traceId,64); r.parentAgent = str(raw.parentAgent,64);
    r.toolCalls = Array.isArray(raw.toolCalls) ? raw.toolCalls.slice(0,20).map(t=>str(t?.name||t,80)).filter(Boolean) : [];
    r.costUsd = num(raw.costUsd) ?? estimateCost(r.model, r.inputTokens, r.outputTokens);
    r.error = str(raw.error,300);
  } else if(raw.type==='metric'){
    r.value = num(raw.value); if(r.value==null) return {error:'metric requires numeric value'};
    r.unit = str(raw.unit,20);
  } else if(raw.type==='log'){
    r.level = ['debug','info','warn','error'].includes(raw.level)?raw.level:'info';
    r.message = str(raw.message,1000); if(!r.message) return {error:'log requires message'};
  } else { // event
    r.kind = EVENT_KINDS.has(raw.kind)?raw.kind:'custom';
    r.severity = ['info','low','medium','high','critical'].includes(raw.severity)?raw.severity:'info';
    r.message = str(raw.message,1000);
    if(r.kind==='security_finding'){ r.finding=str(raw.finding,300); }
  }
  return {record:r};
}

export function aggregate(records, now=Date.now()){
  const spans = records.filter(r=>r.type==='span');
  const byAgent = {};
  for(const a of AGENTS) byAgent[a.id]={agent:a.id,spans:0,errors:0,inputTokens:0,outputTokens:0,costUsd:0,costKnown:0,latencies:[],events:0,findings:0};
  for(const r of records){
    const b = byAgent[r.agent] || (byAgent[r.agent]={agent:r.agent,spans:0,errors:0,inputTokens:0,outputTokens:0,costUsd:0,costKnown:0,latencies:[],events:0,findings:0});
    if(r.type==='span'){ b.spans++; if(r.status==='error')b.errors++; b.inputTokens+=r.inputTokens||0; b.outputTokens+=r.outputTokens||0;
      if(r.costUsd!=null){b.costUsd+=r.costUsd;b.costKnown++;} if(r.latencyMs!=null)b.latencies.push(r.latencyMs); }
    if(r.type==='event'){ b.events++; if(r.kind==='security_finding')b.findings++; }
  }
  const pct=(arr,p)=>{ if(!arr.length)return null; const s=[...arr].sort((x,y)=>x-y); return s[Math.min(s.length-1,Math.floor(p*s.length))]; };
  for(const b of Object.values(byAgent)){ b.errorRate=b.spans?b.errors/b.spans:null; b.p50=pct(b.latencies,.5); b.p95=pct(b.latencies,.95); delete b.latencies; }
  const totals={spans:spans.length,errors:spans.filter(s=>s.status==='error').length,
    inputTokens:spans.reduce((s,x)=>s+(x.inputTokens||0),0),outputTokens:spans.reduce((s,x)=>s+(x.outputTokens||0),0),
    costUsd:spans.reduce((s,x)=>s+(x.costUsd||0),0),
    findings:records.filter(r=>r.kind==='security_finding').length};
  totals.errorRate = totals.spans? totals.errors/totals.spans : null;
  return {totals, byAgent:Object.values(byAgent)};
}

// Alert rules evaluated over a window of records. Returns alert objects.
export const ALERT_RULES = { errorRate:0.2, minSpans:10, p95Ms:5000, dailyCostUsd:5 };
export function evaluateAlerts(records, now=Date.now(), rules=ALERT_RULES){
  const alerts=[]; const {byAgent}=aggregate(records,now);
  for(const b of byAgent){
    if(b.spans>=rules.minSpans && b.errorRate>rules.errorRate)
      alerts.push({agent:b.agent,rule:'error_rate',severity:'high',ts:now,message:`${b.agent} error rate ${(b.errorRate*100).toFixed(0)}% over ${b.spans} spans`});
    if(b.p95!=null && b.p95>rules.p95Ms)
      alerts.push({agent:b.agent,rule:'p95_latency',severity:'medium',ts:now,message:`${b.agent} p95 latency ${Math.round(b.p95)}ms > ${rules.p95Ms}ms`});
    if(b.costUsd>rules.dailyCostUsd)
      alerts.push({agent:b.agent,rule:'cost',severity:'medium',ts:now,message:`${b.agent} LLM cost $${b.costUsd.toFixed(2)} > $${rules.dailyCostUsd} in window`});
  }
  for(const r of records.filter(x=>x.kind==='security_finding'&&(x.severity==='high'||x.severity==='critical')))
    alerts.push({agent:r.agent,rule:'security_finding',severity:r.severity,ts:r.ts,message:r.finding||r.message||'security finding'});
  return alerts;
}

// Health targets are registry-allowlisted only (SSRF-safe by construction).
export function healthTargets(){ return AGENTS.filter(a=>a.healthUrl).map(a=>({id:a.id,url:a.healthUrl})); }
export function isAllowedHealthUrl(url){ return healthTargets().some(t=>t.url===url); }
