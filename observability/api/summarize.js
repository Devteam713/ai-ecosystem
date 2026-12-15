import { aggregate } from '../lib/core.js';
import { readWindow, storeReady } from '../lib/store.js';
import { summarizeIncident } from '../lib/gateway.js';
// AI incident summarizer over the trailing 24h of real ingested data.
export default async function handler(req,res){
  const records = storeReady() ? (await readWindow(2)).filter(r=>Date.now()-r.ts<86400e3) : [];
  const { totals, byAgent } = aggregate(records);
  const context = { totals,
    agents: byAgent.filter(b=>b.spans||b.findings),
    alerts: records.filter(r=>r.kind==='alert').map(r=>r.message).slice(0,20),
    findings: records.filter(r=>r.kind==='security_finding').slice(0,20),
    recentErrors: records.filter(r=>r.type==='span'&&r.status==='error').slice(0,20) };
  const out = await summarizeIncident(context);
  res.status(out.state==='ok'?200:503).json(out);
}
