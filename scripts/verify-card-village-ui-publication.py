#!/usr/bin/env python3
"""Read-only card album public Pages artifact verification. No credentials, deployment or player transactions."""
import argparse,concurrent.futures,hashlib,json,sys,time,urllib.request,urllib.error
from pathlib import Path
COMMIT='3fa29131fcaf05360bc5a06af4f3bb1fb606cb10'
HASHES={'assets/farm/cache-manifest.json': 'a838ce074ee5254c722d6e8f622950f7e4396a7730385db5708faf13d22e4bb6', 'assets/farm/cards/v2/harvest-brahma.webp': 'f52009686c59f184d4bfaad9ffe7acb93fbef8b41a0dcbcc14b88b27a9eb3a38', 'assets/farm/cards/v2/harvest-bresse.webp': '45de107692923ab02a19b736eb17653c2f625edef63981db4999d49e17307729', 'assets/farm/cards/v2/harvest-onagadori.webp': '0e8ac33c96e60488c2bc7ff605b9ceba34d7db737f3bc0ef2b61832cd58f19cc', 'assets/farm/cards/v2/harvest-silkie.webp': '3a11e251f167240f4768e685ef036b1fd5ce7b186ac1bde524530a5a4d2f9bbe', 'css/farm-cards.css': 'b22aaaa6c69ddfac0ae3f4adbe4713353796a5085e237862c36d7027dfe54a6e', 'js/farm/art-cache-revision.js': '3c84705922cb471bbbfb414e443688d3d3b335c666fa0140de0a63407506277b', 'js/farm/card-art.js': 'c973b211c3433824376199f688f396a94fa64b28f0c4d7213cf7b595f380f9fa', 'js/farm/cards-ui.js': 'f28d011f2f6657a979824c77bcdde7d0f6c167bc67b87581ef7be135d0c37f13', 'js/farm/chest-ui.js': '3d416b4c8c09eddd6dc953e2eac58e0ffeb22c9334d83363e1ed46f8875303a0', 'js/farm/client-release.js': 'dec109f3b313838ad8c75f2f8a0bdfe3281c3552592b79e33d95b645db5a819e'}
BASE='https://duncanyen.github.io/kids-checkin/'
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*args):return None

def check_file(rel,expected):
 request=urllib.request.Request(BASE+rel+'?card_village_ui_check='+COMMIT+'&at='+str(time.time_ns()),headers={'Cache-Control':'no-cache','Accept-Encoding':'identity'})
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
 result={'status':'CARD_VILLAGE_UI_ARTIFACTS_VERIFIED' if passed else 'PUBLIC_ARTIFACTS_NOT_YET_VERIFIED','publicationCommit':COMMIT,'checkedFiles':len(rows),'matchedFiles':sum(x['matches'] for x in rows),'files':rows,'productionWrites':False,'deploymentExecuted':False,'featureActivation':False,'manualCardAlbumAcceptance':'PENDING','limitations':['selected eleven card UI files only; not installed PWA cache or a player transaction test'],'output':str(out)}
 out.mkdir(parents=True,mode=0o700);(out/'summary.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n');print(json.dumps(result,ensure_ascii=False,indent=2));return 0 if passed else 2
if __name__=='__main__':
 try:raise SystemExit(main())
 except ValueError as e:raise SystemExit(str(e))
