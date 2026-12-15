// Vercel AI Gateway route. Default model per Erik 2026-12-15; env-overridable.
export const DEFAULT_MODEL = 'deepseek/deepseek-v4.1-flash-1214';
export const gatewayConfig = (env=process.env) => ({
  model: env.AI_GATEWAY_MODEL || DEFAULT_MODEL,
  apiKey: env.AI_GATEWAY_API_KEY || env.VERCEL_OIDC_TOKEN || '',
  baseUrl: env.AI_GATEWAY_BASE_URL || 'https://ai-gateway.vercel.sh/v1',
});
export async function summarizeIncident(context, env=process.env, fetchFn=fetch){
  const cfg = gatewayConfig(env);
  if(!cfg.apiKey) return { state:'setup_pending', model:cfg.model,
    detail:'Set AI_GATEWAY_API_KEY (vercel ai-gateway setup / api-keys create) or enable VERCEL_OIDC_TOKEN for this project.' };
  const r = await fetchFn(cfg.baseUrl + '/chat/completions', {
    method:'POST',
    headers:{ 'content-type':'application/json', authorization:'Bearer '+cfg.apiKey },
    body: JSON.stringify({ model: cfg.model, max_tokens: 400, messages:[
      { role:'system', content:'You are a SOC analyst. Summarize the observability data: what is failing, likely cause, next action. Be concise and factual; do not invent data.' },
      { role:'user', content: JSON.stringify(context).slice(0,8000) } ] }),
  });
  const j = await r.json().catch(()=>({}));
  if(!r.ok) return { state:'gateway_error', model:cfg.model, status:r.status,
    detail: j?.error?.message || JSON.stringify(j).slice(0,300) };
  return { state:'ok', model: j.model || cfg.model,
    summary: j.choices?.[0]?.message?.content || '',
    usage: j.usage || null };
}
