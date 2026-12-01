#!/usr/bin/env node
/** Local evidence inventory/archive only. Upload argv is a proposal, never executed. */
const fs=require('node:fs'),path=require('node:path'),cp=require('node:child_process'),crypto=require('node:crypto');
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
const PLAN='32ad5a0554ac69a566e29fa412ece6568cc75b79b7854e3811283e5857876acd';
function read(file){const s=fs.lstatSync(file);if(!s.isFile()||s.isSymbolicLink()||s.size>8*1024*1024)throw Error('BOUNDED_REGULAR_PRIVATE_FILE_REQUIRED');return fs.readFileSync(file);}
function prepare({designDir,restoreDir,sourceDir,backupPlan,out,D,verifyDesign,validateMetadata,expectedPlan=PLAN}){
 const designBytes=read(path.join(designDir,'design.private.json')),design=JSON.parse(designBytes);verifyDesign(design,{D});if(design.planHash!==expectedPlan)throw Error('EXACT_DESIGN_REQUIRED');
 const sourceBytes=read(path.join(sourceDir,'summary.json'));if(sha(sourceBytes)!==design.plan.sourceSummarySha256)throw Error('SOURCE_SUMMARY_CHANGED');
 const backupBytes=read(backupPlan);if(sha(backupBytes)!==design.plan.backupRequirements.proposedExport?.planSha256)throw Error('BACKUP_PROPOSAL_CHANGED');
 const summaryBytes=read(path.join(restoreDir,'summary.json')),summary=JSON.parse(summaryBytes),metaBytes=read(path.join(restoreDir,'metadata-evidence.json'));validateMetadata(JSON.parse(metaBytes));
 if(summary.planHash!==expectedPlan||summary.status!=='SCOPED_RESTORE_CHECKS_PASSED'||summary.checkedFarms!==26||summary.cleanFarms!==26||summary.blockedFarms!==0||summary.scopedRestoreComparisonPassed!==true||summary.metadataEvidenceVerified!==true||summary.productionPlayerDocumentReads!==0||summary.productionWrites!==false||summary.isolatedWrites!==false)throw Error('COMPLETE_SCOPED_RESTORE_REQUIRED');
 const files=[{name:'design/design.private.json',bytes:designBytes},{name:'design/summary.json',bytes:read(path.join(designDir,'summary.json'))},{name:'source/summary.json',bytes:sourceBytes},{name:'backup/plan.json',bytes:backupBytes},{name:'restore/summary.json',bytes:summaryBytes},{name:'restore/metadata-evidence.json',bytes:metaBytes}];
 for(const b of design.batches){const name=`batch-${String(b.batchNumber).padStart(2,'0')}.private.json`,bytes=read(path.join(designDir,name));if(D.fingerprint(JSON.parse(bytes))!==D.fingerprint(b))throw Error('BATCH_FILE_CHANGED');files.push({name:'design/'+name,bytes});}
 for(const f of design.plan.farms){if(!/^farm-\d{3}\.private\.json$/.test(f.sourceReportName))throw Error('UNSAFE_SOURCE_REPORT_NAME');const bytes=read(path.join(sourceDir,f.sourceReportName));if(sha(bytes)!==f.sourceReportSha256)throw Error('SOURCE_FARM_REPORT_CHANGED');files.push({name:'source/'+f.sourceReportName,bytes});}
 const names=fs.readdirSync(restoreDir).filter(n=>/^farm-\d{3}\.private\.json$/.test(n)).sort();if(names.length!==26)throw Error('EXACT_26_RESTORE_REPORTS_REQUIRED');const seen=new Set();
 for(const name of names){const bytes=read(path.join(restoreDir,name)),r=JSON.parse(bytes),f=design.plan.farms.find(f=>f.scopeHash===r.scopeHash);if(!f||seen.has(r.scopeHash)||r.expectedFarmPlanHash!==f.farmPlanHash||r.projectionContentMatches!==true||r.issues?.length!==0||r.expectedProjectionContentHash!==D.fingerprint(f.projectedSnapshot)||r.restoredProjectionContentHash!==D.fingerprint(r.projectedSnapshot)||D.fingerprint(f.projectedSnapshot)!==D.fingerprint(r.projectedSnapshot))throw Error('RESTORED_FARM_REPORT_CHANGED');seen.add(r.scopeHash);files.push({name:'restore/'+name,bytes});}
 if(files.reduce((n,f)=>n+f.bytes.length,0)>32*1024*1024)throw Error('EVIDENCE_TOTAL_TOO_LARGE');
 const safeOut=path.join(fs.realpathSync(path.dirname(path.resolve(out))),path.basename(out));if(fs.existsSync(safeOut))throw Error('NEW_PRIVATE_OUTPUT_REQUIRED');for(let p=safeOut;;p=path.dirname(p)){if(fs.existsSync(path.join(p,'.git')))throw Error('OUTPUT_OUTSIDE_GIT_REQUIRED');if(p===path.dirname(p))break;}
 fs.mkdirSync(safeOut,{mode:0o700});const staging=path.join(safeOut,'payload');fs.mkdirSync(staging,{mode:0o700});const entries=files.map(f=>({path:f.name,bytes:f.bytes.length,sha256:sha(f.bytes)})).sort((a,b)=>a.path.localeCompare(b.path,'en'));
 for(const f of files){const target=path.join(staging,f.name);fs.mkdirSync(path.dirname(target),{recursive:true,mode:0o700});fs.writeFileSync(target,f.bytes,{flag:'wx',mode:0o600});}
 const manifest={schema:1,planHash:expectedPlan,coverage:'26-farm design, source projections and scoped restore evidence; not fresh full-farm backups',entries},manifestBytes=Buffer.from(JSON.stringify(manifest,null,2)+'\n');fs.writeFileSync(path.join(staging,'manifest.private.json'),manifestBytes,{flag:'wx',mode:0o600});
 const archive=path.join(safeOut,'evidence.private.tar.gz');cp.execFileSync('tar',['--sort=name','--mtime=@0','--owner=0','--group=0','--numeric-owner','-czf',archive,'-C',staging,'.'],{stdio:['ignore','ignore','pipe'],timeout:60000});fs.chmodSync(archive,0o600);
 const archivedManifest=cp.execFileSync('tar',['-xOzf',archive,'./manifest.private.json'],{maxBuffer:2*1024*1024,timeout:60000});if(sha(archivedManifest)!==sha(manifestBytes))throw Error('ARCHIVE_MANIFEST_READBACK_MISMATCH');
 const archiveBytes=fs.readFileSync(archive),archiveSha=sha(archiveBytes),uri='gs://homebasedb-refinement-backup-476832900272/weapon-migration-evidence/'+expectedPlan+'/'+archiveSha+'.tar.gz';
 const proposal={schema:1,mode:'LOCAL_EVIDENCE_UPLOAD_PROPOSAL_ONLY',planHash:expectedPlan,manifestSha256:sha(manifestBytes),archiveSha256:archiveSha,archiveBytes:archiveBytes.length,fileCount:entries.length+1,archivePath:archive,proposedUri:uri,uploadCommandArguments:['gcloud','storage','cp',archive,uri,'--if-generation-match=0','--billing-project=homebasedb'],productionReads:0,cloudWrites:false,uploadExecuted:false,offMachineVerified:false,migrationExecuted:false,featureActivation:false};
 proposal.uploadProposalHash=D.fingerprint(proposal);fs.writeFileSync(path.join(safeOut,'upload-proposal.json'),JSON.stringify(proposal,null,2)+'\n',{flag:'wx',mode:0o600});console.log(JSON.stringify(proposal,null,2));return{proposal,manifest};
}
function main(args=process.argv.slice(2)){
 const flags=['--design-dir','--restore-audit-dir','--source-review','--backup-plan','--output'];if(args.length!==10||flags.some((f,i)=>args[i*2]!==f||!args[i*2+1]||args[i*2+1].startsWith('--')))throw Error('LOCAL_PREPARATION_ARGUMENTS_ONLY');process.umask(0o077);
 // Existing model domain has no SDK side effects; fixed dependency bytes are verified before loading.
 const deps={'lib/farm-batch-design.cjs':'7be8b7d49b036af9df5b73ba8e114174c8de37246f5d601a990ab3134b51ce83','audit-26-farm-restore.cjs':'c653bb4aee295a1e85d1d9e3489bd9416760d402d6692b1dad3e643c067ac51f'};
 for(const[f,h]of Object.entries(deps))if(sha(read(path.join(__dirname,f)))!==h)throw Error('PINNED_EVIDENCE_DEPENDENCY_CHANGED');
 const designDir=fs.realpathSync(args[1]),restoreDir=fs.realpathSync(args[3]),sourceDir=fs.realpathSync(args[5]),backupPlan=fs.realpathSync(args[7]);
 const G=require('./lib/farm-batch-design.cjs'),A=require('./audit-26-farm-restore.cjs');
 // Canonical JSON in these fixed schemas only contains ASCII field names and safe integer numbers.
 const canonical=v=>Array.isArray(v)?v.map(canonical):v&&typeof v==='object'?Object.fromEntries(Object.keys(v).sort().map(k=>[k,canonical(v[k])])):v;
 const D={fingerprint:v=>sha(JSON.stringify(canonical(v)))};
 return prepare({designDir,restoreDir,sourceDir,backupPlan,out:args[9],D,verifyDesign:G.verifyDesign,validateMetadata:A.validateMetadata});
}
if(require.main===module){try{main();}catch(e){console.error('私人證據準備停止：',String(e.code||e.message).replace(/[^A-Z0-9_: -]/gi,'').slice(0,160));process.exitCode=1;}}
module.exports={prepare,main};
