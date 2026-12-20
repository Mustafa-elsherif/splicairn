// Agent connections.
import {t} from './locale.js';
import {icon} from './icons.js';
import {act,badge,check,code,copyBtn,demo,empty,flex,h,head,label,page,pair,para,run,section,select,stack} from './ui.js';
import {api} from './app.js';
import {cols} from './parts.js';
import {settings} from './projects.js';
export async function agentPanel(slot){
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
export function agents(){
 const slot=stack();page.append(head('agents'),slot);
 if(demo)slot.append(para(t('demoInfo')),para(t('agentIntro')),h('pre','','python -m splicairn --root Dispatch --lexical mcp'));
 else{slot.append(empty('loading'));run(()=>agentPanel(slot))}
}
