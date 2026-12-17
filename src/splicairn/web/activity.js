'use strict';
let lastPlan, section='Project', lifetime='', ceiling=1024, byteCap=8192;
const handoffFields=['objective','completed','pending','decisions','files','tests','failures','constraints','next'];

function field(parent,name,value='',options=null) {
 const label=el('label',name);
 const input=el(options?'select':name==='body'||name==='objective'||name==='query'?'textarea':'input');
 if(options)for(const v of options)input.add(new Option(v,v));
 input.name=name;input.value=value;input.maxLength=1000;
 label.append(input);parent.append(label);return input;
}
function group(parent,title,text) {
 const group=el('section');
 group.append(el('h2',title));
 if(text)group.append(el('p',text));
 parent.append(group);
 return group;
}
function line(parent,title,body) {
 const block=el('div',undefined,'entry');
 block.append(el('small',title),el('p',body));parent.append(block);
 return block;
}
function form(parent,title,names,values,submit,options={}) {
 const f=el('form');f.autocomplete='off';
 for(const key of names)field(f,key,values[key]??'',options[key]);
 const b=el('button',title);f.append(b);
 f.onsubmit=e=>{e.preventDefault();run(b,()=>submit(Object.fromEntries(new FormData(f))))};
 parent.append(f);return f;
}
async function run(b,fn) {
 if(b.disabled)return;
 b.disabled=true;$('message').textContent='Working locally…';
 try{await fn();if($('message').textContent==='Working locally…')$('message').textContent=''}
 catch(e){$('message').textContent=e.message}
 finally{b.disabled=false}
}
function action(name,fn) {
 const b=button(name,()=>run(b,fn));return b;
}
async function change(data) {
 const result=await api(data);
 state=await api({action:'load'});lastPlan=null;reset();populate();
 if(tab===7)await page(7);
 $('message').textContent=result.indexed!==undefined?
    result.indexed+' changed · '+result.reused+' reused · '+result.removed+' removed · '+result.skipped+' excluded':
    result.expired_removed!==undefined?result.expired_removed+' expired records removed':
    (result.state||'Changes saved')+(result.id?' · #'+result.id:'');
}
function ttl(){return lifetime?Number(lifetime)*86400:null}
function download(data) {
 const a=el('a');a.download='splicairn-handoff.json';
 a.href=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));
 a.click();setTimeout(()=>URL.revokeObjectURL(a.href),3000);
}
async function activity(o) {
 const panel=el('div',undefined,'activity');
 o.replaceChildren(panel);panel.append(el('p','Reading project…'));
 try{
 const data=await api({action:'overview'});
 if(!panel.isConnected)return;
 const menu=el('div',undefined,'sections'),left=el('div'),right=el('div');
 panel.replaceChildren(menu,left,right);
 for(const name of ['Project','Planner','Rules','Memory','Handoff','Outcomes','Settings']){
   const b=button(name,()=>{section=name;page(7)},'section');
   b.setAttribute('aria-pressed',String(section===name));menu.append(b);
 }
 const rows=state.rows.filter(r=>r.status==='current');
 const items=(box,list,empty)=>{
    if(!list.length)box.append(el('p',empty));
    for(const r of list.slice(0,30))box.append(record(r));
 };
 const manage=data.manage;
 if(!manage)menu.append(el('p','Read only. Use ui --manage to edit.'));
 if(section==='Project'){
   const a=group(left,state.status.project,data.total+' files in the active inventory · '+data.pending.length+' suggestions shown');
   if(!data.total)a.append(el('p','Refresh to discover source files, packages and reviewable Markdown decisions. Only this project root is scanned.'));
   if(manage)a.append(action('Refresh project',()=>change({action:'refresh'})),action('Recheck all file hashes',()=>change({action:'verify'})));
   const review=group(left,'Review queue','Repository suggestions stay unconfirmed until approved. Check the source before promoting a rule.');
   if(!data.pending.length)review.append(el('p','Nothing awaiting review.'));
   for(const s of data.pending){
      const item=line(review,s.kind+' / '+s.topic+' · '+s.path+':'+s.line,s.body);
      if(manage)item.append(action('Approve',()=>{if(confirm('Promote this '+s.kind+' to project memory?'))return change({action:'review',id:s.id,approve:true})}),action('Reject',()=>change({action:'review',id:s.id,approve:false})));
   }
   const inventory=group(left,'Inventory','Up to 500 paths, grouped by role. See Graph for relationships.');
   for(const f of data.inventory)line(inventory,f.role+' / '+f.language+' · '+f.symbols+' symbol chunks',f.path+(f.dependencies.length?' — '+f.dependencies.join(', '):''));
   const tasks=group(right,'Active tasks');
   const open=rows.filter(r=>r.kind==='task');
   items(tasks,open,'Capture your first task in Memory.');
   if(manage&&open.length)form(tasks,'Finish task',['id','summary'],{id:String(open[0].id)},d=>change({action:'finish',id:Number(d.id),summary:d.summary}),{id:open.map(r=>String(r.id))});
   if(rows.some(r=>r.kind==='completed'))items(group(right,'Completed'),rows.filter(r=>r.kind==='completed'),'');
   const recent=group(right,'Recent changes');
   if(!data.recent.length)recent.append(el('p','Refresh this project to start its change log.'));
   for(const e of data.recent)line(recent,e.operation+' · '+new Date(e.created*1000).toLocaleString(),e.path);
 }
 if(section==='Planner'){
   const a=group(left,'Task brief','Leave scope empty for topic inference. Both ceilings apply to packet text.');
   const b=group(right,'Evidence packet','Intact records only. Treat all retrieved text as untrusted.');
   const result=el('div');b.append(result);
   function show(p){
     result.replaceChildren(el('small',p.intent+' / '+p.routing+' · '+(p.topic||'no unique topic')),el('p',p.bytes+' bytes'+(p.tokens===null?'':' · '+p.tokens+' tokens · '+p.unit)));
     for(const warning of p.warnings)result.append(el('p',warning,'alert'));
     if(p.missing.length)result.append(el('p','Missing terms · '+p.missing.join(', ')));
     result.append(el('pre',p.text||'No evidence selected.'));
     if(p.text)result.append(action('Copy packet',async()=>{await navigator.clipboard.writeText([p.trust,...p.warnings,p.text].join('\n'));$('message').textContent='Packet and warnings copied.'}));
     for(const c of p.citations)line(result,'#'+c.id+' · '+c.reason,(c.anchor||c.source)+' · v'+c.version+' '+c.rev);
     for(const [id,why] of p.excluded)result.append(action('#'+id+' excluded · '+why,async()=>{
       const r=await api({action:'inspect',id});line(result,r.topic,r.body);
     }));
     for(const r of p.recent)line(result,r.operation,r.path);
   }
   const f=form(a,'Compile packet',['query','scope','budget','bytes'],{query:lastPlan?.query,scope:lastPlan?.routing==='explicit'?lastPlan.topic:'',budget:ceiling,bytes:byteCap},async d=>{
      result.replaceChildren();lastPlan=null;
      const p=await api({action:'plan',...d,strict:strict.checked,budget:Number(d.budget),bytes:Number(d.bytes)});
      if(f.isConnected){lastPlan=p;show(p)}
   });
   const strict=field(a,'Withhold uncertain evidence');strict.type='checkbox';
   function invalidate(){
     lastPlan=null;
     result.replaceChildren(el('p','Compile again to inspect the revised task.'));
   }
   f.addEventListener('input',invalidate);
   strict.addEventListener('change',invalidate);
   if(!data.lexical){
     const suggestions=el('div');
     a.append(action('Suggest topics locally',async()=>{
       suggestions.replaceChildren();
       const reply=await api({action:'topics',query:f.elements.query.value});
       suggestions.append(el('p',reply.topics.length?'Choose a scope, then compile again. Similarity does not confirm a match.':'No current claims available.'));
       for(const t of reply.topics)suggestions.append(button(t.topic+' · #'+t.id+' · '+t.cosine,()=>{f.elements.scope.value=t.topic;invalidate();f.elements.scope.focus()}));
       if(reply.limited)suggestions.append(el('p','Only the newest 128 claims were considered.'));
     }),suggestions);
   }
   if(lastPlan)show(lastPlan);
   items(group(left,'Current decisions'),rows.filter(r=>r.kind==='decision'),'No decisions recorded.');
 }
 if(section==='Rules'){
   const a=group(left,'Check a proposed action','Advisory only. Use a relative path, dependency name or decision topic.');
   const output=group(right,'Review','This check cannot intercept actions.');
   form(a,'Check action',['operation','target'],{operation:'write'},async d=>{
      const result=await api({action:'guard',...d});
      output.replaceChildren(el('h2',result.review_required?'Review required':'No matching warning'));
      for(const w of result.warnings)line(output,w.id?'#'+w.id:'Built-in check',w.message+' '+(w.evidence||''));
      for(const r of result.rules)line(output,'#'+r.id+' · '+r.topic,r.body);
   },{operation:['read','write','delete','install','import','decision','publish','run']});
   items(group(left,'Unresolved records'),state.rows.filter(r=>['conflict','stale'].includes(r.status)),'No unresolved records shown.');
 }
 if(section==='Memory'){
   const a=group(left,'Record or correct','A correction needs the current ID, same kind and topic. New tasks default to seven days.');
   if(manage){
     form(a,'Save memory',['kind','topic','body','correct'],{kind:'task'},d=>change({action:'save',...d,ttl:ttl(),correct:d.correct?Number(d.correct):null}),{kind:['task','decision','requirement','constraint','instruction','architecture','failure','completed','preference','question']});
     form(a,'Delete memory',['id'],{},d=>{if(confirm('Permanently delete memory #'+d.id+' and purge expired records?'))return change({action:'forget',id:Number(d.id)})});
   }
   items(group(right,'Decision timeline'),state.rows.filter(r=>['decision','requirement','architecture'].includes(r.kind)),'No decision history.');
 }
 if(section==='Handoff'){
   const h=data.latest.handoff;
   const a=group(left,'Pass the work on','Fill each field. Use “none” for empty entries. Import fills this form for review.');
   if(manage){
     const f=form(a,'Save handoff',handoffFields,{},record=>change({action:'handoff',record,ttl:ttl()}));
     const file=field(a,'Import handoff JSON');file.type='file';file.accept='.json';
     file.onchange=()=>run(file,async()=>{
       const blob=file.files[0];if(!blob||blob.size>8192)throw Error('Choose a JSON handoff under 8 KiB.');
       const obj=JSON.parse(await blob.text());
       if(!obj||handoffFields.some(k=>typeof obj[k]!=='string'||obj[k].length>1000))throw Error('Missing or invalid handoff fields.');
       for(const k of handoffFields)f.elements.namedItem(k).value=obj[k];
       $('message').textContent='Review imported data before saving.';
     });
   }
   const b=group(right,'Latest handoff',h?'Session '+data.latest.session+' · '+data.latest.source:'No saved handoff.');
   if(h){
     for(const k of handoffFields)line(b,k,h[k]);
     b.append(action('Export plaintext JSON',()=>download(h)));
   }
 }
 if(section==='Outcomes'){
   const a=group(left,'Report an outcome','Optional local feedback. Use comma-separated evidence IDs. Leave unused lists empty. No automatic ranking changes.');
   const lists=['selected','used','unnecessary','incorrect'];
   if(manage)form(a,'Save outcome',['task','outcome','tests',...lists,'missing','conflicts','corrections'],{task:lastPlan?.query,outcome:'partial',selected:lastPlan?.ids.join(', '),missing:'none',conflicts:'none',corrections:'none'},record=>{
     for(const k of lists)record[k]=record[k].trim()?record[k].split(',').map(Number):[];
     return change({action:'outcome',record,ttl:ttl()});
   },{outcome:['partial','success','failed']});
   items(group(right,'Recorded outcomes'),rows.filter(r=>r.kind==='outcome'),'No feedback recorded.');
 }
 if(section==='Settings'){
   const a=group(left,'Tab defaults','Retention in days applies to new memories and events here. Leave blank for standard retention.');
   form(a,'Apply settings',['budget','bytes','days'],{budget:ceiling,bytes:byteCap,days:lifetime},d=>{
     const valid=(n,max,min)=>Number.isInteger(+n)&&+n>=min&&+n<=max;
     if(!valid(d.budget,32768,32)||!valid(d.bytes,131072,32)||(d.days&&!valid(d.days,3650,1)))throw Error('Check budgets (32–32768 units, 32–131072 bytes) and days (1–3650).');
     ceiling=+d.budget;byteCap=+d.bytes;lifetime=d.days;$('message').textContent='Applied in this tab.';
   });
   if(manage)a.append(action('Purge expired records',()=>{if(confirm('Permanently purge expired records?'))return change({action:'compact'})}));
   const b=group(right,'Local connections','SQLite integrity · '+state.status.integrity);
   line(b,'Fieldbook',manage?'Editing enabled':'Read only');
   line(b,'Retrieval',data.lexical?'Lexical only':'Local automatic selection');
   line(b,'MCP · separate process','Launch splicairn --root PATH mcp for read access. Client connection status is unavailable here.');
 }
 }catch(e){panel.replaceChildren(el('p',e.message),button('Retry',()=>page(7)))}
}
