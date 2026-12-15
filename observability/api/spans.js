import { readWindow, storeReady } from '../lib/store.js';
export default async function handler(req,res){
  if(!storeReady()) return res.status(503).json({error:'setup_pending'});
  const {agent,model,status,type='span',limit='100'}=req.query;
  const records=await readWindow(7);
  const out=records.filter(r=>r.type===type)
    .filter(r=>!agent||r.agent===agent)
    .filter(r=>!model||(r.model||'').includes(model))
    .filter(r=>!status||r.status===status)
    .slice(0,Math.min(500,parseInt(limit,10)||100));
  // agent-to-agent traces: group spans sharing traceId with parentAgent links
  const traces={};
  for(const s of out) if(s.traceId) (traces[s.traceId]??=[]).push({agent:s.agent,parentAgent:s.parentAgent||null,name:s.name,status:s.status,ts:s.ts});
  res.status(200).json({count:out.length,records:out,traces});
}
