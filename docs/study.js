const plot = document.getElementById('plot');
for (const [name,hits] of [['BM25',348],['MiniLM',482],['Listwise',483]]) {
  const row=document.createElement('div'),bar=document.createElement('progress');
  bar.max=942;bar.value=hits;
  bar.setAttribute('aria-label',name+' queries with a top-five match');
  row.append(name,bar,hits+' / 942 queries');
  plot.append(row);
}
