#!/usr/bin/env node
/** Offline prepare/bind only. Binding never grants migration approval. */
const fs=require('node:fs'),path=require('node:path'),D=require('../game-admin/functions/domain.cjs'),E=require('./lib/rebased-second-batch-evidence.cjs'),R=require('./prepare-rebased-second-batch.cjs'),A=require('./lib/rebased-second-batch-admission.cjs');
function copySources(root,out,pins){for(const[p,h]of Object.entries(pins)){if(!/^(scripts|game-admin)\//.test(p)||p.split('/').some(x=>!x||x==='.'||x==='..')||E.sha(E.read(path.join(root,p)))!==h)throw Error('PUBLISHED_WRITE_SOURCE_MANIFEST_CHANGED');const dest=path.join(out,'source',p);fs.mkdirSync(path.dirname(dest),{recursive:true,mode:0o700});fs.writeFileSync(dest,E.read(path.join(root,p)),{flag:'wx',mode:0o600});}}
function prepare({inputs,out,root=path.resolve(__dirname,'..')}){
 if(Object.keys(inputs).sort().join(',')!=='historicalProofDir,historicalSnapshotDir,rebasePrepared')throw Error('EXACT_HISTORICAL_INPUTS_REQUIRED');inputs=Object.fromEntries(Object.entries(inputs).map(([k,v])=>[k,fs.realpathSync(v)]));
 const source=E.json(path.join(root,'scripts/rebased-second-write-sources.json'));if(source.planHash!==A.PLAN||source.batchPlanHash!==A.BATCH||Object.keys(source.files||{}).length<15)throw Error('COMPLETE_PUBLISHED_SOURCE_MANIFEST_REQUIRED');
 const design=E.json(path.join(inputs.rebasePrepared,'design.private.json'));R.validateDesign(design);if(design.planHash!==A.PLAN||design.batch.batchPlanHash!==A.BATCH)throw Error('EXACT_REBASED_SECOND_PLAN_REQUIRED');
 const h=E.archive(path.join(inputs.historicalSnapshotDir,'package'),inputs.historicalProofDir,8);if(h.proposal.archiveSha256!=='0a23f2c557eda7b1a4ddab6bcbab6b5d4298a372d9b6feceb81ff25def4e029d'||String(h.object.generation)!=='1796309053253605')throw Error('EXACT_USER_VERIFIED_HISTORICAL_BACKUP_REQUIRED');
 const dest=E.privateOutput(out);copySources(root,dest,source.files);E.save(path.join(dest,'design.private.json'),design);
 const spec={schema:1,mode:'REBASED_SECOND_BATCH_WRITE_KIT',project:'homebasedb',database:'(default)',planHash:design.planHash,batchPlanHash:design.batch.batchPlanHash,inputs,historicalProofHash:h.proofHash,sourceSha256:source.files};E.save(path.join(dest,'operation.private.json'),spec);E.load(dest);
 const report={status:'REBASED_SECOND_BATCH_WRITE_KIT_PREPARED_NOT_AUTHORIZED',planHash:design.planHash,batchPlanHash:design.batch.batchPlanHash,baseOperationHash:D.fingerprint(spec),sourceManifestHash:D.fingerprint(source.files),farmCount:5,writeExecutorPrepared:true,historicalSnapshotGeneration:String(h.object.generation),historicalSnapshotExpired:true,freshSnapshotsRequired:true,productionDataReads:0,productionWrites:false,approvalFileCreated:false,migrationExecuted:false,featureActivation:false,preparedDirectory:dest};E.save(path.join(dest,'summary.json'),report);console.log(JSON.stringify(report,null,2));return report;
}
function bind({dir,snapshotDir,proofDir,out}){
 const loaded=E.load(dir);if(loaded.spec.freshInputs)throw Error('BIND_FROM_ORIGINAL_WRITE_KIT_REQUIRED');
 const dest=E.privateOutput(out);copySources(path.join(dir,'source'),dest,loaded.spec.sourceSha256);E.save(path.join(dest,'design.private.json'),loaded.design);
 const spec={...loaded.spec,baseOperationHash:D.fingerprint(loaded.spec),freshInputs:{snapshotDir:fs.realpathSync(snapshotDir),proofDir:fs.realpathSync(proofDir)}};E.save(path.join(dest,'operation.private.json'),spec);const final=E.load(dest);
 const report={status:'REBASED_SECOND_BATCH_FINAL_BINDING_PREPARED_NOT_AUTHORIZED',planHash:spec.planHash,batchPlanHash:spec.batchPlanHash,baseOperationHash:spec.baseOperationHash,operationSpecHash:D.fingerprint(spec),sourceManifestHash:D.fingerprint(spec.sourceSha256),preflightHash:final.fresh.proposal.preflightHash,snapshotExpiresAt:new Date(final.fresh.expiresAt).toISOString(),snapshotExpired:Date.now()>=final.fresh.expiresAt,offMachineNewPlanVerified:true,writeExecutorPrepared:true,productionDataReads:0,productionWrites:false,approvalFileCreated:false,migrationExecuted:false,featureActivation:false,preparedDirectory:dest};E.save(path.join(dest,'summary.json'),report);console.log(JSON.stringify(report,null,2));return report;
}
function main(args=process.argv.slice(2)){
 process.umask(0o077);if(args.length===4&&args[0]==='--inputs'&&args[2]==='--output')return prepare({inputs:E.json(args[1]),out:args[3]});
 if(args.length===8&&args[0]==='--write-kit'&&args[2]==='--snapshot-dir'&&args[4]==='--snapshot-proof-dir'&&args[6]==='--output')return bind({dir:fs.realpathSync(args[1]),snapshotDir:args[3],proofDir:args[5],out:args[7]});throw Error('OFFLINE_PREPARE_OR_BIND_ONLY');
}
if(require.main===module)try{main();}catch(e){console.error('新第二批離線入口準備停止：'+String(e.code||e.message).replace(/[^A-Z0-9_: -]/gi,'').slice(0,150));process.exitCode=1;}
module.exports={prepare,bind,copySources,main};
