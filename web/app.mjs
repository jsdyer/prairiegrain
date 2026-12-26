import {sunflowers} from './sunflowers.mjs';
import {allCrops, cropHistory, cropRows, latestCommonIndex, deliveries, formatTonnes, parseView, pct, provincialRows, stationKey, yearLabel} from './model.mjs';

const get = id => document.getElementById(id);
const element = (tag, text, cls) => {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
};
const colors = ['#de8059','#a7ca75','#b8788a','#eea34e','#a1b5d5','#d57946','#86c3ad',
  '#ad9779','#96d2d0','#8fb977','#bdb96a','#c296cd','#ddd08d','#9ac9dc','#b0a4cd',
  '#ceb08c','#cb909a','#b3c1b1','#87aaaf','#f1c56a'];
const historyColors = ['#24664f', '#9c5919'];

function swatch(color) {
  const node = element('span', undefined, 'swatch');
  node.style.backgroundColor = color;
  return node;
}

function cellDisplay(value, total, mode) {
  if (value === undefined) return 'No row';
  if (mode === 'share') return total ? pct(100 * value / total) : '—';
  return formatTonnes(value);
}

function renderBin(station, record, rows, side, view, maxTotal) {
  const bin = element('div', undefined, 'station');
  bin.append(element('h3', station.name), element('p', station.province, 'province'));
  const wrap = element('div', undefined, 'bin-wrap');
  wrap.setAttribute('aria-hidden', 'true');
  const wall = element('div', undefined, 'bin-wall');
  // The rectangular wall is the quantitative axis. Roofs and bases have no data area.
  const scale = view.mode === 'share' ? record.total : maxTotal;
  let shown;
  for (const row of rows) {
    const value = row[side];
    if (value === undefined) continue;
    shown = (shown ?? 0) + value;
    const layer = element('div', undefined, 'layer');
    layer.style.height = (scale ? 100 * value / scale : 0) + '%';
    layer.style.backgroundColor = colors[row.index % colors.length];
    layer.title = row.name + ' · ' + formatTonnes(value) + ' t';
    wall.append(layer);
  }
  wrap.append(element('div', undefined, 'roof'), wall, element('div', undefined, 'bin-foot'));
  const selected = view.crop === allCrops ? 'reported deliveries' : view.crop;
  bin.append(wrap, element('strong', cellDisplay(shown, record.total, view.mode), 'quantity'));
  bin.append(element('span', shown === undefined ? 'in this crop year' :
    (view.mode === 'share' ? 'of station deliveries' : 'tonnes · ' + selected), 'unit'));
  return bin;
}

