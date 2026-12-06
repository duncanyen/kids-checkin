import test from 'node:test';
import assert from 'node:assert/strict';
import { rankFarmPlayers, monsterRankingPatch, MONSTER_RANKING_FIELD, RANKING_MONSTERS, theftRankingPatch, theftRankingStatus, THEFT_RANKING_START, THEFT_RANKING_END, THEFT_RANKING_FIELD, FARM_RANKINGS } from '../js/farm/ranking-core.js';
import { readFileSync } from 'node:fs';

test('rankings separate the same account across groups, deduplicate farms and cap at ten', () => {
    const rows = Array.from({length:15}, (_,i) => ({ groupId:'A', groupName:'同名群組', accountId:`p${String(i).padStart(2,'0')}`,name:`玩家${i}`,farm:{stolenEggs20261207:i} }));
    rows.push({groupId:'B',groupName:'同名群組',accountId:'p01',name:'玩家1',farm:{stolenEggs20261207:20}},
        {groupId:'A',accountId:'zero',farm:{}}, {groupId:'A',accountId:'bad',farm:{stolenEggs20261207:Infinity}});
    const original=structuredClone(rows), result=rankFarmPlayers(rows,'stolenEggs20261207');
    assert.equal(result.length,10);assert.equal(result[0].accountId,'p01');assert.equal(result[0].score,20);
    assert.equal(result[0].groupId,'B');assert.equal(result[1].score,14);assert.deepEqual(rows,original);
    const farms=[{groupId:'B',groupName:'乙',accountId:'same',name:'玩家',farm:{n:3}}, {groupId:'A',groupName:'甲',accountId:'same',name:'玩家',farm:{n:4}}];
    assert.deepEqual(rankFarmPlayers([...farms,farms[1]],'n').map(row=>[row.groupId,row.groupName,row.score]),[['A','甲',4],['B','乙',3]]);
    assert.deepEqual(rankFarmPlayers(farms.map(row=>({...row,farm:{n:2}})),'n').map(row=>row.groupId),['A','B']);
});

test('ranking reads exclude closed villages, removed members/profiles and mid-read privacy changes', async () => {
    const groups=[{id:'A',name:'甲',members:['self','removed','ex-member'],farmVillageVisibility:'public'},
        {id:'B',name:'乙',members:['self'],farmVillageVisibility:'public'},
        {id:'C',name:'丙',members:['other'],farmVillageVisibility:'public'}];
    const docs={
        'groups/A':{...groups[0],members:['self','removed']},
        'groups/B':groups[1], 'groups/C':{...groups[2],farmVillageVisibility:'private'},
        'groups/A/users/self':{farm:{stolenEggs20261207:3}},'groups/B/users/self':{farm:{stolenEggs20261207:4}},
        'groups/A/users/ex-member':{farm:{stolenEggs20261207:500}},'groups/C/users/other':{farm:{stolenEggs20261207:600}},
    };
    const profiles=[{accountId:'self',name:'我'},{accountId:'removed',role:'removed'},{accountId:'ex-member'},{accountId:'other'}];
    globalThis.__rankingFixture={groups,docs,profiles};
    const source=readFileSync(new URL('../js/farm/rankings.js',import.meta.url),'utf8').replace(/^(import|export) .* from .*;\n/gm,'');
    const core=readFileSync(new URL('../js/farm/ranking-core.js',import.meta.url),'utf8');
    const mock=`const {groups,docs,profiles}=globalThis.__rankingFixture,db={},PRIVATE_IDENTITY_ENABLED=false;
      const doc=(_, ...bits)=>bits.join('/'),collection=doc,query=(ref,filter)=>filter,where=(_,__,ids)=>ids;
      const getDoc=async path=>({exists:()=>!!docs[path],data:()=>structuredClone(docs[path])});
      const getDocs=async ids=>({forEach:cb=>profiles.filter(p=>ids.includes(p.accountId)).forEach(p=>cb({data:()=>p}))});
      const isPublicVillage=g=>g?.farmVillageVisibility==='public',listPublicVillages=async()=>groups;`;
    const mod=await import('data:text/javascript;base64,'+Buffer.from(mock+core+source).toString('base64'));
    const result=await mod.loadFarmRanking({groupId:'A',accountId:'self'});
    assert.equal(result.length,2);assert.equal(result[0].score,4);assert.equal(result[0].groupId,'B');assert.equal(result[0].groupName,'乙');assert.equal(result[1].score,3);assert.equal(result[1].groupName,'甲');
    await assert.rejects(mod.loadFarmRanking({groupId:'A',accountId:'outsider'}),/不在此村落/);
    docs['groups/A'].farmVillageVisibility='private';
    assert.equal((await mod.loadFarmRanking({groupId:'A',accountId:'self'}))[0].score,4);
});

