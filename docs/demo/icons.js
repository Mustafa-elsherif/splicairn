// Inline SVG icons.
export const symbols={
 home:'M3 10 12 3l9 7v10H15v-6H9v6H3Z',
 projects:'M3 6a2 2 0 012-2h5l2 3h8a1 1 0 011 1v11H3z M3 10h18',
 memory:'M3 7l9-4 9 4-9 4zM3 12l9 4 9-4M3 17l9 4 9-4',
 brief:'M6 3h9l4 4v14H6ZM14 3v5h5M9 12h7M9 16h7M9 8h3',
 pin:'M9 3h6l-1 6 3 3H7l3-3ZM12 12v9',
 hide:'M3 3l18 18M10.6 6.1A9 9 0 0112 6c5 0 9 6 9 6a15 15 0 01-3 3.4M6.6 7.6A15 15 0 003 12s4 6 9 6a8 8 0 004.2-1.2M10 10a3 3 0 004 4',
 show:'M3 12s4-6 9-6 9 6 9 6-4 6-9 6-9-6-9-6ZM9 12a3 3 0 106 0 3 3 0 10-6 0',
 agents:'M6 8h12a3 3 0 013 3v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a3 3 0 013-3ZM12 8V4m-2 0h4M8 13v2m8-2v2',
 studio:'M4 4h16v16H4ZM9 4v16m4-11 3 3-3 3',
 graph:'M10 5a3 3 0 106 0 3 3 0 10-6 0ZM2 17a3 3 0 106 0 3 3 0 10-6 0ZM16 18a3 3 0 106 0 3 3 0 10-6 0ZM11 8l-5 6m9-6 3 7M8 17h8',
 sessions:'M3 12a9 9 0 109-9 10 10 0 00-8 4M3 3v5h5m4-1v6l4 2',
 activity:'M2 13h5l3-9 4 16 3-9 2 2h3',
 analytics:'M4 20V9m6 11V4m6 16v-7m5 7H2',
 settings:'M3 7h5m5 0h8M8 7a2.5 2.5 0 105 0 2.5 2.5 0 10-5 0ZM3 17h10m5 0h3m-8 0a2.5 2.5 0 105 0 2.5 2.5 0 10-5 0Z',
 panel:'M3 4h18v16H3zM9 4v16',
 search:'M3 10a7 7 0 1014 0 7 7 0 10-14 0M15 15l6 6',
 sun:'M7 12a5 5 0 1010 0 5 5 0 10-10 0M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1',
 moon:'M20 15A9 9 0 019 3a9 9 0 1011 12Z',
 system:'M2 4h20v13H2zM9 21h6m-3-4v4',
 lang:'M2 6h12M8 3v3m3 0c0 5-4 9-9 11m3-8q1 4 6 6m1 6 5-12 5 12m-8-4h6',
 plus:'M5 12h14M12 5v14', close:'M5 5l14 14M5 19 19 5', next:'M9 5l7 7-7 7',arrow:'M4 12h16m-6-6 6 6-6 6',switch:'M7 9l5-5 5 5M7 15l5 5 5-5',
 refresh:'M20 9a8 8 0 00-14-3L3 9m0-6v6h6m-5 6a8 8 0 0014 3l3-3m0 6v-6h-6',
 ok:'M4 12l5 5L20 6',task:'M4 4h16v16H4zM8 12l3 3 5-6',decision:'M12 2 2 12l10 10 10-10ZM8 12l3 3 5-6',
 rule:'M12 2 4 5v6q0 7 8 11 8-4 8-11V5ZM9 12l2 2 4-5',
 file:'M5 2h9l5 5v15H5ZM14 2v6h5M9 12h6m-6 4h4',
 code:'M7 6l-5 6 5 6M17 6l5 6-5 6M14 4l-4 16',
 copy:'M8 8h12v13H8zM4 16V3h11',edit:'M4 16 17 3l4 4L8 20l-5 1ZM14 6l4 4',
 delete:'M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7',
 alert:'M12 3 2 20h20ZM12 9v5m0 3v.2',
 play:'M6 4l14 8-14 8Z',send:'M3 4l18 8-18 8 3-8zM6 12h15',
 download:'M4 15v5h16v-5M12 3v12m-5-5 5 5 5-5',
 local:'M4 4h16v7H4zm0 10h16v6H4zM7 7h1m-1 10h1'
};
export function icon(name,size=18){
 const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
 for(const [k,v] of Object.entries({viewBox:'0 0 24 24',width:size,height:size,fill:'none',stroke:'currentColor','stroke-width':1.7,'stroke-linecap':'round','stroke-linejoin':'round','aria-hidden':true}))svg.setAttribute(k,v);
 const path=document.createElementNS(svg.namespaceURI,'path');path.setAttribute('d',symbols[name]||symbols.file);svg.append(path);
 if(['arrow','next','panel','send','play'].includes(name))svg.classList.add('mirror');
 return svg;
}
