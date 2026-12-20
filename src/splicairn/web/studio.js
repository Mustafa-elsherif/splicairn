// Context packets and guard checks.
import {t} from './locale.js';
import {ui} from './state.js';
import {$,act,badge,btn,check,code,copyBtn,demo,dialog,div,empty,errorKey,flex,form,h,head,input,label,list,local,page,pair,para,raw,requireText,row,section,select,small,stack} from './ui.js';
import {api,data,info,mutate,related,writable} from './app.js';
import {actions,cols,kindIcon,record} from './parts.js';
import {prepare} from './home.js';
import {inspect,ttl} from './memory.js';
export const reasons={'mandatory project rule':'mandatory','topic match':'match','symbol or path':'path','task state':'state','matching terms':'terms','activity only':'activity','outside topic':'scopeMiss','uncertain relevance':'uncertain','selection limit':'limit','withheld for review':'withheld'};
export function warning(s){
 for(const [prefix,k] of [['Candidate','limited'],['Multiple','ambiguous'],['No unique','broad'],['Inspect','historyHint'],['No reliable','insufficient'],['Evidence','omitted'],['Additional','omitted'],['Some task','uncovered'],['No single','single']])if(s.startsWith(prefix))return t(k);
 return t('reviewIssue')
}
export function packetText(p){
 const w=[...new Set(p.warnings.map(warning))];if(p.abstained)w.push(t('abstained'));
 return [t('trust'),...w,p.text].join('\n');
}
export function showPacket(p){
 const body=stack(flex(badge(p.topic?raw(p.topic):t('all')),small(p.bytes+' '+t('bytes')),p.tokens!=null&&small(p.tokens+' '+t('tokens'))));
 const warnings=[...new Set(p.warnings.map(warning))];
 if(p.learning?.requested)body.append(div('note',t(p.learning.reordered.length?'learnUsed':'learnNone')));
 if(p.abstained)warnings.push(t('abstained'));
 if(warnings.length)body.append(div('note warn',warnings.join(' ')));
 if(p.missing.length)body.append(pair('missing',raw(p.missing.join(', '))));
 body.append(para(t('trust')));
 if(p.text)body.append(h('pre','',p.text),actions(copyBtn(packetText(p),'copyPacket'),writable()&&!p.learning?.reordered.length&&act('feedback',()=>report(p),'analytics')));
 const citation=c=>row(kindIcon(c.kind),raw(c.topic),flex(t(reasons[c.reason]||'terms'),code(c.anchor||c.source)),async()=>inspect(await api('inspect',{id:c.id})));
 body.append(section('reasons',list(p.citations.map(citation)),null,p.citations.length));
 if(p.excluded.length){
  const hidden=p.excluded.map(([id,why])=>row('file',raw(data.rows.find(r=>r.id===id)?.topic||t('details')),local(reasons[why]||why),async()=>inspect(await api('inspect',{id}))));
  body.append(h('details','',h('summary','',t('excluded')+' ('+hidden.length+')'),list(hidden)))
 }
 if(p.recent?.length)body.append(section('changes',list(p.recent.map(c=>row('file',code(c.path),local(c.operation))))));
 $('output').replaceChildren(body)
}
export async function compilePlan(){
 const f=$('brief');if(!f)return;
 const d=Object.fromEntries(new FormData(f));requireText(d.query);
 const ticket=++ui.planTicket;ui.sessionDraft=d.query;ui.packet=null;$('output').replaceChildren(empty('loading'));
 try{
  const result=await api('plan',{query:d.query,scope:d.scope.trim(),budget:Number(d.budget),bytes:Number(d.bytes),strict:!!d.strict,learning:!!d.learning});
  if(!f.isConnected||ticket!==ui.planTicket)return;
  ui.packet=result;showPacket(ui.packet);if(innerWidth<=900)$('output').parentElement.scrollIntoView({block:'start'})
 }catch(e){if(f.isConnected&&ticket===ui.planTicket)$('output').replaceChildren(empty(errorKey(e.message)));throw e}
}
export function studio(){
 const q=input('query',ui.sessionDraft||'',true);q.placeholder=t('planIntro');
 const scope=input('scope');scope.maxLength=160;
 const output=div('');output.id='output';
 const more=h('details','',h('summary','',t('advanced')),stack(div('grid',label('budget',input('budget','1024')),label('bytes',input('bytes','8192'))),!demo&&check('learning',false),!demo&&small(t('learnHelp'))));
 const brief=form([label('query',q),label('scope',scope),check('strict',false),more],'prepare',compilePlan,'studio');brief.id='brief';
 brief.oninput=()=>{ui.planTicket++;ui.sessionDraft=q.value;ui.packet=null;output.replaceChildren(para(t('planIntro')))};
 const suggestions=stack();
 if(!info.lexical)suggestions.append(act('suggest',async()=>{
  requireText(q.value);
  const r=await api('topics',{query:q.value});
  const items=r.topics.map(x=>btn(x.topic,()=>{scope.value=x.topic;brief.oninput();scope.focus()},'decision'));
  suggestions.replaceChildren(para(t('suggestHelp')),items.length?flex(...items):empty(),r.limited?small(t('partial')):'')
 },'memory'));
 page.append(head('studio',!demo&&act('guard',guardForm,'rule')),cols([stack(brief,suggestions),section('decisions',list(related('decision').slice(0,7).map(r=>row('decision',raw(r.topic),null,()=>prepare(r.topic)))))],section('packet',output),true));
 if(ui.packet)showPacket(ui.packet);else output.append(empty('planIntro'))
}
export function guardForm(){
 const result=stack();
 dialog('guard',stack(para(t('advisory')),form([label('operation',select('operation',['read','write','install','import','decision','publish','delete','run'],'write')),label('target',input('target'))],'guard',async d=>{
  requireText(d.target);
  const r=await api('guard',d);
  result.replaceChildren(...(r.warnings.length?r.warnings.map(w=>div('note warn',t(w.message.startsWith('Risky')?'risky':w.message.startsWith('Sensitive')||w.message.startsWith('Outside')?'unsafe':w.message.startsWith('Proposed')?'violation':'reviewIssue'),w.evidence&&h('p','content',raw(w.evidence)))):[para(t('clear'))]),...r.rules.map(x=>row('rule',raw(x.topic),raw(x.body))))
 },'rule'),result))
}
export function report(p){
 const fields=['tests','missing','conflicts','corrections'];
 const choices=p.citations.map(c=>labelContent(c.topic,select('status',[['',t('unrated')],'used','unnecessary','incorrect'],'')));
 function labelContent(text,control){return h('label','flex between',raw(text),control)}
 const controls=choices.map(x=>x.querySelector('select'));
 dialog('feedback',form([para(t('feedbackHelp')),raw(p.query),label('outcome',select('outcome',[['partial',t('partialResult')],'success',['failed',t('failedResult')]],'partial')),...choices,...fields.map(k=>label(k,input(k,k==='tests'?'':t('none'))))],'save',d=>{
  requireText(...fields.map(k=>d[k]));delete d.status;
  const record={...d,task:p.query,selected:p.ids};
  for(const name of ['used','incorrect','unnecessary'])record[name]=p.ids.filter((id,i)=>controls[i].value===name);
  return mutate('outcome',{record,ttl:ttl()},'analytics')
 }))
}
