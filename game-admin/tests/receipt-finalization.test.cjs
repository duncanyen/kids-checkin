const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
const D=require('../functions/domain.cjs'),{MemoryDB}=require('./memory-db.cjs'),P=require('../../scripts/lib/receipt-finalization-source-patch.cjs'),A=require('../../scripts/lib/receipt-recovery-source-patch.cjs');
const actor={uid:'profile',groupId:'A',accountId:'alice'},scope=a=>D.hash(JSON.stringify([a.uid,a.groupId,a.accountId])),receiptPath=id=>'ops_farm_transactions/'+D.hash(actor.uid+':'+id),intentPath=id=>'ops_refinement_intents/'+D.hash(actor.uid+':'+id),refinedPath=id=>'ops_refinement_transactions/'+D.hash(actor.uid+':'+id);
const original=A.recovery(fs.readFileSync(path.join(__dirname,'fixtures/farm-recovery-v1.cjs'),'utf8'));
function api(db,who=actor){
 if(process.env.FINALIZATION_FUNCTIONS_ROOT)return require(path.join(process.env.FINALIZATION_FUNCTIONS_ROOT,'farm-recovery.cjs')).createFarmRecovery({db,player:async()=>who,now:()=>123456});
 const module={exports:{}};vm.runInNewContext(P.recovery(original),{module,require:id=>id==='./domain.cjs'?D:id==='./weapon-repository.cjs'?{scope}:id==='./refinement-service.cjs'?{receiptPath:(_a,id)=>refinedPath(id),intentPath:(_a,id)=>intentPath(id)}:null});return module.exports.createFarmRecovery({db,player:async()=>who,now:()=>123456});
}
const req=(action='buyMedicine',payload={quantity:1},id='original-request',resolve=true)=>({data:{action:resolve?'resolveFarmTransaction':'getFarmTransactionResult',requestId:'lookup-request',transactionId:id,originalAction:action,originalPayload:payload,groupId:'A'}});
const fp=(action,payload)=>D.hash(JSON.stringify(Object.fromEntries(Object.entries({...payload,action,groupId:'A'}).sort(([a],[b])=>a.localeCompare(b)))));
test('unknown read is side-effect free; explicit resolution creates an immutable rejection receipt and does not touch assets',async()=>{
 const db=new MemoryDB();db.data.set('groups/A/users/alice',{farm:{coins:100,medicines:0}});const service=api(db),query=req('buyMedicine',{quantity:1},'original-request',false);
 assert.equal((await service.handle(query)).result.status,'unknown');assert.equal(db.data.size,1);assert.equal((await service.handle(req())).result.status,'rejected');
 const row=db.data.get(receiptPath('original-request'));assert.equal(row.recoveryRejected,true);assert.equal(row.fingerprint,fp('buyMedicine',{quantity:1}));assert.deepEqual(db.data.get('groups/A/users/alice').farm,{coins:100,medicines:0});
 const saved=JSON.stringify([...db.data]);assert.equal((await service.handle(req())).result.status,'rejected');assert.equal((await service.handle(query)).result.status,'rejected');assert.equal(JSON.stringify([...db.data]),saved);
});
test('a committed transaction is returned unchanged instead of cancelled or replayed',async()=>{
 const db=new MemoryDB(),response={result:{coins:90,medicines:1}};db.data.set(receiptPath('original-request'),{...actor,fingerprint:fp('buyMedicine',{quantity:1}),response});const saved=JSON.stringify([...db.data]);const result=await api(db).handle(req());assert.equal(result.result.status,'completed');assert.equal(result.result.result.coins,90);assert.equal(JSON.stringify([...db.data]),saved);
});
test('mismatched payload/farm cannot close a different receipt; arbitrary non-economic actions are rejected',async()=>{
 const db=new MemoryDB();await api(db).handle(req());await assert.rejects(api(db).handle(req('buyMedicine',{quantity:2})),{code:'already-exists'});await assert.rejects(api(db,{...actor,groupId:'B'}).handle(req()),{code:'permission-denied'});await assert.rejects(api(db).handle(req('battleAttack',{})),{code:'invalid-argument'});
});
test('both refinement actions can close missing or interrupted intents, retaining their exact ownership and fingerprint',async()=>{
 for(const action of ['refineWeapon','resetRefinement'])for(const pending of [false,true]){
  const db=new MemoryDB(),payload={instanceId:'instance-one',expectedLevel:1,quoteId:'quote-one',configVersion:'v1'},fingerprint=D.fingerprint({ownerId:scope(actor),...(action==='resetRefinement'?{action}:{}),...payload});
  if(pending)db.data.set(intentPath('original-request'),{ownerId:scope(actor),fingerprint,status:'pending',rollBp:123});
  const result=await api(db).handle(req(action,payload));assert.equal(result.result.status,'rejected');const row=db.data.get(intentPath('original-request'));assert.equal(row.status,'rejected');assert.equal(row.error.reason,'RECOVERY_CANCELLED');assert.equal(row.ownerId,scope(actor));assert.equal(row.fingerprint,fingerprint);assert.equal(db.data.get(refinedPath('original-request')),undefined);
 }
});
test('a late original mutation cannot spend after cancellation, while a new request ID works and replays once',async()=>{
 const db=new MemoryDB(),root=process.env.FINALIZATION_FUNCTIONS_ROOT||path.resolve(__dirname,'../functions'),save=await import(path.join(root,'game/save-core.js'));db.data.set('groups/A/users/alice',{farm:{...save.initialFarm(123456),coins:100,warehouseLimit:100}});db.data.set('ops_farm_active/'+D.hash('profile:A'),{targetGroupId:'A',targetAccountId:'alice',result:{outcome:'clear'},harvestPermit:true});
 const service=require(path.join(root,'farm-transactions.cjs')).createFarmTransactions({db,player:async()=>actor,now:()=>123456,enabled:()=>true});const command=id=>({data:{groupId:'A',action:'buyMedicine',quantity:1,requestId:id}});
 await api(db).handle(req());await assert.rejects(service.handle(command('original-request')),{code:'failed-precondition'});assert.equal(db.data.get('groups/A/users/alice').farm.coins,100);
 await service.handle(command('fresh-request'));await service.handle(command('fresh-request'));assert.equal(db.data.get('groups/A/users/alice').farm.coins,90);assert.equal(db.data.get('groups/A/users/alice').farm.medicines,1);
});
test('finalization patch is bounded and refuses duplicate application',()=>{const after=P.recovery(original);assert.ok(after.includes('resolveFarmTransaction'));assert.throws(()=>P.recovery(after));assert.throws(()=>P.farm(P.FARM_AFTER));assert.throws(()=>P.service(P.SERVICE_AFTER));});
test('full deployed service routes finalization through authenticated receipt recovery and rejects an invalid session',{skip:!process.env.FINALIZATION_FUNCTIONS_ROOT},async()=>{
 const db=new MemoryDB(),root=process.env.FINALIZATION_FUNCTIONS_ROOT;db.data.set('users/profile',{accountId:'alice',role:'member'});db.data.set('groups/A',{members:['alice']});db.data.set('groups/A/users/alice',{farm:{coins:100,medicines:0}});
 const service=require(path.join(root,'service.cjs')).createService({db,auth:{getUser:async()=>({disabled:false})},now:()=>123456});const request={auth:{uid:'profile',token:{photoGroupId:'A',photoAccountId:'alice'}},...req()};
 assert.equal((await service.farmTransaction(request)).result.status,'rejected');assert.deepEqual(db.data.get('groups/A/users/alice').farm,{coins:100,medicines:0});await assert.rejects(service.farmTransaction({...request,auth:null}),{code:'unauthenticated'});await assert.rejects(service.farmTransaction({...request,auth:{...request.auth,token:{photoGroupId:'B',photoAccountId:'alice'}}}),{code:'permission-denied'});
});
