/** Run against a LOCAL Firestore Emulator only; never connects to a real project. */
const assert=require('node:assert/strict'),path=require('node:path');
if(!/^127\.0\.0\.1:\d+$/.test(process.env.FIRESTORE_EMULATOR_HOST||''))throw Error('LOCAL_EMULATOR_REQUIRED');
const root=process.env.MERCHANT_FUNCTIONS||path.resolve(__dirname,'../functions');
const {Firestore}=require(require.resolve('@google-cloud/firestore',{paths:[root]}));
const {createFarmTransactions}=require(path.join(root,'farm-transactions.cjs')),D=require(path.join(root,'domain.cjs')),M=require(path.join(root,'merchant-orders.cjs'));
(async()=>{const db=new Firestore({projectId:'demo-egg-merchants'});try{
let stamp=Date.parse('2026-12-11T04:00:00Z');const account='merchant-'+crypto.randomUUID(),actor={uid:account,accountId:account,groupId:'test'};
const P=await import(path.join(root,'game/save-core.js')),farm={...P.initialFarm(stamp),hens:3,hensState:['hen','silkie','bresse'].map((breed,i)=>({id:String(i),breed,laidAt:stamp})),coins:1000,inventoryEggs:7,silkieEggs:7,bresseEggs:7,warehouseLimit:100};
const farmRef=db.doc(`groups/test/users/${account}`),sessionRef=db.doc('ops_farm_active/'+D.hash(account+':test'));
await farmRef.set({farm});await sessionRef.set({targetGroupId:'test',targetAccountId:account,result:{outcome:'clear'}});await db.doc(M.CONFIG).set({enabled:true,chestCount:2,chest:{dropRate:100,coins:{enabled:true,min:100,max:200},items:[]},revision:1});
const service=createFarmTransactions({db,player:async()=>actor,now:()=>stamp,enabled:()=>true,random:()=>.5}),req=(action,p={})=>({auth:{uid:account},data:{action,requestId:crypto.randomUUID(),...p}});
const offer=(await service.handle(req('getMerchantOrder'))).result.order;assert.equal(offer.coins,1080);await service.handle(req('acceptMerchantOrder',{day:offer.day}));
await assert.rejects(service.handle(req('deliverMerchantOrder',{day:offer.day})),/再加油/);
await farmRef.update({'farm.readyEggs':{hen:3,silkie:3,bresse:3},'farm.eggsReady':9});await sessionRef.update({harvestPermit:true});const harvest=req('collectEggs');await service.handle(harvest);await service.handle(harvest);assert.equal((await service.handle(req('getMerchantOrder'))).result.order.eligibleEggs.inventoryEggs,3);
const requests=Array.from({length:5},()=>req('deliverMerchantOrder',{day:offer.day}));let attempts=0,transactions=0;const transaction=db.runTransaction.bind(db);db.runTransaction=(callback,...args)=>{transactions++;return transaction(async t=>{attempts++;return callback(t);},...args);};
await Promise.all(requests.map(r=>service.handle(r)));await service.handle(requests[0]);
let current=(await farmRef.get()).data().farm;assert.equal(current.coins,2080);for(const key of ['inventoryEggs','silkieEggs','bresseEggs'])assert.equal(current[key],7);assert.equal(current.chestCount,2);
const boxes=await db.collection(require(path.join(root,'chests.cjs')).ownerPath(actor)).get();assert.equal(boxes.size,2);assert.ok(boxes.docs.every(d=>!d.data().cardDropSnapshot&&!d.data().refinementStoneReward));
const before=current.coins;await service.handle(req('openChest',{chestId:boxes.docs[0].id}));const paid=(await farmRef.get()).data().farm.coins;await service.handle(req('openChest',{chestId:boxes.docs[0].id}));assert.equal((await farmRef.get()).data().farm.coins,paid);assert.ok(paid>=before+100&&paid<=before+200);
stamp=offer.expiresAt;await assert.rejects(service.handle(req('deliverMerchantOrder',{day:offer.day})),/換日/);assert.equal((await farmRef.get()).data().farm.coins,paid);
console.log(JSON.stringify({emulatorPassed:true,project:'demo-egg-merchants',concurrentDeliveries:5,committedDelivery:1,boxes:2,transactionCallbacks:attempts,transactionCalls:transactions,retriesObserved:attempts-transactions,duplicateOpenPreserved:true,expiredDeliveryPreserved:true},null,2));
}finally{await db.terminate();}})().catch(e=>{console.error(e);process.exitCode=1;});
