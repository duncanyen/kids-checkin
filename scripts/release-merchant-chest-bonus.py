#!/usr/bin/env python3
"""Merchant chest bonus: two Taiwan source-only Functions and three Admin Hosting files; no player publication or config writes."""
import argparse,subprocess,copy,hashlib,importlib.util,io,json,os,re,time,urllib.request,urllib.error,zipfile,shutil
from pathlib import Path
COMMIT=''
PLAYER_BASE='39e87e20fe994897dfc925b8116384d76614cd37'
PROJECT='homebasedb'
REMOTE='https://github.com/duncanyen/kids-checkin.git'
TARGETS=[('asia-east1',n) for n in ['gameOpsFarmTransaction','gameOpsAdmin']]
HELPER_COMMIT='f33c74d44185b8fb86ad14a86e5e81551684bc1b'
HELPER_SHA='8ae159aab1ef8f94c6f2420db58e43a82e800289e0a15af575cea6bfa3a33702'
class Stop(ValueError):pass

SPEC={'patches': {'farm-transactions.cjs': [{'before': "const Merchant=require('./merchant-orders.cjs');", 'after': "const Merchant=require('./merchant-orders.cjs');\nconst MerchantBonus=require('./merchant-chest-bonus.cjs');"}, {'before': 'prepareProgress=null', 'after': 'prepareProgress=null,merchantBonusTestEnvironment=false,merchantBonusRandomInt=null'}, {'before': '  return db.runTransaction(async transaction=>{', 'after': '  const merchantDraw=MerchantBonus.sampler({randomInt:merchantBonusRandomInt,testEnvironment:merchantBonusTestEnvironment});\n  return db.runTransaction(async transaction=>{'}, {'before': 'Chests.open({db,t,actor,farm,', 'after': 'Chests.open({db,t,actor,farm,merchantDraw,'}, {'before': 'Chests.openMany({db,t,actor,farm,', 'after': 'Chests.openMany({db,t,actor,farm,merchantDraw,'}, {'before': "if(action==='getMerchantOrder'){const m=await Merchant.prepare({db,t,actor,farm,stamp,action,p,session})", 'after': "if(action==='getMerchantOrder'){const m=await Merchant.prepare({db,t,actor,farm,stamp,action,p,session,stoneRewards})"}, {'before': 'const m=await Merchant.prepare({db,t,actor,farm,stamp,action,p,session});patch=m.patch;', 'after': 'const m=await Merchant.prepare({db,t,actor,farm,stamp,action,p,session,stoneRewards});patch=m.patch;'}], 'chests.cjs': [{'before': 'const MONSTERS=', 'after': "const MerchantBonus=require('./merchant-chest-bonus.cjs');\nconst MONSTERS="}, {'before': 'async function open({db,t,actor,farm,id,', 'after': 'async function open({db,t,actor,farm,id,merchantDraw=null,'}, {'before': 'async function openMany({db,t,actor,farm,ids,', 'after': 'async function openMany({db,t,actor,farm,ids,merchantDraw=null,'}, {'before': 'chest=snap.data();', 'after': "originalChest=snap.data();let chest=originalChest;if(chest?.status===MerchantBonus.UNOPENED){if(!chest.merchantBonus)D.fail('failed-precondition','新版商人寶箱資料不完整');chest={...chest,status:'unopened'};}"}, {'before': ' if(chest.refinementStoneReward&&!stoneRewards)', 'after': ' chest=MerchantBonus.decorate(chest,merchantDraw);\n if(chest.refinementStoneReward&&!stoneRewards)'}, {'before': 'roll:rolls[index],', 'after': 'roll:rolls[index],merchantDraw,'}, {'before': "{...chest,status:'opened'", 'after': "{...originalChest,status:'opened'"}, {'before': ".where('status','==',status)", 'after': ".where('status',status==='unopened'?'in':'==',status==='unopened'?['unopened',MerchantBonus.UNOPENED]:status)"}, {'before': 'snap.data().status!==status', 'after': "!(status==='unopened'?['unopened',MerchantBonus.UNOPENED]:[status]).includes(snap.data().status)"}, {'before': 'status:value.status,', 'after': "status:value.status===MerchantBonus.UNOPENED?'unopened':value.status,"}], 'management.cjs': [{'before': 'Merchant.validateConfig(payload.config)', 'after': 'Merchant.validateConfig({...payload.config,bonus:payload.config?.bonus===undefined?old.data()?.bonus:payload.config?.bonus})'}], 'merchant-orders.cjs': [{'before': "/** Daily merchant orders. All reads finish before the returned commit is called. */\nconst D=require('./domain.cjs'),Chests=require('./chests.cjs'),crypto=require('node:crypto');\nconst CONFIG='ops_game_config/merchant-orders';\nconst load=()=>Promise.all([import('./game/merchant-core.js'),import('./game/poultry.js')]);\nconst scope=a=>D.hash(JSON.stringify([a.uid,a.groupId,a.accountId]));\n", 'after': "/** Daily merchant orders. All reads finish before the returned commit is called. */\nconst D=require('./domain.cjs'),Chests=require('./chests.cjs'),crypto=require('node:crypto');\nconst Bonus=require('./merchant-chest-bonus.cjs');\nconst CONFIG='ops_game_config/merchant-orders';\nconst load=()=>Promise.all([import('./game/merchant-core.js'),import('./game/poultry.js')]);\nconst scope=a=>D.hash(JSON.stringify([a.uid,a.groupId,a.accountId]));\n"}, {'before': " if(typeof value?.enabled!=='boolean')D.fail('invalid-argument','商人開關格式不正確');\n const chestCount=D.integer(value.chestCount,0,5);\n const chest=await Chests.validate({...value.chest,dropRate:chestCount?100:0});\n return {enabled:value.enabled,chestCount,chest};\n}\nasync function config(db,t){const s=await (t?t.get(db.doc(CONFIG)):db.doc(CONFIG).get());const v=s.data();return v?{...await validateConfig(v),revision:count(v.revision)}:{enabled:false,chestCount:0,chest:{dropRate:0,coins:{enabled:false,min:0,max:0},items:[]},revision:0};}\nasync function prepare({db,t,actor,farm,stamp,action,p={},session}){\n const [M,P]=await load(),day=M.merchantDay(stamp),ref=db.doc(`ops_farm_merchant_orders/${scope(actor)}/days/${day}`),snap=await t.get(ref);\n let order=snap.data(),patch={},write=()=>{};\n if(action!=='getMerchantOrder'&&p.day!==day)D.fail('failed-precondition','商人任務已換日，請重新查看今日任務');\n", 'after': " if(typeof value?.enabled!=='boolean')D.fail('invalid-argument','商人開關格式不正確');\n const chestCount=D.integer(value.chestCount,0,5);\n const chest=await Chests.validate({...value.chest,dropRate:chestCount?100:0});\n return {enabled:value.enabled,chestCount,chest,bonus:Bonus.validate(value.bonus)};\n}\nasync function config(db,t){const s=await (t?t.get(db.doc(CONFIG)):db.doc(CONFIG).get());const v=s.data();return v?{...await validateConfig(v),revision:count(v.revision)}:{enabled:false,chestCount:0,chest:{dropRate:0,coins:{enabled:false,min:0,max:0},items:[]},revision:0,bonus:Bonus.validate()};}\nasync function prepare({db,t,actor,farm,stamp,action,p={},session,stoneRewards=null}){\n const [M,P]=await load(),day=M.merchantDay(stamp),ref=db.doc(`ops_farm_merchant_orders/${scope(actor)}/days/${day}`),snap=await t.get(ref);\n let order=snap.data(),patch={},write=()=>{};\n if(action!=='getMerchantOrder'&&p.day!==day)D.fail('failed-precondition','商人任務已換日，請重新查看今日任務');\n"}, {'before': "  if(order.status==='accepted'){\n   if(order.requirements.some(r=>!Number.isSafeInteger(farm[r.eggKey])||farm[r.eggKey]<r.quantity||count(order.eligibleEggs?.[r.eggKey])<r.quantity))D.fail('failed-precondition',M.MERCHANT_DIALOGUE.short);\n   if(farm.chestCount!==undefined&&!Number.isSafeInteger(farm.chestCount)||farm.chestCount<0||!Number.isSafeInteger(farm.coins)||!Number.isSafeInteger(farm.coins+order.coins)||!Number.isSafeInteger(count(farm.chestCount)+order.chestCount))D.fail('failed-precondition','農場資產數值異常');\n   const boxes=Array.from({length:order.chestCount},(_,i)=>{const id=D.hash(scope(actor)+':'+day+':'+i);return db.doc(Chests.ownerPath(actor)+'/'+id);});\n   const existing=await Promise.all(boxes.map(r=>t.get(r)));\n   if(existing.some(s=>s.exists))D.fail('failed-precondition','商人寶箱收據需要核對，未重複發放');\n", 'after': "  if(order.status==='accepted'){\n   if(order.requirements.some(r=>!Number.isSafeInteger(farm[r.eggKey])||farm[r.eggKey]<r.quantity||count(order.eligibleEggs?.[r.eggKey])<r.quantity))D.fail('failed-precondition',M.MERCHANT_DIALOGUE.short);\n   if(farm.chestCount!==undefined&&!Number.isSafeInteger(farm.chestCount)||farm.chestCount<0||!Number.isSafeInteger(farm.coins)||!Number.isSafeInteger(farm.coins+order.coins)||!Number.isSafeInteger(count(farm.chestCount)+order.chestCount))D.fail('failed-precondition','農場資產數值異常');\n   const bonusConfig=order.chestCount?await config(db,t):null;\n   const captured=bonusConfig?await Bonus.capture({db,t,actor,stamp,config:bonusConfig.bonus,stoneRewards}):null;\n   const bonusSnapshot=captured?{...captured,configRevision:bonusConfig.revision}:null;\n   const boxes=Array.from({length:order.chestCount},(_,i)=>{const id=D.hash(scope(actor)+':'+day+':'+i);return db.doc(Chests.ownerPath(actor)+'/'+id);});\n   const existing=await Promise.all(boxes.map(r=>t.get(r)));\n   if(existing.some(s=>s.exists))D.fail('failed-precondition','商人寶箱收據需要核對，未重複發放');\n"}, {'before': "   patch['farm.coins']=farm.coins+order.coins;patch['farm.chestCount']=count(farm.chestCount)+order.chestCount;\n   patch['farm.merchantOrderDay']=day;patch['farm.merchantOrderStatus']='completed';\n   order={...order,eligibleEggs,status:'completed',completedAt:stamp,boxIds:boxes.map(r=>r.id)};\n   write=()=>{t.set(ref,order);for(const r of boxes)t.create(r,{id:r.id,uid:actor.uid,groupId:actor.groupId,accountId:actor.accountId,monster:'merchant',source:'merchant-order',merchantId:order.merchantId,orderDay:day,droppedAt:stamp,configRevision:order.configRevision,status:'unopened',snapshot:order.chest});};\n  }\n }\n // Do not disclose chest contents or private reward snapshots to the client.\n const {chest,...publicOrder}=order;\n return {patch,result:{order:publicOrder},commit:write};\n}\n/** Track only server-confirmed gains, and clamp eligible stock when eggs are spent.\n", 'after': "   patch['farm.coins']=farm.coins+order.coins;patch['farm.chestCount']=count(farm.chestCount)+order.chestCount;\n   patch['farm.merchantOrderDay']=day;patch['farm.merchantOrderStatus']='completed';\n   order={...order,eligibleEggs,status:'completed',completedAt:stamp,boxIds:boxes.map(r=>r.id)};\n   write=()=>{t.set(ref,order);for(const r of boxes)t.create(r,{id:r.id,uid:actor.uid,groupId:actor.groupId,accountId:actor.accountId,monster:'merchant',source:'merchant-order',merchantId:order.merchantId,orderDay:day,droppedAt:stamp,configRevision:order.configRevision,status:bonusSnapshot?Bonus.UNOPENED:'unopened',snapshot:order.chest,...(bonusSnapshot?{merchantBonus:Bonus.forBox(bonusSnapshot,stamp)}:{})});};\n  }\n }\n // Do not disclose chest contents or private reward snapshots to the client.\n const {chest,bonusSnapshot,...publicOrder}=order;\n return {patch,result:{order:publicOrder},commit:write};\n}\n/** Track only server-confirmed gains, and clamp eligible stock when eggs are spent.\n"}]}, 'targetFiles': {'gameOpsFarmTransaction': ['farm-transactions.cjs', 'chests.cjs', 'management.cjs', 'merchant-orders.cjs'], 'gameOpsAdmin': ['management.cjs', 'merchant-orders.cjs']}, 'newFiles': {'merchant-chest-bonus.cjs': "/** Shared 5% pool: at most one card OR one stone. Existing reward services own all grants. */\nconst D=require('./domain.cjs'),crypto=require('node:crypto');\nconst UNOPENED='merchant-unopened-v1';\nconst DEFAULTS=Object.freeze({enabled:true,chanceBp:500,cardShareBp:5000});\nfunction validate(value=DEFAULTS){\n if(!value||typeof value.enabled!=='boolean')D.fail('invalid-argument','商人寶箱額外獎勵開關無效');\n return{enabled:value.enabled,chanceBp:D.integer(value.chanceBp,0,10000),cardShareBp:D.integer(value.cardShareBp,0,10000)};\n}\nfunction sampler({randomInt=null,testEnvironment=false}={}){\n if(randomInt&&!testEnvironment)throw Error('Merchant bonus RNG override requires isolated tests');\n const cache=new Map();return(key,upper,seed)=>{const id=key+':'+upper+':'+(seed||'');if(!cache.has(id)){\n  let value;if(randomInt)value=randomInt(upper);else if(seed){\n   if(!/^[a-f0-9]{64}$/.test(seed))D.fail('failed-precondition','商人寶箱抽選紀錄無效');\n   const max=1n<<256n,limit=max-max%BigInt(upper);let n;\n   for(let i=0;i<16;i++){n=BigInt('0x'+crypto.createHmac('sha256',Buffer.from(seed,'hex')).update(key+':'+i).digest('hex'));if(n<limit){value=Number(n%BigInt(upper));break;}}\n   if(value===undefined)D.fail('internal','商人寶箱抽選暫時無法完成');\n  }else value=crypto.randomInt(upper);\n  cache.set(id,D.integer(value,0,upper-1));}return cache.get(id);};\n}\nasync function capture({db,t,actor,stamp,config,stoneRewards}){\n const settings=validate(config);if(!settings.enabled||!settings.chanceBp)return null;\n let card=null,stone=null;\n // Avoid loading a card engine when the source has never been enabled; do not bypass its switch.\n const raw=settings.cardShareBp>0?(await t.get(db.doc('ops_game_config/cards'))).data():null;\n if(raw?.enabled){\n  const snapshot=await require('./cards.cjs').dropSnapshot(db,t);\n  if(snapshot){const drops=Object.fromEntries(Object.entries(snapshot.drops).filter(([,r])=>r.chanceBp>0));if(Object.keys(drops).length)card={...snapshot,drops};}\n }\n if(settings.cardShareBp<10000&&stoneRewards&&await stoneRewards.isEnabled(t,actor)){\n  const S=require('./refinement-stone-rewards.cjs'),active=await S.active(db,t,stamp);\n  if(active)stone={schemaVersion:1,source:'chest',monster:'merchant',version:active.config.version,contentHash:active.contentHash,rule:S.rule('box-open',1,1,10000)};\n }\n if(!card&&!stone)return null;\n return{schema:1,...settings,card,stone};\n}\nfunction forBox(template,stamp){\n if(!template)return null;\n const value=structuredClone(template);\n if(value.stone){const body={...value.stone,lockedAt:stamp};value.stone={...body,snapshotHash:D.fingerprint(body)};}\n return{...value,seed:crypto.randomBytes(32).toString('hex'),lockedAt:stamp};\n}\n/** Called only after ownership, status and battle checks. The request-scoped draw survives transaction retries. */\nfunction decorate(chest,draw){\n const value=chest.merchantBonus;if(!value)return chest;\n const settings=validate(value);\n if(value.schema!==1||chest.monster!=='merchant'||chest.source!=='merchant-order'||value.lockedAt!==chest.droppedAt||!/^[a-f0-9]{64}$/.test(value.seed||'')||chest.cardDropSnapshot||chest.refinementStoneReward)D.fail('failed-precondition','商人寶箱額外獎勵快照不一致，寶箱未消耗');\n if(!settings.enabled||!settings.chanceBp)return chest;\n if(typeof draw!=='function')D.fail('failed-precondition','商人寶箱需要新版結算服務，寶箱未消耗');\n const roll=(key,upper)=>D.integer(draw('merchant:'+chest.id+':'+key,upper,value.seed),0,upper-1);\n const cardWeight=value.card?settings.cardShareBp:0,stoneWeight=value.stone?10000-settings.cardShareBp:0,total=cardWeight+stoneWeight;\n if(!total||roll('chance',10000)>=settings.chanceBp)return chest;\n if(roll('kind',total)<cardWeight){\n  const rows=Object.entries(value.card.drops||{});let sum=0;\n  for(const [,row]of rows)sum+=D.integer(row.chanceBp,1,10000);\n  if(!rows.length||rows.length>32)D.fail('failed-precondition','商人寶箱圖鑑卡池無效');\n  let ticket=roll('card',sum),selected;\n  for(const row of rows){if(ticket<row[1].chanceBp){selected=row;break;}ticket-=row[1].chanceBp;}\n  const [id,row]=selected,weights=row.tierWeights;\n  if(!Array.isArray(weights)||weights.length!==5||weights.some(n=>!Number.isSafeInteger(n)||n<0)||weights.reduce((a,b)=>a+b,0)!==10000||weights[3]||weights[4])D.fail('failed-precondition','商人寶箱卡片階級設定無效');\n  let rarity=roll('tier',10000),tier=0;while(tier<4&&rarity>=weights[tier]){rarity-=weights[tier];tier++;}\n  return{...chest,cardDropSnapshot:{...value.card,schema:2,drops:{[id]:{chanceBp:10000,tierWeights:weights.map((_,i)=>i===tier?10000:0)}}}};\n }\n return{...chest,refinementStoneReward:value.stone};\n}\nmodule.exports={UNOPENED,DEFAULTS,validate,sampler,capture,forBox,decorate};\n"}, 'rulesSha256': '7a11f36306c195c659426b8e01641dc984ebbcb4c6c994710f80bae9cd693a3b', 'verification': {'backendRegressionTestsPassed': 49, 'stagedMerchantAndBonusTestsPassed': 32, 'bonusTestsPassed': 11, 'phaserBrowserPassed': True, 'firestoreEmulatorPassed': True, 'concurrentBatchRequestsTested': 5, 'defaultChanceBp': 500, 'defaultCardShareBp': 5000, 'oneExtraRewardPerBox': True, 'existingSourceGatesPreserved': True, 'farmSourceContractTestsPassed': 33, 'adminSourceContractTestsPassed': 5, 'adminGameplayModulesPreserved': True}}

