const plot = document.getElementById('plot');
for (const [name,hits] of [['v0.1',403],['Default',437],['Code',489]]) {
  const row=document.createElement('div'),bar=document.createElement('progress');
  bar.max=528;bar.value=hits;
  bar.setAttribute('aria-label',name+' packets containing target identifier');
  row.append(name,bar,hits+' / 528 packets');
  plot.append(row);
}
