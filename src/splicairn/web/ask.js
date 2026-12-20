// Ask: answers quoted verbatim from project memory, each sentence with its source.
import {t} from './locale.js';
import {ui} from './state.js';
import {badge,btn,code,div,flex,form,h,input,local,raw,requireText,section,small,stack} from './ui.js';
import {api,data} from './app.js';
import {inspect} from './memory.js';

const open=async id=>inspect(data.rows.find(r=>r.id===id)||await api('inspect',{id}));
const place=a=>a.anchor?a.anchor+':'+(a.line||1):a.source||'#'+a.id;
function link(content,fn,ico){const b=btn('',fn,ico,'link');b.append(content);return b}
function quote(a){
 return h('figure','quote',h('blockquote','content',raw(a.text)),
  h('figcaption','flex',badge(local(a.kind)),raw(a.topic),link(code(place(a)),()=>open(a.id),'file')));
}
function unanswered(r){
 return div('note answerless',h('strong','',t('notInMemory')),
  r.missing.length>0&&flex(small(t('missingTerms')),...r.missing.map(w=>badge(raw(w),'warn'))),
  r.related.length>0&&stack(small(t('relatedRecords')),...r.related.map(x=>link(raw(x.topic),()=>open(x.id),'memory'))));
}
export function answer(r){
 return r.answered?stack(...r.answer.map(quote),small(t(r.ranker==='neural'?'askNeural':'askLexical'))):unanswered(r);
}
export function askBox(){
 const out=div('answers');out.setAttribute('aria-live','polite');
 const q=input('askInput',ui.asked?.question||'');q.placeholder=t('askHint');
 const f=form([div('searchline',q)],'askButton',async()=>{
  requireText(q.value);out.replaceChildren(small(t('searching')));
  try{const r=await api('ask',{q:q.value.trim()});ui.asked=r;out.replaceChildren(answer(r))}
  catch(e){out.replaceChildren();throw e}
 },'search');
 f.className='find';
 if(ui.asked)out.replaceChildren(answer(ui.asked));
 return section('ask',stack(f,out));
}
