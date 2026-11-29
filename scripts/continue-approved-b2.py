#!/usr/bin/env python3
"""Continue ONLY the proven retry-prompt abort, keeping the original B2 approval and evidence."""
import argparse
import datetime as dt
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

CORE_SHA='e27a350b05ffaf567b07d1e7984ad84e5ce35fa9d5b15afa42e12ed6696763a9'
MODE='CANONICAL_EVENT_FILTERS_V1'

def load_core(path):
 if hashlib.sha256(path.read_bytes()).hexdigest()!=CORE_SHA:raise ValueError('固定core SHA256不符，停止')
 spec=importlib.util.spec_from_file_location('b2_continuation_core',path);core=importlib.util.module_from_spec(spec);spec.loader.exec_module(core);return core

def bridge(core,cloud,original):
 old=json.loads((original/'baseline.json').read_text());rows=cloud.functions()
 if any(n.rsplit('/',1)[-1] in core.DOCUMENTS for n in rows):raise core.Stop('TARGET_PRESENT_POSTCHECK_ONLY_NOT_CONTINUATION')
 current=core.snapshot(cloud,rows)
 if set(old['protected'])!=set(current['protected']):raise core.Stop('PROTECTED_RESOURCE_SET_CHANGED')
 if old['projectIamHash']!=current['projectIamHash'] or old['hostingLive']!=current['hostingLive']:raise core.Stop('PROJECT_IAM_OR_HOSTING_CHANGED')
 proofs={}
 for name,baseline in old['protected'].items():
  if baseline['runPolicyHash']!=current['protected'][name]['runPolicyHash']:raise core.Stop('PROTECTED_RUN_IAM_CHANGED:'+name)
  proof=core.prove_legacy_filter_order(rows[name],baseline['metadataHash'])
  if proof is None:raise core.Stop('METADATA_NOT_PROVEN_AS_FILTER_ORDER_ONLY:'+name)
  proofs[name]=proof
 # Another read must have identical values after ONLY the known set-order normalization.
 again=cloud.functions()
 if set(again)!=set(rows) or any(core.digest(core.canonical_metadata(rows[n]))!=core.digest(core.canonical_metadata(again[n])) for n in rows):raise core.Stop('REAL_METADATA_DRIFT_DURING_BRIDGE')
 semantic=json.loads(json.dumps(current));semantic['metadataHashMode']=MODE
 for n in semantic['protected']:semantic['protected'][n]['metadataHash']=core.digest(core.canonical_metadata(rows[n]))
 # Same-codebase existing Firestore service means CLI14.18 need not grant new project roles.
 if not any(r.get('labels',{}).get('firebase-functions-codebase')=='nexus-ops' and r.get('eventTrigger',{}).get('eventType')=='google.cloud.firestore.document.v1.written' for r in rows.values()):raise core.Stop('SAME_CODEBASE_EVENT_SERVICE_NOT_CONFIRMED_NO_IAM_AUTO_GRANT')
 return semantic,{'originalRawBaselinePreserved':True,'projectIamAndHostingUnchanged':True,
                  'proofs':proofs,'onlyAllowedNormalization':'eventTrigger.eventFilters unordered list',
                  'twoReadSemanticMetadataStable':True}

def require_known_abort(core,original):
 attempt=json.loads((original/'attempt.json').read_text())
 cli=json.loads((original/'cli-result.json').read_text())
 notes=core.cli_failure_notes(original)
 if attempt.get('project')!=core.PROJECT or attempt.get('candidate')!=core.CANDIDATE or attempt.get('functions')!=list(core.DOCUMENTS):raise core.Stop('ORIGINAL_SCOPE_MISMATCH')
 if cli.get('exitCode')!=1 or not notes['retryPolicyConfirmationRequired'] or notes['functionCreateOrUpdateLogged'] or notes['sourceUploadSuccessLogged']:raise core.Stop('NOT_THE_KNOWN_PRECREATE_RETRY_PROMPT_ABORT')
 raw=(original/'manifest.json').read_bytes()
 if core.sha(raw)!=core.MANIFEST_SHA:raise core.Stop('ORIGINAL_MANIFEST_CHANGED')
 return attempt,json.loads(raw),raw