function setup(data) {
  const controls = {a:get('station-a'), b:get('station-b'), year:get('year'), crop:get('crop')};
  const byKey = new Map(data.stations.map(station => [stationKey(station), station]));
  const profiles = get('selected-histories');
  const storyLinks = new Map([...document.querySelectorAll('#station-stories a[data-point]')]
    .map(link => [link.dataset.point, link.href]));
  const params = new URLSearchParams(location.search);
  let view = parseView(data, params, {a:get('controls').dataset.first, b:get('controls').dataset.second});
  for (const select of [controls.a, controls.b]) {
    let group;
    for (const station of data.stations) {
      if (group?.label !== station.province) {
        group = element('optgroup');
        group.label = station.province;
        select.append(group);
      }
      group.append(new Option(station.name, stationKey(station)));
    }
  }
  for (const year of [...data.years].reverse()) {
    controls.year.add(new Option(yearLabel(year), year));
  }
  controls.crop.add(new Option('All crops', allCrops));
  for (const crop of data.crops) controls.crop.add(new Option(crop, crop));

  function renderHistory() {
    const values = cropHistory(data, view);
    const current = data.years.indexOf(view.year);
    const latest = latestCommonIndex(values, view.mode);
    const common = get('latest-common');
    common.disabled = latest < 0 || latest === current;
    common.textContent = latest < 0 ? 'No shared year' : 'Latest shared year · ' + yearLabel(data.years[latest]);
    common.value = data.years[latest] ?? '';
    const note = get('common-note');
    note.hidden = values[current].every(r => r.kg !== undefined && (view.mode !== 'share' || r.total > 0));
    note.textContent = note.hidden ? '' : latest < 0
      ? 'No year has comparable figures for both stations with these settings. Try another crop or switch the scale.'
      : 'A figure is missing for this year. Choose the latest shared year to see values for both stations.';
    get('picked-year').textContent = yearLabel(view.year);
    get('previous-year').disabled = current === 0;
    get('next-year').disabled = current === data.years.length - 1;
    const quantity = v => cellDisplay(v.kg, v.total, view.mode) +
      (v.kg !== undefined && view.mode === 'tonnes' ? ' t' : '');
    const peak = Math.max(1, ...values.flatMap(pair => pair.map(v => v.kg ?? 0)));
    get('history-note').textContent = (view.crop === allCrops ? 'All reported crops' : view.crop) +
      (view.mode === 'share' ? ' as a share of each station’s yearly deliveries.' : ' in tonnes, on one scale across all years.') +
      ' Choose a year to compare it above. A missing bar can mean there is no source row.';
    const key = [view.a, view.b].map((station, i) => {
      const li = element('li');
      li.append(swatch(historyColors[i]), station.name + ', ' + station.province,
        element('strong', quantity(values[current][i])));
      return li;
    });
    get('history-key').replaceChildren(...key);
    const buttons = values.map((pair, j) => {
      const year = data.years[j], btn = element('button', undefined, 'history-year');
      btn.type = 'button';
      btn.setAttribute('aria-pressed', String(year === view.year));
      const details = pair.map((v, i) => {
        const bar = element('i');
        const denom = view.mode === 'share' ? v.total : peak;
        bar.style.height = (denom ? 100 * (v.kg ?? 0) / denom : 0) + '%';
        bar.style.backgroundColor = historyColors[i];
        btn.append(bar);
        return [view.a, view.b][i].name + ' ' + quantity(v);
      });
      const tip = yearLabel(year) + ' · ' + details.join(' · ');
      btn.title = tip;
      btn.setAttribute('aria-label', tip);
      btn.addEventListener('click', () => {
        controls.year.value = year;
        change();
        get('history-plot').children[j].focus();
      });
      return btn;
    });
    get('history-plot').replaceChildren(...buttons);
    get('first-year').textContent = yearLabel(data.years[0]);
    get('last-year').textContent = yearLabel(data.years.at(-1));
  }

  const exact = value => value.toLocaleString('en-CA', {maximumFractionDigits:6});

  function paintProvince(yearIndex) {
    const section = get('province-ledger');
    section.hidden = view.crop === allCrops;
    if (section.hidden) return;
    const rows = provincialRows(data, view.a.province, yearIndex, view.crop);
    const total = rows.reduce((sum,row) => sum + row.kg, 0);
    const selected = rows.find(row => row.name === view.a.name);
    const slice = [view.a.province, view.crop, yearLabel(view.year)].join(' · ');
    get('province-slice').textContent = slice + ' · ' + exact(total / 1000) +
      ' t across ' + rows.length + ' reported shipping points.';
    get('province-calculation').textContent = !selected ? view.a.name + ' has no published row in this selection.' :
      !total ? 'The reported total is zero. A percentage cannot be calculated.' :
      view.a.name + ' accounted for ' + exact(selected.kg / 1000) + ' t ÷ ' + exact(total / 1000) +
      ' t × 100 = ' + (100 * selected.kg / total).toFixed(2) + '% of this province’s reported crop deliveries.';
    get('province-details').hidden = !rows.length;
    get('province-count').textContent = 'Show the ' + rows.length + ' shipping-point source rows';
    get('province-caption').textContent = slice;
    get('province-rows').replaceChildren(...rows.map(row => {
      const tr = element('tr'), station = element('th', row.name);
      station.scope = 'row';
      tr.append(station, element('td',exact(row.kg / 1e6)), element('td',exact(row.kg / 1000)));
      return tr;
    }));
  }

  function showBins() {
    get('comparison').focus({preventScroll:true});
    get('comparison').scrollIntoView({block:'start'});
  }

  function paint() {
    controls.a.value = stationKey(view.a);
    controls.b.value = stationKey(view.b);
    controls.crop.value = view.crop;
    controls.year.value = view.year;
    document.querySelector('input[value="' + view.mode + '"]').checked = true;
    const j = data.years.indexOf(view.year);
    const a = deliveries(view.a, j), b = deliveries(view.b, j);
    const rows = cropRows(data.crops, a, b, view.crop);
    const maxTotal = Math.max(a.total, b.total);
    get('bins').replaceChildren(renderBin(view.a,a,rows,'a',view,maxTotal), renderBin(view.b,b,rows,'b',view,maxTotal));
    get('explain').textContent = yearLabel(view.year) + ' · ' + (view.mode === 'tonnes'
      ? (maxTotal ? 'Both bins use the same scale. A full bin is ' + formatTonnes(maxTotal) + ' t of deliveries.' : 'No delivery tonnage is available for these stations in this crop year.')
      : 'A full bin represents 100% of that station’s reported deliveries.');
    get('ledger-note').textContent = view.mode === 'tonnes' ? 'Tonnes delivered in ' + yearLabel(view.year) + '.' :
      'Percentage of each station’s reported total in ' + yearLabel(view.year) + '.';
    get('restore-all').hidden = view.crop === allCrops;
    if (view.crop === allCrops && rows.length) get('ledger-note').textContent += ' Select a crop to isolate it.';
    profiles.replaceChildren();
    for (const station of new Set([view.a, view.b])) {
      const url = storyLinks.get(stationKey(station));
      if (url) {
        const link = element('a', station.name + ' delivery history →');
        link.href = url;
        profiles.append(link);
      }
    }
    profiles.hidden = !profiles.childElementCount;
    get('head-a').textContent = view.a.name;
    get('head-b').textContent = view.b.name;
    const trs = rows.map(row => {
      const tr = element('tr');
      const th = element('th', undefined, 'grain');
      th.scope = 'row';
      th.append(swatch(colors[row.index % colors.length]));
      if (view.crop === allCrops) {
        const focus = element('button', row.name, 'pick-crop');
        focus.type = 'button';
        focus.addEventListener('click', () => {
          controls.crop.value = row.name;
          change();
          showBins();
        });
        th.append(focus);
      } else th.append(row.name);
      tr.append(th, element('td',cellDisplay(row.a,a.total,view.mode),row.a === undefined ? 'missing' : ''),
        element('td',cellDisplay(row.b,b.total,view.mode),row.b === undefined ? 'missing' : ''));
      return tr;
    });
    if (!trs.length) {
      const tr = element('tr'), td = element('td','No matching delivery records for this selection.');
      td.colSpan = 3;
      tr.append(td);
      trs.push(tr);
    }
    get('grain-rows').replaceChildren(...trs);
    get('status').textContent = view.a.name + ' and ' + view.b.name + ', ' + yearLabel(view.year) + '. ' + rows.length + ' crops shown.';
    renderHistory();
    paintProvince(j);
  }

  function change() {
    view = {a:byKey.get(controls.a.value), b:byKey.get(controls.b.value), year:controls.year.value,
      crop:controls.crop.value, mode:document.querySelector('input[name=mode]:checked').value};
    const url = new URL(location.href);
    for (const [name, value] of Object.entries({...view, a:stationKey(view.a), b:stationKey(view.b)})) {
      url.searchParams.set(name,value);
    }
    if (url.hash === '#sunflowers') url.hash = 'comparison';
    history.replaceState(null,'',url);
    paint();
  }

  get('controls').addEventListener('change',change);
  get('swap-stations').addEventListener('click', () => {
    [controls.a.value, controls.b.value] = [controls.b.value, controls.a.value];
    change();
  });
  get('latest-common').addEventListener('click', () => {
    controls.year.value = get('latest-common').value;
    change();
    showBins();
  });
  get('restore-all').addEventListener('click', () => {
    controls.crop.value = allCrops;
    change();
    showBins();
  });
  get('back-bins').addEventListener('click', showBins);
  get('see-history').addEventListener('click', () => get('history-title').focus());
  for (const [id, step] of [['previous-year', -1], ['next-year', 1]]) {
    get(id).addEventListener('click', () => {
      controls.year.value = data.years[data.years.indexOf(view.year) + step];
      change();
      if (get(id).disabled) get(step > 0 ? 'previous-year' : 'next-year').focus();
    });
  }
  document.querySelector('fieldset').addEventListener('change',change);
  paint();
  for (const section of ['controls','comparison','history']) get(section).hidden = false;
  get('load').hidden = true;
  sunflowers(data, ([first,second],year,basis) => {
    controls.a.value = stationKey(first);
    controls.b.value = stationKey(second);
    controls.crop.value = 'Sunflower';
    controls.year.value = year;
    document.querySelector('input[name=mode][value="' + (basis === 'mix' ? 'share' : 'tonnes') + '"]').checked = true;
    change();
    showBins();
  });
  if (location.hash === '#province-ledger' && !get('province-ledger').hidden) get('province-ledger').scrollIntoView();
}

fetch(new URL('./data/grain.json',import.meta.url))
  .then(response => {
    if (!response.ok) throw new Error('Data file unavailable');
    return response.json();
  }).then(setup).catch(() => {
    get('load').textContent = 'The comparison could not load. Open a station comparison below for the figures, or reload this page.';
  });
