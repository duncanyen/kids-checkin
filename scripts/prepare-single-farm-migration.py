#!/usr/bin/env python3
"""Prepare exact reviewed single-farm operation scripts. No SDK initialization, production read, approval or migration."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import urllib.request

SCOPE='7fa69086c9404efcaca14bf3b1e4f26b1e9073a83f7e1435dc6138487547c73e'
PLAN='be1919e5f586015859a35911e5bf975a9307d1d9fc25ab41f47553fba8f89d88'
FINGERPRINT='19b45ac04f0c59264d825f29a481773887d9192a1ee79974655832f199cb7f98'
SNAPSHOT='196136e390b640d17b4c564fa0a6a459b1016ba10c628b0a3c417bf57936f71c'
REVIEW_SHA='ca0a903e012cb9d4c6ff7ce5c12b91e259f4fe1dc531fee5141697b50f4ec4db'
HELPER_SHA='63356d517156f7e05f391d95424b445f7a091936be2c9b3ffa7b698c944e6656'
CANDIDATE='19002b89d2a5bfe6874ffc8b3a95f62253a9b837'
PUBLICATION='34fbba302f1d2357a1840edb9e34557d4dade885'
EXTRA={'scripts/firebase-admin-sdk.cjs': '017c7f7ed6dbc44837c8bc522e4c6f06a1656b46a20c96f006c67171a076ef51', 'functions/package.json': 'cbd28ce92645828db5d8176535d77340eeaf09ecf58636ae8167234c9b522b1a'}


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def fixed(p,h):
 if not p.is_file() or sha(p)!=h:raise ValueError('PREPARED_INPUT_HASH_MISMATCH:'+p.name)
 return p

def load(p):
 fixed(p,REVIEW_SHA);s=importlib.util.spec_from_file_location('fixed_review',p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m

def sdk_modules(node):
 roots=[Path.home()/'kids-checkin/functions/node_modules',Path.home()/'kids-checkin/game-admin/functions/node_modules',
        Path.home()/'.nexus-test-tools/node_modules',Path.home()/'gugu-full-review.2FKOds/tools/node_modules',Path.home()/'gugu-full-review.2FKOds/source/functions/node_modules']
 for root in roots:
  package=root/'firebase-admin/package.json'
  if not package.is_file():continue
  data=json.loads(package.read_text())
  if not data.get('version','').startswith('13.'):continue
  js="const {createRequire}=require('module'),r=createRequire(process.argv[1]+'/../package.json');process.stdout.write(JSON.stringify([r.resolve('firebase-admin/app'),r.resolve('firebase-admin/firestore')]))"
  r=subprocess.run([node,'-e',js,str(root.resolve())],capture_output=True,text=True)
  if r.returncode==0:
   entries=[package.resolve(),*[Path(x) for x in json.loads(r.stdout)]]
   return root.resolve(),data['version'],{str(p):sha(p) for p in entries}
 raise ValueError('EXISTING_FIREBASE_ADMIN_13_REQUIRED_NO_INSTALL_OR_GLOBAL_CHANGE')


def prepare(args):
 os.umask(0o077);mod=load(args.original_review)
 if any(os.environ.get(k) for k in ['FIRESTORE_EMULATOR_HOST','FIREBASE_AUTH_EMULATOR_HOST']):raise ValueError('PREPARATION_REJECTS_EMULATOR_ENV')
 refresh=args.refresh_dir.resolve();out=args.output.resolve()
 summary=json.loads((refresh/'summary.json').read_text());manifest=json.loads((refresh/'scope-backup-manifest.json').read_text())
 if summary.get('status')!='REFRESHED_REVIEW_READY_FOR_ASSESSMENT' or summary.get('scopeHash')!=SCOPE or summary.get('planHash')!=PLAN or summary.get('snapshotSha256')!=SNAPSHOT or summary.get('publicClientStatus')!='SELECTED_PUBLIC_ARTIFACTS_MATCH' or summary.get('backupMetadataVerified') is not True:raise ValueError('NEED_EXACT_REFRESHED_USER_REVIEW')
 if manifest.get('boundPlanHash')!=PLAN or manifest.get('sha256')!=SNAPSHOT or manifest.get('sourceFingerprint')!=FINGERPRINT:raise ValueError('SCOPE_BACKUP_MANIFEST_MISMATCH')
 fixed(refresh/'scope-backup.private.json',SNAPSHOT)
 node=mod.find_node22();sdk,version,sdk_entries=sdk_modules(node)
 helper=fixed(args.publication_dir/'check-backend.py',HELPER_SHA)
 publication=json.loads((args.publication_dir/'plan.json').read_text())
 if publication.get('publicationCommit')!=PUBLICATION:raise ValueError('PUBLICATION_BINDING_MISMATCH')
 if any((parent/'.git').exists() for parent in [out,*out.parents]):raise ValueError('PRIVATE_PREPARATION_MUST_BE_OUTSIDE_GIT_CHECKOUT')
 out.mkdir(parents=True,mode=0o700,exist_ok=False)
 for name in ['plan.private.json']:
  shutil.copyfile(refresh/'review'/name,out/name)
 for name in ['scope-backup.private.json','scope-backup-manifest.json']:shutil.copyfile(refresh/name,out/name)
 core=out/'core'
 for p,h in mod.SOURCE.items():
  src=fixed(refresh/'review/pinned-source'/p,h);dst=core/p;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dst)
 opener=urllib.request.build_opener(mod.NoRedirect())
 for p,h in EXTRA.items():
  with opener.open('https://raw.githubusercontent.com/duncanyen/kids-checkin/'+CANDIDATE+'/'+p,timeout=60) as r:data=r.read(1024**2+1)
  if hashlib.sha256(data).hexdigest()!=h:raise ValueError('FIXED_SDK_HELPER_MISMATCH')
  dest=core/p;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(data)
 (core/'functions/node_modules').symlink_to(sdk,target_is_directory=True)
 for rel in ['run-single-farm-migration.cjs','lib/single-farm-migration-guard.cjs']:
  src=Path(__file__).parent/rel;dst=out/rel;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dst)
 source={str(p.relative_to(out)):sha(p) for p in [*core.rglob('*.cjs'),core/'functions/package.json',out/'run-single-farm-migration.cjs',out/'lib/single-farm-migration-guard.cjs'] if 'node_modules' not in p.parts}
 operation={'project':'homebasedb','scopeHash':SCOPE,'planHash':PLAN,'fingerprint':FINGERPRINT,'snapshotSha256':SNAPSHOT,'publicationCommit':PUBLICATION,
  'sourceSha256':source,'sdkVersion':version,'sdkEntrySha256':sdk_entries,'publicationDir':str(args.publication_dir.resolve()),'backendHelperSha256':HELPER_SHA,
  'backendBaselineSha256':sha(args.publication_dir/'backend-before.private.json'),'oldPitrBackupUri':'gs://homebasedb-refinement-backup-476832900272/refinement-release-20261128T224608Z-8a63b5d8/firestore',
  'oldExportOperation':'projects/homebasedb/databases/(default)/operations/ASA0MjcxYjdhYzBjZjYtY2U3OS1mODA0LTY4MDYtNjdiZTlhM2UkGnNlbmlsZXBpcAkKMxI',
  'oldPitrSnapshotTime':'2026-11-28T22:41:00Z','historicalPitrPreviouslyRestored':True,'latestSnapshotIndependentlyRestored':False,'latestOffMachineBackupCreated':False}
 (out/'operation.private.json').write_text(json.dumps(operation,ensure_ascii=False,indent=2)+'\n')
 # Offline validation loads pure core only; never SDK or ADC.
 js="const fs=require('fs'),g=require(process.argv[1]+'/lib/single-farm-migration-guard.cjs');g.validateEvidence({core:process.argv[1]+'/core',plan:JSON.parse(fs.readFileSync(process.argv[1]+'/plan.private.json')),snapshotBytes:fs.readFileSync(process.argv[1]+'/scope-backup.private.json'),manifest:JSON.parse(fs.readFileSync(process.argv[1]+'/scope-backup-manifest.json'))});process.stdout.write('offline bindings verified')"
 r=subprocess.run([node,'-e',js,str(out)],capture_output=True,text=True)
 if r.returncode:raise ValueError('OFFLINE_PLAN_SNAPSHOT_OR_EXPIRY_VALIDATION_FAILED')
 import shlex
 for name,operation_name,approval in [('preflight-only.sh','preflight',None),('migrate-after-approval.sh','migrate',('NEXUS_SCOPE_MIGRATION_APPROVAL','APPROVE_REVIEWED_SINGLE_FARM_MIGRATION')),('postcheck-only.sh','postcheck',None),('rollback-after-separate-approval.sh','rollback',('NEXUS_SCOPE_ROLLBACK_APPROVAL','APPROVE_CONDITIONAL_SINGLE_FARM_ROLLBACK')),('resume-after-reviewed-status.sh','resume',('NEXUS_SCOPE_RESUME_APPROVAL','CONFIRM_REVIEWED_SAME_PLAN_STAGING'))]:
  script='#!/usr/bin/env bash\nset -euo pipefail\numask 077\n'
  if approval:script+='test "${'+approval[0]+':-}" = '+shlex.quote(approval[1])+' || { echo "Separate reviewed operation approval required"; exit 1; }\n'
  script+='exec '+shlex.quote(node)+' '+shlex.quote(str(out/'run-single-farm-migration.cjs'))+' '+shlex.quote(str(out))+' '+operation_name+'\n'
  (out/name).write_text(script);(out/name).chmod(0o700)
 report={'status':'SINGLE_FARM_COMMANDS_PREPARED_NOT_EXECUTED','scopeHash':SCOPE,'planHash':PLAN,'fingerprint':FINGERPRINT,'snapshotSha256':SNAPSHOT,
  'publicationCommit':PUBLICATION,'sourceCandidate':CANDIDATE,'sdkVersion':version,'allocationCount':2,'expectedPaidWeaponCount':2,
  'offlineBindingsVerified':True,'productionDataReads':0,'productionWrites':False,'approvalFileCreated':False,'migrationExecuted':False,'rollbackExecuted':False,'featureActivation':False,
  'newSnapshotRestoredVerified':False,'newSnapshotOffMachineSaved':False,'preparedDir':str(out)}
 (out/'summary.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False,indent=2));return report


if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--original-review',required=True,type=Path);p.add_argument('--refresh-dir',required=True,type=Path);p.add_argument('--publication-dir',required=True,type=Path);p.add_argument('--output',required=True,type=Path);a=p.parse_args()
 try:prepare(a)
 except (ValueError,OSError,subprocess.SubprocessError) as e:raise SystemExit('Preparation stopped: '+(str(e) if isinstance(e,ValueError) else type(e).__name__))
