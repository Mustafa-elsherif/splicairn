// Projects, indexing preview and settings.
import {chooseLang,lang,t,theme,when} from './locale.js';
import {icon} from './icons.js';
import {ui} from './state.js';
import {$,act,ask,check,code,copyBtn,demo,dialog,div,empty,flex,form,h,head,input,label,list,local,notify,page,pair,para,raw,row,section,select,small,stack} from './ui.js';
import {api,current,data,draw,info,manage,monitor,monitoring,mutate,picker,projects,setProjects,setTheme,switchProject,writable} from './app.js';
import {actions,cols,hero} from './parts.js';
export function addProject(){
 const cmd='python -m splicairn workspace --manage --no-browser --project "D:\\Projects\\YourProject"';
 const choose=act('choose',async()=>{
  try{
   const result=await api('choose',{language:lang});
   if(!result.key)return;
   setProjects((await api('projects')).projects);
   await switchProject(projects.find(p=>p.key===result.key))
  }catch{notify(t('pickerError'),true)}
 },'projects','primary');
 dialog('add',stack(picker&&para(t('pickerHelp')),picker&&choose,h('h3','',t('authorize')),para(t('grant')),h('pre','',cmd),copyBtn(cmd),div('note',t('boundary'))))
}
export function projectPage(){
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
export async function inspectFiles(){
 const r=await api('preview');
 dialog('preview',stack(code(current.path),para(t('previewDetail')),pair('eligible',r.count),pair('bytes',r.bytes),
 h('pre','',r.paths.join('\n')||t('empty')),r.count>50&&para(t('partial')),para(t('privacyDetail')),
 writable()&&act('index',()=>mutate('refresh',{},'home'),'refresh','primary')));
}
export function inventory(){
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
export function settings(){
 const choices=stack(label('language',select('language',[['en','English'],['ar','العربية']],lang,v=>{chooseLang(v);ui.packet=null;draw()})),label('theme',select('theme',['system','light','dark'],theme,setTheme)));
 const privacy=stack(para(t(demo?'demoInfo':'privacyDetail')),check('mask',document.body.classList.contains('blur'),v=>document.body.classList.toggle('blur',v)));
 if(writable()){
  privacy.append(check('monitor',!!monitor,monitoring),small(t('monitorInfo')),
  form([label('retention',input('retention',ui.expiry))],'save',d=>{
   if(d.retention&&(!Number.isInteger(+d.retention)||+d.retention<1||+d.retention>3650))throw Error('invalid');
   ui.expiry=d.retention;notify(t('saved'))
  }),actions(act('verify',()=>mutate('verify'),'refresh'),act('purge',()=>ask('purgeAsk',()=>mutate('compact')),'delete','bad')))
 }
 const diag=current?section('diagnostics',stack(pair('integrity',code(data.status.integrity)),pair('mode',t(info.lexical?'lexical':'full')),pair('last',when(info.refreshed)),code(current.path))):null;
 page.append(head('settings'),cols([section('theme',choices),diag],section('privacy',privacy),true));
}
