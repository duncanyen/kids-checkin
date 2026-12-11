#!/usr/bin/env python3
"""Daily egg merchants: two Taiwan source-only Functions, bounded Admin Hosting, 14 player files; no player/config writes."""

import argparse,subprocess,copy,hashlib,importlib.util,io,json,os,re,time,urllib.request,urllib.error,zipfile,shutil
from pathlib import Path

COMMIT=''
PLAYER_BASE='cdc059d7b6b07ac792bcc4ec83f9791773e0ec13'
PROJECT='homebasedb'
REMOTE='https://github.com/duncanyen/kids-checkin.git'
TARGETS=[('asia-east1',n) for n in ['gameOpsFarmTransaction','gameOpsAdmin']]
HELPER_COMMIT='f33c74d44185b8fb86ad14a86e5e81551684bc1b'
HELPER_SHA='8ae159aab1ef8f94c6f2420db58e43a82e800289e0a15af575cea6bfa3a33702'

SPEC={'patches': {'farm-transactions.cjs': [{'before': "const Chests=require('./chests.cjs');", 'after': "const Chests=require('./chests.cjs');\nconst Merchant=require('./merchant-orders.cjs');"}, {'before': 'action=D.enumValue(p.action,[', 'after': "action=D.enumValue(p.action,['getMerchantOrder','acceptMerchantOrder','deliverMerchantOrder',"}, {'before': "   if(action==='listChests')", 'after': "   if(action==='getMerchantOrder'){const m=await Merchant.prepare({db,t,actor,farm,stamp,action,p,session});m.commit();return{serverNow:stamp,result:m.result};}\n   if(action==='listChests')"}, {'before': "   if(action==='openChest'){", 'after': "   if(['acceptMerchantOrder','deliverMerchantOrder'].includes(action)){\n    const m=await Merchant.prepare({db,t,actor,farm,stamp,action,p,session});patch=m.patch;result=m.result;mailWrites.push(m.commit);\n   }else if(action==='openChest'){"}, {'before': 'const mailWrites=[];', 'after': 'const mailWrites=[];let merchantEggSource=null;'}, {'before': "event={type:'COLLECT_EGG_ACTION',collected:collected.total};return collected;", 'after': "merchantEggSource='home';event={type:'COLLECT_EGG_ACTION',collected:collected.total};return collected;"}, {'before': 'result.eggName=breed.eggName;', 'after': "merchantEggSource='theft';result.eggName=breed.eggName;"}, {'before': '   const response={transactionId:receiptRef.id,action,serverNow:stamp,result};', 'after': '   const merchantEggWrite=await Merchant.trackEggs({db,t,actor,farm,patch,stamp,action,source:merchantEggSource});if(merchantEggWrite)mailWrites.push(merchantEggWrite);\n   const response={transactionId:receiptRef.id,action,serverNow:stamp,result};'}], 'management.cjs': [{'before': "const Chests=require('./chests.cjs');", 'after': "const Chests=require('./chests.cjs');\nconst Merchant=require('./merchant-orders.cjs');"}, {'before': 'const WRITE_ACTIONS=[', 'after': "const WRITE_ACTIONS=['saveMerchantConfig',"}, {'before': 'return{combat:{...combat,maxHP:Combat.MAX_HP,maxAttack:Combat.MAX_ATTACK},encounters:{...await Encounters.config(db)', 'after': 'return{merchant:await Merchant.config(db),combat:{...combat,maxHP:Combat.MAX_HP,maxAttack:Combat.MAX_ATTACK},encounters:{...await Encounters.config(db)'}, {'before': "            if(action==='savePlayerControl'||action==='adjustPlayerCoins'){", 'after': "            if(action==='saveMerchantConfig'){\n                const ref=db.doc(Merchant.CONFIG),old=await t.get(ref);requireVersion(old.data(),payload.expectedRevision);\n                before=old.data()||null;after={...await Merchant.validateConfig(payload.config),revision:(old.data()?.revision||0)+1,updatedAt:stamp,updatedBy:uid};target=ref.path;\n                commit=()=>t.set(ref,after);response={revision:after.revision};\n            }else if(action==='savePlayerControl'||action==='adjustPlayerCoins'){"}]}, 'targetFiles': {'gameOpsFarmTransaction': ['farm-transactions.cjs', 'management.cjs'], 'gameOpsAdmin': ['farm-transactions.cjs', 'management.cjs']}, 'newFiles': {'merchant-orders.cjs': "/** Daily merchant orders. All reads finish before the returned commit is called. */\nconst D=require('./domain.cjs'),Chests=require('./chests.cjs');\nconst CONFIG='ops_game_config/merchant-orders';\nconst load=()=>Promise.all([import('./game/merchant-core.js'),import('./game/poultry.js')]);\nconst scope=a=>D.hash(JSON.stringify([a.uid,a.groupId,a.accountId]));\nconst count=v=>Number.isSafeInteger(v)&&v>=0?v:0;\nasync function validateConfig(value){\n if(typeof value?.enabled!=='boolean')D.fail('invalid-argument','商人開關格式不正確');\n const chestCount=D.integer(value.chestCount,0,5);\n const chest=await Chests.validate({...value.chest,dropRate:chestCount?100:0});\n return {enabled:value.enabled,chestCount,chest};\n}\nasync function config(db,t){const s=await (t?t.get(db.doc(CONFIG)):db.doc(CONFIG).get());const v=s.data();return v?{...await validateConfig(v),revision:count(v.revision)}:{enabled:false,chestCount:0,chest:{dropRate:0,coins:{enabled:false,min:0,max:0},items:[]},revision:0};}\nasync function prepare({db,t,actor,farm,stamp,action,p={},session}){\n const [M,P]=await load(),day=M.merchantDay(stamp),ref=db.doc(`ops_farm_merchant_orders/${scope(actor)}/days/${day}`),snap=await t.get(ref);\n let order=snap.data(),patch={},write=()=>{};\n if(action!=='getMerchantOrder'&&p.day!==day)D.fail('failed-precondition','商人任務已換日，請重新查看今日任務');\n if(farm.weaponMigrationState==='staging')D.fail('failed-precondition','武器移轉中，請稍後再找商人');\n if(!order){\n  if(action!=='getMerchantOrder')D.fail('failed-precondition','請先查看今日商人任務');\n  const c=await config(db,t),breeds=M.ownedMerchantBreeds(farm,stamp).filter(b=>P.BREEDS[b]);\n  if(!c.enabled||breeds.length<3)return {patch,result:{order:null},commit:write};\n  const selected=breeds.sort((a,b)=>D.hash(scope(actor)+day+a).localeCompare(D.hash(scope(actor)+day+b))).slice(0,3);\n  const requirements=selected.map(breed=>{const b=P.BREEDS[breed];return {breed,eggKey:b.eggKey,name:b.eggName,icon:b.eggIcon,quantity:3,unitPrice:b.eggPrice};});\n  const coins=requirements.reduce((n,r)=>n+r.unitPrice*r.quantity*3,0);\n  if(!Number.isSafeInteger(coins)||coins<=0)D.fail('failed-precondition','雞蛋收購價格未確認');\n  order={day,merchantId:M.merchantAt(stamp).id,status:'offered',requirements,coins,chestCount:c.chestCount,chest:c.chest,configRevision:c.revision,createdAt:stamp,expiresAt:M.merchantExpires(stamp)};\n  write=()=>t.create(ref,order);\n }\n if(stamp>=order.expiresAt)D.fail('failed-precondition','商人任務已過期，請重新查看');\n if(action==='acceptMerchantOrder'||action==='deliverMerchantOrder'){\n  if(session?.targetGroupId!==actor.groupId||session?.targetAccountId!==actor.accountId)D.fail('failed-precondition','請回到自家村落再與商人交易');\n }\n if(action==='acceptMerchantOrder'&&order.status==='offered'){\n  if(M.ownedMerchantBreeds(farm,stamp).filter(b=>P.BREEDS[b]).length<3)D.fail('failed-precondition','請先擁有三種不同的雞，再來找我吧！');\n  order={...order,status:'accepted',acceptedAt:stamp,eligibleEggs:{},homeEggs:{},stolenEggs:{}};patch={'farm.merchantOrderDay':day,'farm.merchantOrderStatus':'accepted','farm.merchantOrderEligibleEggs':{}};write=()=>t.set(ref,order);\n }\n if(action==='deliverMerchantOrder'){\n  if(order.status==='offered')D.fail('failed-precondition','請先接受今日任務');\n  if(order.status==='accepted'){\n   if(order.requirements.some(r=>!Number.isSafeInteger(farm[r.eggKey])||farm[r.eggKey]<r.quantity||count(order.eligibleEggs?.[r.eggKey])<r.quantity))D.fail('failed-precondition',M.MERCHANT_DIALOGUE.short);\n   if(farm.chestCount!==undefined&&!Number.isSafeInteger(farm.chestCount)||farm.chestCount<0||!Number.isSafeInteger(farm.coins)||!Number.isSafeInteger(farm.coins+order.coins)||!Number.isSafeInteger(count(farm.chestCount)+order.chestCount))D.fail('failed-precondition','農場資產數值異常');\n   const boxes=Array.from({length:order.chestCount},(_,i)=>{const id=D.hash(scope(actor)+':'+day+':'+i);return db.doc(Chests.ownerPath(actor)+'/'+id);});\n   const existing=await Promise.all(boxes.map(r=>t.get(r)));\n   if(existing.some(s=>s.exists))D.fail('failed-precondition','商人寶箱收據需要核對，未重複發放');\n   const eligibleEggs={...order.eligibleEggs};\n   for(const r of order.requirements){patch['farm.'+r.eggKey]=farm[r.eggKey]-r.quantity;eligibleEggs[r.eggKey]-=r.quantity;}\n   patch['farm.merchantOrderEligibleEggs']=eligibleEggs;\n   patch['farm.coins']=farm.coins+order.coins;patch['farm.chestCount']=count(farm.chestCount)+order.chestCount;\n   patch['farm.merchantOrderDay']=day;patch['farm.merchantOrderStatus']='completed';\n   order={...order,eligibleEggs,status:'completed',completedAt:stamp,boxIds:boxes.map(r=>r.id)};\n   write=()=>{t.set(ref,order);for(const r of boxes)t.create(r,{id:r.id,uid:actor.uid,groupId:actor.groupId,accountId:actor.accountId,monster:'merchant',source:'merchant-order',merchantId:order.merchantId,orderDay:day,droppedAt:stamp,configRevision:order.configRevision,status:'unopened',snapshot:order.chest});};\n  }\n }\n // Do not disclose chest contents or private reward snapshots to the client.\n const {chest,...publicOrder}=order;\n return {patch,result:{order:publicOrder},commit:write};\n}\n/** Track only server-confirmed gains, and clamp eligible stock when eggs are spent.\n * Old/unqualified stock is spent first. No extra read for unrelated actions or gains.\n * The private order and farm projection commit with the original economic transaction.\n */\nasync function trackEggs({db,t,actor,farm,patch,stamp,action,source}){\n if(['acceptMerchantOrder','deliverMerchantOrder'].includes(action)||farm.merchantOrderStatus!=='accepted')return null;\n const [M,P]=await load(),day=M.merchantDay(stamp);\n if(farm.merchantOrderDay!==day)return null;\n const changes=Object.values(P.BREEDS).map(b=>b.eggKey).filter(key=>Object.hasOwn(patch,'farm.'+key));\n if(!changes.some(key=>patch['farm.'+key]<count(farm[key])||source&&patch['farm.'+key]>count(farm[key])))return null;\n const ref=db.doc(`ops_farm_merchant_orders/${scope(actor)}/days/${day}`),order=(await t.get(ref)).data();\n if(order?.status!=='accepted'||stamp<order.acceptedAt||stamp>=order.expiresAt)return null;\n const eligibleEggs={...order.eligibleEggs},homeEggs={...order.homeEggs},stolenEggs={...order.stolenEggs};let changed=false;\n for(const r of order.requirements){\n  const key=r.eggKey;if(!changes.includes(key))continue;\n  const next=patch['farm.'+key],previous=count(farm[key]);\n  if(!Number.isSafeInteger(next)||next<0)D.fail('failed-precondition','雞蛋庫存數值異常');\n  const delta=next-previous,earned=source&&delta>0?delta:0,old=count(eligibleEggs[key]);\n  const balance=Math.min(next,Math.min(previous,old)+earned);\n  if(earned){const totals=source==='home'?homeEggs:stolenEggs;totals[key]=count(totals[key])+earned;if(!Number.isSafeInteger(totals[key]))D.fail('failed-precondition','任務雞蛋數值異常');}\n  if(balance!==old||earned){eligibleEggs[key]=balance;changed=true;}\n }\n if(!changed)return null;\n patch['farm.merchantOrderEligibleEggs']=eligibleEggs;\n return()=>t.set(ref,{...order,eligibleEggs,homeEggs,stolenEggs,progressUpdatedAt:stamp});\n}\nmodule.exports={CONFIG,config,validateConfig,prepare,trackEggs};\n", 'game/merchant-core.js': "/** Shared calendar and presentation rules. Rewards and eligibility are validated by the server. */\nexport const MERCHANTS=Object.freeze([\n {id:'squirrel',name:'小松',joke:'你知道什麼水果最燙........梨子，因為(離子燙)'},\n {id:'hedgehog',name:'小刺',joke:'我收蛋從來不抱太緊........我怕破'},\n {id:'panda',name:'小寶',joke:'今天收到好多蛋，開心開心！'},\n {id:'rabbit',name:'小兔',joke:'我一直提醒自己別把蛋當紅蘿蔔，還好今天沒有帶錯籃子。'},\n {id:'otter',name:'小乖',joke:'你問我為什麼一直坐在這裡？因為雞蛋還沒有收夠！'}\n]);\nexport const MERCHANT_DIALOGUE=Object.freeze({offer:'今天想向你收購這三種雞蛋，各三顆。準備好後，再來找我吧！',accepted:'任務完成了嗎？是否要繳交成果',short:'再加油一點，你很快就可以完成這項任務的。',success:'你表現的太棒了，我就知道你一定可以完成這項任務',complete:'今日任務已完成，明天請早',joke:'你是想要我講笑話是嗎？'});\nconst DAY=86400000,SHIFT=7200000,ANCHOR=Math.floor((Date.parse('2026-12-10T22:00:00Z')+SHIFT)/DAY);\nexport const merchantDay=now=>new Date(now+SHIFT).toISOString().slice(0,10);\nexport const merchantExpires=now=>(Math.floor((now+SHIFT)/DAY)+1)*DAY-SHIFT;\nexport const merchantAt=now=>MERCHANTS[((Math.floor((now+SHIFT)/DAY)-ANCHOR)%5+5)%5];\nexport function ownedMerchantBreeds(farm,now){return [...new Set((farm?.hensState||[]).slice(0,Math.max(0,Math.floor(farm.hens||0))).filter(h=>!(h.isSick&&h.sickTimestamp&&now-h.sickTimestamp>48*3600000)).map(h=>h.breed||'hen'))];}\nexport function merchantVisible(farm,now){return ownedMerchantBreeds(farm,now).length>=3||farm?.merchantOrderDay===merchantDay(now)&&['accepted','completed'].includes(farm.merchantOrderStatus);}\n"}, 'playerFiles': {'assets/farm/cache-manifest.json': 'dadfb36aba1813e892b08dd747e61e3ac426ba4ab0a02f767308e320a8d7be2f', 'assets/farm/merchants/v1/merchants.webp': 'f77218f76cc4fce0fffc6a1bdd6923b9c45efcbf048518300c2efe535c24fb41', 'assets/farm/merchants/v1/merchants.json': '5a9e167fa129fddf9a119f3d86bc4aced4dc975dff3c82faf83ff50dfaef95f1', 'css/farm-merchants.css': '383b1a0100024c4c2b49b375a4bf5d06f3f5a216a41c0d53ba043a3b64789f83', 'farmgame.html': '866a7560d77fc04f926d0e4d1cc3ea91cfc814191c4e3f8018e1ee51a6ebcba5', 'js/farm/MyFarmScene.js': 'ce109356438990203eb00100eef3d1c29641c6b13ae55df648d6ecd605a68c6f', 'js/farm/art-cache-revision.js': '0313ae899d3de45ff585d47e6b398640946984dad5ba330be9b81634e3d4af2d', 'js/farm/asset-manifest.js': '357d3c6847e3bc67863f92c0739ffeb71272ca4c4bb54e7c272a76da7ae747b7', 'js/farm/backend-client.js': 'bbe5a39f64ac649fe30ad68558e08dd774d0cb0064e1e1a2ca9e1464f06e9c1f', 'js/farm/transaction-journal.js': '780b436e2ba48cdc78d1c01b5aa601b51ca881c50be364ef6401e2787609f57e', 'js/farm/merchant-core.js': '049176c1db64ba419bde9f60da35e75787939b0692a06c32e6beea4a5793eeca', 'js/farm/merchant-ui.js': '62b477188a1564e7cc91cbe2b9fd83fce704bb15807fc832ebf7966e7d974d77', 'js/farm/merchant-npc.js': '859a03fb081c02a5afb7d71f1a11070a376cc624d036f4773987ccd0a5fdd2c6', 'js/farm/client-release.js': 'f0a234311462208b911b70faa0fe597c2811c6a23e96d7f56a06f766467cb261'}, 'rulesSha256': '7a11f36306c195c659426b8e01641dc984ebbcb4c6c994710f80bae9cd693a3b', 'verification': {'backendTestsPassed': 47, 'merchantTestsPassed': 19, 'phaserBrowserPassed': True, 'acquisitionRule': 'post-accept-home-harvest-or-successful-theft', 'defaultNewOrdersEnabled': False, 'emulatorAcquisitionRulesPassed': True}}

