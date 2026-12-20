// Shared record rows and project source helpers.
import {t,when} from './locale.js';
import {act,badge,code,dialog,dismiss,div,empty,flex,h,list,local,para,raw,row,small,stack} from './ui.js';
import {api,info,mutate} from './app.js';
import {inspect} from './memory.js';
export const kindIcon=k=>({instruction:'rule',constraint:'rule',task:'task',decision:'decision',code:'code',handoff:'send',checkpoint:'sessions',outcome:'analytics',failure:'alert',completed:'ok',requirement:'rule'}[k]||'file');
export const tone=k=>['instruction','constraint','decision','code'].includes(k)?'blue':k==='task'?'amber':'';
export const record=r=>row(kindIcon(r.kind),raw(r.topic),raw(r.body),()=>inspect(r),badge(local(r.status),['conflict','stale'].includes(r.status)?'warn':''),tone(r.kind));
export const records=(rows,key)=>list(rows.map(record),key);
export const cols=(left,right,even=false)=>div('columns'+(even?' even':''),div('',left),div('railGroup',right));
export const actions=(...items)=>flex(...items.filter(Boolean));
export function hero(children){
 const art=h('img','art');art.src='layers.svg';art.alt='';
 return div('hero',art,stack(...children));
}
export function distribution(counts){
 const items=Object.entries(counts||{});if(!items.length)return empty();
 const bar=div('bar'),summary=stack(bar);
 for(const [i,[name,n]] of items.entries()){
  const seg=h('span','');seg.style.flexGrow=n;bar.append(seg);
  summary.append(div('legend',h('span','dot key'+i%4),raw(local(name)),small(n)));
 }
 return summary;
}
export function changes(n=30){
 return list(info.recent.slice(0,n).map(c=>row(c.operation==='added'?'plus':c.operation==='removed'?'delete':'edit',code(c.path),t(c.operation),null,h('time','',when(c.created)),c.operation==='added'?'green':'')),'emptyChanges')
}
export const sources={'git history':'fromCommits','decision records':'fromDecisions','agent files':'fromAgentFiles','code comments':'fromComments'};
export const sourceKey=s=>s.queue!=='proposal'?'inferred':sources[s.origin]||'fromSession';
export async function acceptSource(origin){
 const r=await api('source_preview',{origin}),ids=r.items.map(i=>i.id);
 dialog('acceptSource',stack(badge(t(sources[origin]),'warn'),para(t('acceptSourceAsk')),
   list(r.items.map(i=>row(kindIcon(i.kind),raw(i.topic),raw(i.body),null,i.reference&&small(raw(i.reference)),tone(i.kind))),'noReview'),
   ids.length>0&&actions(act('cancel',dismiss),act('acceptAll',()=>mutate('accept_all',{origin,ids}),'ok','primary'))));
}
