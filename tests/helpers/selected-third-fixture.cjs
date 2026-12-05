const crypto=require('node:crypto'),{setup}=require('./rebased-batch-fixture.cjs'),
 Second=require('../../scripts/lib/refreshed-second-batch-executor.cjs'),D=require('../../game-admin/functions/domain.cjs'),
 W=require('../../game-admin/functions/weapon-repository.cjs'),M=require('../../game-admin/functions/migrations/weapon-instances.cjs');
async function fixture(db){
 if(db.projectId!=='demo-nexus-private-farm'||process.env.FIRESTORE_EMULATOR_HOST!=='127.0.0.1:8095')throw Error('EXACT_DEMO_FIXTURE_REQUIRED');
 for(const name of ['ops_weapon_migration_batch_runs','ops_weapon_migration_rollout_slots']){const docs=(await db.collection(name).get()).docs;for(const s of docs)await s.ref.delete();}
 for(const s of (await db.collection('users').where('accountId','in',['duncan','ethan','nelson','mama','papa']).get()).docs)await s.ref.delete();
 const old=await setup(db);const second=await Second.createExecutor(old).run({attemptId:'second-fixture-complete'});if(!second.complete)throw Error('SECOND_FIXTURE_FAILED');
 const tag=crypto.randomBytes(5).toString('hex'),rows=[],names=['duncan','ethan','nelson','mama','papa'],
 weapons=[['ironhammer','katana','paladinbow'],['katana','paladinbow'],['battleaxe','huntingbow'],['battleaxe','paladinbow'],['ironhammer','paladinbow']];
 for(let i=0;i<5;i++){
  const actor={uid:'third-profile-'+tag+'-'+names[i],groupId:'third-group-'+tag+'-'+(i<3?'a':'b'),accountId:names[i]},
   farm={...Object.fromEntries(W.WEAPON_IDS.map(id=>[id,weapons[i].includes(id)?1:0])),equippedWeapon:i<2?'katana':i===4?'ironhammer':'battleaxe',
    equippedBow:i===2?'huntingbow':'paladinbow',coins:777000+i,refinementStones:99+i,eggs:10+i,progress:{preserve:true}};
  await db.doc('users/'+actor.uid).set({accountId:actor.accountId});const group=db.doc('groups/'+actor.groupId),g=(await group.get()).data();await group.set({members:[...(g?.members||[]),actor.accountId]});
  await db.doc(W.farmPath(actor)).set({farm,outsideFarm:'keep'});const inspected=M.inspect(farm),row={actor,scopeHash:W.scope(actor),farmPath:W.farmPath(actor),sourceFingerprint:inspected.fingerprint,
   expectedCounts:inspected.counts,expectedPaidWeapons:inspected.total,expectedAllocationCount:inspected.allocationCount,equippedWeapon:farm.equippedWeapon,equippedBow:farm.equippedBow,generation:'migrate-'+D.hash(tag+':'+i)};
  rows.push({...row,farmPlanHash:D.fingerprint(row)});
 }
 const first=(await db.doc('ops_weapon_migration_batch_runs/'+old.design.batches[0].batchPlanHash).get()).data(),secondReceipt=(await db.doc('ops_weapon_migration_batch_runs/'+old.design.batch.batchPlanHash).get()).data();
 const priorReceipts=[{planHash:first.planHash,batchPlanHash:first.batchPlanHash,receiptHash:D.fingerprint(first)},
  {planHash:secondReceipt.planHash,batchPlanHash:secondReceipt.batchPlanHash,receiptHash:D.fingerprint(secondReceipt)}];
 const now=Date.now(),plan={project:'homebasedb',database:'(default)',batchNumber:3,createdAt:now,expiresAt:now+86400000,
  requiredRelease:old.design.plan.requiredRelease,originalFarmExcluded:old.design.plan.originalFarmExcluded,previousPlanHash:secondReceipt.planHash,
  previousBatchPlanHash:secondReceipt.batchPlanHash,previousBatchReceiptHash:D.fingerprint(secondReceipt),secondFamilyHash:'fixture-'+tag,
  priorReceipts,farms:rows,runtimeHash:'fixture-runtime',operatorPrincipalSha256:'fixture-principal'};
 const planHash=D.fingerprint(plan),body={designPlanHash:planHash,batchNumber:3,farms:rows.map(r=>({scopeHash:r.scopeHash,farmPlanHash:r.farmPlanHash,generation:r.generation})),authorized:false},batch={...body,batchPlanHash:D.fingerprint(body)};
 const design={plan,planHash,batch,batches:[old.design.batch,batch]};
 await db.doc('ops_identity_state/global').set({ready:true,farmReady:true});await db.doc('ops_weapon_migration_rollout_slots/second-'+plan.secondFamilyHash).set({planHash:secondReceipt.planHash,batchPlanHash:secondReceipt.batchPlanHash,attemptId:secondReceipt.attemptId});
 return{db,project:'demo-nexus-private-farm',env:{FIRESTORE_EMULATOR_HOST:'127.0.0.1:8095'},batchNumber:3,design,rows,priorRows:[...old.firstRows,...old.rows],priorReceipts};
}
module.exports={fixture,D,W,M};