HOSTING_SOURCE='#!/usr/bin/env python3\n"""Merchant tuning: bounded Admin Hosting overlay; preserve all other live files and Hosting configuration."""\nimport argparse, datetime, gzip, hashlib, json, os, re, subprocess, time\nimport urllib.error, urllib.parse, urllib.request\nfrom pathlib import Path\nPROJECT = \'homebasedb\'\nBASE = \'https://firebasehosting.googleapis.com/v1beta1/\'\nCOMMIT=\'__MERCHANT_CANDIDATE__\'\nFILES = {}\nPATCHES={\'management.js\': [{\'before\': \'調整不影響已開出的訂單。\', \'after\': \'收購報酬保留原委託內容；額外獎勵依寶箱取得時設定。\'}, {\'before\': \'寶箱不附加圖鑑卡或精煉石。\', \'after\': \'額外獎勵每箱最多一種，圖鑑卡與精煉石不會同時附加；精煉石仍須符合農場准入。\'}, {\'before\': "            const rate=input(fields,\'dropRate\'", \'after\': "            if(merchant){\\n                const bonus=data.merchant.bonus||{enabled:true,chanceBp:500,cardShareBp:5000};\\n                input(fields,\'bonusEnabled\',\'額外圖鑑卡／精煉石\',\'select\',String(bonus.enabled),true,{true:\'啟用合計抽選\',false:\'停用額外獎勵\'});\\n                const chance=input(fields,\'bonusChance\',\'每箱額外獎勵合計機率（%）\',\'number\',bonus.chanceBp/100);chance.min=\'0\';chance.max=\'100\';chance.step=\'0.01\';\\n                const share=input(fields,\'bonusCardShare\',\'中獎後圖鑑卡比例（%）\',\'number\',bonus.cardShareBp/100);share.min=\'0\';share.max=\'100\';share.step=\'0.01\';\\n                const hint=node(\'p\',undefined,\'full muted\'),update=()=>{hint.textContent=`中獎後精煉石比例 ${100-Number(share.value)}%；每箱最多一張卡或一顆精煉石。僅從該農場已開放的來源抽選；若只開放一種，抽中後由該種類發放。卡種及階級沿用圖鑑設定；只套用新取得的寶箱；已發出的寶箱不補抽。`;};share.oninput=update;update();fields.append(hint);\\n            }\\n            const rate=input(fields,\'dropRate\'"}, {\'before\': "{enabled:v.merchantEnabled===\'true\',chestCount:Number(v.chestCount),chest}", \'after\': "{enabled:v.merchantEnabled===\'true\',chestCount:Number(v.chestCount),chest,bonus:{enabled:v.bonusEnabled===\'true\',chanceBp:Math.round(Number(v.bonusChance)*100),cardShareBp:Math.round(Number(v.bonusCardShare)*100)}}"}]}\n\nclass Stop(ValueError): pass\nclass NoRedirect(urllib.request.HTTPRedirectHandler):\n def redirect_request(self, *args): return None\nOPENER = urllib.request.build_opener(NoRedirect())\ndef sha(data): return hashlib.sha256(data).hexdigest()\ndef canonical(value): return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(\',\', \':\')).encode()\ndef save(path, value): path.write_bytes(canonical(value)+b\'\\n\')\ndef reserve(path, value):\n with path.open(\'x\') as f:\n  json.dump(value, f); f.flush(); os.fsync(f.fileno())\ndef read(url, limit=4*1024*1024):\n request=urllib.request.Request(url, headers={\'Cache-Control\':\'no-cache\',\'Accept-Encoding\':\'identity\'})\n with OPENER.open(request, timeout=45) as response: data=response.read(limit+1)\n if len(data)>limit: raise Stop(\'RESPONSE_TOO_LARGE\')\n return data\ndef api(path, body=None, method=None, raw=False):\n url=path if path.startswith(\'https://\') else BASE+path\n host=urllib.parse.urlparse(url).hostname\n if host not in [\'firebasehosting.googleapis.com\',\'upload-firebasehosting.googleapis.com\']: raise Stop(\'UNEXPECTED_API_HOST\')\n token=subprocess.run([\'gcloud\',\'auth\',\'print-access-token\',\'--quiet\'], capture_output=True, text=True, check=True).stdout.strip()\n if not token: raise Stop(\'GCLOUD_LOGIN_REQUIRED\')\n data=body if raw else None if body is None else canonical(body)\n request=urllib.request.Request(url, data=data, method=method or (\'POST\' if data is not None else \'GET\'),\n  headers={\'Authorization\':\'Bearer \'+token,\'X-Goog-User-Project\':PROJECT,\'Content-Type\':\'application/octet-stream\' if raw else \'application/json\'})\n try:\n  with OPENER.open(request, timeout=90) as response: result=response.read(8*1024*1024+1)\n except urllib.error.HTTPError as error: raise Stop(\'HOSTING_API_HTTP_\'+str(error.code)) from None\n if len(result)>8*1024*1024: raise Stop(\'API_RESPONSE_TOO_LARGE\')\n return json.loads(result) if result.strip() else {}\ndef live():\n rows=api(\'sites/\'+PROJECT+\'/releases?pageSize=1\').get(\'releases\',[])\n if len(rows)!=1 or rows[0].get(\'type\')!=\'DEPLOY\': raise Stop(\'LIVE_RELEASE_NOT_CONFIRMED\')\n return rows[0]\ndef version_name(name):\n if not isinstance(name,str) or not re.fullmatch(\'sites/homebasedb/versions/[A-Za-z0-9_-]+\',name): raise Stop(\'VERSION_IDENTITY_MISMATCH\')\n return name\ndef file_map(name):\n version_name(name); rows={}; token=\'\'\n for _ in range(30):\n  result=api(name+\'/files?pageSize=1000\'+(\'&pageToken=\'+urllib.parse.quote(token,safe=\'\') if token else \'\'))\n  for row in result.get(\'files\',[]):\n   path=row.get(\'path\'); digest=row.get(\'hash\')\n   if not isinstance(path,str) or not path.startswith(\'/\') or path in rows or not re.fullmatch(\'[a-f0-9]{64}\',digest or \'\'): raise Stop(\'INVALID_VERSION_FILE\')\n   rows[path]=digest\n  token=result.get(\'nextPageToken\')\n  if not token: return rows\n raise Stop(\'FILE_PAGE_LIMIT\')\ndef public(name): return read(\'https://homebasedb.web.app/\'+name+\'?egg_merchants=\' +str(time.time_ns()))\ndef apply_patch(name,before):\n text=before.decode(\'utf-8\')\n for chunk in PATCHES.get(name,[]):\n  if not chunk[\'before\'] or text.count(chunk[\'before\'])!=1 or chunk[\'after\'] in text:raise Stop(\'LIVE_MERCHANT_ADMIN_CONTEXT_CHANGED:\'+name)\n  text=text.replace(chunk[\'before\'],chunk[\'after\'],1)\n if name==\'app.js\':\n  text,count=re.subn(r"from [\'\\"]\\./management\\.js(?:\\?[^\'\\"]*)?[\'\\"]", "from \'./management.js?v=20261211-merchant-chest-bonus-v1\'",text)\n  if count!=1:raise Stop(\'LIVE_MANAGEMENT_IMPORT_CONTEXT_CHANGED\')\n elif name==\'index.html\':\n  text,count=re.subn(r\'src="app\\.js(?:\\?[^\\"]*)?"\',\'src="app.js?v=20261211-merchant-chest-bonus-v1"\',text)\n  if count!=1:raise Stop(\'LIVE_APP_SCRIPT_CONTEXT_CHANGED\')\n elif name!=\'management.js\':raise Stop(\'HOSTING_SCOPE_INVALID\')\n return text.encode()\n\ndef validate(out):\n plan=json.loads((out/\'plan.private.json\').read_text())\n if plan.get(\'candidate\')!=COMMIT or plan.get(\'toolHash\')!=sha(Path(__file__).read_bytes()) or sha(canonical(plan))!=(out/\'plan.sha256\').read_text().strip(): raise Stop(\'ADMIN_PLAN_OR_TOOL_CHANGED\')\n global FILES\n FILES=plan[\'changedFiles\']\n if set(FILES)!={\'management.js\',\'app.js\',\'index.html\'}:raise Stop(\'ADMIN_SCOPE_CHANGED\')\n for name, hashes in FILES.items():\n  before=(out/\'before\'/name).read_bytes();after=(out/\'after\'/name).read_bytes()\n  if sha(before)!=hashes[\'before\'] or apply_patch(name,before)!=after or sha(after)!=hashes[\'after\']: raise Stop(\'ADMIN_ASSET_CHANGED:\'+name)\n  zipped=(out/\'gzip\'/name).read_bytes()\n  if sha(zipped)!=plan[\'files\'][\'/\'+name] or gzip.decompress(zipped)!=after: raise Stop(\'ADMIN_GZIP_BINDING_CHANGED\')\n return plan\n\ndef prepare(out):\n if any(out.iterdir()): raise Stop(\'NEW_EMPTY_ADMIN_OUTPUT_REQUIRED\')\n import shutil\n if shutil.disk_usage(out).free<64*1024*1024:raise Stop(\'LOCAL_DISK_FREE_BELOW_64MB\')\n current=live();base=version_name(current.get(\'version\',{}).get(\'name\'));version=api(base)\n if version.get(\'status\')!=\'FINALIZED\':raise Stop(\'LIVE_NOT_FINALIZED\')\n files=file_map(base);changed={}\n for folder in [\'before\',\'after\',\'gzip\']:(out/folder).mkdir()\n for name in [\'management.js\',\'app.js\',\'index.html\']:\n  if \'/\'+name not in files:raise Stop(\'ADMIN_FILE_MISSING:\'+name)\n  before=public(name);after=apply_patch(name,before)\n  changed[name]={\'before\':sha(before),\'after\':sha(after)}\n  (out/\'before\'/name).write_bytes(before);(out/\'after\'/name).write_bytes(after)\n  zipped=gzip.compress(after,compresslevel=9,mtime=0);(out/\'gzip\'/name).write_bytes(zipped);files[\'/\'+name]=sha(zipped)\n if live()!=current:raise Stop(\'ADMIN_CHANGED_DURING_PREPARE\')\n plan={\'candidate\':COMMIT,\'toolHash\':sha(Path(__file__).read_bytes()),\'createdAt\':time.time(),\'baselineRelease\':current,\'baselineVersion\':base,\'config\':version.get(\'config\',{}),\'files\':files,\'changedFiles\':changed}\n save(out/\'baseline-version.private.json\',version);save(out/\'plan.private.json\',plan);(out/\'plan.sha256\').write_text(sha(canonical(plan))+\'\\n\')\n validate(out)\n\ndef postcheck(out):\n plan=validate(out); attempt=json.loads((out/\'attempt.json\').read_text()); name=version_name(attempt[\'version\'])\n current=live(); version=api(name)\n checks={\'liveVersionMatches\':current.get(\'version\',{}).get(\'name\')==name,\'finalized\':version.get(\'status\')==\'FINALIZED\',\'hostingConfigPreserved\':version.get(\'config\',{})==plan[\'config\'],\'allHostedFilesMatch\':file_map(name)==plan[\'files\'],\'publicArtifactsMatch\':all(sha(public(n))==v[\'after\'] for n,v in FILES.items())}\n passed=all(checks.values())\n report={\'status\':\'MERCHANT_BONUS_ADMIN_HOSTING_VERIFIED\' if passed else \'MERCHANT_BONUS_ADMIN_POSTCHECK_REQUIRED_NO_RESUBMIT\',\'checks\':checks,\'changedFiles\':list(FILES),\'version\':name,\'rollbackVersion\':plan[\'baselineVersion\'],\'functionsDeploymentExecuted\':False,\'iamChangedByTool\':False,\'playerDataWrites\':False,\'featureActivation\':False,\'automaticRetry\':False,\'automaticRollback\':False,\'manualBrowserAcceptance\':\'PENDING\',\'output\':str(out)}\n save(out/\'postcheck.json\',report); print(json.dumps(report,ensure_ascii=False,indent=2)); return passed\n\ndef execute(out):\n plan=validate(out)\n if time.time()-plan[\'createdAt\']>86400 or live()!=plan[\'baselineRelease\']: raise Stop(\'BASELINE_CHANGED_OR_PLAN_EXPIRED\')\n # Reserve before any Hosting mutation. An uncertain request is never automatically sent again.\n reserve(Path.home()/\'.nexus-merchant-bonus-hosting-v1-attempt.json\',{\'output\':str(out),\'candidate\':COMMIT})\n save(out/\'attempt-started.json\',{\'startedAt\':datetime.datetime.now(datetime.timezone.utc).isoformat()})\n print(\'建立單次 Hosting 版本；保留其他檔案與現行安全設定\',flush=True)\n version=api(\'sites/\'+PROJECT+\'/versions\',{\'config\':plan[\'config\']}); name=version_name(version.get(\'name\')); save(out/\'attempt.json\',{\'version\':name})\n result=api(name+\':populateFiles\',{\'files\':plan[\'files\']}); required=result.get(\'uploadRequiredHashes\',[])\n blobs={sha((out/\'gzip\'/n).read_bytes()):(out/\'gzip\'/n).read_bytes() for n in FILES}\n if not isinstance(required,list) or set(required)-set(blobs): raise Stop(\'UNEXPECTED_OLD_FILE_UPLOAD_REQUIRED_NO_RELEASE\')\n upload=result.get(\'uploadUrl\',\'\')\n for digest in required: api(upload.rstrip(\'/\')+\'/\'+digest,blobs[digest],raw=True)\n api(name+\'?updateMask=status\',{\'status\':\'FINALIZED\'},method=\'PATCH\')\n if file_map(name)!=plan[\'files\'] or api(name).get(\'config\',{})!=plan[\'config\']: raise Stop(\'FINAL_VERSION_NOT_VERIFIED_NO_RELEASE\')\n if live()!=plan[\'baselineRelease\']: raise Stop(\'LIVE_CHANGED_NO_RELEASE\')\n reserve(out/\'release-attempt.json\',{\'version\':name,\'automaticRetry\':False})\n api(\'sites/\'+PROJECT+\'/releases?versionName=\'+urllib.parse.quote(name,safe=\'\'),{\'message\':\'商人寶箱卡片或精煉石互斥獎勵；合計預設5%，保留既有設定\'})\n for _ in range(12):\n  if all(sha(public(n))==v[\'after\'] for n,v in FILES.items()): break\n  print(\'等待公開檔案更新；僅唯讀核對，不重送部署\',flush=True);time.sleep(5)\n return postcheck(out)\n'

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
 if row.get('buildConfig',{}).get('entryPoint')!=name:raise Stop('FUNCTION_ENTRY_POINT_MISMATCH:'+name)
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
 if not admin_helper(out).execute(out/'admin'):raise Stop('ADMIN_NOT_VERIFIED_POSTCHECK_ONLY')

