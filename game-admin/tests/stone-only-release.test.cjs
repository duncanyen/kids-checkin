const crypto=require('node:crypto'),test=require('node:test'),assert=require('node:assert/strict'),{releaseFixture}=require('./helpers/release-fixture.cjs');
test('stone-only production admission issues day3 once to the nominated farm, keeps refinement closed and excludes same account in another group',async()=>{
 const f=await releaseFixture(),before=await f.farm();await f.farmRef.update({farm:{...before,refinementStones:0}});
 await f.publishRelease(f.releaseConfig({refinement:false,combat:false,reset:false,stoneSources:true}));
 const caps=await f.callProduction('getRefinementCapabilities');assert.equal(caps.testAccount,false);assert.equal(caps.refinementEnabled,false);assert.equal(caps.resetEnabled,false);assert.equal((await f.db.runTransaction(t=>f.release.decision(t,f.actor))).flags.combat,false);const detail=await f.callProduction('getWeaponDetails',{instanceId:f.item.instanceId});assert.equal(detail.refineLevel,0);assert.equal(detail.attackBonus,0);
 await assert.rejects(f.callProduction('previewRefinement',{instanceId:f.item.instanceId}),e=>e.reason==='FEATURE_DISABLED');
 const daily=(groupId,auth,action,p={})=>f.productionService.dailyChallenges({auth,data:{groupId,action,requestId:crypto.randomUUID(),...p}});
 for(let day=1;day<=3;day++){
  const s=await daily(f.actor.groupId,f.auth,'status'),c=s.challenges.checkin,p={type:'checkin',dateKey:s.dateKey,cycleId:c.cycleId,day:c.day};assert.equal(c.day,day);
  const results=await Promise.all([daily(f.actor.groupId,f.auth,'claim',p),daily(f.actor.groupId,f.auth,'claim',p)]);assert.equal(results[0].transactionId,results[1].transactionId);assert.equal(results[0].refinementStoneReward.quantity,day===3?1:0);if(day<3)f.clock.stamp+=86400000;
 }
 assert.equal((await f.farm()).refinementStones,1);assert.equal((await f.farm()).coins,before.coins+300);
 const groupId='stone-other-group',auth={...f.auth,token:{...f.auth.token,photoGroupId:groupId}};await f.db.doc('groups/'+groupId).set({members:[f.actor.accountId]});await f.db.doc('groups/'+groupId+'/users/'+f.actor.accountId).set({farm:{...before,weaponSchemaVersion:1,coins:100,refinementStones:0}});
 for(let day=1;day<=3;day++){
  const s=await daily(groupId,auth,'status'),c=s.challenges.checkin;assert.equal(c.day,day);assert.equal(c.refinementStoneReward,undefined);const r=await daily(groupId,auth,'claim',{type:'checkin',dateKey:s.dateKey,cycleId:c.cycleId,day:c.day});assert.equal(r.refinementStoneReward,undefined);if(day<3)f.clock.stamp+=86400000;
 }
 assert.equal((await f.db.doc('groups/'+groupId+'/users/'+f.actor.accountId).get()).data().farm.refinementStones,0);assert.equal((await f.farm()).refinementStones,1);await f.pause(true);const s=await daily(f.actor.groupId,f.auth,'status');assert.equal(s.challenges.checkin.refinementStoneReward,undefined);assert.ok(Object.values(require('../functions/weapon-instance-config.cjs')).every(v=>v===false));
});
test('runtime master on with empty unpublished allowlist still grants no stones and cannot open refinement',async()=>{
 const f=await releaseFixture(),before=await f.farm();assert.equal(f.master.value,true);await f.farmRef.update({farm:{...before,refinementStones:0}});
 const state=await f.admin('refinementReleaseStatus');assert.equal(state.revision,0);assert.equal(state.config.allowlist.length,0);assert.ok(Object.values(state.config.flags).every(v=>v===false));
 await assert.rejects(f.callProduction('previewRefinement',{instanceId:f.item.instanceId}),e=>e.reason==='FEATURE_DISABLED');
 for(let day=1;day<=3;day++){
  const status=await f.productionService.dailyChallenges({auth:f.auth,data:{groupId:f.actor.groupId,action:'status'}}),c=status.challenges.checkin;assert.equal(c.day,day);assert.equal(c.refinementStoneReward,undefined);
  const r=await f.productionService.dailyChallenges({auth:f.auth,data:{groupId:f.actor.groupId,action:'claim',type:'checkin',dateKey:status.dateKey,cycleId:c.cycleId,day:c.day,requestId:crypto.randomUUID()}});assert.equal(r.refinementStoneReward,undefined);if(day<3)f.clock.stamp+=86400000;
 }
 assert.equal((await f.farm()).refinementStones,0);assert.equal((await f.farm()).coins,before.coins+300);assert.equal((await f.callProduction('getRefinementCapabilities')).refinementEnabled,false);
});
