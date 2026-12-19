'use strict';
const $=id=>document.getElementById(id), demo=document.body.hasAttribute('data-demo');
const secret=location.hash.slice(1);
if(!demo)history.replaceState(null,'',location.pathname);
const pages=['home','projects','memory','brief','agents','studio','graph','sessions','activity','analytics','settings'];
let picker=false,connected=false;
let route='projects',projects=[],current=null,data=null,info=null,manage=false,packet=null,monitor=null,busy=false,lastSearch='',filter='',expiry='',sessionDraft=null;
const writable=()=>manage&&!demo;
const live=()=>data.rows.filter(r=>r.status==='current');
const related=(...kinds)=>live().filter(r=>kinds.includes(r.kind));
const issues=()=>data.rows.filter(r=>['conflict','stale'].includes(r.status));
const modal=$('modal'),toast=$('toast'),page=$('page');
function h(tag,cls,...children){
 const node=document.createElement(tag);node.className=cls;
 node.append(...children.flat().filter(x=>x!==null&&x!==undefined&&x!==false));
 return node;
}
const div=(cls,...c)=>h('div',cls,...c),stack=(...c)=>div('stack',...c),flex=(...c)=>div('flex',...c);
const small=s=>h('small','',s),para=s=>h('p','muted',s),badge=(s,cls='')=>h('span','badge '+cls,s);
function raw(s,cls=''){const b=h('bdi',cls,String(s??''));b.dir='auto';return b}
function code(s){const b=h('bdi','code',s);b.dir='ltr';return b}
function local(key){return catalog.has(key)?t(key):key}
function btn(text,fn,ico,cls=''){
 const b=h('button',cls,ico&&icon(ico),text&&h('span','',text));b.type='button';
 b.onclick=()=>run(fn,b);return b;
}
const act=(key,fn,ico,cls)=>btn(t(key),fn,ico,cls);
function tool(key,fn,ico=key){
 const b=btn('',fn,ico,'icon');b.title=t(key);b.setAttribute('aria-label',t(key));return b;
}
function row(ico,title,sub,fn,tail=null,tone=''){
 const content=[h('span','tile '+tone,icon(ico)),h('span','grow',h('strong','',title),sub&&h('small','abstract',sub)),tail];
 if(!fn)return div('row',content);
 const b=btn('',fn,null,'row');b.append(...content.filter(Boolean),icon('next',15));return b;
}
function section(key,body,extra=null,count=null){
 return h('section','section',div('headline',h('h2','',t(key),count!==null&&badge(count)),extra),body)
}
function empty(key='empty'){return div('empty',icon('memory'),t(key))}
function list(items,key){return div('list',items.length?items:empty(key))}
const head=(key,...actions)=>div('head',h('h1','',t(key)),...actions);
const pair=(key,value)=>div('pair',small(t(key)),value);
function label(key,field){return h('label','',t(key),field)}
function input(key,value='',multi=false){
 const n=h(multi?'textarea':'input','');n.name=key;n.value=value;n.maxLength=1000;n.autocomplete='off';n.dir='auto';n.setAttribute('aria-label',t(key));return n;
}
function select(key,values,chosen,onchange){
 const s=h('select','short');s.name=key;s.setAttribute('aria-label',t(key));
 for(const v of values){
  const [id,text]=Array.isArray(v)?v:[v,local(v)];s.add(new Option(text,id));
 }
 s.value=chosen;if(onchange)s.onchange=()=>run(()=>onchange(s.value));return s;
}
function check(key,value,fn){
 const c=h('input','');c.type='checkbox';c.checked=value;c.name=key;
 if(fn)c.onchange=()=>run(()=>fn(c.checked));
 return h('label','flex',c,t(key))
}
function form(children,key,fn,ico='ok'){
 const b=h('button','primary',icon(ico),t(key));b.type='submit';
 const f=h('form','stack',children,flex(b));f.noValidate=true;
 f.onsubmit=e=>{e.preventDefault();run(()=>fn(Object.fromEntries(new FormData(f))),b)};
 return f;
}
function requireText(...values){if(values.some(v=>!v?.trim()))throw Error('required')}
let hideTimer;
function notify(msg,err=false){
 clearTimeout(hideTimer);(modal.open?modal:document.body).append(toast);
 toast.textContent=msg;toast.hidden=false;toast.setAttribute('role',err?'alert':'status');
 hideTimer=setTimeout(()=>{toast.hidden=true},err?6500:2800);
}
function dismiss(){modal.close();document.body.append(toast);toast.hidden=true}
function dialog(key,...children){
 modal.onkeydown=null;
 modal.replaceChildren(div('headline',h('h2','',t(key)),tool('close',dismiss)),...children);
 modal.setAttribute('aria-label',t(key));if(!modal.open)modal.showModal();modal.scrollTop=0;
}
function ask(key,fn,action='delete'){dialog(key,flex(act('cancel',dismiss),act(action,fn,null,'primary')))}
function errorKey(msg){
 if(catalog.has(msg))return msg;
 if(/budget|Increase/i.test(msg))return 'budgetError';
 if(/mandatory|Resolve .*instruction/i.test(msg))return 'blockedRules';
 if(/changed|Refresh project/i.test(msg))return 'retryLoad';
 if(/models|weights/i.test(msg))return 'modelError';
 return 'invalid';
}
async function run(fn,b){
 if(b?.disabled)return;
 if(b)b.disabled=true;
 try{await fn()}catch(e){notify(t(errorKey(e.message)),true)}finally{if(b)b.disabled=false}
}
async function copy(text){try{await navigator.clipboard.writeText(text);notify(t('copied'))}catch{notify(t('clipboard'),true)}}
const copyBtn=(text,key='copy')=>act(key,()=>copy(text),'copy');
async function api(action,args={},key=current?.key){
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
function connection(ok){
 connected=ok;
 const status=$('connection');if(status)status.replaceChildren(h('span','dot'+(ok?'':' off')),small(t(demo?'static':ok?'online':'offline')));
}
document.addEventListener('pointerdown',e=>{
 if($('shell').classList.contains('open')&&!$('rail').contains(e.target)&&!modal.open)setMenu(false);
});
function setMenu(open){
 $('shell').classList.toggle('open',open);
 $('stage').inert=open;
 if(open)$('rail').querySelector('button').focus();
}
function toggle(){
 if(innerWidth<=900){setMenu(!$('shell').classList.contains('open'));return}
 rememberPref('mini',$('shell').classList.toggle('mini')?'1':'0')
}
function go(name){
 dismiss();setMenu(false);route=name;draw();window.scrollTo(0,0);page.focus({preventScroll:true});
}
function nav(){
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
 const language=btn(lang==='ar'?'English':'العربية',()=>{lang=lang==='ar'?'en':'ar';rememberPref('language',lang);applyLocale();packet=null;draw()},'lang','ghost lang');
 language.title=t('language');
 const appearance=tool('theme',()=>{setTheme(document.documentElement.dataset.theme==='dark'?'light':'dark')},document.documentElement.dataset.theme==='dark'?'sun':'moon');
 if(current)bar.replaceChildren(tool('menu',toggle,'panel'),crumb,finder,language,appearance);
 else{logo.querySelector('button').remove();bar.replaceChildren(logo,div('grow'),language,appearance,route==='projects'?tool('settings',()=>go('settings')):tool('projects',()=>go('projects')))}
 document.title=t(route)+' · Splicairn';
}
function setTheme(v){theme=v;rememberPref('theme',v);applyLocale();draw()}
function draw(){
 document.body.dataset.route=route;nav();page.replaceChildren();
 views[route]();
}
function palette(){
 const q=input('palette'),matches=div('list');q.placeholder=t('palette');
 const search=()=>{
  const key=q.value.toLowerCase().trim();matches.replaceChildren();
  for(const name of pages.filter(p=>current||['projects','settings'].includes(p))){
   if((name+' '+t(name)).toLowerCase().includes(key))matches.append(row(name,t(name),null,()=>go(name)));
  }
  if(current&&key){
   matches.prepend(row('search',t('allSearch'),raw(q.value),()=>{lastSearch=q.value;filter='';go('memory')}));
   for(const r of data.rows.filter(x=>[x.topic,x.body,x.anchor,x.kind].join(' ').toLowerCase().includes(key)).slice(0,8))matches.append(record(r));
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
function monitoring(enabled){
 if(monitor)clearInterval(monitor);monitor=null;
 if(enabled&&writable())monitor=setInterval(()=>{if(!document.hidden&&!busy&&!modal.open)run(async()=>{
   const key=current.key;const r=await api('refresh');
   if(current.key!==key)return;
   if(info)info.refreshed=Date.now()/1000;
   if(r.indexed+r.removed){
    packet=null;planTicket++;notify(t('ready'));
    if($('output'))$('output').replaceChildren(para(t('retryLoad')));
    if($('matches'))$('matches').replaceChildren(para(t('retryLoad')));
    await reload();
    if(key===current?.key&&['home','projects','activity','graph','analytics'].includes(route))draw()
   }
 })},30000);
}
async function reload(){
 const key=current.key;
 const [snapshot,overview]=await Promise.all([api('load'),api('overview')]);
 if(current.key!==key)return;
 data=snapshot;info=overview;
}
async function switchProject(p){
 if(busy)throw Error('busy');
 busy=true;monitoring(false);dismiss();setMenu(false);
 const previous=current;
 try{
  page.replaceChildren(empty('loading'));await api('open',{},p.key);
  current=p;await reload();
  lastSearch='';filter='';packet=null;sessionDraft=null;expiry='';p.opened=Date.now()/1000;
  projects.sort((a,b)=>b.opened-a.opened);go('home');
 }catch(e){current=previous;go('projects');throw e}finally{busy=false}
}
async function mutate(action,args={},next=route){
 if(busy)throw Error('busy');
 const indexing=['refresh','verify'].includes(action);
 busy=true;
 if(indexing)dialog('indexing',h('progress',''));
 try{
  const r=await api(action,args);
  await reload();packet=null;sessionDraft=null;lastSearch='';filter='';
  go(next);
  notify(indexing?[t('ready'),t('indexed')+' '+r.indexed,t('reused')+' '+r.reused,t('skipped')+' '+r.skipped].join(' · '):t('saved'));
 }catch(e){if(indexing)dismiss();throw e}finally{busy=false}
}
async function init(){
 $('shell').classList.toggle('mini',pref('mini','0')==='1');
 page.replaceChildren(empty('loading'));
 try{
  const res=await api('projects');connected=true;projects=res.projects;manage=res.manage;picker=!!res.picker;
  if(res.default)await switchProject(projects.find(p=>p.key===res.default));else draw();
 }catch{nav();connection(false);page.replaceChildren(head('offline'),para(t('reconnect')),act('retry',init,'refresh'))}
}
window.addEventListener('DOMContentLoaded',init);