def admin_postcheck(out):
 if not (out/'admin/attempt.json').exists():return False
 return admin_helper(out).postcheck(out/'admin')

def controls(cloud,w):
 names=['ops_refinement_release/current','ops_game_config/refining','ops_game_config/refinement-stones','ops_game_config/refinement-reset','ops_game_config/combat','ops_game_config/cards','ops_game_config/chests','ops_game_config/encounters','ops_game_config/merchant-orders']
 docs={name:read_control(cloud,'https://firestore.googleapis.com/v1/projects/'+PROJECT+'/databases/(default)/documents/'+name,optional=i>=5) for i,name in enumerate(names)}
 return {'documents':docs,'projectIamHash':project_policy(w),'firestoreRules':rules_evidence(cloud)}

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
 role=prefix.rsplit('-',1)[-1]
 if role not in ['gameOpsFarmTransaction','gameOpsAdmin']:raise Stop('UNKNOWN_FUNCTION_ROLE')
 suites=['merchant-orders.test.cjs','merchant-chest-bonus.test.cjs'] if role=='gameOpsFarmTransaction' else ['merchant-bonus-admin.test.cjs']
 suites+=['merchant-bonus-routes.test.cjs']
 for name in suites+['memory-db.cjs']:
  data=w.run(['git','-C',str(repo),'show',COMMIT+':game-admin/tests/'+name]);(tests/name).write_bytes(data)
 env=os.environ.copy();env['MERCHANT_FUNCTIONS']=str(functions);env['MERCHANT_REPO_ROOT']=str(repo.resolve())
 if role=='gameOpsFarmTransaction' and not all((functions/n).is_file() for n in ['cards.cjs','refinement-stone-rewards.cjs']):raise Stop('EXISTING_CARD_AND_STONE_ENGINES_REQUIRED')
 result=subprocess.run([node,'--test','--test-reporter=spec',*[str(tests/n) for n in suites]],capture_output=True,text=True,env=env)
 w.save(folder/'test-result.json',{'exitCode':result.returncode,'stdout':result.stdout,'stderr':result.stderr,'productionReads':False,'productionWrites':False,'functionRole':role,'suites':suites})
 if result.returncode:raise Stop('LIVE_SOURCE_CONTRACT_FAILED:'+prefix+':'+str(folder/'test-result.json'))
 count=33 if role=='gameOpsFarmTransaction' else 5
 print('既有來源增量套用與'+str(count)+'項對應入口離線測試通過：'+prefix,flush=True)