PLAYER_FILES=SPEC['playerFiles']
class Stop(ValueError):pass

HOSTING_SOURCE='#!/usr/bin/env python3\n"""Raven direct-drop policy: bounded three-file Admin Hosting overlay; preserve all other live files and Hosting configuration."""\nimport argparse, datetime, gzip, hashlib, json, os, re, subprocess, time\nimport urllib.error, urllib.parse, urllib.request\nfrom pathlib import Path\nPROJECT = \'homebasedb\'\nBASE = \'https://firebasehosting.googleapis.com/v1beta1/\'\nCOMMIT=\'__MERCHANT_CANDIDATE__\'\nFILES = {}\nPATCHES={\'management.js\': [{\'before\': \'        const chests=data.chests,value=chests.monsters[kind];\', \'after\': "        const merchant=kind===\'merchant\',chests=merchant?{...data.chests,names:{merchant:\'商人寶箱\'},revision:data.merchant.revision}:data.chests,value=merchant?{...data.merchant.chest,dropRate:100}:chests.monsters[kind];"}, {\'before\': "            const rate=input(fields,\'dropRate\'", \'after\': "            if(merchant){input(fields,\'merchantEnabled\',\'新商人訂單\',\'select\',String(data.merchant.enabled),true,{true:\'開放新訂單\',false:\'暫停新訂單\'});const count=input(fields,\'chestCount\',\'完成委託額外發放寶箱數\',\'number\',data.merchant.chestCount);count.min=\'0\';count.max=\'5\';count.step=\'1\';fields.append(node(\'p\',\'每日 06:00 換日；三種蛋各三顆；收購款為商店蛋價的 3 倍。寶箱不附加圖鑑卡或精煉石。調整不影響已開出的訂單。\',\'full muted\'));}\\n            const rate=input(fields,\'dropRate\'"}, {\'before\': "rate.min=\'0\';rate.max=\'100\';rate.step=\'0.01\';", \'after\': "rate.min=\'0\';rate.max=\'100\';rate.step=\'0.01\';if(merchant){rate.disabled=true;rate.closest(\'label\')?.setAttribute(\'hidden\',\'\');}"}, {\'before\': "},(v,form)=>({action:\'saveChestConfig\',value:{monster:kind,expectedRevision:chests.revision,reason:v.reason,config:{dropRate:Number(v.dropRate),coins:{enabled:v.coinsEnabled===\'true\',min:Number(v.coinMin),max:Number(v.coinMax)},items:[...form.querySelectorAll(\'[data-chest-item-row]\')].map(row=>({itemId:row.querySelector(\'[data-chest-item]\').value,quantity:Number(row.querySelector(\'[data-chest-quantity]\').value)}))}}})", \'after\': "},(v,form)=>{const chest={dropRate:merchant?100:Number(v.dropRate),coins:{enabled:v.coinsEnabled===\'true\',min:Number(v.coinMin),max:Number(v.coinMax)},items:[...form.querySelectorAll(\'[data-chest-item-row]\')].map(row=>({itemId:row.querySelector(\'[data-chest-item]\').value,quantity:Number(row.querySelector(\'[data-chest-quantity]\').value)}))};return{action:merchant?\'saveMerchantConfig\':\'saveChestConfig\',value:{...(merchant?{}:{monster:kind}),expectedRevision:chests.revision,reason:v.reason,config:merchant?{enabled:v.merchantEnabled===\'true\',chestCount:Number(v.chestCount),chest}:chest}};}"}, {\'before\': \'    function balance(){\', \'after\': "    function balance(){\\n        if(data.merchant){const m=section(\'每日收蛋商人 · 獨立寶箱設定\',\'訂單開出時固定蛋價與獎勵。暫停新訂單不會取消已開出的委託。\');m.append(node(\'p\',`新訂單：${data.merchant.enabled?\'開放\':\'暫停\'} · 每份委託額外 ${data.merchant.chestCount} 個商人寶箱`),button(\'編輯商人與寶箱\',()=>editChest(\'merchant\')));}"}]}\n\nclass Stop(ValueError): pass\nclass NoRedirect(urllib.request.HTTPRedirectHandler):\n def redirect_request(self, *args): return None\nOPENER = urllib.request.build_opener(NoRedirect())\ndef sha(data): return hashlib.sha256(data).hexdigest()\ndef canonical(value): return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(\',\', \':\')).encode()\ndef save(path, value): path.write_bytes(canonical(value)+b\'\\n\')\ndef reserve(path, value):\n with path.open(\'x\') as f:\n  json.dump(value, f); f.flush(); os.fsync(f.fileno())\ndef read(url, limit=4*1024*1024):\n request=urllib.request.Request(url, headers={\'Cache-Control\':\'no-cache\',\'Accept-Encoding\':\'identity\'})\n with OPENER.open(request, timeout=45) as response: data=response.read(limit+1)\n if len(data)>limit: raise Stop(\'RESPONSE_TOO_LARGE\')\n return data\ndef api(path, body=None, method=None, raw=False):\n url=path if path.startswith(\'https://\') else BASE+path\n host=urllib.parse.urlparse(url).hostname\n if host not in [\'firebasehosting.googleapis.com\',\'upload-firebasehosting.googleapis.com\']: raise Stop(\'UNEXPECTED_API_HOST\')\n token=subprocess.run([\'gcloud\',\'auth\',\'print-access-token\',\'--quiet\'], capture_output=True, text=True, check=True).stdout.strip()\n if not token: raise Stop(\'GCLOUD_LOGIN_REQUIRED\')\n data=body if raw else None if body is None else canonical(body)\n request=urllib.request.Request(url, data=data, method=method or (\'POST\' if data is not None else \'GET\'),\n  headers={\'Authorization\':\'Bearer \'+token,\'X-Goog-User-Project\':PROJECT,\'Content-Type\':\'application/octet-stream\' if raw else \'application/json\'})\n try:\n  with OPENER.open(request, timeout=90) as response: result=response.read(8*1024*1024+1)\n except urllib.error.HTTPError as error: raise Stop(\'HOSTING_API_HTTP_\'+str(error.code)) from None\n if len(result)>8*1024*1024: raise Stop(\'API_RESPONSE_TOO_LARGE\')\n return json.loads(result) if result.strip() else {}\ndef live():\n rows=api(\'sites/\'+PROJECT+\'/releases?pageSize=1\').get(\'releases\',[])\n if len(rows)!=1 or rows[0].get(\'type\')!=\'DEPLOY\': raise Stop(\'LIVE_RELEASE_NOT_CONFIRMED\')\n return rows[0]\ndef version_name(name):\n if not isinstance(name,str) or not re.fullmatch(\'sites/homebasedb/versions/[A-Za-z0-9_-]+\',name): raise Stop(\'VERSION_IDENTITY_MISMATCH\')\n return name\ndef file_map(name):\n version_name(name); rows={}; token=\'\'\n for _ in range(30):\n  result=api(name+\'/files?pageSize=1000\'+(\'&pageToken=\'+urllib.parse.quote(token,safe=\'\') if token else \'\'))\n  for row in result.get(\'files\',[]):\n   path=row.get(\'path\'); digest=row.get(\'hash\')\n   if not isinstance(path,str) or not path.startswith(\'/\') or path in rows or not re.fullmatch(\'[a-f0-9]{64}\',digest or \'\'): raise Stop(\'INVALID_VERSION_FILE\')\n   rows[path]=digest\n  token=result.get(\'nextPageToken\')\n  if not token: return rows\n raise Stop(\'FILE_PAGE_LIMIT\')\ndef public(name): return read(\'https://homebasedb.web.app/\'+name+\'?egg_merchants=\' +str(time.time_ns()))\ndef apply_patch(name,before):\n text=before.decode(\'utf-8\')\n for chunk in PATCHES.get(name,[]):\n  if not chunk[\'before\'] or text.count(chunk[\'before\'])!=1 or chunk[\'after\'] in text:raise Stop(\'LIVE_MERCHANT_ADMIN_CONTEXT_CHANGED:\'+name)\n  text=text.replace(chunk[\'before\'],chunk[\'after\'],1)\n if name==\'app.js\':\n  text,count=re.subn(r"from [\'\\"]\\./management\\.js(?:\\?[^\'\\"]*)?[\'\\"]", "from \'./management.js?v=20261211-egg-merchants-v1\'",text)\n  if count!=1:raise Stop(\'LIVE_MANAGEMENT_IMPORT_CONTEXT_CHANGED\')\n elif name==\'index.html\':\n  text,count=re.subn(r\'src="app\\.js(?:\\?[^\\"]*)?"\',\'src="app.js?v=20261211-egg-merchants-v1"\',text)\n  if count!=1:raise Stop(\'LIVE_APP_SCRIPT_CONTEXT_CHANGED\')\n elif name!=\'management.js\':raise Stop(\'HOSTING_SCOPE_INVALID\')\n return text.encode()\n\ndef validate(out):\n plan=json.loads((out/\'plan.private.json\').read_text())\n if plan.get(\'candidate\')!=COMMIT or plan.get(\'toolHash\')!=sha(Path(__file__).read_bytes()) or sha(canonical(plan))!=(out/\'plan.sha256\').read_text().strip(): raise Stop(\'ADMIN_PLAN_OR_TOOL_CHANGED\')\n global FILES\n FILES=plan[\'changedFiles\']\n if set(FILES)!={\'management.js\',\'app.js\',\'index.html\'}:raise Stop(\'ADMIN_SCOPE_CHANGED\')\n for name, hashes in FILES.items():\n  before=(out/\'before\'/name).read_bytes();after=(out/\'after\'/name).read_bytes()\n  if sha(before)!=hashes[\'before\'] or apply_patch(name,before)!=after or sha(after)!=hashes[\'after\']: raise Stop(\'ADMIN_ASSET_CHANGED:\'+name)\n  zipped=(out/\'gzip\'/name).read_bytes()\n  if sha(zipped)!=plan[\'files\'][\'/\'+name] or gzip.decompress(zipped)!=after: raise Stop(\'ADMIN_GZIP_BINDING_CHANGED\')\n return plan\n\ndef prepare(out):\n if any(out.iterdir()): raise Stop(\'NEW_EMPTY_ADMIN_OUTPUT_REQUIRED\')\n import shutil\n if shutil.disk_usage(out).free<64*1024*1024:raise Stop(\'LOCAL_DISK_FREE_BELOW_64MB\')\n current=live();base=version_name(current.get(\'version\',{}).get(\'name\'));version=api(base)\n if version.get(\'status\')!=\'FINALIZED\':raise Stop(\'LIVE_NOT_FINALIZED\')\n files=file_map(base);changed={}\n for folder in [\'before\',\'after\',\'gzip\']:(out/folder).mkdir()\n for name in [\'management.js\',\'app.js\',\'index.html\']:\n  if \'/\'+name not in files:raise Stop(\'ADMIN_FILE_MISSING:\'+name)\n  before=public(name);after=apply_patch(name,before)\n  changed[name]={\'before\':sha(before),\'after\':sha(after)}\n  (out/\'before\'/name).write_bytes(before);(out/\'after\'/name).write_bytes(after)\n  zipped=gzip.compress(after,compresslevel=9,mtime=0);(out/\'gzip\'/name).write_bytes(zipped);files[\'/\'+name]=sha(zipped)\n if live()!=current:raise Stop(\'ADMIN_CHANGED_DURING_PREPARE\')\n plan={\'candidate\':COMMIT,\'toolHash\':sha(Path(__file__).read_bytes()),\'createdAt\':time.time(),\'baselineRelease\':current,\'baselineVersion\':base,\'config\':version.get(\'config\',{}),\'files\':files,\'changedFiles\':changed}\n save(out/\'baseline-version.private.json\',version);save(out/\'plan.private.json\',plan);(out/\'plan.sha256\').write_text(sha(canonical(plan))+\'\\n\')\n validate(out)\n\ndef postcheck(out):\n plan=validate(out); attempt=json.loads((out/\'attempt.json\').read_text()); name=version_name(attempt[\'version\'])\n current=live(); version=api(name)\n checks={\'liveVersionMatches\':current.get(\'version\',{}).get(\'name\')==name,\'finalized\':version.get(\'status\')==\'FINALIZED\',\'hostingConfigPreserved\':version.get(\'config\',{})==plan[\'config\'],\'allHostedFilesMatch\':file_map(name)==plan[\'files\'],\'publicArtifactsMatch\':all(sha(public(n))==v[\'after\'] for n,v in FILES.items())}\n passed=all(checks.values())\n report={\'status\':\'EGG_MERCHANTS_ADMIN_HOSTING_VERIFIED\' if passed else \'EGG_MERCHANTS_ADMIN_POSTCHECK_REQUIRED_NO_RESUBMIT\',\'checks\':checks,\'changedFiles\':list(FILES),\'version\':name,\'rollbackVersion\':plan[\'baselineVersion\'],\'functionsDeploymentExecuted\':False,\'iamChangedByTool\':False,\'playerDataWrites\':False,\'featureActivation\':False,\'automaticRetry\':False,\'automaticRollback\':False,\'manualBrowserAcceptance\':\'PENDING\',\'output\':str(out)}\n save(out/\'postcheck.json\',report); print(json.dumps(report,ensure_ascii=False,indent=2)); return passed\n\ndef execute(out):\n plan=validate(out)\n if time.time()-plan[\'createdAt\']>86400 or live()!=plan[\'baselineRelease\']: raise Stop(\'BASELINE_CHANGED_OR_PLAN_EXPIRED\')\n # Reserve before any Hosting mutation. An uncertain request is never automatically sent again.\n reserve(Path.home()/\'.nexus-egg-merchants-hosting-v1-attempt.json\',{\'output\':str(out),\'candidate\':COMMIT})\n save(out/\'attempt-started.json\',{\'startedAt\':datetime.datetime.now(datetime.timezone.utc).isoformat()})\n print(\'建立單次 Hosting 版本；保留其他檔案與現行安全設定\',flush=True)\n version=api(\'sites/\'+PROJECT+\'/versions\',{\'config\':plan[\'config\']}); name=version_name(version.get(\'name\')); save(out/\'attempt.json\',{\'version\':name})\n result=api(name+\':populateFiles\',{\'files\':plan[\'files\']}); required=result.get(\'uploadRequiredHashes\',[])\n blobs={sha((out/\'gzip\'/n).read_bytes()):(out/\'gzip\'/n).read_bytes() for n in FILES}\n if not isinstance(required,list) or set(required)-set(blobs): raise Stop(\'UNEXPECTED_OLD_FILE_UPLOAD_REQUIRED_NO_RELEASE\')\n upload=result.get(\'uploadUrl\',\'\')\n for digest in required: api(upload.rstrip(\'/\')+\'/\'+digest,blobs[digest],raw=True)\n api(name+\'?updateMask=status\',{\'status\':\'FINALIZED\'},method=\'PATCH\')\n if file_map(name)!=plan[\'files\'] or api(name).get(\'config\',{})!=plan[\'config\']: raise Stop(\'FINAL_VERSION_NOT_VERIFIED_NO_RELEASE\')\n if live()!=plan[\'baselineRelease\']: raise Stop(\'LIVE_CHANGED_NO_RELEASE\')\n reserve(out/\'release-attempt.json\',{\'version\':name,\'automaticRetry\':False})\n api(\'sites/\'+PROJECT+\'/releases?versionName=\'+urllib.parse.quote(name,safe=\'\'),{\'message\':\'每日收蛋商人與獨立寶箱設定；保留其他營運功能\'})\n for _ in range(12):\n  if all(sha(public(n))==v[\'after\'] for n,v in FILES.items()): break\n  print(\'等待公開檔案更新；僅唯讀核對，不重送部署\',flush=True);time.sleep(5)\n return postcheck(out)\n'

