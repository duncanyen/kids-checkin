#!/usr/bin/env python3
"""Read-only village notifications public Pages artifact verification. No credentials, deployment or player transactions."""
import argparse,concurrent.futures,hashlib,json,sys,time,urllib.request,urllib.error
from pathlib import Path
COMMIT='1d958fbf05112174c74a669e40a0451d02784dae'
HASHES={'assets/farm/cache-manifest.json': 'cd33b99e3f470c2ac2dd4d4d95aa908996a9c29d0460d90175beaed6238d6748', 'assets/farm/mailbox/v1/announcements.webp': 'ea26d3ef7b9e2169a7f081d64cc03381d2905c54460e4045cd5feaa4b979dc0c', 'assets/farm/mailbox/v1/gifts.webp': '6930bd7df5a587d912f1e64e79829d58b61e3f3882bc42ef6a98fe60a74aedfd', 'assets/farm/mailbox/v1/system.webp': '0d2d856807b3c9762d5b545aeef6fbe33946e77ed70cde85969771eaefe13648', 'assets/farm/mailbox/v1/visitors.webp': '55cc13fef812850ff4ee97632bc45dcef627ee247d5269b5040359db9a7b1b48', 'css/farm-mail.css': '4770954bb55662826dc005d875e670ed34a02e3ddba2b25f01ab56136447751d', 'js/farm/art-cache-revision.js': '405dfb242b45c17adccfd86ecebc310a93fea84f0f020acdd844a30cf1d492cd', 'js/farm/mail-ui.js': '7f0562315263be7b0a35345e5084eaf118d7bd2dce3288eb70502ebf5be5d8cc', 'js/farm/client-release.js': 'c11c2f1820d2bbbeb69be1fe20688f08c2c00612a779e48d33f82c9bbee4cd65'}
BASE='https://duncanyen.github.io/kids-checkin/'
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*args):return None

def check_file(rel,expected):
 request=urllib.request.Request(BASE+rel+'?village_notifications_check='+COMMIT+'&at='+str(time.time_ns()),headers={'Cache-Control':'no-cache','Accept-Encoding':'identity'})
 try:
  with urllib.request.build_opener(NoRedirect()).open(request,timeout=30) as r:
   data=r.read(4*1024*1024+1)
   if len(data)>4*1024*1024:return {'path':rel,'matches':False,'error':'RESPONSE_TOO_LARGE'}
   actual=hashlib.sha256(data).hexdigest()
   return {'path':rel,'matches':actual==expected,'sha256':actual,'expectedSha256':expected}
 except urllib.error.HTTPError as e:return {'path':rel,'matches':False,'http':e.code}
 except (urllib.error.URLError,TimeoutError,OSError) as e:return {'path':rel,'matches':False,'error':type(e).__name__}

def main(argv=None):
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',required=True,type=Path);a=p.parse_args(argv)
 out=a.output.expanduser().resolve()
 if out.exists():raise ValueError('NEW_OUTPUT_DIRECTORY_REQUIRED')
 if any((x/'.git').exists() for x in [out,*out.parents]):raise ValueError('OUTPUT_OUTSIDE_GIT_REQUIRED')
 with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:rows=list(pool.map(lambda x:check_file(*x),HASHES.items()))
 passed=all(x['matches'] for x in rows)
 result={'status':'VILLAGE_NOTIFICATIONS_UI_ARTIFACTS_VERIFIED' if passed else 'PUBLIC_ARTIFACTS_NOT_YET_VERIFIED','publicationCommit':COMMIT,'checkedFiles':len(rows),'matchedFiles':sum(x['matches'] for x in rows),'files':rows,'productionWrites':False,'deploymentExecuted':False,'featureActivation':False,'manualNotificationsAcceptance':'PENDING','limitations':['selected nine notifications UI files only; not installed PWA cache or a player reward/redemption test'],'output':str(out)}
 out.mkdir(parents=True,mode=0o700);(out/'summary.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n');print(json.dumps(result,ensure_ascii=False,indent=2));return 0 if passed else 2
if __name__=='__main__':
 try:raise SystemExit(main())
 except ValueError as e:raise SystemExit(str(e))
