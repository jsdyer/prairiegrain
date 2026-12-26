import test from 'node:test';
import assert from 'node:assert/strict';
import {cropHistory, latestCommonIndex, cropRows, deliveries, parseView, formatTonnes, pct} from '../web/model.mjs';
const a = {name:'A',province:'Prairies',years:[[0,100,1,200],null]};
const b = {name:'B',province:'Prairies',years:[[0,0,2,250],[1,10]]};
const data = {stations:[a,b], years:['2023-2024','2024-2025'], crops:['Wheat','Rye','Oat']};
test('totals and rank preserve a reported zero separately from a missing row', () => {
  const first = deliveries(a,0), second = deliveries(b,0);
  assert.equal(first.total,300);
  assert.deepEqual(cropRows(data.crops,first,second,'all').map(r=>r.name),['Oat','Rye','Wheat']);
  const wheat = cropRows(data.crops,first,second,'Wheat')[0];
  assert.equal(wheat.b,0);
  assert.equal(cropRows(data.crops,first,second,'Rye')[0].b,undefined);
  assert.equal(deliveries(a,1).amounts.size,0);
});
test('deep links accept every source station and sanitize unknown options', () => {
  const preset = {a:'Prairies/A',b:'Prairies/B'};
  assert.equal(parseView(data,new URLSearchParams('a=Prairies/B&year=2023-2024&crop=Rye&mode=share'),preset).a,b);
  assert.equal(parseView(data,new URLSearchParams('year=nonsense&crop=<x>'),preset).year,'2024-2025');
  assert.equal(parseView(data,new URLSearchParams('year=nonsense&crop=<x>'),preset).crop,'all');
});
test('small published quantities retain a visible positive value', () => {
  assert.equal(formatTonnes(2),'<0.1');
  assert.equal(pct(0.004),'<0.1%');
});

test('the latest shared year depends on the crop and a usable share denominator', () => {
  const station = {...a, years:[[0,100],[0,0]]};
  const other = {...b, years:[[0,0,1,10],[0,50]]};
  const wheat = cropHistory(data,{a:station,b:other,crop:'Wheat'});
  assert.equal(latestCommonIndex(wheat,'tonnes'),1);
  assert.equal(latestCommonIndex(wheat,'share'),0);
  assert.equal(latestCommonIndex(cropHistory(data,{a,b,crop:'all'}),'tonnes'),0);
  assert.equal(latestCommonIndex(cropHistory(data,{a,b,crop:'Rye'}),'tonnes'),-1);
});

import {readFileSync} from 'node:fs';
import {flowerHistory} from '../web/model.mjs';
const grains = JSON.parse(readFileSync(new URL('../web/data/grain.json', import.meta.url)));
const config = JSON.parse(readFileSync(new URL('../sources.json', import.meta.url))).sunflowers;
test('same sunflower delivery, two denominators before rounding', () => {
  const history = flowerHistory(grains,config);
  const row = history.find(r => r.year === '2024-2025');
  assert.equal(row.total,21127165);
  const [left,right] = row.points;
  assert.equal(left.kg, 18331321);
  assert.equal(left.record.total,92335963);
  assert.equal(pct(left.crop),'86.8%');
  assert.equal(pct(left.mix),'19.9%');
  assert.equal(pct(right.crop),'6.6%');
  assert.equal(pct(right.mix),'100%');
  assert.equal(history.find(r => r.points.every(p => p.kg !== undefined)).year,'2012-2013');
  assert.deepEqual(history.filter(r => r.year <= '2024-2025').map(r => r.leaders[0]),
    [...Array(6).fill('Deloraine'), ...Array(13).fill('Winkler')]);
});
test('extra stations, ties, zero denominators and scope', () => {
  const point = (name,row,province='Manitoba') => ({name,province,years:[row]});
  const d = {years:['2001-2002'],crops:['Sunflower','Oat'],stations:[
    point('Deloraine',[0,0]),point('Winkler',[1,33]),point('Outside',[0,100],'Alberta')
  ]};
  const empty = flowerHistory(d,config)[0];
  assert.equal(empty.total,0);
  assert.equal(empty.points[0].kg,undefined);
  assert.equal(empty.points[1].kg,0);
  assert.equal(empty.points[1].mix,undefined);
  assert.equal(empty.points[1].crop,undefined);
  assert.deepEqual(empty.leaders,[]);
  d.stations.push(point('New',[0,12]),point('Another',[0,12]));
  const row = flowerHistory(d,config)[0];
  assert.deepEqual(row.leaders,['Another','New']);
  assert.equal(row.total,24);
  assert.equal(row.points[1].crop,0);
  assert.deepEqual(flowerHistory(d,{...config,a:'Gone'}),[]);
});
