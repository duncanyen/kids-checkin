#!/usr/bin/env python3
"""Prepare original-farm stone-source review with projected snapshot reads. No cloud writes, rewards or feature activation."""
import argparse, datetime, hashlib, importlib.util, json, os, re, shutil, subprocess, sys, urllib.request, urllib.error
from pathlib import Path
CANDIDATE='f33c74d44185b8fb86ad14a86e5e81551684bc1b'
SCOPE='7fa69086c9404efcaca14bf3b1e4f26b1e9073a83f7e1435dc6138487547c73e'
ANALYZER_SHA='8cd9a3f66f79fdf864c721ff2250f9f03397e63ad717bc76dd5e741aeea119ee'
REVIEW_SHA='ca0a903e012cb9d4c6ff7ce5c12b91e259f4fe1dc531fee5141697b50f4ec4db'
PREPARED={'run-single-farm-migration.cjs':'ed9bdd071469eb6a038d9d391d64497570620e39a8a7b8e9d8fc04f83f8222cc','lib/single-farm-migration-guard.cjs':'aefce9d676c0319e5880be0254be837ba84298fa7633aebc539f33b8002970c6'}
VALIDATORS={'game-admin/functions/refinement-stone-rewards.cjs':'e3efcee4ff45442ba90513ca44485e87a4392fda4a45ef202b80f1073d1ba495','game-admin/functions/chests.cjs':'13f162399755e3377a8befb6b92da1174aa52eac1de911f0b3a82e41cff0076c','game-admin/functions/transaction-reads.cjs':'208318a95d4cc8f365ad07109ca3c3619196a0f599f39691eda8637f34b74a61','game-admin/functions/refinement-reset-config.cjs':'d766ae899559734ccd4f4b397760f3395ff1803fc2a1bd3ccf323721dd0f1eaa','scripts/review-single-farm-refinement.cjs':'e62ce57d2cca2c70c11ee563b495da15e71de21eccd79831b4697d643d0d61f0'}
PUBLIC={'js/farm/refinement-material.js':'90e18ff427f47bdd31a721151c860979acf868a1cc1efe47a0b3c258bf6ffae1','js/farm/WarehouseScene.js':'3f1ea14c510fe4e238ee2a94edaf968e06711ecaf13917745394f57646b1feef','js/farm/daily-ui.js':'00aa4cd40d281de432b569931b36f55cebca0754fab59ae736bd85610386eae5','js/farm/chest-ui.js':'b7ae79af2688d0dc01c93675b529e2dd645000f84c4b519bcbe15ec01f54087c','assets/farm/refinement/v1/refinement_stone.png':'bccfe01d1cf19507fb398d2f44b3f24b3b27bb2ff51b39f42fc52ab4bad7a44c'}
POINTERS={'refining':('ops_game_config/refining','ops_refinement_versions/'),'reset':('ops_game_config/refinement-reset','ops_refinement_reset_versions/'),'stones':('ops_game_config/refinement-stones','ops_refinement_stone_versions/')}
def sha(data):return hashlib.sha256(data).hexdigest()
def fixed(p,h):
 if not p.is_file() or sha(p.read_bytes())!=h:raise ValueError('PINNED_INPUT_MISMATCH:'+p.name)
 return p