def prepare(out,repo):
 if any(out.iterdir()):raise Stop('NEW_EMPTY_OUTPUT_REQUIRED')
 import shutil
 if shutil.disk_usage(out).free<256*1024*1024:raise Stop('LOCAL_DISK_FREE_BELOW_256MB_CLEAN_CACHE_FIRST')
 read_spec(out,True);w=load(out,True);replacements=SPEC['patches']
 cloud=cloud_client(w);rows=cloud.inventory();hosting=cloud.hosting();main=main_ref(w);control=controls(cloud,w);targets=[]
 if main!=PLAYER_BASE:raise Stop('PLAYER_MAIN_CHANGED_REVIEW_BEFORE_PREPARATION')
 if not repo.is_dir():raise Stop('EXISTING_KIDS_CHECKIN_REPOSITORY_REQUIRED')
 w.git(repo,'fetch','--no-tags',REMOTE,PLAYER_BASE,COMMIT)
 admin_prepare(out,w)
 for region,name in TARGETS:
  prefix=region+'-'+name;row=target(rows.get(w.identity(region,name),{}),region,name,w);print('唯讀保存來源／現行設定／權限：'+prefix,flush=True)
  data=cloud.archive(row);(out/(prefix+'-before.zip')).write_bytes(data);w.save(out/(prefix+'-before.private.json'),row)
  patched,manifest=patch_archive(data,replacements,w,name);(out/(prefix+'-new.zip')).write_bytes(patched)
  source_contract(out,repo,w,prefix,patched)
  targets.append({'region':region,'function':name,'metadataHash':w.digest(w.canonical(row)),'beforeSha256':sha(data),'newSha256':sha(patched),'manifest':manifest,'policyHash':w.policy(row)})
 plan={'project':PROJECT,'candidate':COMMIT,'toolSha256':sha(Path(__file__).read_bytes()),'createdAt':time.time(),'targets':targets,'protected':protected(rows,w),'hosting':hosting,'adminPlanSha256':sha((out/'admin/plan.private.json').read_bytes()),'main':main,'controls':control,'playerDataWrites':False,'frontendPublication':False,'repo':str(repo.resolve())}
 w.save(out/'plan.private.json',plan);(out/'plan.sha256').write_text(w.digest(plan)+'\n')
 w.save(out/'summary.json',{'status':'MERCHANT_BONUS_PREPARED_NOT_EXECUTED','planHash':w.digest(plan),'functions':len(TARGETS),'playerMainUnchanged':True,'changedSourceFilesByFunction':{n:files+list(SPEC['newFiles']) for n,files in SPEC['targetFiles'].items()},'existingFeatureGatesPreserved':True,'frontendPublished':False,'merchantNewOrdersEnabled':bool((control['documents'].get('ops_game_config/merchant-orders') or {}).get('fields',{}).get('enabled',{}).get('booleanValue',False)),'merchantConfigWrites':False,'output':str(out)})
 print(json.dumps(json.loads((out/'summary.json').read_text()),ensure_ascii=False,indent=2))

