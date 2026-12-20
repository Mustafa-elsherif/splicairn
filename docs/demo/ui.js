// DOM helpers, dialogs, notifications and clipboard.
import {catalog,t} from './locale.js';
import {icon} from './icons.js';
import {tone} from './parts.js';
export const $=id=>document.getElementById(id), demo=document.body.hasAttribute('data-demo');
export const secret=location.hash.slice(1);
if(!demo)history.replaceState(null,'',location.pathname);
export const modal=$('modal'),toast=$('toast'),page=$('page');
export function h(tag,cls,...children){
 const node=document.createElement(tag);node.className=cls;
 node.append(...children.flat().filter(x=>x!==null&&x!==undefined&&x!==false));
 return node;
}
export const div=(cls,...c)=>h('div',cls,...c),stack=(...c)=>div('stack',...c),flex=(...c)=>div('flex',...c);
export const small=s=>h('small','',s),para=s=>h('p','muted',s),badge=(s,cls='')=>h('span','badge '+cls,s);
export function raw(s,cls=''){const b=h('bdi',cls,String(s??''));b.dir='auto';return b}
export function code(s){const b=h('bdi','code',s);b.dir='ltr';return b}
export function local(key){return catalog.has(key)?t(key):key}
export function btn(text,fn,ico,cls=''){
 const b=h('button',cls,ico&&icon(ico),text&&h('span','',text));b.type='button';
 b.onclick=()=>run(fn,b);return b;
}
export const act=(key,fn,ico,cls)=>btn(t(key),fn,ico,cls);
export function tool(key,fn,ico=key){
 const b=btn('',fn,ico,'icon');b.title=t(key);b.setAttribute('aria-label',t(key));return b;
}
export function row(ico,title,sub,fn,tail=null,tone=''){
 const content=[h('span','tile '+tone,icon(ico)),h('span','grow',h('strong','',title),sub&&h('small','abstract',sub)),tail];
 if(!fn)return div('row',content);
 const b=btn('',fn,null,'row');b.append(...content.filter(Boolean),icon('next',15));return b;
}
export function section(key,body,extra=null,count=null){
 return h('section','section',div('headline',h('h2','',t(key),count!==null&&badge(count)),extra),body)
}
export function empty(key='empty'){return div('empty',icon('memory'),t(key))}
export function list(items,key){return div('list',items.length?items:empty(key))}
export const head=(key,...actions)=>div('head',h('h1','',t(key)),...actions);
export const pair=(key,value)=>div('pair',small(t(key)),value);
export function label(key,field){return h('label','',t(key),field)}
export function input(key,value='',multi=false){
 const n=h(multi?'textarea':'input','');n.name=key;n.value=value;n.maxLength=1000;n.autocomplete='off';n.dir='auto';n.setAttribute('aria-label',t(key));return n;
}
export function select(key,values,chosen,onchange){
 const s=h('select','short');s.name=key;s.setAttribute('aria-label',t(key));
 for(const v of values){
  const [id,text]=Array.isArray(v)?v:[v,local(v)];s.add(new Option(text,id));
 }
 s.value=chosen;if(onchange)s.onchange=()=>run(()=>onchange(s.value));return s;
}
export function check(key,value,fn){
 const c=h('input','');c.type='checkbox';c.checked=value;c.name=key;
 if(fn)c.onchange=()=>run(()=>fn(c.checked));
 return h('label','flex',c,t(key))
}
export function form(children,key,fn,ico='ok'){
 const b=h('button','primary',icon(ico),t(key));b.type='submit';
 const f=h('form','stack',children,flex(b));f.noValidate=true;
 f.onsubmit=e=>{e.preventDefault();run(()=>fn(Object.fromEntries(new FormData(f))),b)};
 return f;
}
export function requireText(...values){if(values.some(v=>!v?.trim()))throw Error('required')}
export let hideTimer;
export function notify(msg,err=false){
 clearTimeout(hideTimer);(modal.open?modal:document.body).append(toast);
 toast.textContent=msg;toast.hidden=false;toast.setAttribute('role',err?'alert':'status');
 hideTimer=setTimeout(()=>{toast.hidden=true},err?6500:2800);
}
export function dismiss(){modal.close();document.body.append(toast);toast.hidden=true}
export function dialog(key,...children){
 modal.onkeydown=null;
 modal.replaceChildren(div('headline',h('h2','',t(key)),tool('close',dismiss)),...children);
 modal.setAttribute('aria-label',t(key));if(!modal.open)modal.showModal();modal.scrollTop=0;
}
export function ask(key,fn,action='delete'){dialog(key,flex(act('cancel',dismiss),act(action,fn,null,'primary')))}
export function errorKey(msg){
 if(catalog.has(msg))return msg;
 if(/budget|Increase/i.test(msg))return 'budgetError';
 if(/mandatory|Resolve .*instruction/i.test(msg))return 'blockedRules';
 if(/changed|Refresh project/i.test(msg))return 'retryLoad';
 if(/models|weights/i.test(msg))return 'modelError';
 return 'invalid';
}
export async function run(fn,b){
 if(b?.disabled)return;
 if(b)b.disabled=true;
 try{await fn()}catch(e){notify(t(errorKey(e.message)),true)}finally{if(b)b.disabled=false}
}
export async function copy(text){try{await navigator.clipboard.writeText(text);notify(t('copied'))}catch{notify(t('clipboard'),true)}}
export const copyBtn=(text,key='copy')=>act(key,()=>copy(text),'copy');
