// Memory search, inspection and editing.
import {t,when} from './locale.js';
import {ui} from './state.js';
import {$,act,ask,badge,check,code,copyBtn,demo,dialog,div,empty,flex,form,h,head,input,label,local,page,pair,para,raw,requireText,run,section,select,small,stack} from './ui.js';
import {api,current,data,info,mutate,writable} from './app.js';
import {actions,cols,records} from './parts.js';
import {prepare,reviewBox} from './home.js';
export const editable=['decision','task','instruction','constraint','preference','requirement','failure','question','architecture','completed'];
export function editMemory(r,kind='decision'){
 const topic=input('topic',r?.topic),body=input('body',r?.body,true);
 topic.readOnly=!!r;topic.maxLength=160;
 const type=select('kind',editable,r?.kind||kind);type.disabled=!!r;
 dialog(r?'edit':'newMemory',form([label('kind',type),label('topic',topic),label('body',body)],'save',d=>{
  requireText(d.topic,d.body);return mutate('save',{...d,kind:type.value,correct:r?.id??null,ttl:ttl()})
 }));
}
export const ttl=()=>ui.expiry?Number(ui.expiry)*86400:null;
export function inspect(r){
 const parts=[flex(badge(local(r.kind)),badge(local(r.status))),h('h3','',raw(r.topic)),r.kind==='code'?h('pre','',r.body):h('p','content',raw(r.body)),
 pair('source',code(r.source)),pair('created',when(r.created)),pair('session',code(r.session)),pair('version',r.version),pair('confidence',r.confidence)];
 if(r.anchor)parts.push(code(r.anchor+(r.line?':'+r.line:'')));
 if(r.rev)parts.push(code(r.rev));
 const buttons=actions(act('prepare',()=>prepare(r.topic),'studio'));
 if(r.previous)buttons.append(act('previous',async()=>inspect(await api('inspect',{id:r.previous})),'sessions'));
 if(writable()&&r.kind!=='code'){
  if(r.status==='current'||r.status==='conflict'||r.status==='stale'){
   if(editable.includes(r.kind))buttons.append(act('edit',()=>editMemory(r),'edit'));
   if(r.kind==='task'&&r.status==='current')buttons.append(act('finish',()=>dialog('finish',form([label('summary',input('summary','',true))],'finish',d=>{requireText(d.summary);return mutate('finish',{...d,id:r.id})})),'ok','primary'));
  }
  buttons.append(act('delete',()=>ask('confirmDelete',()=>mutate('forget',{id:r.id})),'delete','bad'));
 }
 dialog('details',stack(...parts,buttons));
}
export let results=null;
export async function searchRecords(){
 const term=$('term');if(!term)return;
 ui.lastSearch=term.value.trim();const key=current.key;
 const outlet=$('matches');outlet.replaceChildren(empty('loading'));
 try{
 const response=ui.lastSearch?await api('search',{q:ui.lastSearch,budget:4096,mode:$('mode').value,strict:$('strict').checked,compact:$('compact').checked}):null;
 if(!outlet.isConnected||key!==current.key)return;
 results=response;renderMatches()
 }catch(e){outlet.replaceChildren(empty('failed'));throw e}
}
export function renderMatches(){
 const rows=(results?.hits||data.rows).filter(r=>!ui.filter||[r.kind,r.status].includes(ui.filter));
 const outlet=$('matches');outlet.replaceChildren(records(rows,'noResults'));
 if(results?.context)outlet.prepend(div('sheet',stack(para(t('trust')),h('pre','',results.context.text),copyBtn(results.context.text),demo?small(t('demoInfo')):small(results.elapsed_ms+' ms'))))
}
export function memory(){
 results=null;
 const q=input('search',ui.lastSearch);q.id='term';q.placeholder=t('allSearch');
 const filterBy=select('kind',[['',t('all')],...new Set(data.rows.flatMap(r=>[r.kind,r.status]))],ui.filter,v=>{ui.filter=v;renderMatches()});
 const modes=select('mode',info.lexical?['lexical']:['lexical','full','adaptive','dense'],'lexical');modes.id='mode';
 const strict=check('strict',false),compact=check('compact',false);strict.querySelector('input').id='strict';compact.querySelector('input').id='compact';
 const more=h('details','',h('summary','',t('advanced')),flex(modes,strict,compact));
 const matches=div('');matches.id='matches';
 const f=form([div('searchline',q,filterBy)],'search',searchRecords,'search');f.className='find';
 page.append(head('memory',writable()&&act('newMemory',()=>editMemory(null),'plus','primary')),
 cols([stack(f,more,data.status.partial&&para(t('partial')),matches)],[reviewBox(),section('history',records(data.rows.filter(r=>r.kind==='decision').slice(0,12)))]));
 renderMatches();if(ui.lastSearch)run(searchRecords)
}