def review(args):
 os.umask(0o077);original=fixed(args.original_review,REVIEW_SHA);spec=importlib.util.spec_from_file_location('original_reader',original);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
 prepared=args.prepared_dir.resolve();out=args.output.resolve()
 if any(os.environ.get(k) for k in ['FIRESTORE_EMULATOR_HOST','FIREBASE_AUTH_EMULATOR_HOST']):raise ValueError('NO_EMULATOR_ENV_IN_PRODUCTION_READ_ONLY_REVIEW')
 for p,h in PREPARED.items():fixed(prepared/p,h)
 if any((p/'.git').exists() for p in [out,*out.parents]):raise ValueError('PRIVATE_OUTPUT_MUST_BE_OUTSIDE_GIT')
 if out.exists():raise ValueError('NEW_OUTPUT_DIRECTORY_REQUIRED')
 node=m.find_node22()
 js="const r=require(process.argv[1]+'/run-single-farm-migration.cjs'),v=r.bindings(process.argv[1],'postcheck');process.stdout.write(JSON.stringify({actor:v.actor,scopeHash:v.W.scope(v.actor)}))"
 bound=subprocess.run([node,'-e',js,str(prepared)],capture_output=True,text=True)
 if bound.returncode:raise ValueError('ORIGINAL_SCOPE_PLAN_SNAPSHOT_OR_SDK_BINDING_INVALID')
 actor=json.loads(bound.stdout)['actor']
 if m.scope(actor)!=SCOPE:raise ValueError('ONLY_ORIGINAL_TEST_FARM_ALLOWED')
 out.mkdir(parents=True,mode=0o700);validators=out/'validators';validators.mkdir();opener=urllib.request.build_opener(m.NoRedirect())
 for rel,h in VALIDATORS.items():
  with opener.open('https://raw.githubusercontent.com/duncanyen/kids-checkin/'+CANDIDATE+'/'+rel,timeout=45) as response:data=response.read(2*1024*1024)
  if sha(data)!=h:raise ValueError('VALIDATOR_SOURCE_MISMATCH')
  (validators/Path(rel).name).write_bytes(data)
 for name in ['domain.cjs','refinement-core.cjs']:
  shutil.copyfile(prepared/'core/game-admin/functions'/name,validators/name)
 shutil.copyfile(fixed(Path(__file__).parent/'lib/stone-opening-review.cjs',ANALYZER_SHA),validators/'stone-opening-review.cjs')
 paths=m.paths(actor);paths += [p[0] for p in POINTERS.values()]+['ops_refinement_release/current','ops_identity_state/global']
 m.MASK += ['farm.weaponGeneration','ownerId','profileId','groupId','counts','revision','equippedWeapon','equippedBow','equippedMeleeInstanceId','equippedBowInstanceId','schemaVersion','activeVersion','version','effectiveAt','enabled','contentHash','levels','checkin','mission','chests','gift','extensions','coinsRefundBp','stonesRefundBp','flags','allowlist','ready','farmReady']
 cloud=m.Cloud(paths);docs,read_time=cloud.batch(paths);versions=[]
 for pointer,prefix in POINTERS.values():
  if docs.get(pointer):
   version=docs[pointer].get('activeVersion','')
   if not re.fullmatch(r'[A-Za-z0-9_-]{1,80}',version):raise ValueError('VERSION_ID_INVALID')
   versions.append(prefix+version)
 if versions:
  cloud.allowed.update(m.BASE+p for p in versions);rows,_=cloud.batch(versions,read_time);docs.update(rows)
 input={'actor':actor,'documents':docs,'stamp':int(datetime.datetime.fromisoformat(read_time.replace('Z','+00:00')).timestamp()*1000)}
 js="const fs=require('fs'),r=process.argv[1],core=process.argv[2],d=JSON.parse(fs.readFileSync(0,'utf8'));try{process.stdout.write(JSON.stringify(require(r+'/stone-opening-review.cjs').analyze(d,{D:require(r+'/domain.cjs'),W:require(core+'/game-admin/functions/weapon-repository.cjs'),Core:require(r+'/refinement-core.cjs'),Reset:require(r+'/refinement-reset-config.cjs'),Stone:require(r+'/refinement-stone-rewards.cjs'),releaseState:require(r+'/review-single-farm-refinement.cjs').releaseState})));}catch(e){process.stderr.write(e.message);process.exitCode=1;}"
 r=subprocess.run([node,'-e',js,str(validators),str(prepared/'core')],input=json.dumps(input),capture_output=True,text=True)
 if r.returncode:raise ValueError('STONE_REVIEW_VALIDATION_FAILED:'+(r.stderr.strip().splitlines() or ['NODE_PROCESS_FAILED'])[0][:160])
 result=json.loads(r.stdout);functions=[]
 for region in ['asia-east1','asia-southeast1']:
  for name in ['gameOpsFarmTransaction','gameOpsDailyChallenges','gameOpsRedeem','gameOpsAdmin']:
   url='https://cloudfunctions.googleapis.com/v2/projects/homebasedb/locations/'+region+'/functions/'+name
   request=urllib.request.Request(url,headers={'Authorization':'Bearer '+cloud.token,'X-Goog-User-Project':'homebasedb'})
   with opener.open(request,timeout=45) as response:raw=json.load(response)
   if raw.get('name') not in ['projects/'+p+'/locations/'+region+'/functions/'+name for p in ['homebasedb','476832900272']]:raise ValueError('FUNCTION_IDENTITY_MISMATCH')
   env=raw.get('serviceConfig',{}).get('environmentVariables',{});gate=env.get('NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED','false')
   functions.append({'region':region,'function':name,'state':raw.get('state'),'revision':raw.get('serviceConfig',{}).get('revision'),'releaseControlEnabled':True if gate=='true' else False if gate=='false' else None,'statisticsEnabled':env.get('NEXUS_REFINEMENT_STATISTICS_ENABLED','false')=='true'})
 files=[]
 for file,h in PUBLIC.items():
  try:
   request=urllib.request.Request('https://duncanyen.github.io/kids-checkin/'+file+'?stone_review=20261130',headers={'Cache-Control':'no-cache'})
   with opener.open(request,timeout=45) as response:data=response.read(4*1024*1024)
   files.append({'path':file,'matches':sha(data)==h})
  except (urllib.error.URLError,TimeoutError):files.append({'path':file,'matches':False,'status':'HTTP_UNVERIFIED'})
 gaps=result['gaps']
 if any(x['state']!='ACTIVE' for x in functions):gaps.append('FUNCTION_NOT_ACTIVE')
 if any(x['releaseControlEnabled'] is not True for x in functions):gaps.append('RUNTIME_RELEASE_CONTROL_CLOSED_OR_UNKNOWN_SEPARATE_CHANGE_REQUIRED')
 if any(x['statisticsEnabled'] for x in functions):gaps.append('STATISTICS_STATUS_REVIEW_REQUIRED')
 if not all(x['matches'] for x in files):gaps.append('STONE_PLAYER_ARTIFACTS_NOT_VERIFIED')
 m.save(out/'bundle-draft.private.json',{'bundle':result['bundle'],'expectedRevisions':result['expectedRevisions'],'published':False,'authorization':False})
 m.save(out/'stone-whitelist-proposal.private.json',{'config':result['proposedRelease'],'expectedRevision':result['release']['revision'],'previousVersion':result['release']['version'],'proposalHash':result['proposalHash'],'publicationAuthorized':False})
 report={k:result[k] for k in ['scopeHash','channels','expectedRevisions','bundleHash','release','balance','stoneRules','proposalHash','gaps']}
 report.update({'toolSha256':sha(Path(__file__).read_bytes()),'analyzerSha256':ANALYZER_SHA,'status':'STONE_SOURCE_REVIEW_ONLY_NOT_ACTIVATED','readTime':read_time,'project':'homebasedb','functions':functions,'publicStoneFiles':files,'proposedFlags':result['proposedRelease']['flags'],'proposedFarmCount':1,'productionWrites':False,'playerAwards':False,'settingsPublished':False,'featureActivation':False,'deploymentExecuted':False,'historicalRewardsBackfilled':False,'requestedDocumentReads':len(paths)+len(versions),'firestoreRequests':cloud.calls,'releaseApproval':False,'output':str(out)})
 m.save(out/'summary.json',report);print(json.dumps(report,ensure_ascii=False,indent=2));return report
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prepared-dir',type=Path,default=Path.home()/'nexus-single-farm-plan.pfBzTt/result');p.add_argument('--original-review',type=Path,default=Path.home()/'nexus-migration-review.jdqwRi/review.py');p.add_argument('--output',required=True,type=Path);args=p.parse_args()
 try:review(args)
 except (ValueError,OSError,subprocess.SubprocessError) as e:raise SystemExit('Read-only stone review stopped: '+(str(e) if isinstance(e,ValueError) else type(e).__name__))
