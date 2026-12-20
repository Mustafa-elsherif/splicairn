// Offline demo data.
import {data,live,related} from './app.js';
let sample;
const loadSample=()=>sample??=fetch('sample.json').then(r=>r.json());
export async function demoApi(action,args){
 const p={key:'sample',name:'Dispatch',path:'Dispatch',sample:true};
 if(action==='projects')return {projects:[p],default:'sample',manage:false};
 if(action==='open')return {};
 if(action==='overview')return {recent:[],pending:[],inventory:[],latest:{},languages:{python:2},lexical:true};
 if(action==='load')return loadSample();
 if(action==='home')return {...(await loadSample()).home,manage:false};
 if(action==='inspect')return data.rows.find(r=>r.id===args.id);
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
