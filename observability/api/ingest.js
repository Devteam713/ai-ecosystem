import { authenticate, validateRecord, evaluateAlerts } from '../lib/core.js';
import { appendRecords, readWindow, storeReady } from '../lib/store.js';

const hits = new Map(); // per-instance rate limit: 120 req/min/key
function rateLimited(key){
  const now=Date.now(), arr=(hits.get(key)||[]).filter(t=>now-t<60e3);
  arr.push(now); hits.set(key,arr); return arr.length>120;
}
export default async function handler(req,res){
  if(req.method!=='POST') return res.status(405).json({error:'POST only'});
  if(!storeReady()) return res.status(503).json({error:'setup_pending',detail:'BLOB_READ_WRITE_TOKEN not configured'});
  let hashes={}; try{ hashes=JSON.parse(process.env.OBS_KEY_HASHES||'{}'); }catch{}
  const agent = authenticate(req.headers['x-agent-key'], hashes);
  if(!agent) return res.status(401).json({error:'invalid or missing x-agent-key'});
  if(rateLimited(agent)) return res.status(429).json({error:'rate limited (120/min)'});
  const body = req.body;
  const raw = Array.isArray(body?.records) ? body.records : (body?.type ? [body] : null);
  if(!raw) return res.status(400).json({error:'send {records:[...]} or a single record'});
  if(raw.length>100) return res.status(413).json({error:'batch cap 100 records'});
  if(JSON.stringify(body).length>65536) return res.status(413).json({error:'payload cap 64KB'});
  const records=[], errors=[];
  raw.forEach((r,i)=>{ const v=validateRecord(r,agent); v.error?errors.push({i,error:v.error}):records.push(v.record); });
  if(!records.length) return res.status(400).json({error:'no valid records',errors});
  await appendRecords(records);
  // Alert evaluation on the trailing window; alerts stored as event records.
  try{
    const window = await readWindow(2);
    const fresh = evaluateAlerts(window.filter(r=>Date.now()-r.ts<86400e3));
    const seen = new Set(window.filter(r=>r.kind==='alert').map(r=>r.message));
    const newAlerts = fresh.filter(a=>!seen.has(a.message))
      .map(a=>({type:'event',kind:'custom',agent:a.agent,ts:a.ts,severity:a.severity,name:'alert',message:a.message,alertRule:a.rule}));
    // tag kind via name for feed filtering
    newAlerts.forEach(a=>a.kind='alert');
    if(newAlerts.length) await appendRecords(newAlerts);
  }catch(e){ /* alerts never block ingest */ }
  return res.status(202).json({accepted:records.length,rejected:errors.length,errors,agent});
}
