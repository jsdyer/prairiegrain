export const allCrops = 'all';
export const stationKey = station => station.province + '/' + station.name;
export const yearLabel = year => year.slice(0, 4) + '–' + year.slice(-2);
export const formatTonnes = kg => kg > 0 && kg < 100 ? '<0.1' : (kg / 1000).toLocaleString('en-CA', {maximumFractionDigits: 1});
export const pct = value => value > 0 && value < 0.1 ? '<0.1%' : value.toLocaleString('en-CA', {maximumFractionDigits: 1}) + '%';

export function deliveries(station, yearIndex) {
  const row = station.years[yearIndex];
  const amounts = new Map();
  if (row) {
    for (let i = 0; i < row.length; i += 2) amounts.set(row[i], row[i + 1]);
  }
  return {amounts, total: [...amounts.values()].reduce((sum, n) => sum + n, 0)};
}

export function cropRows(crops, a, b, focus) {
  return crops.map((name, index) => ({name, index, a: a.amounts.get(index), b: b.amounts.get(index)}))
    .filter(row => (row.a !== undefined || row.b !== undefined) &&
      (focus === allCrops || row.name === focus))
    .sort((x, y) => ((y.a ?? 0) + (y.b ?? 0)) - ((x.a ?? 0) + (x.b ?? 0)));
}

// Keep an explicitly reported zero separate from an absent station or crop.
export function cropHistory(data, view) {
  const cropIndex = data.crops.indexOf(view.crop);
  return data.years.map((year, i) => [view.a, view.b].map(station => {
    const {amounts, total} = deliveries(station, i);
    const kg = view.crop === allCrops ? (amounts.size ? total : undefined) : amounts.get(cropIndex);
    return {kg, total};
  }));
}

export function latestCommonIndex(history, mode) {
  // Shares require a nonzero denominator at each station.
  for (let i = history.length - 1; i >= 0; i--) {
    if (history[i].every(r => r.kg !== undefined && (mode !== 'share' || r.total > 0))) return i;
  }
  return -1;
}

export function parseView(data, params, preset) {
  const byKey = new Map(data.stations.map(station => [stationKey(station), station]));
  const a = byKey.get(params.get('a')) || byKey.get(preset.a) || data.stations[0];
  const b = byKey.get(params.get('b')) || byKey.get(preset.b) || data.stations.at(-1);
  const year = data.years.includes(params.get('year')) ? params.get('year') : data.years.at(-1);
  const crop = data.crops.includes(params.get('crop')) ? params.get('crop') : allCrops;
  const mode = params.get('mode') === 'share' ? 'share' : 'tonnes';
  return {a, b, year, crop, mode};
}

export function provincialRows(data, province, yearIndex, crop) {
  const cropIndex = data.crops.indexOf(crop);
  const rows = [];
  for (const station of data.stations) {
    if (station.province !== province) continue;
    const kg = deliveries(station, yearIndex).amounts.get(cropIndex);
    if (kg !== undefined) rows.push({name:station.name, kg});
  }
  return rows.sort((a,b) => b.kg - a.kg || a.name.localeCompare(b.name,'en'));
}
