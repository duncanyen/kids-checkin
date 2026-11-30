const test=require('node:test'),assert=require('node:assert/strict'),path=require('node:path');
const R=require('../scripts/review-single-farm-paid-opening.cjs'),{releaseFixture}=require('../game-admin/tests/helpers/release-fixture.cjs');
async function setup(){
 const f=await releaseFixture({farmPatch:{battleaxe:1,huntingbow:1,equippedWeapon:'battleaxe',equippedBow:'huntingbow'}}),M=R.modules(path.resolve('.')),D=M.D;
 const specs={refining:['ops_game_config/refining','ops_refinement_versions/',M.Core.validateConfig],reset:[M.Reset.pointerPath,'ops_refinement_reset_versions/',M.Reset.validate],stones:[M.Stone.POINTER,'ops_refinement_stone_versions/',M.Stone.validate]},hashes={};
 for(const [key,[pointer,prefix,validate]]of Object.entries(specs)){
  const p=(await f.db.doc(pointer).get()).data(),old=(await f.db.doc(prefix+p.activeVersion).get()).data(),cfg=validate({...old,version:R.VERSION,effectiveAt:0});hashes[key]=D.fingerprint(cfg);
  await f.db.doc(prefix+R.VERSION).set({...cfg,contentHash:hashes[key]});await f.db.doc(pointer).set({schemaVersion:1,revision:1,activeVersion:R.VERSION});
 }
 const publication=await f.publishRelease({schemaVersion:1,flags:R.STONE_FLAGS,allowlist:[f.actor]});
 const damageModel=await import('../js/farm/combat-damage.js');
 const input={db:f.db,actor:f.actor,M,stamp:f.clock.stamp,expectedScope:M.W.scope(f.actor),expectedRelease:publication.version,expectedVersion:R.VERSION,expectedConfigHashes:hashes,damageModel};return{f,input};
}
test('read-only +1 review uses real equipped axe/bow and combat math; no quote, state, balance or publication writes',async()=>{
 const {f,input}=await setup(),before=JSON.stringify([...f.db.data]),r=await R.collect(input);
 assert.deepEqual(r.gaps,[]);assert.equal(JSON.stringify([...f.db.data]),before);assert.equal(r.quoteCreated,false);assert.equal(r.releaseApproval,false);assert.deepEqual(r.proposal.config.flags,{instances:true,refinement:true,combat:true,reset:false,stoneSources:true});
 assert.deepEqual(r.weapons.map(x=>[x.weaponId,x.view.currentStats.attack,x.view.nextStats.attack]),[['battleaxe',120,124],['huntingbow',160,165]]);
 for(const w of r.weapons){assert.deepEqual(w.view.cost,{coins:1000,stones:1});assert.equal(w.view.effectiveSuccessRateBp,10000);assert.equal(w.view.nextStats.criticalRateBp,600);assert.equal(w.view.nextStats.chainCriticalRateBp,600);assert.equal(w.criticalMultiplier,1.5);for(const m of w.monsters){assert.equal(m.hpUnchanged,true);if(!m.compatible)assert.equal(m.afterAttack,0);else{assert.equal(m.afterAttack,w.view.nextStats.attack);assert.equal(m.afterCriticalRate,6);assert.equal(m.afterChainCriticalRate,6);}}}
});
test('scope, release, config hashes and ownership cannot be overridden by a client or historical plan',async()=>{
 for(const change of [async x=>x.input.expectedScope='wrong',async x=>x.input.expectedRelease='old',async x=>x.input.expectedConfigHashes.refining='bad',async x=>{await x.f.db.doc(x.input.M.W.ownerPath(x.f.actor)).update({profileId:'foreign'});}]){const x=await setup();await change(x);await assert.rejects(R.collect(x.input));}
});
test('resource shortage and active battle remain explicit blocking gaps, without minting or ending battle',async()=>{
 const {f,input}=await setup();await f.farmRef.update({farm:{...await f.farm(),coins:0,refinementStones:0}});await f.db.doc('ops_farm_active/'+input.M.D.hash(f.actor.uid+':'+f.actor.groupId)).set({id:'ongoing'});const before=JSON.stringify([...f.db.data]),r=await R.collect(input);assert.ok(r.gaps.includes('ACTIVE_BATTLE_MUST_FINISH'));assert.ok(r.gaps.some(x=>x.includes('INSUFFICIENT_STONES')));assert.equal(JSON.stringify([...f.db.data]),before);
});
test('read facade rejects unapproved paths and every write method; CLI rejects apply/project options',async()=>{
 const {f,input}=await setup(),r=R.reader(f.db,f.actor,input.M.W,input.M.D);assert.throws(()=>r.doc('users/foreign'));await assert.rejects(r.run(t=>t.set(f.farmRef,{})),/READ_ONLY/);await assert.rejects(R.main(['--apply']),/READ_ONLY_ARGUMENTS_ONLY/);
});
test('isolated actual transaction +1 for original weapon types uses same preview; pause preserves earned combat and existing stone entitlement',async()=>{
 const {f,input}=await setup(),r=await R.collect(input);await f.publishRelease(r.proposal.config);
 for(const item of r.weapons){
  const q=await f.callProduction('previewRefinement',{instanceId:item.instanceId});assert.deepEqual(q.nextStats,item.view.nextStats);assert.deepEqual(q.cost,item.view.cost);
  const before=await f.farm(),reply=await f.callProduction('refineWeapon',{instanceId:item.instanceId,quoteId:q.quoteId,configVersion:q.configVersion,expectedLevel:0});assert.equal(reply.refineLevel,1);assert.equal((await f.farm()).coins,before.coins-1000);assert.equal((await f.farm()).refinementStones,before.refinementStones-1);
 }
 await f.pause(false);const status=await f.admin('refinementReleaseStatus');assert.deepEqual(status.config.flags,{instances:true,refinement:false,combat:true,reset:false,stoneSources:true});
 const b=await input.M.Balance.merge(),farm=await f.farm(),a=await f.db.runTransaction(t=>input.M.Abilities.equippedAbilities({db:f.db,t,actor:f.actor,farm,balance:b}));assert.equal(a.slots.melee.stats.attack,124);assert.equal(a.slots.ranged.stats.attack,165);
 for(const item of r.weapons)await assert.rejects(f.callProduction('previewRefinement',{instanceId:item.instanceId}),e=>e.reason==='FEATURE_DISABLED');
 await assert.rejects(f.callProduction('previewRefinementReset',{instanceId:r.weapons[0].instanceId}),e=>e.reason==='FEATURE_DISABLED');
});
test('downloaded fixed model is dependency-complete; corrupted bytes fail before import',async()=>{
 const fs=require('node:fs'),os=require('node:os'),cp=require('node:child_process'),dir=fs.mkdtempSync(path.join(os.tmpdir(),'paid-review-model-'));
 try{
  const fetcher=async url=>{const rel=url.split('/'+R.MODEL_COMMIT+'/')[1],data=cp.execFileSync('git',['show',R.MODEL_COMMIT+':'+rel]);return{ok:true,arrayBuffer:async()=>data};};
  await R.downloadModel(dir,fetcher);const {input}=await setup(),M=R.modules(dir),damageModel=await import(require('node:url').pathToFileURL(path.join(dir,'game-admin/functions/game/combat-damage.js')).href);const result=await R.collect({...input,M,damageModel});assert.equal(result.weapons.length,2);assert.deepEqual(result.gaps,[]);
  await assert.rejects(R.downloadModel(path.join(dir,'bad'),async()=>({ok:true,arrayBuffer:async()=>Buffer.from('corrupt')})),/PINNED_MODEL_HASH_MISMATCH/);
 }finally{fs.rmSync(dir,{recursive:true,force:true});}
});
