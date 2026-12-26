import {flowerHistory, formatTonnes, pct, yearLabel} from './model.mjs';

const get = id => document.getElementById(id);
function textNode(tag, text) {
  const node = document.createElement(tag);
  node.textContent = text;
  return node;
}
const exact = kg => (kg/1000).toLocaleString('en-CA', {maximumFractionDigits:3}) + ' t';

function flower(share) {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('viewBox', '-90 -90 180 180');
  svg.setAttribute('aria-hidden', 'true');
  function mark(name, attrs) {
    const node = document.createElementNS(svg.namespaceURI, name);
    for (const [k,v] of Object.entries(attrs)) node.setAttribute(k, v);
    svg.append(node);
  }
  for (let i = 0; i < 24; i++) {
    mark('ellipse', {cx:0, cy:-62, rx:10, ry:26, transform:'rotate(' + (i*15) + ')',
      fill:i%2 ? '#ffce4c' : '#eb9233', stroke:'#995229', 'stroke-width':1});
  }
  mark('circle', {r:60, fill:'#fcdf99', stroke:'#68301e', 'stroke-width':3});
  // Vogel spiral. Sort by angle so the highlighted portion reads clockwise.
  const seeds = Array.from({length:100}, (_, i) => ({
    angle:i * Math.PI * (3 - Math.sqrt(5)) % (2*Math.PI), r:5.38 * Math.sqrt(i+0.5)
  })).sort((a,b) => a.angle - b.angle);
  seeds.forEach(({angle,r}, i) => mark('circle', {
    cx:r*Math.sin(angle), cy:-r*Math.cos(angle), r:3.93,
    fill:i < Math.round(share) ? '#35221a' : '#fff7db', stroke:'#754d27', 'stroke-width':.8
  }));
  return svg;
}

export function sunflowers(data, openBins) {
  const section = get('sunflowers');
  const cfg = section.dataset;
  const historyRows = flowerHistory(data, cfg);
  if (!historyRows.length) return;
  const params = new URLSearchParams(location.search);
  let current = historyRows.find(r => r.year === params.get('seed')) ||
    historyRows.find(r => r.year === cfg.start) || historyRows.at(-1);
  let basis = params.get('basis') === 'mix' ? 'mix' : 'crop';
  const select = get('seed-year');
  for (const {year} of historyRows.slice().reverse()) select.add(new Option(yearLabel(year),year));
  const firstBoth = historyRows.find(r => r.points.every(point => point.kg !== undefined));
  get('seed-first').hidden = !firstBoth;
  get('seed-first').onclick = () => { current = firstBoth; change(); };
  get('seed-bins').onclick = () => openBins(current.points.map(p => p.station),current.year,basis);
  select.onchange = () => { current = historyRows.find(r => r.year === select.value); change(); };
  for (const key of ['mix', 'crop']) get('seed-' + key).onclick = () => { basis = key; change(); };
  const leaders = historyRows.map(row => {
    const names = row.leaders;
    const label = row.total ? names.join(' and ') : 'No positive deliveries';
    const button = textNode('button', !row.total ? '–' : names.length > 1 ? '=' : names[0][0]);
    button.type = 'button';
    button.title = yearLabel(row.year) + ' · ' + label;
    button.setAttribute('aria-label', button.title);
    if (row.total && names.length === 1) button.dataset.point = names[0] === cfg.a ? 'a' : names[0] === cfg.b ? 'b' : '';
    button.onclick = () => { current = row; change(); };
    return button;
  });
  get('seed-years').replaceChildren(...leaders);
  get('seed-key').textContent = historyRows.filter(r => r.leaders.length === 1 && r.leaders[0] === cfg.b).length +
    ' years led by ' + cfg.b + ' · ' + historyRows.filter(r => r.leaders.length === 1 && r.leaders[0] === cfg.a).length +
    ' by ' + cfg.a + ' · ' + yearLabel(historyRows[0].year) + ' to ' + yearLabel(historyRows.at(-1).year);

  function change() {
    const url = new URL(location.href);
    url.searchParams.set('seed', current.year);
    url.searchParams.set('basis', basis);
    url.hash = 'sunflowers';
    history.replaceState(null,'',url);
    draw();
  }
  function rows(title, values) {
    const list = textNode('ul','');
    for (const [name, kg] of values) list.append(textNode('li', name + ' · ' + exact(kg)));
    return [textNode('h4',title),list];
  }
  function draw() {
    select.value = current.year;
    leaders.forEach((button,i) => button.setAttribute('aria-pressed', String(historyRows[i] === current)));
    for (const key of ['mix','crop']) get('seed-' + key).setAttribute('aria-pressed', String(key === basis));
    get('seed-question').textContent = basis === 'crop'
      ? 'Where did Manitoba’s reported sunflower deliveries go?'
      : 'How much of each station’s deliveries was sunflower?';
    const evidence = get('seed-evidence');
    evidence.replaceChildren(...rows(cfg.province + ' · Sunflower · ' + current.year, current.rows.map(r => [r.name,r.kg])));
    get('seed-flowers').replaceChildren(...current.points.map(({station,record,kg,...shares}) => {
      const point = document.createElement('div');
      const info = document.createElement('div');
      const share = shares[basis];
      const denominator = basis === 'mix' ? record.total : current.total;
      const heading = textNode('h3',station.name);
      info.append(heading);
      if (share === undefined) {
        info.append(textNode('strong',kg === undefined ? 'No row' : 'No share'),
          textNode('p',kg === undefined ? 'No sunflower entry for this year.' : 'The total is zero.'));
      } else {
        point.append(flower(share));
        info.append(textNode('strong',pct(share)),textNode('p',formatTonnes(kg) + ' t of ' +
          formatTonnes(denominator) + ' t'),textNode('p',basis === 'mix' ? 'All crops here' : 'Sunflower in Manitoba'));
      }
      point.append(info);
      const items = [...record.amounts].map(([i,amount]) => [data.crops[i],amount]);
      evidence.append(...rows(station.name + ' · All crops · ' + (items.length ? exact(record.total) : 'No rows'), items));
      return point;
    }));
    const [first, second] = current.points;
    get('seed-who').textContent = yearLabel(current.year) + ' · ' + (current.leaders.join(' and ') || 'No positive total');
    const leader = current.leaders.join(' and ');
    const missing = current.points.some(p => p.kg === undefined);
    get('seed-read').textContent = !current.total ? 'No positive sunflower deliveries in the province for this year.' :
      missing ? leader + ' led this year. A missing row leaves a gap. Try the first year with both stations.' :
      basis === 'crop' ? leader + ' led in sunflower tonnes. Switch to “Each station’s mix” to see what else arrived.' :
      second.mix === 100 && first.mix < 100 ? 'Sunflower made up all reported deliveries at ' + cfg.b + '. ' +
        cfg.a + ' also took other crops. Open the rows below to see which ones.' :
      'Each flower now represents all crops at that station. The sunflower tonnage stays the same.';
    get('seed-note').textContent = yearLabel(current.year) + ' · ' +
      (current.total ? exact(current.total) + ' of reported sunflower deliveries in ' + cfg.province + '.' : 'No positive total.');
  }
  section.hidden = get('seed-link').hidden = false;
  draw();
  if (location.hash === '#sunflowers') section.scrollIntoView();
}
