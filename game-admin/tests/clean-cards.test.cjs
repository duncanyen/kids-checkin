const test=require('node:test'),assert=require('node:assert/strict');
const Cards=require('../functions/cards.cjs');const {MemoryDB}=require('./memory-db.cjs');
const weights=[9000,900,100,0,0],drops={harvest_hen:{chanceBp:250,tierWeights:weights},clean_hen:{chanceBp:250,tierWeights:weights}};
const actor={uid:'profile',groupId:'group-A',accountId:'alice'};
const withTx=(db,fn)=>db.runTransaction(fn);
const initial=()=>({coins:1000,hens:1,poultryVersion:2,hensState:[{id:'hen',breed:'hen',laidAt:0}],readyEggs:{hen:0},cleanliness:0});
test('shared pool exhaustive 10000 tickets: exactly 5%, half each, at most one; tier boundaries are unchanged',async()=>{
 const snapshot={schema:2,catalogVersion:1,drops},counts={harvest_hen:0,clean_hen:0};
 for(let n=0;n<10000;n++){const results=await Cards.draw(snapshot,[[n,0]]);assert.ok(results.length<=1);if(results.length)counts[results[0].cardId]++;}
 assert.deepEqual(counts,{harvest_hen:250,clean_hen:250});
 for(const [n,tier]of [[8999,0],[9000,1],[9899,1],[9900,2],[9999,2]])assert.equal((await Cards.draw(snapshot,[[250,n]]))[0].tier,tier);
 await assert.rejects(Cards.validateConfig({enabled:true,selection:'shared',drops:{harvest_hen:{chanceBp:6000,tierWeights:weights},clean_hen:{chanceBp:5000,tierWeights:weights}}}));
});
test('legacy snapshots preserve old probabilities and cannot receive new card retroactively',async()=>{
 const old={schema:1,catalogVersion:1,drops:{harvest_hen:{chanceBp:500,tierWeights:weights}}};
 assert.deepEqual(await Cards.draw(old,[[499,0]]),[{cardId:'harvest_hen',tier:0,quantity:1}]);assert.deepEqual(await Cards.draw(old,[[500,0]]),[]);assert.deepEqual(await Cards.draw(null,[]),[]);
});
test('all five cleanliness effects preserve fractional dirt and compose with speed effects',async()=>{
 const P=await import('../functions/game/poultry.js'),M=await import('../functions/game/card-catalog.js');
 for(const [tier,reduction]of [[0,1000],[1,1500],[2,2000],[3,2500],[4,3000]]){
  const effects=M.cardEffects({clean_hen:[0,0,0,0,0].map((_,i)=>i===tier?5:0),harvest_hen:[0,0,0,0,1]});assert.equal(effects.dirtReductionBp,reduction);assert.equal(effects.productionSpeedBp,1000);
  let farm={...initial(),cardDirtReductionBp:reduction};const settled=P.settlePoultry(farm,4*P.HOUR);assert.equal(settled.cleanliness,2*(10000-reduction)/10000);
  farm={...farm,...Object.fromEntries(Object.entries(P.poultryPatch(settled)).map(([k,v])=>[k.slice(5),v])),readyEggs:{hen:0},hensState:settled.hens.map(h=>({...h,pausedFull:false}))};
  assert.equal(P.settlePoultry(farm,8*P.HOUR).cleanliness,4*(10000-reduction)/10000);
 }
});
test('first award settles earlier eggs at old effect, canonical ownership rejects forged reduction and scopes groups',async()=>{
 const db=new MemoryDB(),P=await import('../functions/game/poultry.js');const base=initial();
 const changed=await withTx(db,async t=>{const c=await Cards.change({db,t,actor,farm:base,stamp:4*P.HOUR,rewards:[{cardId:'clean_hen',tier:0,quantity:1}]});c.commit();return c;});
 assert.equal(changed.patch['farm.cleanliness'],2);assert.equal(changed.patch['farm.cardDirtReductionBp'],1000);
 const trusted=await withTx(db,t=>Cards.trustedFarm(t,db,actor,{...base,cardDirtReductionBp:3000}));assert.equal(trusted.cardDirtReductionBp,1000);
 const other=await withTx(db,t=>Cards.trustedFarm(t,db,{...actor,groupId:'group-B'},{...base,cardDirtReductionBp:3000}));assert.equal(other.cardDirtReductionBp,0);
});
test('clean card recipes preserve inventory, apply only highest tier, and retain speed bonuses',async()=>{
 const db=new MemoryDB();for(const [tier,cost,rate]of [[0,3,1500],[1,3,2000],[2,3,2500],[3,2,3000]]){
  const counts=[0,0,0,0,0];counts[tier]=cost;await db.doc(Cards.ownerPath(actor)).set({schema:1,...actor,cards:{harvest_hen:[0,0,0,0,1],clean_hen:counts},unlocked:{},revision:0});
  const c=await withTx(db,async t=>{const c=await Cards.change({db,t,actor,farm:initial(),stamp:0,merge:{cardId:'clean_hen',tier,expectedRevision:0}});c.commit();return c;});
  assert.equal(c.result.cards.clean_hen[tier],0);assert.equal(c.result.cards.clean_hen[tier+1],1);assert.equal(c.result.effects.dirtReductionBp,rate);assert.equal(c.result.effects.productionSpeedBp,1000);assert.equal(c.patch['farm.coins'],undefined);
 }
});