test('fixed Taipei contest dates include the start and exclude the midnight cutoff', () => {
    assert.equal(FARM_RANKINGS.stolenEggs.period, '記錄期間：2026/12/07 06:00:00～2026/12/14 00:00:00（台灣時間）');
    assert.equal(THEFT_RANKING_START, Date.parse('2026-12-06T22:00:00Z'));
    assert.equal(THEFT_RANKING_END, Date.parse('2026-12-13T16:00:00Z'));
    const farm = { [THEFT_RANKING_FIELD]: 8, stolenEggsTotal: 999 };
    assert.deepEqual(theftRankingPatch(farm, { now: THEFT_RANKING_START - 1, publicVillage: true }), {});
    assert.deepEqual(theftRankingPatch(farm, { now: THEFT_RANKING_START, publicVillage: true }), { ['farm.'+THEFT_RANKING_FIELD]: 9 });
    assert.deepEqual(theftRankingPatch(farm, { now: Date.parse('2026-12-09T00:00:00+08:00'), publicVillage: true }), { ['farm.'+THEFT_RANKING_FIELD]: 9 });
    assert.deepEqual(theftRankingPatch(farm, { now: THEFT_RANKING_END - 1, publicVillage: true }), { ['farm.'+THEFT_RANKING_FIELD]: 9 });
    assert.deepEqual(theftRankingPatch(farm, { now: THEFT_RANKING_END, publicVillage: true }), {});
    assert.deepEqual(theftRankingPatch(farm, { now: THEFT_RANKING_START, publicVillage: false }), {});
    assert.deepEqual(theftRankingPatch({ stolenEggsTotal: 999 }, { now: THEFT_RANKING_START, publicVillage: true }), { ['farm.'+THEFT_RANKING_FIELD]: 1 });
    assert.equal(theftRankingStatus(THEFT_RANKING_START - 1), '尚未開始');
    assert.equal(theftRankingStatus(THEFT_RANKING_END - 1), '記錄中');
    assert.equal(theftRankingStatus(THEFT_RANKING_END), '已截止');
    assert.equal(farm[THEFT_RANKING_FIELD],8);
});

test('new contest resets every previous participant and only accumulates the new period',()=>{
    const previous=[1,300,9999].map((score,i)=>({groupId:'A',accountId:'p'+i,farm:{stolenEggs20261130:score,stolenEggs20261109:score,stolenEggs20261116:score,stolenEggs20261123:score,stolenEggsTotal:score+100}}));
    const original=structuredClone(previous);
    assert.equal(THEFT_RANKING_FIELD,'stolenEggs20261207');
    assert.deepEqual(rankFarmPlayers(previous,THEFT_RANKING_FIELD),[]);
    for(const row of previous)assert.deepEqual(theftRankingPatch(row.farm,{now:THEFT_RANKING_START,publicVillage:true}),{'farm.stolenEggs20261207':1});
    assert.deepEqual(previous,original,'reading or beginning the new period must not alter the archived scores');
    const current=[...previous,{groupId:'B',accountId:'new',farm:{stolenEggs20261109:99999,stolenEggs20261207:2}}];
    assert.deepEqual(rankFarmPlayers(current,THEFT_RANKING_FIELD).map(row=>[row.accountId,row.score]),[['new',2]]);
});

