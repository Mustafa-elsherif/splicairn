'use strict';
const views={home,projects:projectPage,memory,brief:briefPage,agents,studio,graph,sessions,activity,analytics,settings};
const kindIcon=k=>({instruction:'rule',constraint:'rule',task:'task',decision:'decision',code:'code',handoff:'send',checkpoint:'sessions',outcome:'analytics',failure:'alert',completed:'ok',requirement:'rule'}[k]||'file');
const tone=k=>['instruction','constraint','decision','code'].includes(k)?'blue':k==='task'?'amber':'';
const record=r=>row(kindIcon(r.kind),raw(r.topic),raw(r.body),()=>inspect(r),badge(local(r.status),['conflict','stale'].includes(r.status)?'warn':''),tone(r.kind));
const records=(rows,key)=>list(rows.map(record),key);
const cols=(left,right,even=false)=>div('columns'+(even?' even':''),div('',left),div('railGroup',right));
const actions=(...items)=>flex(...items.filter(Boolean));
function hero(children){
 const art=h('img','art');art.src='layers.svg';art.alt='';
 return div('hero',art,stack(...children));
}
function addProject(){
 const cmd='python -m splicairn workspace --manage --no-browser --project "D:\\Projects\\YourProject"';
 const choose=act('choose',async()=>{
  try{
   const result=await api('choose',{language:lang});
   if(!result.key)return;
   projects=(await api('projects')).projects;
   await switchProject(projects.find(p=>p.key===result.key))
  }catch{notify(t('pickerError'),true)}
 },'projects','primary');
 dialog('add',stack(picker&&para(t('pickerHelp')),picker&&choose,h('h3','',t('authorize')),para(t('grant')),h('pre','',cmd),copyBtn(cmd),div('note',t('boundary'))))
}
function projectPage(){
 const candidates=projects.filter(p=>!p.sample),sample=projects.find(p=>p.sample);
 const choose=p=>row('projects',raw(p.name),code(p.path),()=>switchProject(p),p.opened&&p!==current?small(when(p.opened)):null,'blue');
 const recent=candidates.filter(p=>p.opened),fresh=candidates.filter(p=>!p.opened);
 const selection=div('',recent.length&&recent.length>0?section('recent',list(recent.map(choose))):null,
 fresh.length?section('allowed',list(fresh.map(choose))):null,
 !candidates.length&&empty('emptyProjects'));
 const buttons=actions(!demo&&act('add',addProject,'plus','primary'),sample&&act('try',()=>switchProject(sample),'play'));
 if(!current){
  page.append(div('welcome',hero([flex(icon('local'),small(t('local'))),h('h1','',t('welcome')),para(t('welcomeText')),buttons]),
   cols(selection,section('privacy',stack(para(t('boundary')),sample&&para(t('sampleInfo')))))));
  return;
 }
 page.append(head('projects',buttons),cols([selection,sample&&section('sample',list([choose(sample)]))],
 section('inspect',stack(h('h3','',raw(current.name)),code(current.path),para(t('privacyDetail')),!demo&&act('preview',inspectFiles,'file')))));
 if(!demo&&info.inventory.length)page.append(inventory());
}
async function inspectFiles(){
 const r=await api('preview');
 dialog('preview',stack(code(current.path),para(t('previewDetail')),pair('eligible',r.count),pair('bytes',r.bytes),
 h('pre','',r.paths.join('\n')||t('empty')),r.count>50&&para(t('partial')),para(t('privacyDetail')),
 writable()&&act('index',()=>mutate('refresh',{},'home'),'refresh','primary')));
}
function inventory(){
 const rows=info.inventory;
 const likely=rows.filter(r=>/(^|\/)(main|index|app|server|manage|__main__)\.[a-z]+$/i.test(r.path));
 const deps=rows.filter(r=>r.dependencies.length);
 const frameworks=deps.map(r=>({...r,dependencies:r.dependencies.filter(d=>/^(flask|django|fastapi|react|vue|svelte|next|express|angular|spring|axum|rocket|nuxt|vite)$/i.test(d))})).filter(r=>r.dependencies.length);
 const render=group=>list(group.map(r=>row('file',code(r.path),r.dependencies.length?code(r.dependencies.join(', ')):local(r.role)+' · '+r.symbols+' '+t('symbols'))));
 const query=input('search'),slot=div('');
 function show(){slot.replaceChildren(render(rows.filter(r=>r.path.toLowerCase().includes(query.value.toLowerCase()))))}
 query.placeholder=t('search');query.oninput=show;show();
 return cols(section('inventory',stack(query,info.total>rows.length&&para(t('partial')),slot),null,info.total),[
  section('modules',para([...new Set(rows.map(r=>r.area))].join(' · '))),section('entries',stack(para(t('inference')),render(likely))),
  section('frameworks',render(frameworks)),section('dependencies',render(deps)),section('tests',render(rows.filter(r=>r.role==='test')))]);
}
function distribution(counts){
 const items=Object.entries(counts||{});if(!items.length)return empty();
 const bar=div('bar'),summary=stack(bar);
 for(const [i,[name,n]] of items.entries()){
  const seg=h('span','');seg.style.flexGrow=n;bar.append(seg);
  summary.append(div('legend',h('span','dot key'+i%4),raw(local(name)),small(n)));
 }
 return summary;
}
function changes(n=30){
 return list(info.recent.slice(0,n).map(c=>row(c.operation==='added'?'plus':c.operation==='removed'?'delete':'edit',code(c.path),t(c.operation),null,h('time','',when(c.created)),c.operation==='added'?'green':'')),'emptyChanges')
}
const sources={'git history':'fromCommits','decision records':'fromDecisions','agent files':'fromAgentFiles','code comments':'fromComments'};
const sourceKey=s=>s.queue!=='proposal'?'inferred':sources[s.origin]||'fromSession';
async function acceptSource(origin){
 const r=await api('source_preview',{origin}),ids=r.items.map(i=>i.id);
 dialog('acceptSource',stack(badge(t(sources[origin]),'warn'),para(t('acceptSourceAsk')),
   list(r.items.map(i=>row(kindIcon(i.kind),raw(i.topic),raw(i.body),null,i.reference&&small(raw(i.reference)),tone(i.kind))),'noReview'),
   ids.length>0&&actions(act('cancel',dismiss),act('acceptAll',()=>mutate('accept_all',{origin,ids}),'ok','primary'))));
}
function reviewBox(){
 return section('review',info.pending.length?stack(para(t('reviewHelp')),list(info.pending.map(s=>row(kindIcon(s.kind),raw(s.topic),raw(s.body),()=>dialog('review',stack(
   flex(badge(local(s.kind)),badge(t(sourceKey(s)),'warn')),h('p','content',raw(s.body)),
   ...(s.queue==='proposal'?[s.quote&&pair('quoted',h('p','content',raw(s.quote))),s.reference&&small(raw(s.reference))]:[code(s.path+':'+s.line)]),small(when(s.created)),para(t('approveAsk')),
   writable()&&actions(act('approve',()=>mutate('review',{id:s.id,approve:true,queue:s.queue}),'ok','primary'),act('reject',()=>mutate('review',{id:s.id,approve:false,queue:s.queue}),'close'),
     s.queue==='proposal'&&sources[s.origin]&&act('acceptSource',()=>acceptSource(s.origin),'task')))),null,'amber')))):stack(empty('noReview'),para(t('reviewTip')),code('Decision[delivery]: Use stable IDs.')),null,info.pending.length);
}
function taskList(){
 const tasks=related('task');
 return section('tasks',list(tasks.map(r=>row('task',raw(r.topic),raw(r.body),()=>inspect(r),null,'amber')),'noTasks'),writable()&&act('newTask',()=>editMemory(null,'task'),'plus','link'),tasks.length)
}
function resumeData(){
 if(info.latest?.handoff)return info.latest;
 const r=related('checkpoint')[0];if(!r)return null;
 const [done,pending]=r.body.replace(/^Completed: /,'').split('\nPending: ');
 return {...r,handoff:{completed:done,pending:pending||r.topic,next:pending||r.topic}};
}
function prepare(query=''){packet=null;sessionDraft=query;go('studio');if(query)return compilePlan()}
function resume(item=resumeData()){
 const d=item.handoff;
 dialog('resume',stack(small(when(item.created)),...Object.entries(d).map(([k,v])=>div('part',small(local(k)),raw(v))),para(t('trust')),act('prepare',()=>prepare(d.objective||d.next),'studio','primary')))
}
function home(){
 if(demo)page.append(div('note',t('demoInfo')));
 const last=resumeData(),tasks=related('task'),unindexed=!info.refreshed&&!data.status.files&&!demo;
 const rules=related('constraint','instruction'),decisions=related('decision','architecture');
 const focus=last?.handoff.next||tasks[0]?.body||decisions[0]?.body;
 const query=decisions[0]?.topic||tasks[0]?.topic||info.inventory[0]?.path||'';
 page.append(head('overview',current.sample&&badge(t('sample')),!manage&&badge(t('readOnly')),
 !demo&&writable()&&act('refresh',()=>unindexed?inspectFiles():mutate('refresh'),'refresh'),!unindexed&&act('prepare',()=>prepare(query),'studio','primary')));
 page.append(hero(unindexed?[small(t('local')),h('h2','',t('newProject')),para(t('startText')),actions(act('preview',inspectFiles,'file','primary'))]:
 [flex(icon('sessions'),small(last?t('nextUp'):t('workspace')),last&&small(when(last.created))),h('h2','',raw(focus||t('prepare'))),
 para(raw(last?.handoff.completed||t('planIntro'))),
 actions(last?act('resume',()=>resume(),'play','primary'):act('prepare',()=>prepare(query),'studio','primary'),act('agents',()=>go('agents'),'agents','ghost'))]));
 const problems=issues();
 if(problems.length)page.append(section('conflicts',records(problems.slice(0,3)),null,problems.length));
 const structure=stack(pair('files',data.status.files),distribution(info.languages),!demo&&pair('last',when(info.refreshed)),!demo&&act('inventory',()=>go('projects'),'projects','link'));
 page.append(cols([info.pending.length?reviewBox():null,taskList(),section('history',records(decisions.slice(0,4)),act('seeAll',()=>{filter='decision';lastSearch='';go('memory')},'arrow','link')),
 section('changes',changes(5),act('activity',()=>go('activity'),'activity','link'))],
 [section('structure',structure),section('rules',records(rules.slice(0,6)),null,rules.length),!info.pending.length&&!demo&&reviewBox()]));
}
const editable=['decision','task','instruction','constraint','preference','requirement','failure','question','architecture','completed'];
function editMemory(r,kind='decision'){
 const topic=input('topic',r?.topic),body=input('body',r?.body,true);
 topic.readOnly=!!r;topic.maxLength=160;
 const type=select('kind',editable,r?.kind||kind);type.disabled=!!r;
 dialog(r?'edit':'newMemory',form([label('kind',type),label('topic',topic),label('body',body)],'save',d=>{
  requireText(d.topic,d.body);return mutate('save',{...d,kind:type.value,correct:r?.id??null,ttl:ttl()})
 }));
}
const ttl=()=>expiry?Number(expiry)*86400:null;
function inspect(r){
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
let results=null;
async function searchRecords(){
 const term=$('term');if(!term)return;
 lastSearch=term.value.trim();const key=current.key;
 const outlet=$('matches');outlet.replaceChildren(empty('loading'));
 try{
 const response=lastSearch?await api('search',{q:lastSearch,budget:4096,mode:$('mode').value,strict:$('strict').checked,compact:$('compact').checked}):null;
 if(!outlet.isConnected||key!==current.key)return;
 results=response;renderMatches()
 }catch(e){outlet.replaceChildren(empty('failed'));throw e}
}
function renderMatches(){
 const rows=(results?.hits||data.rows).filter(r=>!filter||[r.kind,r.status].includes(filter));
 const outlet=$('matches');outlet.replaceChildren(records(rows,'noResults'));
 if(results?.context)outlet.prepend(div('sheet',stack(para(t('trust')),h('pre','',results.context.text),copyBtn(results.context.text),demo?small(t('demoInfo')):small(results.elapsed_ms+' ms'))))
}
function memory(){
 results=null;
 const q=input('search',lastSearch);q.id='term';q.placeholder=t('allSearch');
 const filterBy=select('kind',[['',t('all')],...new Set(data.rows.flatMap(r=>[r.kind,r.status]))],filter,v=>{filter=v;renderMatches()});
 const modes=select('mode',info.lexical?['lexical']:['lexical','full','adaptive','dense'],'lexical');modes.id='mode';
 const strict=check('strict',false),compact=check('compact',false);strict.querySelector('input').id='strict';compact.querySelector('input').id='compact';
 const more=h('details','',h('summary','',t('advanced')),flex(modes,strict,compact));
 const matches=div('');matches.id='matches';
 const f=form([div('searchline',q,filterBy)],'search',searchRecords,'search');f.className='find';
 page.append(head('memory',writable()&&act('newMemory',()=>editMemory(null),'plus','primary')),
 cols([stack(f,more,data.status.partial&&para(t('partial')),matches)],[reviewBox(),section('history',records(data.rows.filter(r=>r.kind==='decision').slice(0,12)))]));
 renderMatches();if(lastSearch)run(searchRecords)
}

const reasons={'mandatory project rule':'mandatory','topic match':'match','symbol or path':'path','task state':'state','matching terms':'terms','activity only':'activity','outside topic':'scopeMiss','uncertain relevance':'uncertain','selection limit':'limit','withheld for review':'withheld'};
function warning(s){
 for(const [prefix,k] of [['Candidate','limited'],['Multiple','ambiguous'],['No unique','broad'],['Inspect','historyHint'],['No reliable','insufficient'],['Evidence','omitted'],['Additional','omitted'],['Some task','uncovered'],['No single','single']])if(s.startsWith(prefix))return t(k);
 return t('reviewIssue')
}
function showPacket(p){
 const body=stack(flex(badge(p.topic?raw(p.topic):t('all')),small(p.bytes+' '+t('bytes')),p.tokens!=null&&small(p.tokens+' '+t('tokens'))));
 const warnings=[...new Set(p.warnings.map(warning))];
 if(p.learning?.requested)body.append(div('note',t(p.learning.reordered.length?'learnUsed':'learnNone')));
 if(p.abstained)warnings.push(t('abstained'));
 if(warnings.length)body.append(div('note warn',warnings.join(' ')));
 if(p.missing.length)body.append(pair('missing',raw(p.missing.join(', '))));
 body.append(para(t('trust')));
 if(p.text)body.append(h('pre','',p.text),actions(copyBtn([t('trust'),...warnings,p.text].join('\n'),'copyPacket'),writable()&&!p.learning?.reordered.length&&act('feedback',()=>report(p),'analytics')));
 const citation=c=>row(kindIcon(c.kind),raw(c.topic),flex(t(reasons[c.reason]||'terms'),code(c.anchor||c.source)),async()=>inspect(await api('inspect',{id:c.id})));
 body.append(section('reasons',list(p.citations.map(citation)),null,p.citations.length));
 if(p.excluded.length){
  const hidden=p.excluded.map(([id,why])=>row('file',raw(data.rows.find(r=>r.id===id)?.topic||t('details')),local(reasons[why]||why),async()=>inspect(await api('inspect',{id}))));
  body.append(h('details','',h('summary','',t('excluded')+' ('+hidden.length+')'),list(hidden)))
 }
 if(p.recent?.length)body.append(section('changes',list(p.recent.map(c=>row('file',code(c.path),local(c.operation))))));
 $('output').replaceChildren(body)
}
let planTicket=0;
async function compilePlan(){
 const f=$('brief');if(!f)return;
 const d=Object.fromEntries(new FormData(f));requireText(d.query);
 const ticket=++planTicket;sessionDraft=d.query;packet=null;$('output').replaceChildren(empty('loading'));
 try{
  const result=await api('plan',{query:d.query,scope:d.scope.trim(),budget:Number(d.budget),bytes:Number(d.bytes),strict:!!d.strict,learning:!!d.learning});
  if(!f.isConnected||ticket!==planTicket)return;
  packet=result;showPacket(packet);if(innerWidth<=900)$('output').parentElement.scrollIntoView({block:'start'})
 }catch(e){if(f.isConnected&&ticket===planTicket)$('output').replaceChildren(empty(errorKey(e.message)));throw e}
}
function studio(){
 const q=input('query',sessionDraft||'',true);q.placeholder=t('planIntro');
 const scope=input('scope');scope.maxLength=160;
 const output=div('');output.id='output';
 const more=h('details','',h('summary','',t('advanced')),stack(div('grid',label('budget',input('budget','1024')),label('bytes',input('bytes','8192'))),!demo&&check('learning',false),!demo&&small(t('learnHelp'))));
 const brief=form([label('query',q),label('scope',scope),check('strict',false),more],'prepare',compilePlan,'studio');brief.id='brief';
 brief.oninput=()=>{planTicket++;sessionDraft=q.value;packet=null;output.replaceChildren(para(t('planIntro')))};
 const suggestions=stack();
 if(!info.lexical)suggestions.append(act('suggest',async()=>{
  requireText(q.value);
  const r=await api('topics',{query:q.value});
  const items=r.topics.map(x=>btn(x.topic,()=>{scope.value=x.topic;brief.oninput();scope.focus()},'decision'));
  suggestions.replaceChildren(para(t('suggestHelp')),items.length?flex(...items):empty(),r.limited?small(t('partial')):'')
 },'memory'));
 page.append(head('studio',!demo&&act('guard',guardForm,'rule')),cols([stack(brief,suggestions),section('decisions',list(related('decision').slice(0,7).map(r=>row('decision',raw(r.topic),null,()=>prepare(r.topic)))))],section('packet',output),true));
 if(packet)showPacket(packet);else output.append(empty('planIntro'))
}
function guardForm(){
 const result=stack();
 dialog('guard',stack(para(t('advisory')),form([label('operation',select('operation',['read','write','install','import','decision','publish','delete','run'],'write')),label('target',input('target'))],'guard',async d=>{
  requireText(d.target);
  const r=await api('guard',d);
  result.replaceChildren(...(r.warnings.length?r.warnings.map(w=>div('note warn',t(w.message.startsWith('Risky')?'risky':w.message.startsWith('Sensitive')||w.message.startsWith('Outside')?'unsafe':w.message.startsWith('Proposed')?'violation':'reviewIssue'),w.evidence&&h('p','content',raw(w.evidence)))):[para(t('clear'))]),...r.rules.map(x=>row('rule',raw(x.topic),raw(x.body))))
 },'rule'),result))
}
function report(p){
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
const handoffFields=['objective','completed','pending','decisions','files','tests','failures','constraints','next'];
function handoffForm(){
 const initial={objective:packet?.query||'',decisions:related('decision').slice(0,3).map(r=>r.topic).join(', '),pending:related('task').slice(0,4).map(r=>r.body).join('\n'),constraints:related('instruction','constraint').slice(0,4).map(r=>r.body).join('\n')};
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
function exportReport(d){
 const a=h('a','');a.download='splicairn-handoff.json';a.href=URL.createObjectURL(new Blob([JSON.stringify(d,null,2)],{type:'application/json'}));a.click();setTimeout(()=>URL.revokeObjectURL(a.href),3000)
}
function sessions(){
 const last=resumeData();
 const names=[...new Set(data.rows.map(r=>r.session))],slot=div('');
 function show(name){slot.replaceChildren(records(data.rows.filter(r=>!name||r.session===name)))}
 show('');
 page.append(head('sessions',writable()&&act('newHandoff',handoffForm,'plus','primary')),
 cols(section('recentSessions',slot,select('session',[['',t('all')],...names.map(s=>[s,s])],'',show)),
 section('handoff',last?stack(para(t('sessionHelp')),act('resume',()=>resume(last),'play','primary'),...Object.entries(last.handoff).map(([k,v])=>div('part',small(local(k)),raw(v))),info.latest?.handoff&&act('export',()=>exportReport(info.latest.handoff),'download')):empty('sessionHelp'))))
}
function activity(){
 page.append(head('activity',writable()&&act('refresh',()=>mutate('refresh'),'refresh')),cols([reviewBox(),section('changes',changes())],[section('conflicts',records(issues())),section('completed',records(related('completed'))),section('newMemory',records(data.rows.filter(r=>r.kind!=='code').slice(0,12)))]))
}
function analytics(){
 const kinds={},pending={},sessions={};
 for(const r of data.rows){if(r.kind!=='code')kinds[r.kind]=(kinds[r.kind]||0)+1;if(r.session&&r.kind!=='code')sessions[r.session]=(sessions[r.session]||0)+1}
 for(const s of info.pending)pending[s.kind]=(pending[s.kind]||0)+1;
 const affected=issues().filter(r=>['decision','architecture','constraint','instruction'].includes(r.kind));
 const active=Object.fromEntries(Object.entries(sessions).sort((a,b)=>b[1]-a[1]).slice(0,6));
 page.append(head('analytics'),cols([section('stats',stack(para(t('ownData')),distribution(kinds))),section('review',distribution(pending),null,info.pending.length)],[section('affected',records(affected),null,affected.length),section('sessionActivity',distribution(active),null,Object.keys(sessions).length)]))
}
function neighbors(center,links,nodes,selectNode){
 const others=[...new Set(links.map(([a,b])=>a===center.id?b:a))].slice(0,6).map(i=>nodes.get(i)).filter(Boolean);
 const map=div('map');
 if(!others.length)return null;
 const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');svg.setAttribute('viewBox','0 0 360 235');svg.setAttribute('aria-hidden','true');
 map.append(svg);
 function node(n,x,y,cls){
  const b=btn('',()=>selectNode(n),null,cls);b.append(raw(n.name,'clip'));b.title=n.name;
  b.style.left=x/3.6+'%';b.style.top=y/2.35+'%';map.append(b);
 }
 others.forEach((n,i)=>{
  const angle=Math.PI*2*i/others.length-Math.PI/2;
  const x=180+123*Math.sin(angle),y=117+92*Math.cos(angle);
  const edge=document.createElementNS(svg.namespaceURI,'line');
  for(const [k,v] of Object.entries({x1:180,y1:117,x2:x,y2:y,stroke:'currentColor'}))edge.setAttribute(k,v);
  svg.append(edge);node(n,x,y,'');
 });
 node(center,180,117,'primary');return map;
}
function graph(){
 const nodes=new Map(data.graph.nodes.map(n=>[n.id,n])),edges=data.graph.edges;
 const roles={'bound to':'bound','belongs to':'belongs','import candidate':'imports','call candidate':'calls','imported call':'calls'};
 const left=div('list'),right=stack(),filter=input('search');filter.placeholder=t('search');
 function drawNode(n){
  const links=edges.filter(([a,b])=>a===n.id||b===n.id);
  right.replaceChildren(div('sheet',stack(flex(icon('graph'),raw(n.name)),small(local(n.kind)),typeof n.id==='number'?act('details',async()=>inspect(await api('inspect',{id:n.id})),'file'):'')));
  const map=neighbors(n,links,nodes,drawNode);if(map)right.append(map);
  const group=links.map(([a,b,role])=>{
    const other=nodes.get(a===n.id?b:a);
    return other&&row(kindIcon(other.kind),raw(other.name),local(roles[role]||role),()=>drawNode(other),icon('arrow',15),'blue')
  }).filter(Boolean);
  right.append(section('relations',div('branches',list(group.slice(0,60))),null,group.length),group.length>60?small(t('partial')):'');
 }
 function show(){
  const selected=[...nodes.values()].filter(n=>n.name.toLowerCase().includes(filter.value.toLowerCase())).slice(0,80);
  left.replaceChildren(...selected.map(n=>row(kindIcon(n.kind),raw(n.name),local(n.kind),()=>{drawNode(n);if(innerWidth<=900)right.scrollIntoView()})));
  if(!selected.length)left.append(empty('noResults'))
 }
 filter.oninput=show;show();if(nodes.size)drawNode(nodes.get(edges[0]?.[0])||nodes.values().next().value);
 page.append(head('graph'),cols(stack(para(t('graphHint')),filter,left),right,true))
}

async function agentPanel(slot){
 const settings=await api('agents');
 const choices=[...Object.keys(settings.hosts),t('generic')];
 const client=select('client',choices,choices[0],show);
 const events=check('allowEvents',false,show),checkpoint=check('allowCheck',false,show);
 const out=stack(),tools=stack();
 const flags=()=>({events:events.querySelector('input').checked,checkpoint:checkpoint.querySelector('input').checked});
 async function show(){
  const config=(await api('agents',flags())).config;
  const key=client.value;
  const cfg=key==='Codex'?[
   '[mcp_servers.splicairn]','command = '+JSON.stringify(config.command),'args = '+JSON.stringify(config.args),'',
   '[mcp_servers.splicairn.env]',...Object.entries(config.env).map(([k,v])=>k+' = '+JSON.stringify(v))
  ].join('\n'):JSON.stringify({[key==='VS Code'?'servers':'mcpServers']:{splicairn:config}},null,2);
  out.replaceChildren(pair('client',settings.hosts[key]?badge(t('available')):badge(t('untested'))),para(t('genericHint')),h('pre','',cfg),copyBtn(cfg),para(t('configHint')));
  tools.replaceChildren()
 }
 slot.replaceChildren(cols(stack(para(t('agentIntro')),label('client',client),section('permissions',stack(para(t('permissionHint')),events,checkpoint)),
 act('diagnose',async()=>{
   tools.replaceChildren(empty('loading'));
   try{
    const r=await api('diagnose',flags());
    tools.replaceChildren(flex(icon('ok'),badge(t('verified'),'ok')),section('tools',stack(...r.tools.map(name=>code(name)))))
   }catch{tools.replaceChildren(empty('blocked'))}
 },'activity','primary'),tools),section('config',out),true));
 await show()
}
function agents(){
 const slot=stack();page.append(head('agents'),slot);
 if(demo)slot.append(para(t('demoInfo')),para(t('agentIntro')),h('pre','','python -m splicairn --root Dispatch --lexical mcp'));
 else{slot.append(empty('loading'));run(()=>agentPanel(slot))}
}
const briefStates={off:'briefOff',synced:'briefSynced',stale:'briefStale',missing:'briefMissing',damaged:'briefDamaged'};
function briefPage(){
 const slot=stack();page.append(head('brief'),slot);
 if(demo){slot.append(para(t('demoInfo')),para(t('briefIntro')),h('pre','','python -m splicairn --root Dispatch brief sync --target agents'));return}
 slot.append(empty('loading'));run(async()=>briefPanel(slot,await api('brief')));
}
function briefPanel(slot,b){
 const can=writable(),picked=new Set(b.targets.filter(x=>x.state!=='off').map(x=>x.name));
 if(!picked.size)['claude','agents'].forEach(n=>picked.add(n));
 const again=async(key='saved')=>{dismiss();briefPanel(slot,await api('brief'));notify(t(key))};
 const edit=async args=>{await api('brief_edit',args);await again()};
 const chosen=()=>{const names=b.targets.map(x=>x.name).filter(n=>picked.has(n));if(!names.length)throw Error('briefPick');return names};
 const fix=l=>dialog('briefEdit',form([small(raw(l.original||l.text)),label('briefText',input('briefText',l.text,true))],'save',d=>{requireText(d.briefText);return edit({op:'edit',id:l.key,value:d.briefText})}));
 const line=l=>div('part briefLine'+(l.hidden?' off':''),raw(l.text),l.cite&&small(raw(l.cite)),flex(
  l.pinned&&badge(t('briefPinned'),'ok'),l.hidden&&badge(t('briefHidden'),'warn'),l.edited&&badge(t('briefEdited')),l.added&&badge(t('briefAdded')),
  can&&div('grow'),
  can&&tool(l.pinned?'briefUnpin':'briefPin',()=>edit({op:l.pinned?'unpin':'pin',id:l.key}),'pin'),
  can&&tool(l.hidden?'briefShow':'briefHide',()=>edit({op:l.hidden?'unhide':'hide',id:l.key}),l.hidden?'show':'hide'),
  can&&tool('briefEdit',()=>fix(l),'edit'),
  can&&(l.edited||l.added||l.pinned||l.hidden)&&tool('briefReset',()=>edit({op:'reset',id:l.key}),'refresh')));
 const sections=b.sections.map(s=>section(s.name,list(s.lines.map(line),'briefNone'),null,s.lines.filter(l=>!l.hidden).length));
 async function review(remove){
  const names=chosen(),r=await api('brief_preview',{targets:names,remove});
  const files=r.diffs.map(d=>div('part',flex(code(d.rel),badge(t(d.changed?'briefChanges':'briefSame'),d.changed?'warn':'ok')),d.changed&&h('pre','',d.diff)));
  dialog(remove?'briefRemove':'briefPreview',stack(...files,para(t(remove?'briefRemoveHelp':can?'briefWriteHelp':'briefReadOnly')),
   can?flex(act('cancel',dismiss),act(remove?'briefRemove':'briefWrite',async()=>{
    const s=await api('brief_sync',{targets:names,remove});await again(s.changed?(remove?'briefRemoved':'briefWritten'):'briefCurrent')
   },remove?'delete':'download',remove?'bad':'primary')):act('cancel',dismiss)));
 }
 const pick=x=>{
  const c=h('input','');c.type='checkbox';c.checked=picked.has(x.name);c.name='target';c.value=x.name;
  c.onchange=()=>{if(c.checked)picked.add(x.name);else picked.delete(x.name)};
  return h('label','flex briefTarget',c,code(x.path),div('grow'),badge(t(briefStates[x.state]||'briefDamaged'),x.state==='synced'?'ok':x.state==='off'?'':'warn'));
 };
 const add=can&&form([label('briefSection',select('briefSection',b.sections.map(s=>s.name),'conventions')),label('briefText',input('briefText','',true))],'briefAdd',d=>{
  requireText(d.briefText);return edit({op:'add',section:d.briefSection,value:d.briefText})
 },'plus');
 const files=stack(para(t('briefTargets')),...b.targets.map(pick),actions(act(can?'briefReview':'briefPreview',()=>review(false),'file','primary'),
  can&&b.targets.some(x=>x.state!=='off')&&act('briefRemove',()=>review(true),'delete','bad')));
 slot.replaceChildren(para(t('briefIntro')),cols(sections,[section('briefFiles',files),add&&section('briefAdd',add)]));
}
function settings(){
 const choices=stack(label('language',select('language',[['en','English'],['ar','العربية']],lang,v=>{lang=v;rememberPref('language',v);applyLocale();packet=null;draw()})),label('theme',select('theme',['system','light','dark'],theme,setTheme)));
 const privacy=stack(para(t(demo?'demoInfo':'privacyDetail')),check('mask',document.body.classList.contains('blur'),v=>document.body.classList.toggle('blur',v)));
 if(writable()){
  privacy.append(check('monitor',!!monitor,monitoring),small(t('monitorInfo')),
  form([label('retention',input('retention',expiry))],'save',d=>{
   if(d.retention&&(!Number.isInteger(+d.retention)||+d.retention<1||+d.retention>3650))throw Error('invalid');
   expiry=d.retention;notify(t('saved'))
  }),actions(act('verify',()=>mutate('verify'),'refresh'),act('purge',()=>ask('purgeAsk',()=>mutate('compact')),'delete','bad')))
 }
 const diag=current?section('diagnostics',stack(pair('integrity',code(data.status.integrity)),pair('mode',t(info.lexical?'lexical':'full')),pair('last',when(info.refreshed)),code(current.path))):null;
 page.append(head('settings'),cols([section('theme',choices),diag],section('privacy',privacy),true));
}
let sampleData;
async function demoApi(action,args){
 const p={key:'sample',name:'Dispatch',path:'Dispatch',sample:true};
 if(action==='projects')return {projects:[p],default:'sample',manage:false};
 if(action==='open')return {};
 if(action==='overview')return {recent:[],pending:[],inventory:[],latest:{},languages:{python:2},lexical:true};
 if(action==='load'){sampleData=await (await fetch('sample.json')).json();return sampleData}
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