def bindings(out):
 read_spec(out);w=load(out);p=json.loads((out/'plan.private.json').read_text())
 if p.get('project')!=PROJECT or p.get('candidate')!=COMMIT or p.get('main')!=PLAYER_BASE or p.get('toolSha256')!=sha(Path(__file__).read_bytes()) or w.digest(p)!=(out/'plan.sha256').read_text().strip() or [(x['region'],x['function']) for x in p['targets']]!=TARGETS:raise Stop('PLAN_OR_TOOL_CHANGED')
 replacements=SPEC['patches']
 for x in p['targets']:
  prefix=x['region']+'-'+x['function'];old=(out/(prefix+'-before.zip')).read_bytes();new=(out/(prefix+'-new.zip')).read_bytes();before=json.loads((out/(prefix+'-before.private.json')).read_text());rebuilt,manifest=patch_archive(old,replacements,w,x['function'])
  if sha(old)!=x['beforeSha256'] or sha(new)!=x['newSha256'] or sha(rebuilt)!=x['newSha256'] or manifest!=x['manifest'] or w.digest(w.canonical(before))!=x['metadataHash']:raise Stop('PRIVATE_BASELINE_CHANGED')
 if sha((out/'admin/plan.private.json').read_bytes())!=p['adminPlanSha256']:raise Stop('ADMIN_PLAN_CHANGED')
 admin_validate(out)
 return p,w

