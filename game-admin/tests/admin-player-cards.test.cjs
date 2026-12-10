const test=require('node:test'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const {fixture}=require('./fixture.cjs'),Cards=require('../functions/cards.cjs'),D=require('../functions/domain.cjs');
const actor=(groupId='A')=>({uid:'alice',accountId:'alice',groupId});
const read=f=>f.admin('playerCardCollection',{uid:'alice',groupId:'A'});
const set=(f,cardId,counts,expectedRevision=0,extra={})=>f.admin('setPlayerCardCounts',{uid:'alice',groupId:'A',cardId,counts,expectedRevision,reason:'測試玩家卡冊調整'},extra);
const farm=f=>f.db.data.get('groups/A/users/alice').farm;
test('read uses profile and explicit group, lists both card types and all five tiers',async()=>{
 const f=await fixture(),r=await read(f);assert.equal(r.uid,'alice');assert.equal(r.groupId,'A');assert.equal(r.types.length,2);assert.equal(r.rarities.length,5);assert.equal(r.revision,0);
 assert.deepEqual(r.cards.clean_hen,[0,0,0,0,0]);
 await assert.rejects(f.admin('playerCardCollection',{uid:'bob',groupId:'B'}),{code:'failed-precondition'});
 assert.equal((await f.admin('playerCardCollection',{uid:'alice',groupId:'A',accountId:'bob'})).accountId,'alice');
});
test('set counts updates canonical ownership/effects, preserves other groups and permanent unlocks',async()=>{
 const f=await fixture();await set(f,'harvest_hen',[1,2,0,0,1]);assert.equal(farm(f).cardProductionSpeedBp,1000);
 await set(f,'clean_hen',[0,0,0,0,2],1);assert.equal(farm(f).cardDirtReductionBp,3000);
 assert.equal(f.db.data.get('groups/A/users/alice').keep,'unchanged');assert.equal(farm(f).coins,100);
 assert.equal(f.db.data.has(Cards.ownerPath(actor('B'))),false);
 await set(f,'clean_hen',[0,0,0,0,0],2);assert.equal(farm(f).cardDirtReductionBp,0);assert.equal(farm(f).cardProductionSpeedBp,1000);
 const r=await read(f);assert.equal(r.unlocked.clean_hen[4],true);assert.deepEqual(r.cards.clean_hen,[0,0,0,0,0]);
});
test('new card effect settles prior production at previous ability, never retroactive',async()=>{
 const f=await fixture(),P=await import('../functions/game/poultry.js');f.clock(f.now()+4*P.HOUR);
 await set(f,'clean_hen',[0,0,0,0,1]);assert.equal(farm(f).cleanliness,2);assert.equal(farm(f).cardDirtReductionBp,3000);
});
test('admin request replay is idempotent, payload reuse and stale revisions are rejected',async()=>{
 const f=await fixture(),requestId=crypto.randomUUID(),payload={uid:'alice',groupId:'A',cardId:'clean_hen',counts:[3,0,0,0,0],expectedRevision:0,reason:'修正數量'};
 await f.admin('setPlayerCardCounts',payload,{data:{action:'setPlayerCardCounts',payload,requestId}});
 const r=await f.admin('setPlayerCardCounts',payload,{data:{action:'setPlayerCardCounts',payload,requestId}});assert.equal(r.replayed,true);assert.equal((await read(f)).revision,1);
 await assert.rejects(set(f,'clean_hen',[4,0,0,0,0],0),{code:'failed-precondition'});
 const other={...payload,counts:[9,0,0,0,0]};await assert.rejects(f.admin('setPlayerCardCounts',other,{data:{action:'setPlayerCardCounts',payload:other,requestId}}),{code:'invalid-argument'});
 const audit=[...f.db.data.entries()].filter(([p,v])=>p.startsWith('ops_audit/')&&v.action==='setPlayerCardCounts'&&v.result==='success');assert.equal(audit.length,1);assert.deepEqual(audit[0][1].before.cards.clean_hen,[0,0,0,0,0]);assert.equal(audit[0][1].reason,'修正數量');
});
test('players and revoked admins cannot query or change cards; invalid quantities do not mutate',async()=>{
 const f=await fixture();await assert.rejects(f.admin('playerCardCollection',{uid:'alice',groupId:'A'},{auth:f.request().auth}),{code:'permission-denied'});
 for(const counts of [[-1,0,0,0,0],[1.2,0,0,0,0],[1,2],[Cards.MAX_COPIES+1,0,0,0,0]])await assert.rejects(set(f,'clean_hen',counts));
 assert.equal(f.db.data.has(Cards.ownerPath(actor())),false);f.revoke();await assert.rejects(set(f,'clean_hen',[1,0,0,0,0]),{code:'permission-denied'});
});
test('gift catalog exposes card types/rarities and saves a card-only diamond gift',async()=>{
 const f=await fixture(),catalog=await f.admin('catalog');assert.equal(catalog.cards.length,2);assert.equal(catalog.cardRarities.length,5);assert.equal(catalog.limits.card,1000);
 await f.admin('saveGift',f.gift({rewards:[{kind:'card',cardId:'clean_hen',tier:4,amount:2}]}));
 const request=f.request(),first=await f.service.redeem(request),again=await f.service.redeem(request);assert.equal(again.replayed,true);assert.equal(first.rewards[0].tier,4);
 assert.deepEqual((await read(f)).cards.clean_hen,[0,0,0,0,2]);assert.equal(farm(f).cardDirtReductionBp,3000);assert.equal(farm(f).coins,100);
 await assert.rejects(f.service.redeem(f.request('alice','SUMMER2026',crypto.randomUUID(),'B')),{code:'already-exists'});assert.equal(f.db.data.has(Cards.ownerPath(actor('B'))),false);
});
test('mixed gift card/coin/item delivery is atomic on full inventory and retry awards once',async()=>{
 const f=await fixture();farm(f).warehouseLimit=1;
 const rewards=[{kind:'coins',amount:50},{kind:'item',itemKey:'worms',amount:3},{kind:'card',cardId:'harvest_hen',tier:1,amount:2}];
 await f.admin('saveGift',f.gift({rewards}));const request=f.request();await assert.rejects(f.service.redeem(request),{code:'resource-exhausted'});
 assert.equal(farm(f).coins,100);assert.equal(f.db.data.has(Cards.ownerPath(actor())),false);
 farm(f).warehouseLimit=100;await f.service.redeem(request);await f.service.redeem(request);assert.equal(farm(f).coins,150);assert.equal(farm(f).worms,3);assert.deepEqual((await read(f)).cards.harvest_hen,[0,2,0,0,0]);
});
test('unknown cards, invalid gift tiers and overflow are rejected without paying coins',async()=>{
 const f=await fixture();await assert.rejects(f.admin('saveGift',f.gift({rewards:[{kind:'card',cardId:'forged_card',tier:0,amount:1}]})),{code:'invalid-argument'});
 await assert.rejects(f.admin('saveGift',f.gift({rewards:[{kind:'card',cardId:'clean_hen',tier:5,amount:1}]})),{code:'invalid-argument'});
 await set(f,'clean_hen',[Cards.MAX_COPIES,0,0,0,0]);await f.admin('saveGift',f.gift({rewards:[{kind:'coins',amount:50},{kind:'card',cardId:'clean_hen',tier:0,amount:1}]}));
 await assert.rejects(f.service.redeem(f.request()),{code:'resource-exhausted'});assert.equal(farm(f).coins,100);assert.equal((await read(f)).cards.clean_hen[0],Cards.MAX_COPIES);
});
