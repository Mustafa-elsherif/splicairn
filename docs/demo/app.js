// Shell, routing, API access and the Ctrl+K palette.
import {chooseLang,chooseTheme,lang,pref,rememberPref,t} from './locale.js';
import {icon} from './icons.js';
import {ui} from './state.js';
import {$,act,badge,btn,copy,demo,dialog,dismiss,div,empty,h,head,input,list,modal,notify,page,para,raw,row,run,secret,small,toast,tool} from './ui.js';
import {record} from './parts.js';
import {defaultQuery,openReview,prepare,resume,resumeData} from './home.js';
import {packetText} from './studio.js';
import {demoApi} from './demo.js';
import {views} from './views.js';
export const pages=['home','projects','memory','brief','agents','studio','graph','sessions','activity','analytics','settings'];
export let picker=false,connected=false;
export let route='projects',projects=[],current=null,data=null,info=null,cockpit=null,manage=false,monitor=null,busy=false;
export function setProjects(list){projects=list}
export const writable=()=>manage&&!demo;
export const live=()=>data.rows.filter(r=>r.status==='current');
export const related=(...kinds)=>live().filter(r=>kinds.includes(r.kind));
export const issues=()=>data.rows.filter(r=>['conflict','stale'].includes(r.status));
export async function api(action,args={},key=current?.key){
 if(demo)return demoApi(action,args);
 let res;
 try{res=await fetch('/api',{method:'POST',headers:{'Content-Type':'application/json','X-Workspace':secret},body:JSON.stringify({...args,action,project:key})})}
 catch{connection(false);throw Error('reconnect')}
 if(res.status===403){connection(false);throw Error('reconnect')}
 if(res.status===429)throw Error('busy');
 connection(true);
 if(res.status>=500)throw Error('failed');
 const obj=await res.json();if(obj.error)throw Error(obj.error);return obj;
}
export function connection(ok){
 connected=ok;
 const status=$('connection');if(status)status.replaceChildren(h('span','dot'+(ok?'':' off')),small(t(demo?'static':ok?'online':'offline')));
}
document.addEventListener('pointerdown',e=>{
 if($('shell').classList.contains('open')&&!$('rail').contains(e.target)&&!modal.open)setMenu(false);
});
export function setMenu(open){
 $('shell').classList.toggle('open',open);
 $('stage').inert=open;
 if(open)$('rail').querySelector('button').focus();
}
export function toggle(){
 if(innerWidth<=900){setMenu(!$('shell').classList.contains('open'));return}
 rememberPref('mini',$('shell').classList.toggle('mini')?'1':'0')
}
export function go(name){
 dismiss();setMenu(false);route=name;draw();window.scrollTo(0,0);page.focus({preventScroll:true});
}
export function nav(){
 const rail=$('rail'),bar=$('bar');
 $('shell').classList.toggle('onboarding',!current);
 const mark=h('img','');mark.src='mark.svg';mark.alt='';
 const logo=div('brand',mark,h('span','','Splicairn'));
 const close=tool('close',()=>setMenu(false));close.classList.add('mobileClose');logo.append(close);
 const project=btn('',()=>go('projects'),null,'projectBtn');project.title=t('switch');project.setAttribute('aria-label',t('switch'));
 project.append(h('span','initial',current?current.name.slice(0,1).toUpperCase():icon('projects')),h('span','clip grow',current?raw(current.name):t('projects')),h('span','switcher',icon('switch',16)));
 const menu=h('nav','');menu.setAttribute('aria-label',t('workspace'));
 for(const key of pages){
  if(!current&&!['projects','settings'].includes(key))continue;
  if(key==='home'||key==='graph')menu.append(small(t(key==='home'?'workspace':'insights')));
  const b=act(key,()=>go(key),key);b.title=t(key);b.dataset.nav=key;b.setAttribute('aria-label',t(key));
  if(route===key)b.setAttribute('aria-current','page');
  if(key==='memory'&&info&&(issues().length+info.pending.length))b.append(badge(issues().length+info.pending.length,'warn'));
  menu.append(b)
 }
 const status=h('footer','');status.id='connection';rail.replaceChildren(logo,project,menu,status);connection(connected||demo);
 const crumb=div('crumb',h('span','clip muted',current?raw(current.name):'Splicairn'),icon('next',14),h('strong','',t(route)));
 const finder=act('search',palette,'search','search');finder.setAttribute('aria-label',t('palette'));finder.append(h('kbd','','Ctrl K'));
 const language=btn(lang==='ar'?'English':'العربية',()=>{chooseLang(lang==='ar'?'en':'ar');ui.packet=null;draw()},'lang','ghost lang');
 language.title=t('language');
 const appearance=tool('theme',()=>{setTheme(document.documentElement.dataset.theme==='dark'?'light':'dark')},document.documentElement.dataset.theme==='dark'?'sun':'moon');
 if(current)bar.replaceChildren(tool('menu',toggle,'panel'),crumb,finder,language,appearance);
 else{logo.querySelector('button').remove();bar.replaceChildren(logo,div('grow'),language,appearance,route==='projects'?tool('settings',()=>go('settings')):tool('projects',()=>go('projects')))}
 document.title=t(route)+' · Splicairn';
}
export function setTheme(v){chooseTheme(v);draw()}
export function draw(){
 document.body.dataset.route=route;nav();page.replaceChildren();
 views[route]();
}
export function commands(){
 if(!current)return [];
 const later=fn=>()=>{dismiss();return fn()};
 return [
  ['prepare','studio',later(()=>prepare(defaultQuery()))],
  ['copyLast','copy',later(()=>ui.packet?.text?copy(packetText(ui.packet)):notify(t('noPacket'),true))],
  resumeData()&&['resume','play',later(()=>resume())],
  info.pending.length&&['reviewNext','decision',()=>openReview(info.pending[0])],
  ['syncBrief','brief',later(()=>go('brief'))],
  writable()&&['refresh','refresh',later(()=>mutate('refresh'))]
 ].filter(Boolean);
}
export function palette(){
 const q=input('palette'),matches=div('list');q.placeholder=t('palette');
 const search=()=>{
  const key=q.value.toLowerCase().trim(),has=k=>(k+' '+t(k)).toLowerCase().includes(key);
  const actions=commands().filter(([k])=>has(k)),places=pages.filter(p=>(current||['projects','settings'].includes(p))&&has(p));
  matches.replaceChildren();
  if(current&&key)matches.append(row('search',t('allSearch'),raw(q.value),()=>{ui.lastSearch=q.value;ui.filter='';go('memory')}));
  if(actions.length)matches.append(h('h3','group',t('commands')),...actions.map(([k,ico,fn])=>row(ico,t(k),null,fn,null,'blue')));
  if(places.length)matches.append(h('h3','group',t('pages')),...places.map(name=>row(name,t(name),null,()=>go(name))));
  if(current&&key){
   const found=data.rows.filter(x=>[x.topic,x.body,x.anchor,x.kind].join(' ').toLowerCase().includes(key)).slice(0,8);
   if(found.length)matches.append(h('h3','group',t('records')),...found.map(r=>record(r)));
  }
  if(!matches.children.length)matches.append(empty('noResults'));
 };
 q.oninput=search;search();dialog('palette',q,matches);q.focus();
 modal.onkeydown=e=>{
  const buttons=[q,...matches.querySelectorAll('button')],idx=buttons.indexOf(document.activeElement);
  if(['ArrowDown','ArrowUp'].includes(e.key)){e.preventDefault();buttons[(idx+(e.key==='ArrowDown'?1:-1)+buttons.length)%buttons.length].focus()}
  if(e.key==='Enter'&&idx===0)matches.querySelector('button')?.click();
 };
}
modal.onclose=()=>{modal.onkeydown=null;document.body.append(toast)};
document.addEventListener('keydown',e=>{
 if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'){e.preventDefault();palette()}
 if(e.key==='Escape'&&!modal.open)setMenu(false);
 if(e.key==='/'&&!modal.open&&!/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)){e.preventDefault();palette()}
});
window.addEventListener('resize',()=>{if(innerWidth>900)setMenu(false)});
export function monitoring(enabled){
 if(monitor)clearInterval(monitor);monitor=null;
 if(enabled&&writable())monitor=setInterval(()=>{if(!document.hidden&&!busy&&!modal.open)run(async()=>{
   const key=current.key;const r=await api('refresh');
   if(current.key!==key)return;
   if(info)info.refreshed=Date.now()/1000;
   if(r.indexed+r.removed){
    ui.packet=null;ui.planTicket++;notify(t('ready'));
    if($('output'))$('output').replaceChildren(para(t('retryLoad')));
    if($('matches'))$('matches').replaceChildren(para(t('retryLoad')));
    await reload();
    if(key===current?.key&&['home','projects','activity','graph','analytics'].includes(route))draw()
   }
 })},30000);
}
export async function reload(){
 const key=current.key;
 // The server allows two requests at a time: fetch the cockpit after the snapshot.
 const [[snapshot,today],overview]=await Promise.all([api('load').then(async s=>[s,await api('home').catch(()=>null)]),api('overview')]);
 if(current.key!==key)return;
 data=snapshot;info=overview;cockpit=today;
}
export async function switchProject(p){
 if(busy)throw Error('busy');
 busy=true;monitoring(false);dismiss();setMenu(false);
 const previous=current;
 try{
  page.replaceChildren(empty('loading'));await api('open',{},p.key);
  current=p;await reload();
  ui.lastSearch='';ui.filter='';ui.packet=null;ui.sessionDraft=null;ui.expiry='';ui.asked=null;p.opened=Date.now()/1000;
  projects.sort((a,b)=>b.opened-a.opened);go('home');
 }catch(e){current=previous;go('projects');throw e}finally{busy=false}
}
export async function mutate(action,args={},next=route){
 if(busy)throw Error('busy');
 const indexing=['refresh','verify'].includes(action);
 busy=true;
 if(indexing)dialog('indexing',h('progress',''));
 try{
  const r=await api(action,args);
  await reload();ui.packet=null;ui.sessionDraft=null;ui.lastSearch='';ui.filter='';ui.asked=null;
  go(next);
  notify(indexing?[t('ready'),t('indexed')+' '+r.indexed,t('reused')+' '+r.reused,t('skipped')+' '+r.skipped].join(' · '):t('saved'));
 }catch(e){if(indexing)dismiss();throw e}finally{busy=false}
}
export async function init(){
 $('shell').classList.toggle('mini',pref('mini','0')==='1');
 page.replaceChildren(empty('loading'));
 try{
  const res=await api('projects');connected=true;projects=res.projects;manage=res.manage;picker=!!res.picker;
  if(res.default)await switchProject(projects.find(p=>p.key===res.default));else draw();
 }catch{nav();connection(false);page.replaceChildren(head('offline'),para(t('reconnect')),act('retry',init,'refresh'))}
}
window.addEventListener('DOMContentLoaded',init);
