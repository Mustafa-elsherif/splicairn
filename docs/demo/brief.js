// Agent brief.
import {t} from './locale.js';
import {act,badge,code,demo,dialog,dismiss,div,empty,flex,form,h,head,input,label,list,notify,page,para,raw,requireText,run,section,select,small,stack,tool} from './ui.js';
import {api,writable} from './app.js';
import {actions,cols} from './parts.js';
export const briefStates={off:'briefOff',synced:'briefSynced',stale:'briefStale',missing:'briefMissing',damaged:'briefDamaged'};
export function briefPage(){
 const slot=stack();page.append(head('brief'),slot);
 if(demo){slot.append(para(t('demoInfo')),para(t('briefIntro')),h('pre','','python -m splicairn --root Dispatch brief sync --target agents'));return}
 slot.append(empty('loading'));run(async()=>briefPanel(slot,await api('brief')));
}
export function briefPanel(slot,b){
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
