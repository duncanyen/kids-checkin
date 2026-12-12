/** Real Firestore transactions; explicitly emulator-only, no production fallback. */
const {test,after}=require('node:test'),assert=require('node:assert/strict'),path=require('node:path'),{createRequire}=require('node:module');
if(!/^127\.0\.0\.1:\d+$/.test(process.env.FIRESTORE_EMULATOR_HOST||''))throw Error('Local Firestore Emulator required');
const backend=process.env.CHRISTMAS_ADMIN_MODULES?createRequire(path.join(process.env.CHRISTMAS_ADMIN_MODULES,'package.json')):require;
const {initializeApp,deleteApp}=backend('firebase-admin/app'),{getFirestore}=backend('firebase-admin/firestore');
const app=initializeApp({projectId:'demo-christmas'},'christmas-tests'),db=getFirestore(app),X=require('../functions/christmas-event.cjs'),D=require('../functions/domain.cjs');
after(async()=>{await db.terminate();await deleteApp(app);});
test('real Firestore: concurrent progress and claims preserve exactly one chest, permanent ownership and farm scope',async()=>{
 const actor={uid:'emulator-profile',groupId:'A',accountId:'alice'},stamp=Date.parse('2026-12-12T10:00:00+08:00'),C=await X.load(),ref=db.doc(X.statePath(actor,C.CHRISTMAS_ID)),farmRef=db.doc('groups/A/users/alice');
 await db.doc(X.CONFIG).set({...await X.defaults(),enabled:true,revision:1});await ref.delete();await db.doc(X.decorPath(actor)).delete();await db.doc(require('../functions/chests.cjs').ownerPath(actor)+'/'+D.hash('christmas:'+X.scope(actor)+':'+C.CHRISTMAS_ID+':daily:'+C.christmasDay(stamp)+':0')).delete();await farmRef.set({farm:{chestCount:0}});
 for(const type of ['COLLECT_EGG_ACTION','HELP_CLEAN_OTHER','DEFEAT_MONSTER']){const n=type==='COLLECT_EGG_ACTION'?3:2;await Promise.all(Array.from({length:n},()=>db.runTransaction(async t=>{const write=await X.track({db,t,actor,stamp,event:{type,collected:1}});write?.();})));}
 assert.equal((await ref.get()).data().stars,30);
 const claim=rewardId=>db.runTransaction(async t=>{const farm=(await t.get(farmRef)).data().farm,x=await X.prepare({db,t,actor,farm,stamp,action:'christmasClaim',p:{rewardId}});x.commit();if(Object.keys(x.patch).length)t.update(farmRef,x.patch);return x.result;});
 await Promise.all(Array.from({length:4},()=>claim('daily:'+C.christmasDay(stamp))));
 assert.equal((await farmRef.get()).data().farm.chestCount,1);
 const Chests=require('../functions/chests.cjs'),box=db.doc(Chests.ownerPath(actor)+'/'+D.hash('christmas:'+X.scope(actor)+':'+C.CHRISTMAS_ID+':daily:'+C.christmasDay(stamp)+':0'));
 assert.equal((await box.get()).data().source,'christmas-event');assert.equal((await box.get()).data().status,'unopened');
 await claim('welcome');await claim('welcome');assert.ok((await db.doc(X.decorPath(actor)).get()).data().owned.ribbon);
 const other={...actor,accountId:'bob'};await db.doc(X.decorPath(other)).delete();await assert.rejects(db.runTransaction(async t=>{const x=await X.prepare({db,t,actor:other,farm:{},stamp,action:'christmasDecorate',p:{item:'ribbon',visible:true}});x.commit();}),{code:'permission-denied'});
});

test('real Firestore: concurrent free placements persist both items and reject invalid positions without changing rewards',async()=>{
 const actor={uid:'free-placement-profile',groupId:'A',accountId:'free-player'},stamp=Date.parse('2026-12-12T10:00:00+08:00'),dref=db.doc(X.decorPath(actor)),farmRef=db.doc('groups/A/users/free-player');
 await dref.set({owned:{ribbon:{},wreath:{}},slots:{},fixed:{wreath:true}});await farmRef.set({farm:{coins:123,chestCount:0}});
 const put=(item,placement)=>db.runTransaction(async t=>{const farm=(await t.get(farmRef)).data().farm,x=await X.prepare({db,t,actor,farm,stamp,action:'christmasDecorate',p:{item,placement}});x.commit();t.update(farmRef,x.patch);return x.result;});
 await Promise.all([put('ribbon',{x:.22,y:.55,scale:1.5}),put('wreath',{x:.53,y:.31,scale:.75})]);
 const stored=(await dref.get()).data(),farm=(await farmRef.get()).data().farm;
 assert.deepEqual(stored.placements,{ribbon:{x:.22,y:.55,scale:1.5},wreath:{x:.53,y:.31,scale:.75}});assert.deepEqual(farm.seasonalDecorations.placements,stored.placements);assert.equal(farm.coins,123);assert.equal(farm.chestCount,0);
 await assert.rejects(put('wreath',{x:4,y:.4,scale:1}),{code:'invalid-argument'});assert.deepEqual((await dref.get()).data(),stored);
 await put('wreath',null);assert.equal((await dref.get()).data().placements.wreath,undefined);assert.ok((await dref.get()).data().owned.wreath);assert.deepEqual((await dref.get()).data().placements.ribbon,stored.placements.ribbon);
});
