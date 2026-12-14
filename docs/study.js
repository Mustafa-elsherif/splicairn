fetch('demo/results.json').then(r=>r.json()).then(({metrics})=>{
 for(const name of ['lexical','dense','hybrid','full']){
  const row=document.createElement('div'),bar=document.createElement('progress'),m=metrics[name];
  bar.max=1;bar.value=m.recall;bar.setAttribute('aria-label',name+' recall at five');
  row.append(name,bar,(100*m.recall).toFixed(1)+'% Recall@5');document.getElementById('plot').append(row);
 }
}).catch(()=>document.getElementById('plot').textContent='See the raw results in the repository.');
