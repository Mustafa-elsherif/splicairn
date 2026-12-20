// Home: the daily cockpit.
import {t,when} from './locale.js';
import {icon} from './icons.js';
import {ui} from './state.js';
import {act,badge,code,copyBtn,demo,dialog,div,empty,flex,h,head,list,local,modal,page,pair,para,raw,row,run,section,small,stack} from './ui.js';
import {api,cockpit,current,data,go,info,issues,manage,mutate,related,writable} from './app.js';
import {acceptSource,actions,changes,cols,distribution,hero,kindIcon,records,sourceKey,sources} from './parts.js';
import {inspectFiles} from './projects.js';
import {editMemory,inspect} from './memory.js';
import {compilePlan,packetText} from './studio.js';
import {briefStates} from './brief.js';
import {askBox} from './ask.js';
const names={'claude-code':'Claude Code',codex:'Codex',cursor:'Cursor',copilot:'GitHub Copilot',gemini:'Gemini CLI'};
const states={pending:'awaiting',accepted:'acceptedState',rejected:'dismissedState',dismissed:'dismissedState'};
const briefTone=s=>s==='synced'?'ok':['stale','missing','damaged'].includes(s)?'warn':'';
const mark=(ok,text)=>badge([icon(ok?'ok':'close',13),text],ok?'ok':'');
const plain=e=>!(e.ctrlKey||e.metaKey||e.altKey)&&!e.target.closest?.('input,textarea,select');
const keys=()=>div('keys',h('kbd','','A'),small(t('approve')),h('kbd','','R'),small(t('reject')));
export function defaultQuery(){
 const decisions=related('decision','architecture'),tasks=related('task');
 return decisions[0]?.topic||tasks[0]?.topic||info.inventory[0]?.path||'';
}
async function decide(s,approve){
 await mutate('review',{id:s.id,approve,queue:s.queue});
 document.querySelector('#page [data-review]')?.focus();
}
function reviewKeys(s,e,b=null){
 if(!writable()||!plain(e)||!['KeyA','KeyR'].includes(e.code))return;
 e.preventDefault();run(()=>decide(s,e.code==='KeyA'),b);
}
export function openReview(s){
 dialog('review',stack(
  flex(badge(local(s.kind)),badge(t(sourceKey(s)),'warn')),h('p','content',raw(s.body)),
  ...(s.queue==='proposal'?[s.quote&&pair('quoted',h('p','content',raw(s.quote))),s.reference&&small(raw(s.reference))]:[code(s.path+':'+s.line)]),
  small(when(s.created)),writable()&&para(t('approveAsk')),
  writable()&&actions(act('approve',()=>decide(s,true),'ok','primary'),act('reject',()=>decide(s,false),'close'),
   s.queue==='proposal'&&sources[s.origin]&&act('acceptSource',()=>acceptSource(s.origin),'task')),
  writable()&&keys()));
 modal.onkeydown=e=>reviewKeys(s,e);
}
export function reviewBox(){
 const pending=info.pending;
 if(!pending.length)return section('review',stack(empty('noReview'),para(t('reviewTip')),code('Decision[delivery]: Use stable IDs.')));
 const rows=pending.map(s=>{
  const b=row(kindIcon(s.kind),raw(s.topic),raw(s.body),()=>openReview(s),null,'amber');
  b.dataset.review=s.id;b.onkeydown=e=>reviewKeys(s,e,b);return b;
 });
 return section('review',stack(list(rows),para(t('reviewHelp')),writable()&&keys()),null,pending.length);
}
export function taskList(){
 const tasks=related('task');
 return section('tasks',list(tasks.map(r=>row('task',raw(r.topic),raw(r.body),()=>inspect(r),null,'amber')),'noTasks'),writable()&&act('newTask',()=>editMemory(null,'task'),'plus','link'),tasks.length)
}
export function resumeData(){
 if(info.latest?.handoff)return info.latest;
 const r=related('checkpoint')[0];if(!r)return null;
 const [done,pending]=r.body.replace(/^Completed: /,'').split('\nPending: ');
 return {...r,handoff:{completed:done,pending:pending||r.topic,next:pending||r.topic}};
}
export function prepare(query=''){ui.packet=null;ui.sessionDraft=query;go('studio');if(query)return compilePlan()}
export function resume(item=resumeData()){
 const d=item.handoff;
 dialog('resume',stack(small(when(item.created)),...Object.entries(d).map(([k,v])=>div('part',small(local(k)),raw(v))),para(t('trust')),act('prepare',()=>prepare(d.objective||d.next),'studio','primary')))
}
function agentRow(a){
 return div('agent',flex(h('strong','',names[a.name]||a.name),div('grow'),a.verified&&badge(t('verifiedAgent'),'ok')),
  flex(a.autopilot!==null&&a.autopilot!==undefined&&mark(a.autopilot,t('autopilot')),
   badge(t('brief')+': '+t(briefStates[a.brief]||'briefOff'),briefTone(a.brief)),mark(a.mcp,'MCP')));
}
export async function handoff(agent){
 const query=resumeData()?.handoff.next||defaultQuery();
 if(!query)return prepare();
 const p=await api('plan',{query,budget:1024,bytes:8192});ui.packet=p;
 const a=(cockpit?.agents||[]).find(x=>x.name===agent);
 dialog(agent==='codex'?'handoffCodex':'handoffClaude',stack(para(t('handoffHint')),a&&agentRow(a),
  p.text?h('pre','',p.text):empty('abstained'),actions(p.text&&copyBtn(packetText(p),'copyPacket'),act('prepare',()=>prepare(query),'studio','ghost'))));
}
const captured=(counts={})=>Object.entries(counts).filter(([,n])=>n).map(([k,n])=>badge(n+' '+t(states[k]||'captured'),k==='pending'?'warn':''));
function openSession(s){
 const parts=[['lastRequest',s.request],['task',s.task],['files',s.files],['tests',s.tests],['lastError',s.error]].filter(([,v])=>v);
 dialog('session',stack(small(when(s.created)),...parts.map(([k,v])=>div('part',small(local(k)),raw(v))),flex(...captured(s.captured))));
}
function sessionsBox(){
 const items=cockpit?.sessions||[];
 return section('lastSessions',list(items.map(s=>{
  const total=Object.values(s.captured||{}).reduce((a,n)=>a+n,0);
  return row('sessions',raw(s.request||s.task||t('session')),[when(s.created),s.files&&' · ',s.files&&raw(s.files)],()=>openSession(s),
   total?badge(total+' '+t('captured'),s.captured.pending?'warn':''):null,'blue');
 }),'noSessions'),null,items.length||null);
}
function affectedBox(){
 const items=cockpit?.affected||[];
 return section('affected',list(items.slice(0,5).map(r=>row(kindIcon(r.kind),raw(r.topic),r.commit?[code(r.commit.sha.slice(0,7)),' ',raw(r.commit.subject)]:raw(r.body),
  ()=>inspect(data.rows.find(x=>x.id===r.id)||r),badge(local(r.status),['conflict','stale'].includes(r.status)?'warn':''),'blue')),'noAffected'),
  items.length>5&&act('seeAll',()=>{ui.filter='decision';ui.lastSearch='';go('memory')},'arrow','link'),items.length||null);
}
function connections(){
 const items=cockpit?.agents||[];if(!items.length)return null;
 return section('connections',stack(...items.map(agentRow)),act('agents',()=>go('agents'),'agents','link'));
}
function briefBox(){
 const targets=cockpit?.brief||[];if(!targets.length)return null;
 return section('brief',stack(...targets.map(b=>div('pair',code(b.path),badge(t(briefStates[b.state]||'briefOff'),briefTone(b.state))))),
  !demo&&act('syncBrief',()=>go('brief'),'brief','link'));
}
export function home(){
 if(demo)page.append(div('note',t('demoInfo')));
 const last=resumeData(),tasks=related('task'),unindexed=!info.refreshed&&!data.status.files&&!demo;
 const rules=related('constraint','instruction'),decisions=related('decision','architecture');
 const focus=last?.handoff.next||tasks[0]?.body||decisions[0]?.body;
 const query=defaultQuery();
 page.append(head('overview',current.sample&&badge(t('sample')),!manage&&badge(t('readOnly')),
 !demo&&writable()&&act('refresh',()=>unindexed?inspectFiles():mutate('refresh'),'refresh'),!unindexed&&act('prepare',()=>prepare(query),'studio','primary')));
 page.append(hero(unindexed?[small(t('local')),h('h2','',t('newProject')),para(t('startText')),actions(act('preview',inspectFiles,'file','primary'))]:
 [flex(icon('sessions'),small(last?t('nextUp'):t('workspace')),last&&small(when(last.created))),h('h2','',raw(focus||t('prepare'))),
 para(raw(last?.handoff.completed||t('planIntro'))),
 actions(last?act('resume',()=>resume(),'play','primary'):act('prepare',()=>prepare(query),'studio','primary'),
  act('handoffClaude',()=>handoff('claude-code'),'send','ghost'),act('handoffCodex',()=>handoff('codex'),'send','ghost'))]));
 const problems=issues();
 if(problems.length)page.append(section('conflicts',records(problems.slice(0,3)),null,problems.length));
 if(!unindexed)page.append(askBox());
 const structure=stack(pair('files',data.status.files),distribution(info.languages),!demo&&pair('last',when(info.refreshed)),!demo&&act('inventory',()=>go('projects'),'projects','link'));
 page.append(cols([info.pending.length?reviewBox():null,sessionsBox(),affectedBox(),taskList(),
 section('rules',records(rules.slice(0,6)),null,rules.length),section('changes',changes(5),act('activity',()=>go('activity'),'activity','link'))],
 [connections(),briefBox(),section('structure',structure),!info.pending.length&&!demo&&reviewBox()]));
}
