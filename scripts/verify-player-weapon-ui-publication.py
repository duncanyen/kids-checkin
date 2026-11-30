#!/usr/bin/env python3
"""Read-only public Pages artifact verification. No credentials, deployment or player transactions."""
import argparse,concurrent.futures,hashlib,json,sys,time,urllib.request,urllib.error
from pathlib import Path
COMMIT='f5cd36044cf3522b848f4427f4db1bbe38d7f94b'
HASHES={'assets/farm/cache-manifest.json': 'd5dde613b099f043f8e440107a89f91bf0bf7a08e19b2c49f72bf0d8b2fb5d86', 'assets/farm/club.png': 'b6c4b000d84d407eac7af5f9e53b7f8d0a0b58efe8ff479c2888dfd6dc43017b', 'css/farm-chest.css': 'fb5a010e8a0f2e14745d11a32c70a57d9412cac4f91c01ec5739df67c6ca05f4', 'js/farm/BootScene.js': 'dcd17dccb993ecc2ef2adf6ea0ae6c4d6752a0867c76e6ba2fa1c259127b8501', 'js/farm/art-cache-revision.js': '04256d76ecba8c5a1f51477f2b5ce4af9b8247f872250bcd309aaf34d60c50e0', 'js/farm/asset-manifest.js': '56c1bd9f3d609adc2bb31cb92c5bc427257e9fdc2c144bdb3c21349578e5a6ff', 'js/farm/weapon-instance-ui.js': '3c53748960877f88b91aada967494991962b77e1479faaa53fbc3dda24854384', 'js/farm/weapon-refinement-ui.js': 'bc39750ba2b4835c7f311ce1a21684cbda1fbd08e69c804c25ecc741df8d4ac9', 'js/farm/client-release.js': 'fd9cafed9f812d3b8abe0b0a5a11530cd68c4fc591be00e3d8a491f4d09859e2'}
BASE='https://duncanyen.github.io/kids-checkin/'
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*args):return None

def check_file(rel,expected):
 request=urllib.request.Request(BASE+rel+'?weapon_ui_check='+COMMIT+'&at='+str(time.time_ns()),headers={'Cache-Control':'no-cache','Accept-Encoding':'identity'})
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
 result={'status':'PLAYER_WEAPON_UI_ARTIFACTS_VERIFIED' if passed else 'PUBLIC_ARTIFACTS_NOT_YET_VERIFIED','publicationCommit':COMMIT,'checkedFiles':len(rows),'matchedFiles':sum(x['matches'] for x in rows),'files':rows,'productionWrites':False,'deploymentExecuted':False,'featureActivation':False,'manualWarehouseAcceptance':'PENDING','limitations':['selected nine publication files only; not installed PWA cache or a player transaction test'],'output':str(out)}
 out.mkdir(parents=True,mode=0o700);(out/'summary.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n');print(json.dumps(result,ensure_ascii=False,indent=2));return 0 if passed else 2
if __name__=='__main__':
 try:raise SystemExit(main())
 except ValueError as e:raise SystemExit(str(e))
