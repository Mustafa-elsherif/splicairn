// Memory graph.
import {t} from './locale.js';
import {icon} from './icons.js';
import {act,btn,div,empty,flex,head,input,list,local,page,para,raw,row,section,small,stack} from './ui.js';
import {api,data} from './app.js';
import {cols,kindIcon} from './parts.js';
import {inspect} from './memory.js';
export function neighbors(center,links,nodes,selectNode){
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
export function graph(){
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
