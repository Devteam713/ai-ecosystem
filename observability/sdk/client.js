// Zero-dep JS client. Usage:
//   import { obs } from './client.js';
//   const o = obs({ url:'https://<deployment>', key:process.env.OBS_AGENT_KEY });
//   await o.span({ name:'triage', model:'claude-sonnet-4-5', inputTokens:1200, outputTokens:300, latencyMs:840, traceId, toolCalls:[{name:'scan'}] });
//   await o.event({ kind:'security_finding', severity:'high', finding:'...' });
//   await o.metric({ name:'queue_depth', value:3 }); await o.log({ level:'error', message:'...' });
export function obs({ url, key }) {
  const send = records => fetch(url.replace(/\/$/,'') + '/api/ingest', {
    method:'POST', headers:{'content-type':'application/json','x-agent-key':key},
    body: JSON.stringify({ records }) }).then(r => r.json());
  return {
    send,
    span:   s => send([{ type:'span', ...s }]),
    metric: m => send([{ type:'metric', ...m }]),
    log:    l => send([{ type:'log', ...l }]),
    event:  e => send([{ type:'event', ...e }]),
  };
}
