const{test,after}=require('node:test'),assert=require('node:assert/strict');
if(process.env.FIRESTORE_EMULATOR_HOST!=='127.0.0.1:8095'||process.env.GOOGLE_CLOUD_PROJECT!=='demo-nexus-private-farm')throw Error('EXACT_DEMO_EMULATOR_REQUIRED');
const sdk=require('../scripts/firebase-admin-sdk.cjs'),{initializeApp,deleteApp}=sdk('firebase-admin/app'),{getFirestore}=sdk('firebase-admin/firestore');
const{fixture,D,W}=require('./helpers/selected-third-fixture.cjs'),Core=require('../scripts/lib/selected-third-executor.cjs'),P=require('../scripts/prepare-approved-seven-publication.cjs'),E=require('../scripts/review-seven-farm-admission.cjs'),Release=require('../game-admin/functions/refinement-release.cjs'),Service=require('../game-admin/functions/service.cjs');
const app=initializeApp({projectId:'demo-nexus-private-farm'},'approved-seven-tests'),db=getFirestore(app);after(()=>deleteApp(app));
async function setup(){
 const f=await fixture(db);assert.equal((await Core.createExecutor(f).run({attemptId:'third-approved-publication'})).complete,true);
 for(const s of (await db.collection('ops_refinement_release_versions').get()).docs)await s.ref.delete();
 await db.doc('ops_refinement_release/current').update({updatedAt:Date.now()});
 const release=await Release.createReleaseControl({db}).current({get:ref=>ref.get()}),original=release.config.allowlist[0],rows=[...f.rows,f.priorRows[0],f.priorRows[5]],source=rows[0];
 const farm=(await db.doc(source.farmPath).get()).data().farm,h=(await db.doc(W.ownerPath(source.actor)).get()).data();
 await db.doc('users/'+original.uid).set({accountId:original.accountId});await db.doc('groups/'+original.groupId).set({members:[original.accountId]});await db.doc(W.farmPath(original)).set({farm});
 await db.doc(W.ownerPath(original)).set({...h,ownerId:W.scope(original),profileId:original.uid,accountId:original.accountId,groupId:original.groupId});
 for(const[pointer,collection,config]of [
  ['refining','ops_refinement_versions',require('../game-admin/functions/refinement-core.cjs').defaults('approved-config')],
  ['refinement-stones','ops_refinement_stone_versions',require('../game-admin/functions/refinement-stone-rewards.cjs').defaults('approved-config')],
  ['refinement-reset','ops_refinement_reset_versions',require('../game-admin/functions/refinement-reset-config.cjs').defaults('approved-config')]]){
  await db.doc('ops_game_config/'+pointer).set({schemaVersion:1,revision:1,activeVersion:config.version});await db.doc(collection+'/'+config.version).set({...config,contentHash:D.fingerprint(config)});
 }
 await db.doc('ops_game_config/combat').set({revision:1,weapons:{katana:{attack:100,criticalRate:5,chainCriticalRate:5}}});
 const evidence=await db.runTransaction(async t=>{const config={};for(const[k,m]of [['refining','refinement-config'],['stones','refinement-stone-rewards'],['reset','refinement-reset-config']])config[k]=await require('../game-admin/functions/'+m+'.cjs').active(db,t,Date.now());return{config,combat:(await t.get(db.doc('ops_game_config/combat'))).data()};},{readOnly:true});
 const payload=E.proposal({release},rows.map(r=>r.actor)),preview=await E.preview(E.readOnly(db),payload),receipts=[];
 for(const r of [...f.priorReceipts,{batchPlanHash:f.design.batch.batchPlanHash}]){const data=(await db.doc('ops_weapon_migration_batch_runs/'+r.batchPlanHash).get()).data();receipts.push({batchPlanHash:r.batchPlanHash,receiptHash:D.fingerprint(data)});}
 const binding={currentRelease:release,receipts,selectedAssets:rows.map(r=>({scopeHash:r.scopeHash})),publication:{payload:{...payload,confirmationHash:preview.confirmationHash,confirm:true}}},packet=P.packet({binding},evidence);
 packet.requestId='demo-seven-'+f.design.planHash.slice(0,32);packet.version='release-'+D.hash(P.OPERATOR+':'+packet.requestId);
 const claims={role:'admin',refinementPermissions:['read','edit','publish','risk']};let disabled=false;
 const service=Service.createService({db,auth:{getUser:async uid=>({uid,disabled,customClaims:claims})},refinementReleaseControlEnabled:()=>true});
 const call=(action,p={},requestId)=>service.adminAPI({auth:{uid:P.OPERATOR,token:{role:'admin'}},data:{action,payload:p,requestId}});
 return{f,rows,evidence,packet,call,claims,disable:()=>disabled=true};
}
test('actual admin service and Firestore: authenticated publish writes one release/receipt/audit, keeps eight scopes and assets; same request is idempotent',async()=>{
 const f=await setup(),p=f.packet,before=(await Promise.all(f.rows.map(r=>db.doc(r.farmPath).get()))).map(s=>s.data());
 assert.equal((await f.call('refinementPreviewRelease',{config:p.binding.publication.payload.config,reason:p.binding.publication.payload.reason,expectedRevision:4},'official-preview-demo')).confirmationHash,p.binding.publication.payload.confirmationHash);
 const result=await f.call('refinementPublishRelease',p.binding.publication.payload,p.requestId);assert.equal(result.version,p.version);assert.equal(result.revision,5);
 const replay=await f.call('refinementPublishRelease',p.binding.publication.payload,p.requestId);assert.equal(replay.replayed,true);assert.equal(replay.version,p.version);
 const checked=await P.auditPublished(E.readOnly(db),p,f.evidence,E);assert.deepEqual(checked.issues,[]);assert.equal(checked.allowlistCount,8);assert.equal(checked.flags.reset,false);
 assert.deepEqual((await Promise.all(f.rows.map(r=>db.doc(r.farmPath).get()))).map(s=>s.data()),before);
 await db.doc('ops_refinement_release_requests/'+D.hash(P.OPERATOR+':'+p.requestId)).update({fingerprint:'changed'});assert.ok((await P.auditPublished(E.readOnly(db),p,f.evidence,E)).issues.includes('REQUEST_RECEIPT_NOT_VERIFIED'));
});
test('actual admin service: live risk permission revoked or admin disabled blocks release even with old token',async()=>{
 const f=await setup(),p=f.packet;f.claims.refinementPermissions=['read','edit','publish'];await assert.rejects(f.call('refinementPublishRelease',p.binding.publication.payload,p.requestId),/risk/);
 f.claims.refinementPermissions.push('risk');f.disable();await assert.rejects(f.call('refinementPublishRelease',p.binding.publication.payload,p.requestId),/撤銷/);
 assert.equal((await db.doc('ops_refinement_release/current').get()).data().revision,4);
});
test('actual UI-shaped publish with random requestId and unsorted form rows is discovered and fully reconciled; unchanged old release is not success',async()=>{
 const f=await setup(),Form=require('../scripts/lib/seven-admission-form.cjs'),p=f.packet,data=Form.fields(p),requestId=require('node:crypto').randomUUID();
 const initial=await P.auditFormPublished(E.readOnly(db),p,f.evidence,E);assert.ok(initial.issues.includes('EXACT_FORM_PUBLICATION_NOT_FOUND_POSTCHECK_ONLY'));assert.equal(initial.revision,4);
 const published=await f.call('refinementPublishRelease',data.payload,requestId);assert.equal(published.revision,5);assert.notEqual(published.version,p.version);
 const checked=await P.auditFormPublished(E.readOnly(db),p,f.evidence,E);assert.deepEqual(checked.issues,[]);assert.equal(checked.requestId,requestId);assert.equal(checked.publicationRoute,'OPERATIONS_CENTER_FORM');assert.equal(checked.allowlistCount,8);
 await db.doc('ops_audit/'+published.version).update({requestId:'wrong-request-id'});
 assert.ok((await P.auditFormPublished(E.readOnly(db),p,f.evidence,E)).issues.includes('EXACT_FORM_PUBLICATION_NOT_FOUND_POSTCHECK_ONLY'));
});
test('read-only history proves revisions 5 and 6 separately without treating the second publication as authorized; tampered receipt is detected',async()=>{
 const f=await setup(),H=require('../scripts/lib/seven-admission-history.cjs'),Form=require('../scripts/lib/seven-admission-form.cjs'),p=f.packet;
 const base=(await db.doc('ops_refinement_release/current').get()).data();await db.doc('ops_refinement_release_versions/'+base.version).set({...base,before:{}});
 const payload5=Form.fields(p).payload,first=await f.call('refinementPublishRelease',payload5,require('node:crypto').randomUUID());
 const initial=await H.audit(E.readOnly(db),p,f.evidence);assert.equal(initial.revision,5);assert.equal(initial.singlePublicationApprovalSatisfied,true);
 const draft={config:p.binding.publication.payload.config,reason:p.binding.publication.payload.reason,expectedRevision:5},preview=await f.call('refinementPreviewRelease',draft,'history-preview-demo');
 const secondId=require('node:crypto').randomUUID(),second=await f.call('refinementPublishRelease',{...draft,confirmationHash:preview.confirmationHash,confirm:true},secondId);
 assert.equal(first.revision,5);assert.equal(second.revision,6);
 const before=(await db.doc('ops_refinement_release/current').get()).data(),r=await H.audit(E.readOnly(db),p,f.evidence);
 assert.equal(r.revision,6);assert.equal(r.currentAdmissionMatchesApproved,true);assert.equal(r.historyIntegrityVerified,true);assert.equal(r.additionalPublicationCount,1);
 assert.equal(r.singlePublicationApprovalSatisfied,false);assert.equal(r.requestId,secondId);assert.equal(r.requestReceiptFound,true);assert.deepEqual(r.issues,[]);
 assert.deepEqual(r.history.map(v=>v.revision),[4,5,6]);assert.ok(r.history.slice(1).every(v=>v.integrityVerified));assert.equal(new Set(r.history.slice(1).map(v=>v.requestId)).size,2);
 assert.deepEqual((await db.doc('ops_refinement_release/current').get()).data(),before);
 await db.doc('ops_refinement_release_requests/'+D.hash(P.OPERATOR+':'+secondId)).update({fingerprint:'not-proven'});
 const bad=await H.audit(E.readOnly(db),p,f.evidence);assert.equal(bad.historyIntegrityVerified,false);assert.ok(bad.issues.includes('REVISION_6:RAW_REQUEST_FINGERPRINT_NOT_VERIFIED'));
});
test('history reports an actual pause at revision 6 and does not call eight preserved scopes an active approved admission',async()=>{
 const f=await setup(),H=require('../scripts/lib/seven-admission-history.cjs'),Form=require('../scripts/lib/seven-admission-form.cjs'),p=f.packet;
 const base=(await db.doc('ops_refinement_release/current').get()).data();await db.doc('ops_refinement_release_versions/'+base.version).set({...base,before:{}});
 await f.call('refinementPublishRelease',Form.fields(p).payload,require('node:crypto').randomUUID());
 await f.call('refinementPauseRelease',{reason:'demo isolated pause',expectedRevision:5,confirm:true,pauseStoneSources:false},require('node:crypto').randomUUID());
 const r=await H.audit(E.readOnly(db),p,f.evidence);assert.equal(r.revision,6);assert.equal(r.allowlistCount,8);assert.equal(r.flags.refinement,false);assert.equal(r.flags.combat,true);
 assert.equal(r.currentAdmissionMatchesApproved,false);assert.equal(r.historyIntegrityVerified,true);assert.equal(r.history[2].action,'refinementPauseRelease');assert.equal(r.singlePublicationApprovalSatisfied,false);
});
test('history verifies the actual partial-three then append-five UI sequence without ignoring reason, flags or raw fingerprint',async()=>{
 const f=await setup(),H=require('../scripts/lib/seven-admission-history.cjs'),Form=require('../scripts/lib/seven-admission-form.cjs'),p=f.packet;
 const base=(await db.doc('ops_refinement_release/current').get()).data();await db.doc('ops_refinement_release_versions/'+base.version).set({...base,before:{}});
 const all=Form.fields(p).payload.config,firstRows=[all.allowlist[0],all.allowlist[1],all.allowlist[6]],reason='白名單發布';
 const draft5={config:{...all,allowlist:firstRows},reason,expectedRevision:4},preview5=await f.call('refinementPreviewRelease',draft5,'partial-preview-five');
 await f.call('refinementPublishRelease',{...draft5,confirmationHash:preview5.confirmationHash,confirm:true},require('node:crypto').randomUUID());
 const current=await f.call('refinementReleaseStatus'),existing=current.config.allowlist;
 const keys=new Set(existing.map(a=>W.scope(a))),added=all.allowlist.filter(a=>!keys.has(W.scope(a)));
 assert.equal(existing.length,3);assert.equal(added.length,5);
 const draft6={config:{...all,allowlist:[...existing,...added]},reason,expectedRevision:5},preview6=await f.call('refinementPreviewRelease',draft6,'partial-preview-six');
 const requestId=require('node:crypto').randomUUID();await f.call('refinementPublishRelease',{...draft6,confirmationHash:preview6.confirmationHash,confirm:true},requestId);
 const r=await H.audit(E.readOnly(db),p,f.evidence);assert.equal(r.historyIntegrityVerified,true);assert.equal(r.currentAdmissionMatchesApproved,true);assert.deepEqual(r.issues,[]);
 assert.equal(r.currentReasonMatchesApproved,false);assert.equal(r.singlePublicationApprovalSatisfied,false);assert.equal(r.additionalPublicationCount,1);
 assert.equal(r.history[1].allowlistCount,3);assert.equal(r.history[2].allowlistCount,8);assert.equal(r.history[2].rawRequestMatchedOrdering,'PREVIOUS_ROWS_PLUS_NEW_FARMS');
 const source=D.hash(P.OPERATOR+':'+requestId);await db.doc('ops_refinement_release_requests/'+source).update({fingerprint:D.fingerprint({action:'refinementPublishRelease',payload:{...draft6,reason:'other'}})});
 const altered=await H.audit(E.readOnly(db),p,f.evidence);assert.ok(altered.issues.includes('REVISION_6:RAW_REQUEST_FINGERPRINT_NOT_VERIFIED'));
});
