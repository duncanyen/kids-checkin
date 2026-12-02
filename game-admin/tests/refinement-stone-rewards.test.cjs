const test=require('node:test'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const S=require('../functions/refinement-stone-rewards.cjs'),C=require('../functions/chests.cjs'),D=require('../functions/domain.cjs'),{fixture}=require('./helpers/stone-reward-fixture.cjs'),DAY=86400000;
test('stone defaults cover real monster IDs and preserve all base chest settings',()=>{
 const cfg=S.defaults();for(const id of ['wolf','tiger','gorilla'])assert.equal(cfg.chests[id].chanceBp,1000);for(const id of ['mole','dragon','eagle'])assert.equal(cfg.chests[id].chanceBp,2000);for(const id of ['cobra','giant'])assert.deepEqual([cfg.chests[id].chanceBp,cfg.chests[id].min,cfg.chests[id].max],[5000,1,2]);assert.equal(cfg.chests.hornet.enabled,false);assert.equal(cfg.checkin.days[3].min,1);assert.equal(cfg.checkin.days[7].min,3);assert.equal(cfg.mission.min,1);assert.equal(JSON.stringify(cfg).includes('dropRate'),false);assert.deepEqual(S.validate(cfg),cfg);
 for(const mutate of [c=>c.mission.chanceBp=10001,c=>c.chests.cobra.min=3,c=>c.gift.chanceBp=50,c=>c.extensions.weekly.enabled=true,c=>delete c.chests.hornet,c=>c.checkin.days[3].claimLimit=2]){const c=structuredClone(cfg);mutate(c);assert.throws(()=>S.validate(c));}
 assert.equal(C.DEFAULTS.wolf.dropRate,20);assert.equal(C.DEFAULTS.eagle.dropRate,50);assert.equal(C.DEFAULTS.giant.dropRate,80);
});
test('seven original checkin gold payouts unchanged; only days 3 and 7 add stones once',async()=>{
 const f=await fixture();let gold=100;
 for(let day=1;day<=7;day++){const state=await f.status(),expected=day===7?1000:100;const results=await Promise.all(Array.from({length:4},()=>f.claim('checkin',state)));assert.equal(results.filter(r=>!r.replayed).length,1);assert.equal(results[0].amount,expected);assert.equal(results[0].refinementStoneReward.quantity,day===3?1:day===7?3:0);gold+=expected;assert.equal(f.farm().coins,gold);f.clock.stamp+=DAY;}
 assert.equal(f.farm().refinementStones,4);assert.equal(f.farm().coins,1700);assert.equal((await f.db.collection('ops_daily_grants').get()).size,7);
});
test('all original mission conditions required, Taipei daily grant atomic across devices/groups and resets next day',async()=>{
 const f=await fixture();await assert.rejects(f.claim('mission'),{code:'failed-precondition'});await f.complete();const state=await f.status();assert.equal(state.challenges.mission.canClaim,true);const r=await Promise.all([f.claim('mission',state),f.claim('mission',state)]);assert.equal(r[0].amount,200);assert.equal(r[0].transactionId,r[1].transactionId);assert.equal(f.farm().refinementStones,1);assert.equal(f.farm().coins,300);
 await f.complete('B');await f.claim('mission',null,'B');assert.equal(f.farm('B').refinementStones,1);assert.equal(f.farm().refinementStones,1);
 f.clock.stamp+=DAY;await assert.rejects(f.claim('mission',state),{code:'deadline-exceeded'});await assert.rejects(f.claim('mission'),{code:'failed-precondition'});await f.complete();const next=await f.claim('mission');assert.equal(next.amount,400);assert.equal(f.farm().refinementStones,2);
});
test('previously claimed checkin never backfills when source enabled later',async()=>{
 const f=await fixture();f.flags.enabled=false;const c=S.defaults('day-one-test');c.checkin.days[1]=S.rule('checkin-day');f.flags.enabled=true;await f.publish(c,1);f.flags.enabled=false;const state=await f.status(),old=await f.claim('checkin',state);assert.equal(old.refinementStoneReward,undefined);f.flags.enabled=true;const replay=await f.claim('checkin',state);assert.equal(replay.replayed,true);assert.equal(replay.refinementStoneReward,undefined);assert.equal(f.farm().refinementStones,undefined);assert.equal((await f.status()).challenges.checkin.refinementStoneReward,undefined);
});
test('daily delivery failure rolls back gold, stones and grant; same claim retries safely',async()=>{
 const f=await fixture();await f.complete();const state=await f.status();f.db.failAward=true;await assert.rejects(f.claim('mission',state),/simulated/);assert.equal(f.farm().coins,100);assert.equal(f.farm().refinementStones,undefined);assert.equal((await f.db.collection('ops_daily_grants').get()).size,0);await f.claim('mission',state);assert.equal(f.farm().coins,300);assert.equal(f.farm().refinementStones,1);
});
test('disabled global adds no source reads and no stones; malformed auto source does not block original gold',async()=>{
 const f=await fixture({enabled:false});let reads=0;await f.db.runTransaction(async t=>{const wrapped={get:r=>{reads++;return t.get(r);}};assert.equal(await f.stone.dailyPreview(wrapped,{type:'checkin',day:3},f.clock.stamp),null);assert.equal(await f.stone.captureChest(wrapped,'wolf',f.clock.stamp),null);});assert.equal(reads,0);const old=await f.claim();assert.equal(old.amount,100);assert.equal(f.farm().refinementStones,undefined);
 f.flags.enabled=true;await f.publish(S.defaults());f.db.data.get(S.versionPath('stone-rewards-v1')).contentHash='corrupt';f.clock.stamp+=DAY;const next=await f.claim();assert.equal(next.amount,100);assert.equal(next.refinementStoneReward,undefined);
 const g=await fixture(),off=S.defaults('sources-off');off.mission.enabled=false;off.checkin.enabled=false;off.chests.eagle.enabled=false;await g.publish(off,1);await g.complete();const task=await g.claim('mission');assert.equal(task.amount,200);assert.equal(task.refinementStoneReward.quantity,0);for(let i=0;i<3;i++){await g.claim();g.clock.stamp+=DAY;}assert.equal(g.farm().refinementStones,undefined);const box=(await g.win()).result.chest;const opened=(await g.api.handle(g.request('openChest',{chestId:box.id}))).result;assert.equal(opened.coins,100);assert.equal(opened.refinementStoneReward.quantity,0);assert.equal(g.farm().eagleFeathers,1);
});
test('new chest locks material version at drop; changed config cannot change opening, old boxes stay unchanged',async()=>{
 const f=await fixture(),base=structuredClone(C.DEFAULTS.eagle);f.flags.enabled=false;const old=(await f.win()).result.chest;f.flags.enabled=true;const fresh=(await f.win()).result.chest;const chest=f.db.data.get(C.ownerPath(f.actor)+'/'+fresh.id);assert.deepEqual(chest.snapshot,base);assert.equal(chest.refinementStoneReward.version,'stone-rewards-v1');
 const changed=S.defaults('stone-v2');changed.chests.eagle=S.rule('box-open',99,99);await f.publish(changed,1);
 const a=(await f.api.handle(f.request('openChest',{chestId:old.id}))).result;assert.equal(a.refinementStoneReward,undefined);assert.equal(a.coins,100);
 const req=f.request('openChest',{chestId:fresh.id}),answers=await Promise.all([f.api.handle(req),f.api.handle(f.request('openChest',{chestId:fresh.id}))]);assert.equal(answers[0].result.refinementStoneReward.version,'stone-rewards-v1');assert.equal(f.farm().refinementStones,1);assert.equal(f.farm().eagleFeathers,2);assert.equal(f.farm().coins,300);assert.equal(f.farm().chestCount,0);await f.api.handle(req);assert.equal(f.farm().refinementStones,1);
});
test('zero, exact threshold, maximum quantity and full chance use independent inclusive secure draws',async()=>{
 for(const [value,expected]of [[0,1],[1999,1],[2000,0],[9999,0]]){const f=await fixture({random:upper=>upper===10000?value:upper-1}),b=(await f.win()).result.chest;const opened=(await f.api.handle(f.request('openChest',{chestId:b.id}))).result;assert.equal(opened.refinementStoneReward.quantity,expected);assert.equal(opened.coins,100,'material RNG must not consume the base gold stream');}
 for(const [value,expected]of [[0,1],[1,2]]){const f=await fixture({random:upper=>upper===10000?0:value}),b=(await f.win('cobra')).result.chest;const r=(await f.api.handle(f.request('openChest',{chestId:b.id}))).result;assert.equal(r.refinementStoneReward.quantity,expected);}
 const f=await fixture(),c=S.defaults('certain');c.chests.eagle=S.rule('box-open',7,7,10000);await f.publish(c,1);const b=(await f.win()).result.chest;await f.api.handle(f.request('openChest',{chestId:b.id}));assert.equal(f.farm().refinementStones,7);assert.equal(f.draws(),0);
 const z=await fixture(),disabled=S.defaults('zero');disabled.chests.eagle=S.rule('box-open',1,1,0);await z.publish(disabled,1);const box=(await z.win()).result.chest;await z.api.handle(z.request('openChest',{chestId:box.id}));assert.equal(z.farm().refinementStones,undefined);assert.equal(z.draws(),0);
});
test('pausing new material sources honors already locked chest rewards and old boxes',async()=>{
 const f=await fixture(),newBox=(await f.win()).result.chest;f.flags.enabled=false;const old=(await f.win()).result.chest;const request=f.request('openChest',{chestId:newBox.id});await f.api.handle(request);assert.equal(f.farm().chestCount,1);assert.equal(f.farm().coins,200);assert.equal(f.farm().refinementStones,1);await f.api.handle(f.request('openChest',{chestId:old.id}));assert.equal(f.farm().coins,300);f.flags.enabled=true;await f.api.handle(request);assert.equal(f.farm().refinementStones,1);
 const cfg=S.defaults('hornet-test');await f.publish(cfg,1);f.db.data.set('ops_game_config/chests',{revision:1,monsters:{hornet:{dropRate:100,coins:{enabled:true,min:8,max:8},items:[]}}});const h=(await f.win('hornet')).result.chest;f.flags.enabled=false;await f.api.handle(f.request('openChest',{chestId:h.id}));assert.equal(f.farm().honey,1);assert.equal(f.farm().refinementStones,1);
});
test('overlapping batch opens and failed original item delivery never pay material twice or partially',async()=>{
 const f=await fixture(),ids=[(await f.win()).result.chest.id,(await f.win()).result.chest.id];const request=f.request('openChests',{chestIds:ids});f.db.failAward=true;await assert.rejects(f.api.handle(request),/simulated/);assert.equal(f.farm().coins,100);assert.equal(f.farm().chestCount,2);assert.equal(f.farm().refinementStones,undefined);const r=await Promise.all([f.api.handle(request),f.api.handle(f.request('openChests',{chestIds:[...ids].reverse()}))]);assert.equal(r[0].result.items.find(i=>i.itemId==='refinement_stone').quantity,2);assert.equal(f.farm().refinementStones,2);assert.equal(f.farm().coins,300);
});
test('material stacks separately without full inventory blocking original coin rewards; cannot be granted unguarded',async()=>{
 const f=await fixture();f.farm().warehouseLimit=1;f.farm().worms=100;await f.complete();await f.claim('mission');assert.equal(f.farm().coins,300);assert.equal(f.farm().refinementStones,1);assert.equal(f.farm().worms,100);
 const reward=[{kind:'item',itemKey:'refinement_stone',amount:2}];await assert.rejects(D.award(f.farm(),reward,f.clock.stamp),{code:'failed-precondition'});const awarded=await D.award(f.farm(),reward,f.clock.stamp,{allowRefinementStones:true});assert.equal(awarded.refinementStones,3);
 for(const bad of [-1,1.5,Number.MAX_SAFE_INTEGER])await assert.rejects(D.award({...f.farm(),refinementStones:bad},reward,f.clock.stamp,{allowRefinementStones:true}));
 for(const action of ['sellItem','buyWeapon','equipWeapon','discardItem'])for(const item of ['refinement_stone','refinementStones'])await assert.rejects(f.api.handle(f.request(action,{item,quantity:1,currentlyEquipped:false})),{code:'invalid-argument'});assert.equal(f.farm().refinementStones,1);
});
test('snapshots cannot be corrupted and foreign actors cannot open stone boxes',async()=>{
 const f=await fixture(),b=(await f.win()).result.chest;await assert.rejects(f.api.handle({...f.request('openChest',{chestId:b.id}),auth:{uid:'other'}}),{code:'not-found'});const raw=f.db.data.get(C.ownerPath(f.actor)+'/'+b.id);raw.refinementStoneReward.rule.min=99;await assert.rejects(f.api.handle(f.request('openChest',{chestId:b.id})),{code:'failed-precondition'});assert.equal(f.farm().chestCount,1);assert.equal(f.farm().coins,100);
});
test('gift authorization keeps explicit quantities and original claim rules; duplicate rows checked as sum',async()=>{
 const f=await fixture(),rewards=[{kind:'coins',amount:50},{kind:'item',itemKey:'refinement_stone',amount:2}];assert.equal((await f.db.runTransaction(t=>f.stone.authorizeGift(t,rewards,f.clock.stamp))).quantity,2);f.flags.enabled=false;await assert.rejects(f.db.runTransaction(t=>f.stone.authorizeGift(t,rewards,f.clock.stamp)),{code:'failed-precondition'});assert.equal(await f.db.runTransaction(t=>f.stone.authorizeGift(t,[{kind:'coins',amount:50}],f.clock.stamp)),null);f.flags.enabled=true;await assert.rejects(f.db.runTransaction(t=>f.stone.authorizeGift(t,[{kind:'item',itemKey:'refinement_stone',amount:600},{kind:'item',itemKey:'refinement_stone',amount:600}],f.clock.stamp)),{code:'failed-precondition'});
});
test('sampler caches retry draws; production cannot inject controllable RNG; config immutable revision and request replay',async()=>{
 assert.throws(()=>S.createStoneRewardService({testRandomInt:()=>0}),/isolated/);const f=await fixture(),draw=f.stone.sampler();assert.equal(draw('same',100),0);assert.equal(draw('same',100),0);assert.equal(f.draws(),1);draw('other',100);assert.equal(f.draws(),2);
 const input={config:S.defaults('v2'),expectedRevision:1},id=crypto.randomUUID();const a=await f.stone.publishConfiguration('operator',input,id),b=await f.stone.publishConfiguration('operator',input,id);assert.equal(a.contentHash,b.contentHash);assert.equal(b.replayed,true);await assert.rejects(f.stone.publishConfiguration('operator',{...input,expectedRevision:2},id),{code:'already-exists'});await assert.rejects(f.publish(S.defaults('v2'),2),{code:'already-exists'});await assert.rejects(f.publish(S.defaults('v3'),0),{code:'failed-precondition'});f.flags.enabled=false;await assert.rejects(f.publish(S.defaults('v3'),2),{code:'failed-precondition'});
});
test('actual service admin claims, full gift redemption, disabled retry and one atomic gold/material grant',async()=>{
 const f=await fixture(),I=require('../../functions/identity-domain.cjs'),{createService}=require('../functions/service.cjs');let adminEnabled=true;
 f.db.data.set('users/profile',{accountId:'alice',name:'Alice',role:'member'});f.db.data.set('ops_identity_credentials/profile',{authUid:I.profileUid('profile'),accountId:'alice',disabled:false,sessionVersion:1});f.db.data.set('ops_identity_state/global',{ready:true,farmReady:true});
 const service=createService({db:f.db,auth:{getUser:async uid=>({disabled:false,customClaims:uid==='admin'&&adminEnabled?{role:'admin',refinementPermissions:['read','edit','publish','risk'],opsLegacyAccess:true}:{}})},now:()=>f.clock.stamp,privateIdentityEnabled:()=>true,farmBackendEnabled:()=>true,refinementStoneRewardEnabled:()=>f.flags.enabled,stoneRewardTestEnvironment:true,stoneRewardRandomInt:()=>0});
 const auth={uid:I.profileUid('profile'),token:{nexusProfileId:'profile',nexusAccountId:'alice',nexusSessionVersion:1,photoGroupId:'A',photoAccountId:'alice'}};
 const admin=(action,payload={})=>service.adminAPI({auth:{uid:'admin',token:{role:'admin'}},data:{action,payload,requestId:crypto.randomUUID()}});
 await assert.rejects(service.adminAPI({auth,data:{action:'refinementStoneConfig'}}),{code:'permission-denied'});
 assert.equal((await admin('refinementStoneConfig')).config.version,'stone-rewards-v1');await assert.rejects(admin('publishRefinementStoneConfig',{config:S.defaults('service-v2'),expectedRevision:1}),{code:'failed-precondition'});assert.equal((await admin('refinementStoneConfig')).config.version,'stone-rewards-v1');
 await admin('saveGift',{name:'材料測試',description:'isolated',type:'universal',code:'STONETEST',rewards:[{kind:'coins',amount:50},{kind:'item',itemKey:'refinement_stone',amount:2}],maxRedemptions:null,maxRedemptionsPerUser:1,targetAccountIds:[],startAt:f.clock.stamp-1000,endAt:f.clock.stamp+100000,status:'active'});
 const req={auth,data:{code:'STONETEST',groupId:'A',requestId:crypto.randomUUID()}};f.flags.enabled=false;await assert.rejects(service.redeem(req),{code:'failed-precondition'});assert.equal(f.farm().coins,100);assert.equal(f.farm().refinementStones,undefined);f.flags.enabled=true;const [a,b]=await Promise.all([service.redeem(req),service.redeem(req)]);assert.equal(a.refinementStoneReward.quantity,2);assert.equal(b.replayed,true);assert.equal(f.farm().coins,150);assert.equal(f.farm().refinementStones,2);await assert.rejects(service.redeem({...req,data:{...req.data,requestId:crypto.randomUUID()}}),{code:'already-exists'});
 adminEnabled=false;await assert.rejects(admin('refinementStoneConfig'),{code:'permission-denied'});
});
test('Firestore callback retry keeps material draw identical and failed original item delivery grants nothing',async()=>{
 const f=await fixture(),b=(await f.win()).result.chest,ref=C.ownerPath(f.actor)+'/'+b.id;f.db.data.get(ref).snapshot.items=[{itemId:'medicine',quantity:2}];f.farm().warehouseLimit=1;const req=f.request('openChest',{chestId:b.id});await assert.rejects(f.api.handle(req),{code:'resource-exhausted'});assert.equal(f.farm().coins,100);assert.equal(f.farm().refinementStones,undefined);assert.equal(f.db.data.get(ref).status,'unopened');
 f.farm().warehouseLimit=100;const run=f.db.runTransaction.bind(f.db);let retried=false;f.db.runTransaction=callback=>run(async t=>{if(!retried){retried=true;await callback({get:r=>t.get(r),set:()=>{},update:()=>{},create:()=>{},delete:()=>{}});}return callback(t);});const before=f.draws();await f.api.handle(req);assert.equal(f.draws()-before,1);assert.equal(f.farm().medicines,2);assert.equal(f.farm().refinementStones,1);assert.equal(f.farm().coins,200);
});
test('reward grants and Phase 3 refinement debit share the same material balance with no second inventory counter',async()=>{
 const f=await require('./helpers/refinement-fixture.cjs').fixture(),before=await f.farm(),stone=S.createStoneRewardService({db:f.db,now:()=>f.clock.stamp,enabled:()=>true,trustedReady:()=>true}),cfg=S.defaults('refine-integration');cfg.checkin.days[1]=S.rule('checkin-day');await stone.publishConfiguration('operator',{config:cfg,expectedRevision:0},crypto.randomUUID());
 const daily=require('../functions/daily-challenges.cjs').createDailyChallenges({db:f.db,now:()=>f.clock.stamp,player:f.player,playerSession:f.player,throttle:async()=>{},stoneRewards:stone}),state=await daily.handle(f.request('status')),c=state.challenges.checkin;await daily.handle(f.request('claim',{type:'checkin',dateKey:state.dateKey,cycleId:c.cycleId,day:c.day}));assert.equal((await f.farm()).refinementStones,before.refinementStones+1);await f.execute(await f.quote());assert.equal((await f.farm()).refinementStones,before.refinementStones);assert.equal((await f.state()).refineLevel,1);assert.equal((await f.farm()).refinement_stone,undefined);
});

test('pre-raven immutable material versions retain exact content hash and continue daily/chest rewards',async()=>{
 const f=await fixture(),legacy=S.defaults('pre-raven');delete legacy.chests.raven;
 assert.deepEqual(S.validate(legacy),legacy);const hash=D.fingerprint(legacy);
 await f.publish(legacy,1);
 const version=f.db.data.get(S.versionPath('pre-raven'));assert.equal(version.contentHash,hash);
 const stored=structuredClone([...f.db.data]);
 const active=await f.db.runTransaction(t=>S.active(f.db,t,f.clock.stamp));
 assert.deepEqual(active.config,legacy);assert.equal(active.contentHash,hash);
 const snap=await f.db.runTransaction(t=>f.stone.captureChest(t,'raven',f.clock.stamp,f.actor));
 assert.equal(snap.version,'pre-raven');assert.equal(snap.rule.enabled,false);assert.equal(snap.rule.chanceBp,0);
 assert.deepEqual([...f.db.data],stored,'configuration reads must not rewrite immutable versions or player assets');
 const day=await f.claim();assert.equal(day.refinementStoneReward.version,'pre-raven');
 const chest=(await f.win()).result.chest;const opened=(await f.api.handle(f.request('openChest',{chestId:chest.id}))).result;
 assert.equal(opened.refinementStoneReward.version,'pre-raven');assert.equal(opened.refinementStoneReward.quantity,1);
 assert.equal(f.db.data.get(S.versionPath('pre-raven')).contentHash,hash);
 f.db.data.get(S.versionPath('pre-raven')).mission.min=999;
 await assert.rejects(f.db.runTransaction(t=>S.active(f.db,t,f.clock.stamp)),{code:'failed-precondition'});
});
test('legacy compatibility only permits absent raven; unknown/missing legacy/malformed explicit raven still reject',()=>{
 const legacy=S.defaults();delete legacy.chests.raven;
 for(const id of Object.keys(legacy.chests)){const bad=structuredClone(legacy);delete bad.chests[id];assert.throws(()=>S.validate(bad),{code:'invalid-argument'});}
 for(const change of [c=>c.chests.unknown=S.rule('box-open'),c=>c.chests.raven=null,c=>c.chests.raven={...S.rule('box-open'),chanceBp:10001},c=>c.chests=[]]){const bad=structuredClone(legacy);change(bad);assert.throws(()=>S.validate(bad),{code:'invalid-argument'});}
 const current=S.defaults();assert.deepEqual(S.validate(current),current);assert.equal(current.chests.raven.enabled,false);
});