def sha(x):return hashlib.sha256(x).hexdigest()

def load(out,download=False):
 p=out/'metadata-helper.py'
 if download:
  with urllib.request.urlopen('https://raw.githubusercontent.com/duncanyen/kids-checkin/'+HELPER_COMMIT+'/scripts/release-weekly-rankings-20261130.py',timeout=45) as r:data=r.read(1024*1024)
  if sha(data)!=HELPER_SHA:raise Stop('HELPER_DOWNLOAD_HASH_MISMATCH')
  p.write_bytes(data)
 if sha(p.read_bytes())!=HELPER_SHA:raise Stop('FIXED_HELPER_CHANGED')
 spec=importlib.util.spec_from_file_location('entry_metadata_helper',p);w=importlib.util.module_from_spec(spec);spec.loader.exec_module(w);return w

def read_spec(out,download=False):return SPEC

def target(row,region,name,w):
 env=row.get('serviceConfig',{}).get('environmentVariables',{})
 if name in ['gameOpsFarmTransaction','gameOpsAdmin'] and env.get('NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED')!='true':raise Stop('EXISTING_MASTER_GATE_NOT_TRUE_STOP_FOR_REVIEW')
 if env.get('NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED','false') not in ['true','false']:raise Stop('INVALID_EXISTING_MASTER_GATE')
 test=copy.deepcopy(row);test.setdefault('serviceConfig',{}).setdefault('environmentVariables',{})['NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED']='false'
 w.closed(test,name,region);return row

