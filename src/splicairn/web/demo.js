// Offline demo data.
import {data,live,related} from './app.js';
let sample;
// The same extractive rules as the desktop app without models: whole sentences
// quoted from memory when most of the question's subject words appear together.
const SKIP=new Set('a an to be in is on of the for it how can what where which do and or our by i we with should are was about any did does explain find give had has have many me much please show tell there us use used uses using were when who why هل ما ماذا لماذا كيف أين متى من في على عن هو هي نستخدم'.split(' '));
const words=s=>new Set((s.replace(/([a-z])([A-Z])/g,'$1 $2').toLowerCase().match(/[\p{L}\p{N}]+/gu)||[]).filter(w=>!SKIP.has(w)));
function spans(body){
 const out=[];let start=0;
 for(const m of [...body.matchAll(/(?<=[.!?\u061f\u06d4])\s+|\n+/g),null]){
  const end=m?m.index:body.length;let s=start,e=end;
  while(s<e&&/[\s>*#|`\-\u2022\u00b7]/.test(body[s]))s++;
  while(e>s&&/\s/.test(body[e-1]))e--;
  if(/\p{L}{2}/u.test(body.slice(s,e)))out.push([s,e]);
  if(m)start=m.index+m[0].length;
 }
 return out;
}
function demoAsk(question){
 const q=String(question||'').trim(),need=[...words(q)];
 const has=(r,w)=>words(r.topic+' '+r.body).has(w);
 const hits=live().map(r=>[r,need.filter(w=>has(r,w)).length]).filter(x=>x[1]).sort((a,b)=>b[1]-a[1]).map(x=>x[0]);
 const pool=[];
 hits.slice(0,6).forEach((r,rank)=>{for(const [s,e] of spans(r.body)){
  const got=new Set([...words(r.topic),...words(r.body.slice(s,e))]);
  const cover=need.filter(w=>got.has(w)).length/need.length;
  if(cover>=0.6)pool.push({r,s,e,value:cover-0.02*rank});
 }});
 const answer=[],seen=new Set();
 for(const {r,s,e,value} of pool.sort((a,b)=>b.value-a.value)){
  const text=r.body.slice(s,e);if(seen.has(text.toLowerCase()))continue;seen.add(text.toLowerCase());
  answer.push({text,id:r.id,kind:r.kind,topic:r.topic,source:r.source,anchor:r.anchor||'',
   line:r.line?r.line+(r.body.slice(0,s).match(/\n/g)||[]).length:null,start:s,end:e,score:Math.round(Math.min(Math.max(value,0),1)*1000)/1000});
  if(answer.length===3)break;
 }
 const missing=answer.length?[]:need.filter(w=>!hits.some(r=>has(r,w))).sort();
 return {question:q,answered:answer.length>0,answer,missing,related:hits.slice(0,5).map(r=>({id:r.id,kind:r.kind,topic:r.topic})),ranker:'lexical'};
}
const loadSample=()=>sample??=fetch('sample.json').then(r=>r.json());
export async function demoApi(action,args){
 const p={key:'sample',name:'Dispatch',path:'Dispatch',sample:true};
 if(action==='projects')return {projects:[p],default:'sample',manage:false};
 if(action==='open')return {};
 if(action==='overview')return {recent:[],pending:(await loadSample()).pending||[],inventory:[],latest:{},languages:{python:2},lexical:true};
 if(action==='load')return loadSample();
 if(action==='home')return {...(await loadSample()).home,manage:false};
 if(action==='inspect')return data.rows.find(r=>r.id===args.id);
 if(action==='ask')return demoAsk(args.q);
 if(!['search','plan'].includes(action))throw Error('invalid');
 const terms=(args.q||args.query).toLowerCase().split(/\s+/).filter(Boolean);
 const rank=r=>terms.reduce((a,w)=>a+Number((r.topic+' '+r.body).toLowerCase().includes(w))+Number(r.topic.includes(w)),0);
 const hits=live().filter(r=>rank(r)&&(!args.scope||r.topic.includes(args.scope))&&r.kind!=='instruction').sort((a,b)=>rank(b)-rank(a));
 const citations=[],excluded=[];let text='';
 const enc=new TextEncoder(),limit=Math.min(args.bytes||8192,args.budget);
 for(const r of [...related('instruction'),...hits]){
  const line=(text+'\n['+r.source+'] '+r.body).trim();
  if(enc.encode(line).length>limit){if(r.kind==='instruction')throw Error('budgetError');excluded.push([r.id,'budget']);continue}
  if(args.strict&&r.kind!=='instruction'&&!terms.every(k=>(r.topic+' '+r.body).toLowerCase().includes(k))){excluded.push([r.id,'withheld']);continue}
  citations.push({...r,reason:r.kind==='instruction'?'mandatory project rule':'matching terms'});text=line;
 }
 const context={text,citations,excluded,abstained:citations.length<=1,warnings:[],missing:[],bytes:enc.encode(text).length,tokens:null};
 return action==='plan'?context:{hits,context,elapsed_ms:null}
}
