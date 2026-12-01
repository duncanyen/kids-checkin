#!/usr/bin/env node
/** Offline preparation only. Deliberately contains no export/import/migration execution entry. */
const fs=require('node:fs'),path=require('node:path');
const G=require('./lib/farm-batch-design.cjs');
const read=file=>{if(fs.statSync(file).size>8*1024*1024)throw Error('INPUT_TOO_LARGE');return fs.readFileSync(file);};
function loadModels(prepared,review){
 const helper=path.join(__dirname,'review-single-farm-paid-opening.cjs');
 if(G.sha(read(helper))!=='081b068a229a80708ff7b56bac28dfc5054ffc92e30d9ea2b8a14453433ff929')throw Error('PINNED_HELPER_CHANGED');
 const R=require(helper),model=path.join(review,'pinned-model');
 for(const pin of Object.values(R.MODEL_PINS))if(G.sha(read(path.join(model,pin.destination)))!==pin.sha256)throw Error('PINNED_MODEL_CHANGED');
 for(const[file,h]of [['run-single-farm-migration.cjs','ed9bdd071469eb6a038d9d391d64497570620e39a8a7b8e9d8fc04f83f8222cc'],['lib/single-farm-migration-guard.cjs','aefce9d676c0319e5880be0254be837ba84298fa7633aebc539f33b8002970c6']])if(G.sha(read(path.join(prepared,file)))!==h)throw Error('ORIGINAL_MODEL_BINDING_CHANGED');
 // Historical binding validation reads local evidence and SDK file hashes only; never invokes a CLI or SDK.
 const binding=require(path.join(prepared,'run-single-farm-migration.cjs')).bindings(prepared,'postcheck');
 const inspector=path.join(binding.core,'game-admin/functions/migrations/weapon-instances.cjs');
 if(G.sha(read(inspector))!=='6443ceb4563b6d143565372bfdf594720afece3682ed8bc51aa99daba241b3fe')throw Error('PINNED_INSPECTOR_CHANGED');
 const M={...R.modules(model),Inspector:require(inspector)};if(M.W.scope(binding.actor)!==G.ORIGINAL_SCOPE)throw Error('ORIGINAL_BINDING_REQUIRED');return M;
}
function main(args=process.argv.slice(2),{models=loadModels}={}){
 const flags=['--source-review','--prepared-dir','--review-dir','--output'];
 const verify=args.at(-1)==='--verify-only',pairs=verify?args.slice(0,-1):args;
 const hasBackup=pairs.length===10&&pairs[8]==='--backup-plan'&&pairs[9]&&!pairs[9].startsWith('--');
 if((pairs.length!==8&&!hasBackup)||flags.some((f,i)=>args[i*2]!==f||!args[i*2+1]||args[i*2+1].startsWith('--')))throw Error('OFFLINE_PREPARATION_ARGUMENTS_ONLY');
 process.umask(0o077);
 const [source,prepared,review]=[args[1],args[3],args[5]].map(p=>fs.realpathSync(p));
 const requested=path.resolve(args[7]),out=path.join(fs.realpathSync(path.dirname(requested)),path.basename(requested));
 for(let p=out;;p=path.dirname(p)){if(fs.existsSync(path.join(p,'.git')))throw Error('OUTPUT_OUTSIDE_GIT_REQUIRED');if(p===path.dirname(p))break;}
 if(verify?(!fs.existsSync(out)||fs.lstatSync(out).isSymbolicLink()):fs.existsSync(out))throw Error('NEW_PRIVATE_OUTPUT_OR_EXISTING_VERIFY_REQUIRED');
 const M=models(prepared,review),summaryBytes=read(path.join(source,'summary.json'));
 const names=fs.readdirSync(source).filter(n=>/^farm-\d{3}\.private\.json$/.test(n)).sort();if(names.length!==26)throw Error('EXACT_26_FARM_REPORTS_REQUIRED');
 const files=names.map(name=>({name,bytes:read(path.join(source,name))}));
 const backupBytes=hasBackup?read(fs.realpathSync(pairs[9])):null;
 const result=G.build({summary:JSON.parse(summaryBytes),summarySha256:G.sha(summaryBytes),files,M,backupPlan:backupBytes?JSON.parse(backupBytes):null,backupPlanSha256:backupBytes?G.sha(backupBytes):null});G.verifyDesign(result,M);
 if(verify){
  const old=JSON.parse(read(path.join(out,'design.private.json')));
  if(M.D.fingerprint(old)!==M.D.fingerprint(result))throw Error('SAVED_DESIGN_OR_SOURCE_CHANGED');
  for(const batch of result.batches)if(M.D.fingerprint(JSON.parse(read(path.join(out,`batch-${String(batch.batchNumber).padStart(2,'0')}.private.json`))))!==M.D.fingerprint(batch))throw Error('SAVED_BATCH_CHANGED');
  console.log(JSON.stringify({status:'OFFLINE_DESIGN_BINDINGS_VERIFIED',planHash:result.planHash,productionWrites:false,migrationExecuted:false,backupVerified:false}));return result;
 }
 fs.mkdirSync(out,{mode:0o700});
 const save=(name,data)=>fs.writeFileSync(path.join(out,name),JSON.stringify(data,null,2)+'\n',{flag:'wx',mode:0o600});
 save('design.private.json',result);for(const batch of result.batches)save(`batch-${String(batch.batchNumber).padStart(2,'0')}.private.json`,batch);
 save('summary.json',{...result.summary,output:out});
 console.log(JSON.stringify({...result.summary,output:out},null,2));return result;
}
if(require.main===module){try{main();}catch(e){console.error('離線準備停止：',String(e.code||e.message).replace(/[^A-Z0-9_: -]/gi,'').slice(0,160));process.exitCode=1;}}
module.exports={main,loadModels};
