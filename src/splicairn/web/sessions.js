// Handoffs, activity and analytics.
import {t} from './locale.js';
import {ui} from './state.js';
import {act,dialog,div,empty,form,h,head,input,label,local,notify,page,para,raw,requireText,run,section,select,small,stack} from './ui.js';
import {data,info,issues,mutate,related,writable} from './app.js';
import {actions,changes,cols,distribution,records} from './parts.js';
import {resume,resumeData,reviewBox} from './home.js';
import {ttl} from './memory.js';
export const handoffFields=['objective','completed','pending','decisions','files','tests','failures','constraints','next'];
export function handoffForm(){
 const initial={objective:ui.packet?.query||'',decisions:related('decision').slice(0,3).map(r=>r.topic).join(', '),pending:related('task').slice(0,4).map(r=>r.body).join('\n'),constraints:related('instruction','constraint').slice(0,4).map(r=>r.body).join('\n')};
 const fields=handoffFields.map(k=>label(k,input(k,initial[k]||'',k==='objective')));
 const f=form([div('grid',fields)],'save',d=>{
  requireText(d.objective,d.next);
  for(const k of handoffFields)if(!d[k].trim())d[k]=t('none');
  return mutate('handoff',{record:d,ttl:ttl()},'sessions')
 });
 const file=h('input','');file.type='file';file.accept='.json';file.hidden=true;
 file.onchange=()=>run(async()=>{
  const blob=file.files[0];if(!blob||blob.size>8192)throw Error('invalid');
  const obj=JSON.parse(await blob.text());
  if(!obj||Object.keys(obj).length!==handoffFields.length||handoffFields.some(k=>typeof obj[k]!=='string'||obj[k].length>1000))throw Error('invalid');
  for(const k of handoffFields)f.elements.namedItem(k).value=obj[k];notify(t('importHint'))
 });
 dialog('newHandoff',stack(para(t('importHint')),actions(file,act('import',()=>file.click(),'projects')),f))
}
export function exportReport(d){
 const a=h('a','');a.download='splicairn-handoff.json';a.href=URL.createObjectURL(new Blob([JSON.stringify(d,null,2)],{type:'application/json'}));a.click();setTimeout(()=>URL.revokeObjectURL(a.href),3000)
}
export function sessions(){
 const last=resumeData();
 const names=[...new Set(data.rows.map(r=>r.session))],slot=div('');
 function show(name){slot.replaceChildren(records(data.rows.filter(r=>!name||r.session===name)))}
 show('');
 page.append(head('sessions',writable()&&act('newHandoff',handoffForm,'plus','primary')),
 cols(section('recentSessions',slot,select('session',[['',t('all')],...names.map(s=>[s,s])],'',show)),
 section('handoff',last?stack(para(t('sessionHelp')),act('resume',()=>resume(last),'play','primary'),...Object.entries(last.handoff).map(([k,v])=>div('part',small(local(k)),raw(v))),info.latest?.handoff&&act('export',()=>exportReport(info.latest.handoff),'download')):empty('sessionHelp'))))
}
export function activity(){
 page.append(head('activity',writable()&&act('refresh',()=>mutate('refresh'),'refresh')),cols([reviewBox(),section('changes',changes())],[section('conflicts',records(issues())),section('completed',records(related('completed'))),section('newMemory',records(data.rows.filter(r=>r.kind!=='code').slice(0,12)))]))
}
export function analytics(){
 const kinds={},pending={},sessions={};
 for(const r of data.rows){if(r.kind!=='code')kinds[r.kind]=(kinds[r.kind]||0)+1;if(r.session&&r.kind!=='code')sessions[r.session]=(sessions[r.session]||0)+1}
 for(const s of info.pending)pending[s.kind]=(pending[s.kind]||0)+1;
 const affected=issues().filter(r=>['decision','architecture','constraint','instruction'].includes(r.kind));
 const active=Object.fromEntries(Object.entries(sessions).sort((a,b)=>b[1]-a[1]).slice(0,6));
 page.append(head('analytics'),cols([section('stats',stack(para(t('ownData')),distribution(kinds))),section('review',distribution(pending),null,info.pending.length)],[section('affected',records(affected),null,affected.length),section('sessionActivity',distribution(active),null,Object.keys(sessions).length)]))
}