def reserve(core,original,new,attempt):
 marker=original/'retry-prompt-continuation.json'
 try:fd=os.open(marker,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
 except FileExistsError:raise core.Stop('CONTINUATION_ALREADY_ATTEMPTED_POSTCHECK_ONLY') from None
 with os.fdopen(fd,'w') as f:
  json.dump({'evidenceDir':str(new),'candidate':core.CANDIDATE,'automaticRetry':False},f);f.flush();os.fsync(f.fileno())
 directory=os.open(original,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(directory)
 finally:os.close(directory)
 core.save(new/'attempt.json',attempt)

def interactive_command(core,node,cli,work):
 args=core.deployment_command(node,cli,work)
 if args[-1]!='--non-interactive':raise core.Stop('UNEXPECTED_COMMAND_LAYOUT')
 args=args[:-1]
 if '--force' in args or any('hosting:' in a for a in args):raise core.Stop('COMMAND_SCOPE_MISMATCH')
 return args

def continue_once(core,original):
 if not sys.stdin.isatty() or not sys.stdout.isatty():raise core.Stop('CLOUD_SHELL_INTERACTIVE_TERMINAL_REQUIRED')
 marker=original/'retry-prompt-continuation.json'
 if marker.exists():raise core.Stop('CONTINUATION_ALREADY_ATTEMPTED_POSTCHECK_ONLY')
 old,manifest,raw=require_known_abort(core,original)
 for name in ('FUNCTIONS_EMULATOR','FIRESTORE_EMULATOR_HOST','FIREBASE_AUTH_EMULATOR_HOST','FIREBASE_DATABASE_EMULATOR_HOST','FIREBASE_STORAGE_EMULATOR_HOST'):
  if os.environ.get(name):raise core.Stop('EMULATOR_ENV_PRESENT:'+name)
 for name in ('GOOGLE_CLOUD_PROJECT','GCLOUD_PROJECT'):
  if os.environ.get(name) and os.environ[name]!=core.PROJECT:raise core.Stop('AMBIENT_PROJECT_MISMATCH')
 node,cli,env=core.tools();env.update(core.PARAMS)
 if env.get('CI','').lower() not in ('','0','false'):raise core.Stop('CI_ENV_WOULD_DISABLE_INTERACTIVE_RETRY_CONFIRMATION')
 print('唯讀證明舊metadata差異是否僅為filter順序；不略過任何真實變更',flush=True)
 cloud=core.Cloud();baseline,proof=bridge(core,cloud,original)
 repo=json.loads(core.command(['gcloud','artifacts','repositories','describe','gcf-artifacts','--location=asia-east1','--project=homebasedb','--billing-project=homebasedb','--format=json']))
 if not repo.get('cleanupPolicies') and repo.get('labels',{}).get('firebase-functions-cleanup-opted-out')!='true':raise core.Stop('EXISTING_ARTIFACT_CLEANUP_POLICY_NOT_CONFIRMED_NO_POLICY_CHANGE_AUTHORIZED')
 for service in core.APIS:
  if cloud.request('https://serviceusage.googleapis.com/v1/projects/476832900272/services/'+service).get('state')!='ENABLED':raise core.Stop('API_NOT_ENABLED:'+service)
 new=original/'retry-confirmed';new.mkdir(mode=0o700,exist_ok=True)
 if any(new.iterdir()):raise core.Stop('CONTINUATION_DIRECTORY_NOT_EMPTY_NO_OVERWRITE')
 core.save(new/'baseline.json',baseline);core.save(new/'baseline-bridge.json',proof);(new/'manifest.json').write_bytes(raw)
 config=next((p.split('=',1)[1] for p in old['command'] if p.startswith('--config=')),None)
 if not config:raise core.Stop('ORIGINAL_CONFIG_PATH_MISSING')
 work=Path(config).parent
 if not work.exists():
  work=Path(tempfile.mkdtemp(prefix='nexus-b2-continuation-'))/'source';core.prepare(work,manifest)
 if Path('/tmp') not in work.resolve().parents:raise core.Stop('SOURCE_MUST_REMAIN_IN_TMP_NOT_B1_OR_HOME')
 for rel,h in manifest.items():
  if not (work/rel).is_file() or core.sha((work/rel).read_bytes())!=h:raise core.Stop('ORIGINAL_PREPARED_SOURCE_CHANGED:'+rel)
 if shutil.disk_usage(original).free<32*1024**2:raise core.Stop('EVIDENCE_SPACE_INSUFFICIENT')
 npm=shutil.which('npm',path=env['PATH'])
 if not npm:raise core.Stop('NPM_NOT_FOUND')
 print('核對成功；重用固定來源，保持統計false，在/tmp核對依賴',flush=True)
 core.command([npm,'ci','--ignore-scripts','--no-audit','--no-fund','--cache',str(work.parent/(work.name+'-npm-cache'))],env=env,cwd=work/'functions',log_path=new/'npm-ci.log')
 for rel,h in manifest.items():
  if core.sha((work/rel).read_bytes())!=h:raise core.Stop('POSTINSTALL_SOURCE_CHANGED:'+rel)
 # Source preparation may take time: validate the same anchored baseline again.
 final_baseline,_=bridge(core,core.Cloud(),original)
 if final_baseline!=baseline:raise core.Stop('PREDEPLOY_BASELINE_DRIFT')
 args=interactive_command(core,node,cli,work)
 attempt={'project':core.PROJECT,'candidate':core.CANDIDATE,'functions':list(core.DOCUMENTS),'region':'asia-east1','parameters':core.PARAMS,'startedAt':dt.datetime.now(dt.timezone.utc).isoformat(),'command':args,'automaticRetry':False,'continuationOf':str(original)}
 reserve(core,original,new,attempt)
 print('只對畫面列出的八支retry政策確認回答 y；其他擴權／刪除／cleanup詢問請中止。沒有--force。',flush=True)
 code=None
 try:code=subprocess.call(args,env=env,cwd=work)
 except KeyboardInterrupt:code=130
 except OSError:code=None
 finally:
  core.save(new/'cli-result.json',{'exitCode':code,'automaticRetry':False,'interactive':True})
  print('此次續行已記錄；不要再送部署。證據：'+str(new),flush=True)
 print('開始唯讀來源／參數／舊服務／IAM／Hosting後檢',flush=True)
 return 0 if core.postcheck(core.Cloud(),new) else 2

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',required=True);m=p.add_mutually_exclusive_group(required=True);m.add_argument('--continue-approved-b2',action='store_true');m.add_argument('--postcheck-only',action='store_true');a=p.parse_args();os.umask(0o077)
 core=load_core(Path(__file__).with_name('b2-core.py'));original=Path(a.evidence_dir).expanduser().resolve()
 if not original.is_dir():raise core.Stop('ORIGINAL_EVIDENCE_MISSING')
 with (original/'.operation.lock').open('a') as lock:
  try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  except BlockingIOError:raise core.Stop('OPERATION_IN_PROGRESS') from None
  if a.postcheck_only:return 0 if core.postcheck(core.Cloud(),original/'retry-confirmed') else 2
  slot=json.loads((Path.home()/'.nexus-b2-closed-attempt.json').read_text())
  if slot.get('candidate')!=core.CANDIDATE or Path(slot.get('evidenceDir','')).resolve()!=original:raise core.Stop('ORIGINAL_SINGLE_ATTEMPT_SLOT_MISMATCH')
  return continue_once(core,original)

if __name__=='__main__':
 try:raise SystemExit(main())
 except (ValueError,OSError,subprocess.SubprocessError) as error:
  print('B2續行停止：'+str(error)[:300]+'；不要force、刪紀錄或換目錄重送。B3未執行。',file=sys.stderr)
  raise SystemExit(2)