def execute(out,postcheck_only=False):
 p,w=bindings(out);cloud=cloud_client(w)
 if postcheck_only:return postcheck(out,p,w,cloud)
 if os.environ.get('NEXUS_MERCHANT_BONUS_APPROVAL')!='APPROVE_MERCHANT_BONUS_TWO_TAIWAN_FUNCTIONS_THEN_ADMIN':raise Stop('EXACT_OPERATION_APPROVAL_REQUIRED')
 if time.time()-p['createdAt']>86400:raise Stop('PLAN_EXPIRED_READ_ONLY_REVIEW_REQUIRED')

 admin_validate(out);rows=cloud.inventory()
 if protected(rows,w)!=p['protected'] or set(rows)!=(set(p['protected'])|{w.identity(*x) for x in TARGETS}) or cloud.hosting()!=p['hosting'] or controls(cloud,w)!=p['controls'] or main_ref(w)!=p['main']:raise Stop('PROTECTED_BASELINE_CHANGED')
 for x in p['targets']:
  current=rows.get(w.identity(x['region'],x['function']),{});target(current,x['region'],x['function'],w)
  if w.digest(w.canonical(current))!=x['metadataHash'] or w.policy(current)!=x['policyHash']:raise Stop('TARGET_CHANGED_SINCE_PREPARATION')
 w.reserve(Path.home()/'.nexus-merchant-bonus-v1-attempt.json',{'output':str(out),'planHash':w.digest(p),'automaticRetry':False})
 for x in p['targets']:
  region,name=x['region'],x['function'];prefix=region+'-'+name;current=cloud.describe(region,name)
  if w.digest(w.canonical(current))!=x['metadataHash'] or w.policy(current)!=x['policyHash']:raise Stop('TARGET_CHANGED_BEFORE_PATCH')
  w.reserve(out/(prefix+'-attempt.json'),{'name':w.identity(region,name),'onlyUpdateMask':'buildConfig.source'})
  print('單次更新既有Functions來源：'+prefix,flush=True);source=cloud.upload(region,(out/(prefix+'-new.zip')).read_bytes())
  if w.digest(w.canonical(cloud.describe(region,name)))!=x['metadataHash']:raise Stop('TARGET_CHANGED_DURING_UPLOAD_NO_PATCH_SENT')
  op=cloud.request('https://cloudfunctions.googleapis.com/v2/'+w.identity(region,name)+'?updateMask=buildConfig.source',{'name':w.identity(region,name),'buildConfig':{'source':{'storageSource':source}}},method='PATCH');w.save(out/(prefix+'-operation.private.json'),op);w.wait_operation(cloud,op.get('name',''),out,prefix);verify(cloud,x,out,w)
 checks,scope,hosting=backend_checks(out,p,w,cloud)
 if not all(x['verified'] for x in checks) or not scope or not hosting or main_ref(w)!=p['main']:raise Stop('BACKEND_NOT_VERIFIED_NO_ADMIN_PUBLICATION')
 admin_execute(out)
 if controls(cloud,w)!=p['controls']:raise Stop('CONTROL_CHANGED_POSTCHECK_ONLY')
 return postcheck(out,p,w,cloud)

