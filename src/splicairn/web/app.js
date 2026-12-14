'use strict';
const $=id=>document.getElementById(id);
const key=location.hash.slice(1);
history.replaceState(null,'',location.pathname);
const demo=document.body.hasAttribute('data-demo');
let state, hits, selected, tab=0, ticket=0;
const titles=['Find the thread.','Follow the evidence.','Resume the work.','Measure recall.','Control visibility.'];
const nav=[...document.querySelectorAll('nav button')];
function el(tag,text,cls){
 const n=document.createElement(tag);
 if(text!==undefined)n.textContent=text;
 if(cls)n.className=cls;
 return n;
}
function button(label,fn,cls='jump'){
 const b=el('button',label,cls);b.onclick=fn;return b;
}
async function api(data){
 const res=await fetch('/api',{method:'POST',headers:{'X-Workspace':key,'Content-Type':'application/json'},body:JSON.stringify(data)});
 if(!res.ok&&res.status!==400)throw Error('Reconnect using the private URL printed in the terminal.');
 const body=await res.json();
 if(body.error)throw Error(body.error);
 return body;
}
function find(i){return hits.find(r=>r.id===i)||state.rows.find(r=>r.id===i)}
function openRecord(id){
 if(!find(id))return;
 selected=id;$('kind').value='';
 if(!hits.some(r=>r.id===id))hits=state.rows;
 page(0);
 if(innerWidth<600)$('detail').scrollIntoView();
}
function record(r){
 const b=button('',()=>openRecord(r.id),'record');
 b.setAttribute('aria-pressed',r.id===selected);
 b.append(el('small','#'+r.id+' / '+r.kind+' · '+r.status),el('b',r.topic),el('span',r.body));
 return b;
}
function list(){
 const rows=hits.filter(r=>!$('kind').value||r.kind===$('kind').value);
 $('records').replaceChildren(...rows.map(record));
 if(!rows.length)$('records').append(el('p','No records found.'));
 const d=$('detail'), r=rows.find(r=>r.id===selected)||rows[0];d.replaceChildren();
 if(!r){d.append(el('h3','Start a trail.'),el('p','Run splicairn index in the project, then reopen the inspector.'));return}
 d.append(el('small','Evidence / '+r.kind+' #'+r.id),el('h3',r.topic),el('pre',r.body));
 const dl=el('dl');
 const info={State:r.status+' · v'+r.version,Source:r.source+(r.line?' · lines '+r.line+'–'+r.endline:''),Session:r.session,Recorded:new Date(r.created*1000).toLocaleString(),Confidence:r.confidence,File:r.anchor,Revision:r.rev,Hash:r.hash?.slice(0,16)};
 if(r.trace)Object.assign(info,{Backend:r.trace.backend,Score:r.score,Cosine:r.trace.cosine?.toFixed(3),Reranker:r.trace.logit?.toFixed(3)});
 for(const [k,v] of Object.entries(info))if(v!==undefined&&v!=='')dl.append(el('dt',k),el('dd',v));
 d.append(dl,el('h2','Linked evidence'));
 const links=state.graph.edges.filter(([a,b])=>(a===r.id||b===r.id)&&find(a)&&find(b)).slice(0,12);
 for(const [a,b,role] of links){const j=r.id===a?b:a;d.append(button(role+' #'+j,()=>openRecord(j)))}
 if(!links.length)d.append(el('p','No linked records in this view.'));
}
function chart(o){
 const nodes=state.rows.slice(0,20),pos=new Map();
 const ns='http://www.w3.org/2000/svg',shape=(name,attrs={})=>{const n=document.createElementNS(ns,name);for(const [k,v]of Object.entries(attrs))n.setAttribute(k,v);return n};
 const svg=shape('svg',{viewBox:'0 0 950 500','aria-label':'Select a record to inspect its neighbors'});
 nodes.forEach((r,i)=>{let a=i*2*Math.PI/nodes.length;pos.set(r.id,[475+240*Math.cos(a),250+198*Math.sin(a)])});
 for(const [a,b] of state.graph.edges)if(pos.has(a)&&pos.has(b)){
  const [x1,y1]=pos.get(a),[x2,y2]=pos.get(b);
  svg.append(shape('line',{x1,y1,x2,y2,stroke:'#77958a','stroke-width':1.6}));
 }
 for(const r of nodes){
  const [x,y]=pos.get(r.id),right=x>=475;
  const g=shape('g',{transform:'translate('+x+' '+y+')',tabindex:0,role:'button','aria-label':r.topic});
  const t=shape('text',{x:right?18:-18,y:4,'text-anchor':right?'start':'end'});t.textContent='#'+r.id+' '+r.topic.slice(0,22);
  g.append(shape('circle',{r:10,fill:r.status!=='current'?'#a5aaa6':r.kind==='code'?'#122f32':'#b84624'}),t);
  g.onclick=()=>openRecord(r.id);g.onkeydown=e=>{if(['Enter',' '].includes(e.key))g.onclick()};svg.append(g);
 }
 o.append(el('p','Latest 20 records · ink for source, clay for memory, grey for inactive. Select a point to inspect its links.'),svg);
 for(const r of nodes)o.append(button('#'+r.id+' '+r.topic,()=>openRecord(r.id)));
}
async function page(i){
 tab=i;nav.forEach((b,j)=>b.setAttribute('aria-current',i===j?'page':'false'));
 $('title').textContent=titles[i];$('folio').textContent='0'+(i+1)+' / PROJECT MEMORY';
 $('desk').hidden=$('search').hidden=i!==0;
 const o=$('other');o.hidden=i===0;o.replaceChildren();
 if(i===0)list();
 if(i===1)chart(o);
 if(i===2){
  for(const session of new Set(state.rows.map(r=>r.session))){
   const entries=state.rows.filter(r=>r.session===session);
   o.append(el('h2',session+' / '+entries.length+' records'));
   for(const r of entries.filter(r=>['checkpoint','task','decision','event'].includes(r.kind)))o.append(record(r));
  }
 }
 if(i===3){
  try{
   const stats=await (await fetch('results.json')).json();
   if(tab!==3)return;
   o.append(el('h2',stats.label),el('p',stats.note));
   const table=el('table'),tr=el('tr');
   for(const label of ['Method','Recall@5','MRR','nDCG@5','Task','Mean tokens'])tr.append(el('th',label));
   table.append(tr);
   for(const [method,m] of Object.entries(stats.metrics)){
    const row=el('tr');row.append(el('td',method));const bar=el('progress');bar.max=1;bar.value=m.recall;
    for(const k of ['recall','mrr','ndcg','task','tokens'])row.append(el('td',m[k].toFixed(k==='tokens'?0:3)));
    row.children[1].prepend(bar,' ');table.append(row);
   }o.append(table);
  }catch{if(tab===3)o.append(el('p','No evaluation file installed.'))}
 }
 if(i===4){
  o.append(el('h2',demo?'Static sample only':'Read-only loopback session'),el('p','No telemetry. Visibility controls apply only to this tab. The database remains on disk. Delete memories with splicairn forget ID. Remove indexed files at source and reindex. Exports and backups require separate removal.'));
  const mask=el('input');mask.type='checkbox';mask.checked=document.body.classList.contains('masked');
  mask.onchange=()=>document.body.classList.toggle('masked',mask.checked);
  const label=el('label','Blur record text when screen sharing');label.append(mask);o.append(label);
  o.append(button('Clear search and packet',()=>{$('q').value='';reset();page(0)}));
 }
}
function reset(){ticket++;hits=state.rows;selected=null;$('text').textContent='Run a search to build context.';$('citations').replaceChildren();$('measure').textContent='';$('message').textContent='';$('kind').value=''}
async function search(){
 const q=$('q').value.trim(),budget=Number($('budget').value);
 reset();if(!q){list();return}
 const seq=ticket;$('message').textContent='Retrieving evidence…';
 try{
  const out=demo?sample(q,budget):await api({action:'search',q,budget});
  if(seq!==ticket)return;
  hits=out.hits;selected=hits[0]?.id;list();
  const c=out.context;
  $('message').textContent=c.abstained?'No supporting evidence fits this request.':(c.review.length?'Review #'+c.review.join(', #'):'');
  $('measure').textContent=c.tokens+' / '+budget+' · '+c.unit;
  $('text').textContent=c.text||'No context.';
  $('citations').replaceChildren(...c.ids.map(id=>button('#'+id,()=>openRecord(id))));
 }catch(e){if(seq===ticket){hits=[];list();$('message').textContent=e.message}}
}
function sample(q,budget){
 const terms=q.toLowerCase().match(/\w{3,}/g)||[];
 const rank=r=>terms.reduce((s,t)=>s+Number((r.topic+' '+r.body).toLowerCase().includes(t))+Number(r.topic.includes(t)),0);
 const hits=state.rows.filter(r=>r.status==='current'&&rank(r)).sort((a,b)=>rank(b)-rank(a));
 let text='',ids=[];
 for(const r of [...state.rows.filter(r=>r.kind==='instruction'),...hits]){
  const next=(text+'\n[#'+r.id+'] '+r.body).trim();
  if(!ids.includes(r.id)&&next.length<=budget){text=next;ids.push(r.id)}
 }
 return {hits,context:{text,ids,unit:'sample characters',tokens:text.length,review:[],abstained:ids.length<2}};
}
(async()=>{
 try{
  state=demo?await(await fetch('sample.json')).json():await api({action:'load'});

  hits=state.rows;selected=hits[0]?.id;
  $('workspace').textContent=state.status.project+' / '+hits.length+' records';
  $('connection').textContent=demo?'Static sample · keyword search':'● Local only';
  for(const kind of new Set(hits.map(r=>r.kind)))$('kind').add(new Option(kind,kind));
  $('kind').onchange=list;
  nav.forEach((b,i)=>b.onclick=()=>page(i));
  $('search').onsubmit=e=>{e.preventDefault();search()};
  $('budget').oninput=()=>$('amount').value=$('budget').value;
  $('budget').onchange=search;
  $('copy').onclick=async()=>{try{await navigator.clipboard.writeText($('text').textContent);$('message').textContent='Copied context.'}catch{$('message').textContent='Select the text and copy manually.'}};
  document.addEventListener('keydown',e=>{if(e.key==='/'&&document.activeElement.tagName!=='INPUT'){e.preventDefault();page(0);$('q').focus()}});
  page(0);if(demo){$('q').value='retry policy';search()}
 }catch(e){$('message').textContent=e.message}
})();
