import { AGENTS, aggregate, healthTargets } from '../lib/core.js';
import { readWindow, storeReady } from '../lib/store.js';

async function checkHealth(){
  return Promise.all(healthTargets().map(async t=>{
    const start=Date.now();
    try{
      const ctl=new AbortController(); const to=setTimeout(()=>ctl.abort(),6000);
      const r=await fetch(t.url,{signal:ctl.signal,redirect:'follow'}); clearTimeout(to);
      return {id:t.id,url:t.url,status:r.status,ok:r.ok,latencyMs:Date.now()-start,checkedAt:Date.now()};
    }catch(e){ return {id:t.id,url:t.url,status:null,ok:false,latencyMs:Date.now()-start,error:String(e.name||e),checkedAt:Date.now()}; }
  }));
}
async function checkCI(){
  const repos=[...new Set(AGENTS.map(a=>a.repo).filter(Boolean))];
  const token=process.env.GITHUB_TOKEN||'';
  return Promise.all(repos.map(async repo=>{
    try{
      const r=await fetch(`https://api.github.com/repos/${repo}/actions/runs?per_page=5`,
        {headers:{'user-agent':'ai-ecosystem-observability',accept:'application/vnd.github+json',...(token?{authorization:'Bearer '+token}:{})}});
      if(r.status===404) return {repo,state:'pending_token',detail:'private repo or not found — set GITHUB_TOKEN env for CI visibility'};
      if(!r.ok) return {repo,state:'error',detail:`GitHub API ${r.status}`};
      const j=await r.json();
      return {repo,state:'ok',runs:(j.workflow_runs||[]).map(w=>({name:w.name,status:w.status,conclusion:w.conclusion,branch:w.head_branch,createdAt:w.created_at,url:w.html_url}))};
    }catch(e){ return {repo,state:'error',detail:String(e)}; }
  }));
}
export default async function handler(req,res){
  const days=Math.min(7,Math.max(1,parseInt(req.query.days||'2',10)||2));
  const [health,ci,records]=await Promise.all([checkHealth(),checkCI(),storeReady()?readWindow(days):Promise.resolve([])]);
  const window=records.filter(r=>Date.now()-r.ts<days*86400e3);
  const {totals,byAgent}=aggregate(window);
  const healthById=Object.fromEntries(health.map(h=>[h.id,h]));
  res.status(200).json({
    generatedAt:Date.now(), windowDays:days, storeReady:storeReady(),
    agents:AGENTS.map(a=>({...a,health:healthById[a.id]||null,stats:byAgent.find(b=>b.agent===a.id)||null})),
    totals, ci,
    alerts:window.filter(r=>r.kind==='alert').slice(0,50),
    findings:window.filter(r=>r.kind==='security_finding').slice(0,50),
    recentEvents:window.filter(r=>r.type==='event').slice(0,50),
    recordCount:window.length,
  });
}