def patch_archive(data,replacements,w,name):
 z,rows=w.zip_entries(data);files=SPEC['targetFiles'][name];added=SPEC['newFiles']
 with z:
  names={r.filename for r in rows}
  if not set(files)<=names:raise Stop('SOURCE_MODULE_MISSING:'+name)
  if set(added)&names:raise Stop('MERCHANT_MODULE_ALREADY_EXISTS_REVIEW_REQUIRED')
  changed={}
  for file in files:
   text=z.read(file).decode('utf-8')
   for chunk in replacements[file]:
    if not chunk['before'] or text.count(chunk['before'])!=1:raise Stop('UNREVIEWED_SOURCE_CONTEXT:'+name+':'+file)
    text=text.replace(chunk['before'],chunk['after'],1)
   changed[file]=text.encode()
  buf=io.BytesIO()
  with zipfile.ZipFile(buf,'w') as dest:
   for row in rows:dest.writestr(copy.copy(row),changed.get(row.filename,z.read(row)))
   for file,text in added.items():
    info=zipfile.ZipInfo(file,date_time=(1980,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16;dest.writestr(info,text.encode())
 result=buf.getvalue();before=w.archive_map(data);after=w.archive_map(result)
 if set(after)-set(before)!=set(added) or set(before)-set(after) or {p for p in before if before[p]!=after[p]}!=set(files):raise Stop('SOURCE_CHANGE_SCOPE_NOT_EXACT')
 return result,after

def project_policy(w):
 raw=json.loads(w.run(['gcloud','projects','get-iam-policy',PROJECT,'--format=json']))
 return w.digest({'bindings':sorted([{**b,'members':sorted(b.get('members',[]))} for b in raw.get('bindings',[])],key=lambda b:json.dumps(b,sort_keys=True)),'auditConfigs':raw.get('auditConfigs',[])})

def cloud_client(w):
 class RefreshingCloud(w.Cloud):
  def refresh(self):
   if not self.token or time.time()-self.at>30:
    self.token=w.run(['gcloud','auth','print-access-token','--quiet']).decode().strip();self.at=time.time()
  def request(self,*args,**kwargs):
   self.refresh();return super().request(*args,**kwargs)
 return RefreshingCloud()

def protected(rows,w):return {k:w.digest(w.canonical(v)) for k,v in rows.items() if k not in {w.identity(*x) for x in TARGETS}}

def main_ref(w):return w.run(['git','ls-remote','https://github.com/duncanyen/kids-checkin.git','refs/heads/main']).decode().strip().split()[0]

def prepare_player(repo,out,w):
 if not repo.is_dir():raise Stop('EXISTING_KIDS_CHECKIN_REPOSITORY_REQUIRED')
 w.git(repo,'rev-parse','--git-dir');w.git(repo,'fetch','--no-tags',REMOTE,PLAYER_BASE,COMMIT)
 env=os.environ.copy();env['GIT_INDEX_FILE']=str(out/'player.index')
 for kind in ['AUTHOR','COMMITTER']:
  for field,config,fallback in [('NAME','user.name','Nexus Release'),('EMAIL','user.email','noreply@users.noreply.github.com')]:
   r=subprocess.run(['git','-C',str(repo),'config','--get',config],capture_output=True,text=True);env.setdefault('GIT_'+kind+'_'+field,r.stdout.strip() or fallback)
 w.git(repo,'read-tree',PLAYER_BASE,env=env)
 for rel,h in PLAYER_FILES.items():
  data=w.run(['git','-C',str(repo),'show',COMMIT+':'+rel])
  if sha(data)!=h:raise Stop('FIXED_PLAYER_SOURCE_MISMATCH')
  dest=out/'player-files'/rel;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(data)
  row=w.git(repo,'ls-tree',COMMIT,'--',rel);meta,name=row.split('\t');mode,kind,blob=meta.split()
  if kind!='blob' or name!=rel:raise Stop('PLAYER_FILE_IDENTITY_MISMATCH')
  w.git(repo,'update-index','--add','--cacheinfo',mode+','+blob+','+rel,env=env)
 tree=w.git(repo,'write-tree',env=env);commit=w.git(repo,'commit-tree',tree,'-p',PLAYER_BASE,env=env,data=b'Publish daily egg merchants with post-accept egg provenance\n')
 if sorted(w.git(repo,'diff','--name-only',PLAYER_BASE,commit).splitlines())!=sorted(PLAYER_FILES):raise Stop('PLAYER_PUBLICATION_SCOPE_MISMATCH')
 w.git(repo,'update-ref','refs/nexus-prepared/egg-merchants-'+commit,commit)
 return commit

def validate_player(out,p,w):
 repo=Path(p['repo']);commit=p['publicationCommit']
 if w.git(repo,'rev-parse',commit+'^')!=PLAYER_BASE or sorted(w.git(repo,'diff','--name-only',PLAYER_BASE,commit).splitlines())!=sorted(PLAYER_FILES):raise Stop('PREPARED_PLAYER_COMMIT_CHANGED')
 for rel,h in PLAYER_FILES.items():
  if sha((out/'player-files'/rel).read_bytes())!=h or sha(w.run(['git','-C',str(repo),'show',commit+':'+rel]))!=h:raise Stop('PREPARED_PLAYER_ARTIFACT_CHANGED')

def publish_player(out,p,w):
 validate_player(out,p,w)
 if main_ref(w)!=PLAYER_BASE:raise Stop('MAIN_CHANGED_NO_PLAYER_PUSH')
 w.reserve(out/'player-push-attempt.json',{'publicationCommit':p['publicationCommit'],'automaticRetry':False})
 print('台灣兩個Functions及營運中心後檢通過；發布每日收蛋商人玩家前端',flush=True)
 w.git(Path(p['repo']),'push',REMOTE,p['publicationCommit']+':refs/heads/main')
 if main_ref(w)!=p['publicationCommit']:raise Stop('PLAYER_PUSH_READBACK_NOT_VERIFIED_POSTCHECK_ONLY')

def source_contract(out,repo,w,prefix,archive):
 node=shutil.which('node')
 fallback=Path.home()/'.nexus-test-tools/node_modules/node/bin/node'
 if node:
  major=subprocess.run([node,'-p','process.versions.node.split(".")[0]'],capture_output=True,text=True,check=True).stdout.strip()
  if not major.isdigit() or int(major)<22:node=None
 if not node and fallback.is_file():node=str(fallback)
 if not node:raise Stop('NODE_22_REQUIRED_FOR_OFFLINE_SOURCE_VALIDATION')
 folder=out/'source-validation'/prefix;functions=folder/'functions';tests=folder/'tests';functions.mkdir(parents=True);tests.mkdir()
 z,entries=w.zip_entries(archive)
 with z:
  for entry in entries:
   if entry.is_dir():continue
   dest=functions/entry.filename;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(z.read(entry))
 for name in ['merchant-orders.test.cjs','memory-db.cjs']:
  data=w.run(['git','-C',str(repo),'show',COMMIT+':game-admin/tests/'+name]);(tests/name).write_bytes(data)
 env=os.environ.copy();env['MERCHANT_FUNCTIONS']=str(functions)
 result=subprocess.run([node,'--test','--test-reporter=spec',str(tests/'merchant-orders.test.cjs')],capture_output=True,text=True,env=env)
 w.save(folder/'test-result.json',{'exitCode':result.returncode,'stdout':result.stdout,'stderr':result.stderr,'productionReads':False,'productionWrites':False})
 if result.returncode:raise Stop('LIVE_SOURCE_CONTRACT_FAILED:'+prefix+':'+str(folder/'test-result.json'))
 print('既有來源增量套用與19項離線商人測試通過：'+prefix,flush=True)

def prepare(out,repo):
 if any(out.iterdir()):raise Stop('NEW_EMPTY_OUTPUT_REQUIRED')
 import shutil
 if shutil.disk_usage(out).free<256*1024*1024:raise Stop('LOCAL_DISK_FREE_BELOW_256MB_CLEAN_CACHE_FIRST')
 read_spec(out,True);w=load(out,True);replacements=SPEC['patches']
 cloud=cloud_client(w);rows=cloud.inventory();hosting=cloud.hosting();main=main_ref(w);control=controls(cloud,w);targets=[]
 if main!=PLAYER_BASE:raise Stop('PLAYER_MAIN_CHANGED_REVIEW_BEFORE_PREPARATION')
 admin_prepare(out,w); player=prepare_player(repo,out,w)
 for region,name in TARGETS:
  prefix=region+'-'+name;row=target(rows.get(w.identity(region,name),{}),region,name,w);print('唯讀保存來源／現行設定／權限：'+prefix,flush=True)
  data=cloud.archive(row);(out/(prefix+'-before.zip')).write_bytes(data);w.save(out/(prefix+'-before.private.json'),row)
  patched,manifest=patch_archive(data,replacements,w,name);(out/(prefix+'-new.zip')).write_bytes(patched)
  source_contract(out,repo,w,prefix,patched)
  targets.append({'region':region,'function':name,'metadataHash':w.digest(w.canonical(row)),'beforeSha256':sha(data),'newSha256':sha(patched),'manifest':manifest,'policyHash':w.policy(row)})
 plan={'project':PROJECT,'candidate':COMMIT,'toolSha256':sha(Path(__file__).read_bytes()),'createdAt':time.time(),'targets':targets,'protected':protected(rows,w),'hosting':hosting,'adminPlanSha256':sha((out/'admin/plan.private.json').read_bytes()),'main':main,'controls':control,'playerDataWrites':False,'frontendPublication':False,'repo':str(repo.resolve()),'publicationCommit':player}
 w.save(out/'plan.private.json',plan);(out/'plan.sha256').write_text(w.digest(plan)+'\n')
 w.save(out/'summary.json',{'status':'EGG_MERCHANTS_PREPARED_NOT_EXECUTED','planHash':w.digest(plan),'functions':len(TARGETS),'publicationCommit':player,'playerFiles':list(PLAYER_FILES),'changedSourceFilesByFunction':{n:files+list(SPEC['newFiles']) for n,files in SPEC['targetFiles'].items()},'existingFeatureGatesPreserved':True,'frontendPublished':False,'merchantNewOrdersEnabled':bool((control['documents'].get('ops_game_config/merchant-orders') or {}).get('fields',{}).get('enabled',{}).get('booleanValue',False)),'merchantConfigWrites':False,'output':str(out)})
 print(json.dumps(json.loads((out/'summary.json').read_text()),ensure_ascii=False,indent=2))

def bindings(out):
 read_spec(out);w=load(out);p=json.loads((out/'plan.private.json').read_text())
 if p.get('project')!=PROJECT or p.get('candidate')!=COMMIT or p.get('main')!=PLAYER_BASE or not re.fullmatch('[a-f0-9]{40}',p.get('publicationCommit','')) or p.get('toolSha256')!=sha(Path(__file__).read_bytes()) or w.digest(p)!=(out/'plan.sha256').read_text().strip() or [(x['region'],x['function']) for x in p['targets']]!=TARGETS:raise Stop('PLAN_OR_TOOL_CHANGED')
 replacements=SPEC['patches']
 for x in p['targets']:
  prefix=x['region']+'-'+x['function'];old=(out/(prefix+'-before.zip')).read_bytes();new=(out/(prefix+'-new.zip')).read_bytes();before=json.loads((out/(prefix+'-before.private.json')).read_text());rebuilt,manifest=patch_archive(old,replacements,w,x['function'])
  if sha(old)!=x['beforeSha256'] or sha(new)!=x['newSha256'] or sha(rebuilt)!=x['newSha256'] or manifest!=x['manifest'] or w.digest(w.canonical(before))!=x['metadataHash']:raise Stop('PRIVATE_BASELINE_CHANGED')
 validate_player(out,p,w)
 if sha((out/'admin/plan.private.json').read_bytes())!=p['adminPlanSha256']:raise Stop('ADMIN_PLAN_CHANGED')
 admin_validate(out)
 return p,w

def verify(cloud,x,out,w):
 row=target(cloud.describe(x['region'],x['function']),x['region'],x['function'],w);prefix=x['region']+'-'+x['function'];before=json.loads((out/(prefix+'-before.private.json')).read_text())
 if w.stable_config(row)!=w.stable_config(before):raise Stop('EXISTING_ENV_SECRET_OR_SERVICE_SETTINGS_CHANGED:'+prefix)
 if w.policy(row)!=x['policyHash']:raise Stop('INVOKER_IAM_CHANGED:'+prefix)
 if w.archive_map(cloud.archive(row))!=x['manifest']:raise Stop('DEPLOYED_SOURCE_NOT_VERIFIED:'+prefix)
 w.save(out/(prefix+'-after.private.json'),row)

def backend_checks(out,p,w,cloud):
 checks=[]
 for x in p['targets']:
  try:verify(cloud,x,out,w);checks.append({'region':x['region'],'function':x['function'],'verified':True})
  except Exception as e:checks.append({'region':x['region'],'function':x['function'],'verified':False,'error':str(e) if isinstance(e,(Stop,w.Stop)) else type(e).__name__})
 rows=cloud.inventory();scope=protected(rows,w)==p['protected'] and set(rows)==(set(p['protected'])|{w.identity(*x) for x in TARGETS});hosting=cloud.hosting()==p['hosting'] and controls(cloud,w)==p['controls']
 return checks,scope,hosting

def public_check(w):
 opener=urllib.request.build_opener(w.NoRedirect());rows=[]
 for rel,h in PLAYER_FILES.items():
  try:
   request=urllib.request.Request('https://duncanyen.github.io/kids-checkin/'+rel+'?egg_merchants='+COMMIT+'&at='+str(time.time_ns()),headers={'Cache-Control':'no-cache','Accept-Encoding':'identity'})
   with opener.open(request,timeout=30) as r:data=r.read(4*1024*1024+1)
   rows.append({'path':rel,'matches':len(data)<=4*1024*1024 and sha(data)==h})
  except Exception:rows.append({'path':rel,'matches':False})
 return rows

def execute(out,postcheck_only=False):
 p,w=bindings(out);cloud=cloud_client(w)
 if postcheck_only:return postcheck(out,p,w,cloud)
 if os.environ.get('NEXUS_EGG_MERCHANTS_APPROVAL')!='APPROVE_EGG_MERCHANTS_TWO_TAIWAN_FUNCTIONS_ADMIN_THEN_PLAYER_FILES':raise Stop('EXACT_OPERATION_APPROVAL_REQUIRED')
 if time.time()-p['createdAt']>86400:raise Stop('PLAN_EXPIRED_READ_ONLY_REVIEW_REQUIRED')

 admin_validate(out);rows=cloud.inventory()
 if protected(rows,w)!=p['protected'] or set(rows)!=(set(p['protected'])|{w.identity(*x) for x in TARGETS}) or cloud.hosting()!=p['hosting'] or controls(cloud,w)!=p['controls'] or main_ref(w)!=p['main']:raise Stop('PROTECTED_BASELINE_CHANGED')
 for x in p['targets']:
  current=rows.get(w.identity(x['region'],x['function']),{});target(current,x['region'],x['function'],w)
  if w.digest(w.canonical(current))!=x['metadataHash'] or w.policy(current)!=x['policyHash']:raise Stop('TARGET_CHANGED_SINCE_PREPARATION')
 w.reserve(Path.home()/'.nexus-egg-merchants-v1-attempt.json',{'output':str(out),'planHash':w.digest(p),'automaticRetry':False})
 for x in p['targets']:
  region,name=x['region'],x['function'];prefix=region+'-'+name;current=cloud.describe(region,name)
  if w.digest(w.canonical(current))!=x['metadataHash'] or w.policy(current)!=x['policyHash']:raise Stop('TARGET_CHANGED_BEFORE_PATCH')
  w.reserve(out/(prefix+'-attempt.json'),{'name':w.identity(region,name),'onlyUpdateMask':'buildConfig.source'})
  print('單次更新既有Functions來源：'+prefix,flush=True);source=cloud.upload(region,(out/(prefix+'-new.zip')).read_bytes())
  if w.digest(w.canonical(cloud.describe(region,name)))!=x['metadataHash']:raise Stop('TARGET_CHANGED_DURING_UPLOAD_NO_PATCH_SENT')
  op=cloud.request('https://cloudfunctions.googleapis.com/v2/'+w.identity(region,name)+'?updateMask=buildConfig.source',{'name':w.identity(region,name),'buildConfig':{'source':{'storageSource':source}}},method='PATCH');w.save(out/(prefix+'-operation.private.json'),op);w.wait_operation(cloud,op.get('name',''),out,prefix);verify(cloud,x,out,w)
 checks,scope,hosting=backend_checks(out,p,w,cloud)
 if not all(x['verified'] for x in checks) or not scope or not hosting or main_ref(w)!=p['main']:raise Stop('BACKEND_NOT_VERIFIED_NO_PLAYER_PUSH')
 admin_execute(out)
 if controls(cloud,w)!=p['controls']:raise Stop('CONTROL_CHANGED_NO_PLAYER_PUSH')
 publish_player(out,p,w)
 for attempt in range(12):
  if all(x['matches'] for x in public_check(w)):break
  print('等待Pages公開檔案更新；只做唯讀核對，不重送部署…',flush=True);time.sleep(10)
 return postcheck(out,p,w,cloud)

def read_control(cloud,url,optional=False):
 cloud.refresh();req=urllib.request.Request(url,headers={'Authorization':'Bearer '+cloud.token,'X-Goog-User-Project':PROJECT})
 try:
  with cloud.opener.open(req,timeout=45) as r:data=r.read(2*1024*1024+1)
 except urllib.error.HTTPError as e:
  if optional and e.code==404:return None
  raise Stop('READ_ONLY_CONTROL_HTTP_'+str(e.code)) from None
 if len(data)>2*1024*1024:raise Stop('CONTROL_RESPONSE_TOO_LARGE')
 return json.loads(data)

def rules_evidence(cloud):
 release=read_control(cloud,'https://firebaserules.googleapis.com/v1/projects/'+PROJECT+'/releases/cloud.firestore')
 name=release.get('rulesetName','')
 if not re.fullmatch(r'projects/(?:homebasedb|476832900272)/rulesets/[A-Za-z0-9_-]+',name):raise Stop('RULESET_IDENTITY_UNKNOWN')
 rules=read_control(cloud,'https://firebaserules.googleapis.com/v1/'+name)
 files=rules.get('source',{}).get('files',[])
 if len(files)!=1 or sha(files[0].get('content','').encode())!=SPEC['rulesSha256']:raise Stop('LIVE_FIRESTORE_RULES_REQUIRE_READ_ONLY_REVIEW_NO_DEPLOYMENT')
 return {'release':release,'ruleset':rules}

def admin_helper(out):
 path=out/'merchant-hosting-helper.py';expected=HOSTING_SOURCE.replace('__MERCHANT_CANDIDATE__',COMMIT).encode()
 if path.exists() and path.read_bytes()!=expected:raise Stop('ADMIN_HELPER_CHANGED')
 if not path.exists():path.write_bytes(expected)
 spec=importlib.util.spec_from_file_location('merchant_hosting_helper',path);h=importlib.util.module_from_spec(spec);spec.loader.exec_module(h);return h

def admin_prepare(out,w):
 h=admin_helper(out);folder=out/'admin';folder.mkdir(mode=0o700);h.prepare(folder)

def admin_validate(out):return admin_helper(out).validate(out/'admin')

def admin_execute(out):
 if not admin_helper(out).execute(out/'admin'):raise Stop('ADMIN_NOT_VERIFIED_NO_PLAYER_PUBLICATION')

def admin_postcheck(out):
 if not (out/'admin/attempt.json').exists():return False
 return admin_helper(out).postcheck(out/'admin')

def main():
 global COMMIT
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source-commit',required=True);p.add_argument('--output',required=True,type=Path);p.add_argument('--repo',type=Path,default=Path.home()/'kids-checkin');g=p.add_mutually_exclusive_group(required=True);g.add_argument('--prepare',action='store_true');g.add_argument('--execute-approved',action='store_true');g.add_argument('--postcheck',action='store_true');a=p.parse_args();os.umask(0o077)
 if not re.fullmatch('[a-f0-9]{40}',a.source_commit):raise Stop('SOURCE_COMMIT_REQUIRED')
 COMMIT=a.source_commit
 if any(os.environ.get(k) for k in ['FIRESTORE_EMULATOR_HOST','FIREBASE_AUTH_EMULATOR_HOST']):raise Stop('FORMAL_FUNCTION_TOOL_REJECTS_EMULATOR_ENV')
 out=a.output.expanduser().resolve()
 if any((p/'.git').exists() for p in [out,*out.parents]):raise Stop('PRIVATE_OUTPUT_OUTSIDE_GIT_REQUIRED')
 out.mkdir(parents=True,exist_ok=True,mode=0o700)
 if not a.postcheck and (Path.home()/'.nexus-egg-merchants-v1-attempt.json').exists():raise Stop('PRIOR_MERCHANT_ATTEMPT_POSTCHECK_ONLY')
 if a.prepare:prepare(out,a.repo)
 else:
  if not execute(out,a.postcheck):raise SystemExit(2)

def controls(cloud,w):
 names=['ops_refinement_release/current','ops_game_config/refining','ops_game_config/refinement-stones','ops_game_config/refinement-reset','ops_game_config/combat','ops_game_config/cards','ops_game_config/chests','ops_game_config/encounters','ops_game_config/merchant-orders']
 docs={name:read_control(cloud,'https://firestore.googleapis.com/v1/projects/'+PROJECT+'/databases/(default)/documents/'+name,optional=i>=5) for i,name in enumerate(names)}
 return {'documents':docs,'projectIamHash':project_policy(w),'firestoreRules':rules_evidence(cloud)}

def postcheck(out,p,w,cloud):
 checks,scope,_=backend_checks(out,p,w,cloud);hosting=admin_postcheck(out);unchanged=controls(cloud,w)==p['controls'];published=main_ref(w)==p['publicationCommit'];artifacts=public_check(w) if published else []
 passed=all(x['verified'] for x in checks) and scope and hosting and unchanged and published and len(artifacts)==len(PLAYER_FILES) and all(x['matches'] for x in artifacts)
 report={'status':'EGG_MERCHANTS_RELEASE_VERIFIED' if passed else 'EGG_MERCHANTS_POSTCHECK_REQUIRED_NO_REDEPLOY','functionsVerified':sum(x['verified'] for x in checks),'checks':checks,'otherFunctionsUnchanged':scope,'adminHostingVerified':hosting,'controlsAndProjectIamUnchanged':unchanged,'mainPublished':published,'publicationCommit':p['publicationCommit'],'publicArtifactsVerified':published and len(artifacts)==len(PLAYER_FILES) and all(x['matches'] for x in artifacts),'publicArtifacts':artifacts,'playerDataWritesByTool':False,'automaticRetry':False,'automaticRollback':False,'merchantRules':{'requiredBreeds':3,'eggsPerBreed':3,'priceMultiplier':3,'postAcceptHarvestOrTheftOnly':True,'resetHourTaipei':6},'merchantConfigUnchanged':unchanged,'merchantNewOrdersEnabled':bool((p['controls']['documents'].get('ops_game_config/merchant-orders') or {}).get('fields',{}).get('enabled',{}).get('booleanValue',False)),'newOrderConfiguration':'SET_IN_OPERATIONS_CENTER','featureActivationByTool':False,'verification':SPEC['verification'],'manualBrowserAcceptance':'PENDING','output':str(out)}
 w.save(out/'postcheck-summary.json',report);print(json.dumps(report,ensure_ascii=False,indent=2));return passed

if __name__=='__main__':
 try:main()
 except Exception as e:
  if isinstance(e,NameError):
   import traceback
   last=traceback.extract_tb(e.__traceback__)[-1]
   print(json.dumps({'error':'NameError','missingName':getattr(e,'name',None),'function':last.name,'line':last.lineno},ensure_ascii=False),file=__import__('sys').stderr)
  message='準備未完成；未執行部署，保留目錄：' if '--prepare' in __import__('sys').argv else '停止；保留證據，只執行postcheck，不重送／不自動回復：'
  raise SystemExit(message+(str(e) if isinstance(e,ValueError) or type(e).__name__=='Stop' else type(e).__name__))
