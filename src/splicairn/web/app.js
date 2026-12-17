'use strict';
const $=id=>document.getElementById(id);
const key=location.hash.slice(1);
history.replaceState(null,'',location.pathname);
const demo=document.body.hasAttribute('data-demo');
let state, hits, selected, tab=0, ticket=0;
const titles=['Find the thread.','Follow the evidence.','Resume the work.','Measure recall.','Control visibility.','Trace the changes.','Inspect the workspace.'];
titles.push("Plan the next change.");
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
 selected=id;
 if($('kind').value!==find(id).kind)$('kind').value='';
 if(!hits.some(r=>r.id===id))hits=state.rows;
 page(0);
 $('detail').tabIndex=-1;$('detail').focus({preventScroll:true});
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
 if(!r){d.append(el('h3','No matching evidence.'),el('p',state.rows.length?'Try another phrase or clear the filter.':'Run splicairn index in this project, then refresh the workspace.'),button('Reset view',()=>{$('q').value='';reset();list()}));return}
 d.append(el('small','Evidence / '+r.kind+' #'+r.id),el('h3',r.topic),el('pre',r.body));
 const dl=el('dl');
 const info={State:r.status+' · v'+r.version,Source:r.source+(r.line?' · lines '+r.line+'–'+r.endline:''),Session:r.session,Recorded:new Date(r.created*1000).toLocaleString(),Confidence:r.confidence,File:r.anchor,Revision:r.rev,Hash:r.hash?.slice(0,16)};
 if(r.trace)Object.assign(info,{Backend:r.trace.backend,Route:r.trace.route,Score:r.score,Cosine:r.trace.cosine?.toFixed(3),Reranker:r.trace.logit?.toFixed(3)});
 if(r.importance!=null)info.Importance=r.importance;
 if(r.sequence!=null)info.Sequence=r.sequence;
 if(r.moved_from)info['Moved from']=r.moved_from.path+' · '+r.moved_from.line;
 if(r.trace?.edges.length)info['Graph path']=r.trace.edges.map(([id,role])=>'#'+id+' · '+role).join(', ');
 for(const [k,v] of Object.entries(info))if(v!==undefined&&v!=='')dl.append(el('dt',k),el('dd',v));
 d.append(dl,el('h2','Linked evidence'));
 const links=state.graph.edges.filter(([a,b])=>(a===r.id||b===r.id)&&find(a)&&find(b)).slice(0,12);
 for(const [a,b,role] of links){const j=r.id===a?b:a;d.append(button(role+' #'+j,()=>openRecord(j)))}
 if(!links.length)d.append(el('p','No linked records in this view.'));
}
function chart(o,focus=null){
 const pos=new Map();
 const near=state.graph.edges.filter(([a,b])=>a===focus||b===focus);
 const related=new Set(near.flatMap(([a,b])=>[a,b]));
 const nodes=state.rows.filter(r=>!focus||related.has(r.id)||r.id===focus).slice(0,20);
 const control=el('select');control.setAttribute('aria-label','Center graph on a record');
 control.add(new Option('Latest records',''));
 for(const r of state.rows)control.add(new Option('#'+r.id+' · '+r.topic,String(r.id)));
 control.value=focus||'';
 control.onchange=()=>{o.replaceChildren();chart(o,Number(control.value)||null);o.querySelector('select').focus()};
 o.append(control);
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
  g.onclick=()=>openRecord(r.id);g.onkeydown=e=>{if(['Enter',' '].includes(e.key)){e.preventDefault();g.onclick()}};svg.append(g);
 }
 o.append(el('p','Up to 20 records · ink for source, clay for memory, grey for inactive. Select a point to inspect its links.'),svg);
 for(const r of nodes)o.append(button('#'+r.id+' '+r.topic,()=>openRecord(r.id)));
 if(focus){
  const labels=new Map(state.graph.nodes.map(n=>[n.id,n.name]));
  o.append(el('h2','Relations'));
  for(const [a,b,role] of near.slice(0,40))o.append(el('p',labels.get(a)+' → '+role+' → '+labels.get(b),'relation'));
 }
}
async function page(i){
 tab=i;nav.forEach((b,j)=>b.setAttribute('aria-current',i===j?'page':'false'));
 $('title').textContent=titles[i];$('folio').textContent='0'+(i+1)+' / PROJECT MEMORY';
 $('desk').hidden=$('search').hidden=i!==0;
 $('shortcuts').hidden=!demo||i!==0;
 $('controls').hidden=demo||i!==0;
 const o=$('other');o.hidden=i===0;o.replaceChildren();
 if(i===7)activity(o);
 if(i===0)list();
 if(i===1)chart(o);
 if(i===2){
  for(const session of new Set(state.rows.map(r=>r.session))){
   const entries=state.rows.filter(r=>r.session===session);
   o.append(el('h2',session+' / '+entries.length+' records'));
   for(const r of entries.filter(r=>['checkpoint','task','decision','event','handoff','outcome'].includes(r.kind)))o.append(record(r));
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
    const row=el('tr');row.append(el('td',method));const bar=el('progress');bar.max=1;bar.value=m.recall;bar.setAttribute('aria-label',method+' Recall at five');
    for(const k of ['recall','mrr','ndcg','task','tokens'])row.append(el('td',m[k].toFixed(k==='tokens'?0:3)));
    row.children[1].prepend(bar,' ');table.append(row);
   }o.append(table);
  }catch{if(tab===3)o.append(el('p','No evaluation file installed.'))}
 }
 if(i===4){
  o.append(el('h2',demo?'Static sample only':state.manage?'Local editing enabled':'Read-only loopback session'),el('p','No telemetry. Visibility controls apply only to this tab. The database remains on disk. Delete memories with splicairn forget ID. Remove indexed files at source and reindex. Exports and backups require separate removal.'));
  const mask=el('input');mask.type='checkbox';mask.checked=document.body.classList.contains('masked');
  mask.onchange=()=>document.body.classList.toggle('masked',mask.checked);
  const label=el('label','Blur record text when screen sharing');label.append(mask);o.append(label);
  o.append(button('Clear search and packet',()=>{$('q').value='';reset();page(0)}));
 }
 if(i===5){
  const filter=el('select'),items=el('div',undefined,'timeline');
  filter.setAttribute('aria-label','Session history');
  filter.add(new Option('All sessions',''));
  for(const name of new Set(state.rows.map(r=>r.session)))filter.add(new Option(name,name));
  function draw(){
   items.replaceChildren();
   const history=state.rows.filter(r=>!filter.value||r.session===filter.value);
   if(!history.length)items.append(el('p','No records in this session.'));
   for(const r of history){
    const item=el('section');
    item.append(el('time',new Date(r.created*1000).toLocaleString()),record(r));
    if(r.previous&&find(r.previous))item.append(button('Compare with #'+r.previous,()=>openRecord(r.previous)));
    items.append(item);
   }
  }
  filter.onchange=draw;o.append(filter,items);draw();
 }
 if(i===6){
  const s=state.status;
  o.append(el('h2',s.project),el('p',s.files+' indexed files · SQLite check '+s.integrity));
  if(s.partial)o.append(el('p','Counts and graph cover the newest 1,200 records. Symbol links requiring a complete index are hidden. Search covers the full project.'));
  const statuses=el('dl');
  for(const [name,n] of Object.entries(s.counts))statuses.append(el('dt',name),el('dd',n));
  o.append(statuses,el('h2','Last retrieval'),el('p',$('telemetry').textContent||'Search to inspect this session.'));
  o.append(el('p',demo?'Static Dispatch snapshot. No code is uploaded.':'This viewer is bound to a single project. To switch, open splicairn --root PATH ui in another terminal with a separate port.'));
  const reload=button('Refresh records',async()=>{
   reload.disabled=true;reload.textContent='Refreshing…';
   try{state=demo?await(await fetch('sample.json')).json():await api({action:'load'});$('q').value='';reset();populate();page(0)}
   catch(e){reload.disabled=false;reload.textContent='Retry refresh';$('message').textContent=e.message}
  });o.append(reload);
 }
}
function populate(){
 $('workspace').textContent=state.status.project+' / '+state.rows.length+' records shown';
 $('kind').replaceChildren(new Option('All kinds',''));
 for(const kind of new Set(state.rows.map(r=>r.kind)))$('kind').add(new Option(kind,kind));
}
function reset(){ticket++;$('support').textContent='Check citations before acting.';hits=state.rows;selected=null;$('text').textContent='Run a search to build context.';$('citations').replaceChildren();$('measure').textContent='';$('message').textContent='';$('kind').value='';$('loss').hidden=true;$('usage').value=0;$('telemetry').textContent='';$('copy').disabled=true}
async function search(){
 const q=$('q').value.trim(),budget=Number($('budget').value);
 const filter=$('kind').value;
 reset();if(!q){list();return}
 $('kind').value=filter;
 const seq=ticket;$('message').textContent='Retrieving evidence…';
 try{
  $('support').textContent='Checking records…';
  const out=demo?sample(q,budget):await api({action:'search',q,budget,mode:$('routing').value,strict:$('strict').checked,compact:$('compact').checked});
  if(seq!==ticket)return;
  hits=out.hits;selected=hits[0]?.id;list();
  const c=out.context;
  $('message').textContent=c.abstained?'No supporting evidence fits this request.':(c.review.length?'Review #'+c.review.join(', #'):'');
  const limit=c.budget||budget;
  $('support').textContent=c.support?(c.support.review_required?'Review · ':'')+c.support.reason+(c.support.missing.length?' · Missing terms '+c.support.missing.join(', '):''):'';
  $('support').classList.toggle('review',!!c.support?.review_required);
  $('measure').textContent=c.tokens+' / '+limit+' · '+c.unit+(limit<budget?' · compact limit':'');
  $('usage').max=limit;$('usage').value=c.tokens;$('copy').disabled=!c.text;
  $('telemetry').textContent=demo?'Keyword matching · static sample':(hits[0]?.trace?.backend||'No hits')+' · '+out.device+' · '+out.elapsed_ms+' ms · '+c.reserved+' reserved';
  $('loss').hidden=!c.omissions?.length;
  $('loss').querySelector('ul').replaceChildren(...(c.omissions||[]).map(([id,why])=>el('li','#'+id+' · '+why)));
  $('text').textContent=c.text||'No context.';
  $('citations').replaceChildren(...c.ids.map(id=>button('#'+id,()=>openRecord(id))));
 }catch(e){if(seq===ticket){hits=[];list();$('support').textContent='No packet available';$('message').textContent=e.message}}
}
function sample(q,budget){
 const terms=q.toLowerCase().match(/\w{3,}/g)||[];
 const rank=r=>terms.reduce((s,t)=>s+Number((r.topic+' '+r.body).toLowerCase().includes(t))+Number(r.topic.includes(t)),0);
 const hits=state.rows.filter(r=>r.status==='current'&&rank(r)).sort((a,b)=>rank(b)-rank(a));
 let text='',ids=[];
 for(const r of [...state.rows.filter(r=>r.kind==='instruction'),...hits]){
  const next=(text+'\n[#'+r.id+'] '+r.body).trim();
  if(r.kind==='instruction'&&next.length>budget&&!ids.includes(r.id))throw Error('Increase the budget to retain the privacy rule.');
  if(!ids.includes(r.id)&&next.length<=budget){text=next;ids.push(r.id)}
 }
 return {hits,context:{text,ids,unit:'sample characters',tokens:text.length,review:[],abstained:ids.length<2}};
}
(async()=>{
 try{
  state=demo?await(await fetch('sample.json')).json():await api({action:'load'});

  hits=state.rows;selected=hits[0]?.id;
  populate();$('copy').disabled=true;
  $('connection').textContent=demo?'Static sample · keyword search':'● Local only';
  if(demo)for(const term of ['retry policy','incident','timeout','privacy'])$('shortcuts').append(button(term,()=>{$('q').value=term;search()}));
  $('kind').onchange=list;
  for(const id of ['strict','compact','routing'])$(id).onchange=search;
  $('q').addEventListener('input',()=>{ticket++;$('support').textContent='Submit to update results';$('copy').disabled=true});
  nav.forEach((b,i)=>b.onclick=()=>page(i));
  $('search').onsubmit=e=>{e.preventDefault();search()};
  $('budget').oninput=()=>$('amount').value=$('budget').value;
  $('budget').onchange=search;
  $('copy').onclick=async()=>{try{await navigator.clipboard.writeText($('text').textContent);$('message').textContent='Copied context.'}catch{$('message').textContent='Select the text and copy manually.'}};
  document.addEventListener('keydown',e=>{if(e.key==='/'&&!['INPUT','TEXTAREA','SELECT'].includes(document.activeElement.tagName)){e.preventDefault();page(0);$('q').focus()}});
  if(demo)$('active').hidden=true;page(state.manage?7:0);if(demo){$('q').value='retry policy';search()}
 }catch(e){$('message').textContent=e.message}
})();