test('optimized ranking uses server rows and never full-scans on authorization/network failures',async()=>{
 const source=readFileSync(new URL('../js/farm/rankings.js',import.meta.url),'utf8').replace(/^(import|export) .* from .*;\n/gm,'');
 const core=readFileSync(new URL('../js/farm/ranking-core.js',import.meta.url),'utf8');
 globalThis.__rankingAPIResult={rows:[{accountId:'a',groupId:'A',score:4}]};
 const mock=`const PRIVATE_IDENTITY_ENABLED=true,db={},createGameOperationsClient=()=>({farmRanking:async()=>{if(globalThis.__rankingAPIResult.error)throw Object.assign(Error('denied'),{code:globalThis.__rankingAPIResult.error});return{ranking:'stolenEggs',scoreField:globalThis.__rankingAPIResult.oldPeriod?'stolenEggs20261116':'stolenEggs20261207',rows:globalThis.__rankingAPIResult.rows}}});const getDoc=()=>{throw Error('must not full scan')};`;
 const mod=await import('data:text/javascript;base64,'+Buffer.from(mock+core+source).toString('base64'));
 assert.deepEqual(await mod.loadFarmRanking({groupId:'A',accountId:'a'}),globalThis.__rankingAPIResult.rows);
 globalThis.__rankingAPIResult.oldPeriod=true;await assert.rejects(mod.loadFarmRanking({groupId:'A',accountId:'a'}),/服務正在同步/);delete globalThis.__rankingAPIResult.oldPeriod;
 for(const code of ['functions/permission-denied','functions/unavailable']){globalThis.__rankingAPIResult.error=code;await assert.rejects(mod.loadFarmRanking({groupId:'A',accountId:'a'}),{code});}
});

test('monster contest shares dates and ranking rules, counts all ten monster types and starts at zero',()=>{
 assert.equal(FARM_RANKINGS.monsterKills.period,FARM_RANKINGS.stolenEggs.period);
 assert.equal(MONSTER_RANKING_FIELD,'monsterKills20261207');assert.equal(RANKING_MONSTERS.length,10);
 for(const monster of RANKING_MONSTERS){
  const options={monster,now:THEFT_RANKING_START,publicVillage:true};
  const farm={stolenEggs20261116:999,stolenEggs20261207:5,monsterKills20261116:100,monsterKills20261123:77};
  assert.deepEqual(monsterRankingPatch(farm,options),{'farm.monsterKills20261207':1});
  assert.deepEqual(monsterRankingPatch(farm,{...options,now:THEFT_RANKING_START-1}),{});
  assert.deepEqual(monsterRankingPatch(farm,{...options,now:THEFT_RANKING_END-1}),{'farm.monsterKills20261207':1});
  assert.deepEqual(monsterRankingPatch(farm,{...options,now:THEFT_RANKING_END}),{});
  assert.deepEqual(monsterRankingPatch(farm,{...options,publicVillage:false}),{});
 }
 assert.deepEqual(monsterRankingPatch({}, {monster:'unknown',now:THEFT_RANKING_START,publicVillage:true}),{});
});

// The exact preceding week is archival data, including the six-hour contest gap.
test('November 30 scores remain archived and the December 7 pre-start gap cannot score',()=>{
 const old={stolenEggs20261130:42,monsterKills20261130:81},original=structuredClone(old);
 for(const now of [Date.parse('2026-12-06T23:59:59+08:00'),Date.parse('2026-12-07T00:00:00+08:00'),Date.parse('2026-12-07T05:59:59.999+08:00')]){
  assert.deepEqual(theftRankingPatch(old,{now,publicVillage:true}),{});
  assert.deepEqual(monsterRankingPatch(old,{now,publicVillage:true,monster:'wolf'}),{});
 }
 for(const key of ['stolenEggs','monsterKills'])assert.deepEqual(rankFarmPlayers([{groupId:'A',accountId:'alice',farm:old}],FARM_RANKINGS[key].field),[]);
 assert.deepEqual(theftRankingPatch(old,{now:THEFT_RANKING_START,publicVillage:true}),{'farm.stolenEggs20261207':1});
 assert.deepEqual(monsterRankingPatch(old,{now:THEFT_RANKING_START,publicVillage:true,monster:'hornet'}),{'farm.monsterKills20261207':1});
 assert.deepEqual(old,original);
});