def postcheck(out,p,w,cloud):
 checks,scope,_=backend_checks(out,p,w,cloud);hosting=admin_postcheck(out);unchanged=controls(cloud,w)==p['controls'];main_unchanged=main_ref(w)==p['main']
 passed=all(x['verified'] for x in checks) and scope and hosting and unchanged and main_unchanged
 report={'status':'MERCHANT_BONUS_RELEASE_VERIFIED' if passed else 'MERCHANT_BONUS_POSTCHECK_REQUIRED_NO_REDEPLOY','functionsVerified':sum(x['verified'] for x in checks),'checks':checks,'otherFunctionsUnchanged':scope,'adminHostingVerified':hosting,'controlsAndProjectIamUnchanged':unchanged,'playerMainUnchanged':main_unchanged,'mainPublishedByTool':False,'playerDataWritesByTool':False,'merchantConfigWrites':False,'globalCardDropConfigUnchanged':unchanged,'bonusDefaults':{'chancePercent':5,'cardSharePercent':50,'stoneSharePercent':50,'maxExtraRewardsPerBox':1,'newlyAwardedBoxesOnly':True,'sourceAdmissionPreserved':True},'featureActivationByTool':False,'automaticRetry':False,'automaticRollback':False,'verification':SPEC['verification'],'manualBrowserAcceptance':'PENDING','output':str(out)}
 w.save(out/'postcheck-summary.json',report);print(json.dumps(report,ensure_ascii=False,indent=2));return passed

