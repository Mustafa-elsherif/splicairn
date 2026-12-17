const plot = document.getElementById('plot');
for (const [name,hits] of [['BM25',348],['MiniLM',482],['Listwise',483]]) {
  const row=document.createElement('div'),bar=document.createElement('progress');
  bar.max=942;bar.value=hits;
  bar.setAttribute('aria-label',name+' queries with a top-five match');
  row.append(name,bar,hits+' / 942 queries');
  plot.append(row);
}

// Leave the listing link and assessment available if the remote card fails.
const card = document.getElementById('market-card');
const badge = card.querySelector('img');
const hideCard = () => { card.hidden = true; };
badge.addEventListener('error', hideCard, { once: true });
if (badge.complete && !badge.naturalWidth) hideCard();
