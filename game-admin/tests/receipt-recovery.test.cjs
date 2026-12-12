/** Execute the deployed v1 receipt reader with the bounded allowlist fix; dependencies are isolated. */
const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
const D=require('../functions/domain.cjs'),{MemoryDB}=require('./memory-db.cjs'),P=require('../../scripts/lib/receipt-recovery-source-patch.cjs');
const before=fs.readFileSync(path.join(__dirname,'fixtures/farm-recovery-v1.cjs'),'utf8');
function reader(db,actor,source){
 if(source===undefined&&process.env.RECOVERY_FUNCTIONS_ROOT)return require(path.join(process.env.RECOVERY_FUNCTIONS_ROOT,'farm-recovery.cjs')).createFarmRecovery({db,player:async()=>actor,now:()=>1234});
 source??=P.recovery(before);
 const module={exports:{}};vm.runInNewContext(source,{module,require:id=>{if(id==='./domain.cjs')return D;if(id==='./weapon-repository.cjs')return{scope:a=>D.hash(JSON.stringify([a.uid,a.groupId,a.accountId]))};if(id==='./refinement-service.cjs')return{receiptPath:(a,id)=>'ops_refinement_transactions/'+D.hash(a.uid+':'+id),intentPath:(a,id)=>'ops_refinement_intents/'+D.hash(a.uid+':'+id)};throw Error('Unexpected dependency');}});
 return module.exports.createFarmRecovery({db,player:async()=>actor,now:()=>1234});
}
const actor={uid:'profile',groupId:'A',accountId:'alice'},request=(action,payload={},id='original-receipt')=>({data:{action:'getFarmTransactionResult',requestId:'query-request',transactionId:id,originalAction:action,originalPayload:payload,groupId:'A'}});
function receipt(db,action,payload,id='original-receipt',overrides={}){const fields={...payload,action,groupId:'A'},fingerprint=D.hash(JSON.stringify(Object.fromEntries(Object.keys(fields).sort().map(k=>[k,fields[k]]))));db.data.set('ops_farm_transactions/'+D.hash(actor.uid+':'+id),{...actor,fingerprint,response:{result:{coins:123,chestCount:1}},...overrides});}
test('reproduce v1 merchant query rejection; bounded patch returns committed original result without any writes',async()=>{
 for(const action of ['acceptMerchantOrder','deliverMerchantOrder']){const db=new MemoryDB(),payload={day:'2026-12-12'};receipt(db,action,payload);const snapshot=JSON.stringify([...db.data]);await assert.rejects(reader(db,actor,before).handle(request(action,payload)),{code:'invalid-argument'});const value=await reader(db,actor).handle(request(action,payload));assert.equal(value.result.status,'completed');assert.equal(value.result.result.coins,123);assert.equal(JSON.stringify([...db.data]),snapshot);}
});
test('unknown merchant result remains unknown; ownership and exact original payload remain enforced',async()=>{
 const db=new MemoryDB(),api=reader(db,actor),payload={day:'2026-12-12'};assert.equal((await api.handle(request('deliverMerchantOrder',payload))).result.status,'unknown');assert.equal(db.data.size,0);
 receipt(db,'deliverMerchantOrder',payload);await assert.rejects(api.handle(request('deliverMerchantOrder',{day:'different'})),{code:'already-exists'});await assert.rejects(reader(db,{...actor,groupId:'B'}).handle(request('deliverMerchantOrder',payload)),{code:'permission-denied'});await assert.rejects(api.handle(request('battleAttack',{})),{code:'invalid-argument'});
});
test('all frontend journal actions are accepted by the server receipt reader; no mutation is replayed',async()=>{
 const source=fs.readFileSync(path.resolve(__dirname,'../../js/farm/transaction-journal.js'),'utf8'),items=source.match(/const writes=new Set\(\[([^\]]+)\]\)/)[1].matchAll(/'([^']+)'/g);
 for(const [,action]of items){const db=new MemoryDB(),payload=['refineWeapon','resetRefinement'].includes(action)?{instanceId:'instance-one',expectedLevel:0,quoteId:'quote-one',configVersion:'v1'}:{};assert.equal((await reader(db,actor).handle(request(action,payload))).result.status,'unknown',action);assert.equal(db.data.size,0);}
});
test('source patch is confined to two added actions and refuses duplicate or unknown source context',()=>{const fixed=P.recovery(before);assert.equal(fixed.replace(P.AFTER,P.BEFORE),before);assert.throws(()=>P.recovery(fixed));assert.throws(()=>P.recovery('unreviewed source'));});
