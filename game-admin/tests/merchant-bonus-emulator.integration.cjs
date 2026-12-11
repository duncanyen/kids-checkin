/** LOCAL ONLY: canonical card and stone services, real Firestore transactions. */
const assert=require('node:assert/strict'),path=require('node:path'),crypto=require('node:crypto');
if(!/^127\.0\.0\.1:\d+$/.test(process.env.FIRESTORE_EMULATOR_HOST||''))throw Error('LOCAL_EMULATOR_REQUIRED');
const root=process.env.MERCHANT_FUNCTIONS;if(!root)throw Error('CARD_STONE_AWARE_STAGED_SOURCE_REQUIRED');
const {Firestore}=require(require.resolve('@google-cloud/firestore',{paths:[path.resolve(__dirname,'../functions')]})),D=require(path.join(root,'domain.cjs')),B=require(path.join(root,'merchant-chest-bonus.cjs')),Cards=require(path.join(root,'cards.cjs')),Stone=require(path.join(root,'refinement-stone-rewards.cjs')),Chests=require(path.join(root,'chests.cjs'));
(async()=>{const db=new Firestore({projectId:'demo-merchant-bonus'});try{
 const stamp=Date.parse('2026-12-11T04:00:00Z'),account='bonus-'+crypto.randomUUID(),actor={uid:account,accountId:account,groupId:'test'},P=await import(path.join(root,'game/save-core.js'));
 const farmRef=db.doc('groups/test/users/'+account),sessionRef=db.doc('ops_farm_active/'+D.hash(account+':test'));
 await farmRef.set({farm:{...P.initialFarm(stamp),coins:1000,hens:3,hensState:['hen','silkie','bresse'].map((breed,i)=>({id:String(i),breed,laidAt:stamp})),inventoryEggs:5,silkieEggs:5,bresseEggs:5,warehouseLimit:100}});
 await sessionRef.set({targetGroupId:'test',targetAccountId:account,result:{outcome:'clear'},harvestPermit:true});
 const config=Stone.defaults('merchant-bonus-emulator',0);await db.doc(Stone.POINTER).set({schemaVersion:1,activeVersion:config.version,revision:1});await db.doc(Stone.versionPath(config.version)).set({...config,contentHash:D.fingerprint(config)});
 await db.doc('ops_game_config/cards').set({enabled:true,selection:'shared',drops:{harvest_hen:{chanceBp:500,tierWeights:[9000,900,100,0,0]},clean_hen:{chanceBp:500,tierWeights:[9000,900,100,0,0]}},revision:1});
 await db.doc('ops_game_config/merchant-orders').set({enabled:true,chestCount:2,chest:{dropRate:100,coins:{enabled:true,min:100,max:100},items:[]},bonus:{enabled:true,chanceBp:10000,cardShareBp:5000},revision:1});
 const stoneRewards=Stone.createStoneRewardService({db,now:()=>stamp,enabled:()=>false,trustedReady:()=>true,sourceAdmission:async(_t,a)=>a.uid===actor.uid});
 const service=require(path.join(root,'farm-transactions.cjs')).createFarmTransactions({db,player:async()=>actor,enabled:()=>true,now:()=>stamp,random:()=>.5,stoneRewards});
 const request=(action,p={})=>({auth:{uid:account},data:{action,requestId:crypto.randomUUID(),...p}}),run=async(action,p)=>service.handle(request(action,p));
 const order=(await run('getMerchantOrder',{quoteProtocol:2})).result.order;await run('acceptMerchantOrder',{day:order.day});await farmRef.update({'farm.readyEggs':{hen:5,silkie:5,bresse:5},'farm.eggsReady':15});await run('collectEggs');const ids=(await run('deliverMerchantOrder',{day:order.day})).result.order.boxIds;
 // Select private fixture seeds to deterministically cover both production reward paths.
 for(let n=0;n<ids.length;n++){
  const ref=db.doc(Chests.ownerPath(actor)+'/'+ids[n]),box=(await ref.get()).data();assert.equal(box.status,B.UNOPENED);
  let seed;for(let i=0;i<128;i++){const candidate=crypto.createHash('sha256').update('fixture:'+n+':'+i).digest('hex'),result=B.decorate({...box,merchantBonus:{...box.merchantBonus,seed:candidate}},B.sampler());if(n===0?!!result.cardDropSnapshot:!!result.refinementStoneReward){seed=candidate;break;}}
  assert.ok(seed);await ref.update({'merchantBonus.seed':seed});
 }
 const list=(await run('listChests')).result;assert.equal(list.rows.length,2);assert.ok(list.rows.every(r=>r.status==='unopened'));assert.equal((await run('listChests',{cursor:list.rows[0].id})).result.rows.length,1);
 const coins=(await farmRef.get()).data().farm.coins,requests=Array.from({length:5},()=>request('openChests',{chestIds:ids}));await Promise.all(requests.map(r=>service.handle(r)));await service.handle(requests[0]);
 const current=(await farmRef.get()).data().farm,owner=(await db.doc(Cards.ownerPath(actor)).get()).data();assert.equal(current.coins,coins+200);assert.equal(current.refinementStones,1);assert.equal(Object.values(owner.cards).flat().reduce((a,b)=>a+b,0),1);assert.equal(current.chestCount,0);
 for(const id of ids){const box=(await db.doc(Chests.ownerPath(actor)+'/'+id).get()).data();assert.equal(box.status,'opened');assert.ok(!(box.result.cards.length&&box.result.refinementStoneReward?.quantity));}
 console.log(JSON.stringify({emulatorPassed:true,project:'demo-merchant-bonus',concurrentBatchRequests:5,openedBoxes:2,grantedCards:1,grantedStones:1,grantedBaseCoins:200,paginationPassed:true,exactlyOncePassed:true,testChancePercent:100,productionDefaultChancePercent:5},null,2));
}finally{await db.terminate();}})().catch(e=>{console.error(e);process.exitCode=1;});
