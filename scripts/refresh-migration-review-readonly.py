#!/usr/bin/env python3
"""Refresh one previously resolved farm review and retain a consistent private full-farm snapshot. No writes to cloud."""
import argparse
import datetime as dt
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import urllib.error
import urllib.request

REVIEW_SHA='ca0a903e012cb9d4c6ff7ce5c12b91e259f4fe1dc531fee5141697b50f4ec4db'
BACKUP_REVIEW_SHA='925b7e65bd52ac8b6aab51824876441e14d9b2506878f640f50bc1a3d0c3146b'
BACKEND_HELPER_SHA='63356d517156f7e05f391d95424b445f7a091936be2c9b3ffa7b698c944e6656'
PUBLICATION='34fbba302f1d2357a1840edb9e34557d4dade885'
SCOPE='7fa69086c9404efcaca14bf3b1e4f26b1e9073a83f7e1435dc6138487547c73e'


def fixed(path,expected):
 if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=expected:raise ValueError('FIXED_TOOL_HASH_MISMATCH:'+path.name)
 return path


def load(path):
 fixed(path,REVIEW_SHA)
 spec=importlib.util.spec_from_file_location('fixed_review',path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m


def age(stamp,now=None):
 when=dt.datetime.fromisoformat(stamp.replace('Z','+00:00'))
 if when.tzinfo is None:raise ValueError('READ_TIME_TIMEZONE_MISSING')
 seconds=((now or dt.datetime.now(dt.timezone.utc))-when).total_seconds()
 if not -60<=seconds<=600:raise ValueError('REVIEW_TOO_OLD_FOR_SAME_TIME_SCOPE_BACKUP')
 return seconds


def full_backup(mod,cloud,a,stamp,projected):
 mod.actor(a)
 if mod.scope(a)!=SCOPE:raise ValueError('ONLY_PREVIOUSLY_RESOLVED_TEST_FARM_ALLOWED')
 age(stamp)
 name=mod.BASE+mod.paths(a)[0]
 if cloud.allowed!={name}:raise ValueError('FULL_BACKUP_MUST_HAVE_EXACT_SINGLE_FARM_SCOPE')
 body={'documents':[name],'mask':{'fieldPaths':['farm']},'readTime':stamp}
 req=urllib.request.Request(mod.ENDPOINT,data=json.dumps(body).encode(),method='POST',headers={
  'Authorization':'Bearer '+cloud.token,'X-Goog-User-Project':'homebasedb','Content-Type':'application/json'})
 try:
  with cloud.opener.open(req,timeout=60) as r:raw=r.read(4*1024**2+1)
 except urllib.error.HTTPError as e:raise ValueError('FULL_FARM_READ_HTTP_'+str(e.code)) from None
 if len(raw)>4*1024**2:raise ValueError('FULL_FARM_RESPONSE_TOO_LARGE')
 return check_full(mod,a,stamp,projected,json.loads(raw))


def check_full(mod,a,stamp,projected,rows):
 if not isinstance(rows,list) or len(rows)!=1:raise ValueError('EXPECTED_ONE_FARM_RESPONSE')
 row=rows[0];doc=row.get('found',{})
 if row.get('readTime')!=stamp or doc.get('name')!=mod.BASE+mod.paths(a)[0] or row.get('missing'):
  raise ValueError('FULL_FARM_IDENTITY_OR_READ_TIME_MISMATCH')
 fields=doc.get('fields',{})
 if set(fields)!={'farm'} or not isinstance(fields['farm'].get('mapValue'),dict):raise ValueError('ONLY_FARM_MAP_FIELDS_ALLOWED')
 raw_farm=fields['farm']['mapValue'].get('fields',{})
 known=[p.removeprefix('farm.') for p in mod.MASK if p.startswith('farm.')]
 subset={k:mod.value(raw_farm[k]) for k in known if k in raw_farm}
 if subset!=projected:raise ValueError('FULL_FARM_DOES_NOT_MATCH_REVIEW_PROJECTION')
 # Preserve raw Firestore value types; never coerce the unselected farm fields.
 return {'schema':1,'kind':'PRIVATE_READ_ONLY_FULL_FARM_SNAPSHOT','project':'homebasedb','scopeHash':mod.scope(a),
         'readTime':stamp,'actor':a,'document':doc,'independentlyRestoredVerified':False,'wholeFarmOverwriteAuthorized':False}


def verify_file(path,sha):
 if hashlib.sha256(path.read_bytes()).hexdigest()!=sha:raise ValueError('PRIVATE_SNAPSHOT_INTEGRITY_MISMATCH')


def run(args,out,log):
 with log.open('x') as f:
  p=subprocess.Popen(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
  for line in p.stdout:f.write(line);f.flush();print(line,end='',flush=True)
  return p.wait()


def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--original-review',type=Path,required=True);p.add_argument('--resolved-scope',type=Path,required=True)
 p.add_argument('--backup-review',type=Path,required=True);p.add_argument('--publication-dir',type=Path,required=True)
 p.add_argument('--output',type=Path,required=True);p.add_argument('--manual-v1-accepted',action='store_true',required=True)
 a=p.parse_args();os.umask(0o077)
 if a.resolved_scope.stat().st_size>4096:raise ValueError('SCOPE_FILE_TOO_LARGE')
 mod=load(a.original_review);fixed(a.backup_review,BACKUP_REVIEW_SHA)
 actor=mod.actor(json.loads(a.resolved_scope.read_text()))
 if mod.scope(actor)!=SCOPE:raise ValueError('RESOLVED_TEST_SCOPE_CHANGED')
 helper=fixed(a.publication_dir/'check-backend.py',BACKEND_HELPER_SHA)
 plan=json.loads((a.publication_dir/'plan.json').read_text())
 if plan.get('publicationCommit')!=PUBLICATION or plan.get('fileCount')!=38:raise ValueError('PUBLICATION_PLAN_CHANGED')
 if any(os.environ.get(k) for k in ('FIRESTORE_EMULATOR_HOST','FIREBASE_AUTH_EMULATOR_HOST')):raise ValueError('EMULATOR_ENV_PRESENT')
 for k in ('GOOGLE_CLOUD_PROJECT','GCLOUD_PROJECT'):
  if os.environ.get(k) and os.environ[k]!='homebasedb':raise ValueError('ENV_PROJECT_MISMATCH')
 mod.find_node22()
 remote=subprocess.run(['git','ls-remote','https://github.com/duncanyen/kids-checkin.git','refs/heads/main'],capture_output=True,text=True,timeout=60)
 if remote.returncode or remote.stdout.split()[:1]!=[PUBLICATION]:raise ValueError('PLAYER_MAIN_DRIFT_REVIEW_REQUIRED')
 a.output.mkdir(mode=0o700,parents=True,exist_ok=False)
 mod.save(a.output/'manual-v1-acceptance.json',{'source':'user explicitly confirmed all V1 gameplay tests normal','accepted':True,'publicationCommit':PUBLICATION,'independentDeviceRecording':False})
 if run([sys.executable,str(helper),'after'],a.output,a.output/'backend-check.log')!=0:raise ValueError('BACKEND_CLOSED_BASELINE_CHECK_FAILED')
 review=a.output/'review'
 code=run([sys.executable,str(a.original_review),'--scope-file',str(a.resolved_scope),'--output',str(review)],a.output,a.output/'review.log')
 if code!=0:return code
 summary=json.loads((review/'summary.json').read_text());snapshot=json.loads((review/'snapshot.private.json').read_text())
 if summary.get('status')!='DRY_RUN_READY_FOR_REVIEW' or summary.get('scopeHash')!=SCOPE or snapshot.get('actor')!=actor or snapshot.get('readTime')!=summary.get('readTime'):
  raise ValueError('FRESH_REVIEW_NOT_VALID')
 farm=snapshot['documents'][mod.paths(actor)[0]]['farm']
 backup=full_backup(mod,mod.Cloud(mod.paths(actor)[:1]),actor,summary['readTime'],farm)
 file=a.output/'scope-backup.private.json';mod.save(file,backup);sha=hashlib.sha256(file.read_bytes()).hexdigest();verify_file(file,sha)
 mod.save(a.output/'scope-backup-manifest.json',{'kind':backup['kind'],'scopeHash':SCOPE,'readTime':summary['readTime'],'file':file.name,'sha256':sha,'boundPlanHash':summary['planHash'],
  'sourceFingerprint':summary['weaponSummary']['fingerprint'],'sameReadTimeAsPlan':True,'independentlyRestoredVerified':False,'offMachineBackupCreated':False,'overwriteProductionAuthorized':False})
 code=run([sys.executable,str(a.backup_review),'--previous-review',str(review),'--output',str(a.output/'backup-review')],a.output,a.output/'backup-review.log')
 if code not in (0,2):raise ValueError('BACKUP_METADATA_REVIEW_FAILED')
 baseline=json.loads((a.output/'backup-review/summary.json').read_text())
 report={'status':'REFRESHED_REVIEW_READY_FOR_ASSESSMENT' if code==0 else 'REFRESHED_REVIEW_HAS_GAPS','scopeHash':SCOPE,'publicationCommit':PUBLICATION,
  'manualV1Acceptance':'USER_CONFIRMED_ALL_NORMAL','readTime':summary['readTime'],'planHash':summary['planHash'],'weaponSummary':summary['weaponSummary'],
  'fullLocalFarmSnapshotSaved':True,'snapshotSha256':sha,'snapshotSameReadTimeAsPlan':True,'snapshotRestoreTested':False,'offMachineBackupCreated':False,
  'publicClientStatus':baseline['publicClientStatus'],'backupMetadataVerified':baseline['backupMetadataVerified'],'oldBackupGapSeconds':baseline['backupGapSecondsToPreviousReview'],
  'oldBackupComparison':baseline['backupAssetComparison'],'productionPlayerDocumentReadsRequested':8,'isolatedFarmDocumentReadsRequested':1,
  'productionWrites':False,'migrationExecuted':False,'approvalFileCreated':False,'featureActivation':False,'releaseApproval':False,
  'reviewLimitations':['full local scope snapshot is not a new managed backup or independently restored backup',
                      'no full orphan-allocation/history audit; unexpected V2/journal/owner states require separate review',
                      'new gameplay or plan expiry requires renewed review; migration and any backup write require separate approval']}
 mod.save(a.output/'summary.json',report);print(json.dumps(report,ensure_ascii=False,indent=2));print('私人更新審查目錄：'+str(a.output))
 return code


if __name__=='__main__':
 try:raise SystemExit(main())
 except (ValueError,OSError,subprocess.SubprocessError) as e:raise SystemExit('停止：'+(str(e) if isinstance(e,ValueError) else type(e).__name__))
