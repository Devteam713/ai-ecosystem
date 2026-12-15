// Blob-backed JSONL store. One file per UTC day: obs/YYYY-MM-DD.jsonl
// Append = read-modify-write (honest limit: low-volume, last-writer-wins
// under concurrent ingest; fine at current scale, documented in README).
import { put, list } from '@vercel/blob';
const token = () => process.env.BLOB_READ_WRITE_TOKEN || '';
export const storeReady = () => !!token();
const dayKey = ts => `obs/${new Date(ts).toISOString().slice(0,10)}.jsonl`;

async function readDay(key){
  const { blobs } = await list({ prefix: key, token: token() });
  const b = blobs.find(x => x.pathname === key);
  if(!b) return [];
  const res = await fetch(b.url, { headers:{ Authorization:'Bearer '+token() } });
  if(!res.ok) return [];
  const text = await res.text();
  return text.split('\n').filter(Boolean).map(l=>{ try{return JSON.parse(l)}catch{return null} }).filter(Boolean);
}
export async function appendRecords(records){
  const byDay = {};
  for(const r of records) (byDay[dayKey(r.ts)] ??= []).push(r);
  for(const [key, recs] of Object.entries(byDay)){
    const existing = await readDay(key);
    const body = [...existing, ...recs].map(r=>JSON.stringify(r)).join('\n') + '\n';
    await put(key, body, { access:'private', addRandomSuffix:false, allowOverwrite:true,
      contentType:'application/x-ndjson', token: token() });
  }
}
export async function readWindow(days=2){
  const out=[]; const now=Date.now();
  for(let i=0;i<days;i++) out.push(...await readDay(dayKey(now - i*86400e3)));
  return out.sort((a,b)=>b.ts-a.ts);
}