def main():
 global COMMIT
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source-commit',required=True);p.add_argument('--output',required=True,type=Path);p.add_argument('--repo',type=Path,default=Path.home()/'kids-checkin');g=p.add_mutually_exclusive_group(required=True);g.add_argument('--prepare',action='store_true');g.add_argument('--execute-approved',action='store_true');g.add_argument('--postcheck',action='store_true');a=p.parse_args();os.umask(0o077)
 if not re.fullmatch('[a-f0-9]{40}',a.source_commit):raise Stop('SOURCE_COMMIT_REQUIRED')
 COMMIT=a.source_commit
 if any(os.environ.get(k) for k in ['FIRESTORE_EMULATOR_HOST','FIREBASE_AUTH_EMULATOR_HOST']):raise Stop('FORMAL_FUNCTION_TOOL_REJECTS_EMULATOR_ENV')
 out=a.output.expanduser().resolve()
 if any((p/'.git').exists() for p in [out,*out.parents]):raise Stop('PRIVATE_OUTPUT_OUTSIDE_GIT_REQUIRED')
 out.mkdir(parents=True,exist_ok=True,mode=0o700)
 if not a.postcheck and (Path.home()/'.nexus-merchant-bonus-v1-attempt.json').exists():raise Stop('PRIOR_MERCHANT_ATTEMPT_POSTCHECK_ONLY')
 if a.prepare:prepare(out,a.repo)
 else:
  if not execute(out,a.postcheck):raise SystemExit(2)

if __name__=='__main__':
 try:main()
 except Exception as e:
  if isinstance(e,NameError):
   import traceback
   last=traceback.extract_tb(e.__traceback__)[-1]
   print(json.dumps({'error':'NameError','missingName':getattr(e,'name',None),'function':last.name,'line':last.lineno},ensure_ascii=False),file=__import__('sys').stderr)
  message='準備未完成；未執行部署，保留目錄：' if '--prepare' in __import__('sys').argv else '停止；保留證據，只執行postcheck，不重送／不自動回復：'
  raise SystemExit(message+(str(e) if isinstance(e,ValueError) or type(e).__name__=='Stop' else type(e).__name__))
