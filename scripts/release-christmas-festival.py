#!/usr/bin/env python3
"""Christmas festival: two Taiwan source-only Functions, bounded Admin Hosting, 20 player files; no player/config writes."""

import argparse,subprocess,copy,hashlib,importlib.util,io,json,os,re,time,urllib.request,urllib.error,zipfile,shutil
from pathlib import Path

COMMIT=''
PLAYER_BASE='7b1a6e7add396b143fd00bc82a5c2b7c836e7425'
PROJECT='homebasedb'
REMOTE='https://github.com/duncanyen/kids-checkin.git'
TARGETS=[('asia-east1',n) for n in ['gameOpsFarmTransaction','gameOpsAdmin']]
HELPER_COMMIT='f33c74d44185b8fb86ad14a86e5e81551684bc1b'
HELPER_SHA='8ae159aab1ef8f94c6f2420db58e43a82e800289e0a15af575cea6bfa3a33702'

SPEC={'patches': {'farm-transactions.cjs': [{'before': "const Chests=require('./chests.cjs');", 'after': "const Chests=require('./chests.cjs');\nconst Christmas=require('./christmas-event.cjs');"}, {'before': 'action=D.enumValue(p.action,[', 'after': "action=D.enumValue(p.action,['getChristmasEvent','christmasClaim','christmasBless','christmasDecorate',"}, {'before': "   if(action==='listChests')", 'after': "   if(action==='getChristmasEvent'){const x=await Christmas.prepare({db,t,actor,farm,stamp,action,p});x.commit();return{serverNow:stamp,result:x.result};}\n   if(action==='listChests')"}, {'before': "   if(['acceptMerchantOrder','deliverMerchantOrder'].includes(action)){", 'after': "   if(['christmasClaim','christmasBless','christmasDecorate'].includes(action)){\n    const target=action==='christmasBless'?await readTarget(p.targetGroupId,p.targetAccountId):null;\n    const x=await Christmas.prepare({db,t,actor,farm,stamp,action,p,target});patch=x.patch;result=x.result;mailWrites.push(x.commit);\n   }else if(['acceptMerchantOrder','deliverMerchantOrder'].includes(action)){"}, {'before': '   const chestWrite=await Chests.drop(', 'after': '   const christmasWrite=await Christmas.track({db,t,actor,stamp,event,result,action});\n   const chestWrite=await Chests.drop('}, {'before': '   const response={transactionId:receiptRef.id,action,serverNow:stamp,result};', 'after': '   const response={transactionId:receiptRef.id,action,serverNow:stamp,result};\n   if(christmasWrite?.progress)response.christmasProgress=christmasWrite.progress;'}, {'before': 'for(const write of mailWrites)write();progressWrite?.();', 'after': 'for(const write of mailWrites)write();progressWrite?.();christmasWrite?.();'}], 'management.cjs': [{'before': "const Chests=require('./chests.cjs');", 'after': "const Chests=require('./chests.cjs');\nconst Christmas=require('./christmas-event.cjs');"}, {'before': 'const READ_ACTIONS=[', 'after': "const READ_ACTIONS=['christmasConfig',"}, {'before': 'const WRITE_ACTIONS=[', 'after': "const WRITE_ACTIONS=['saveChristmasConfig',"}, {'before': '    async function query(action,payload){', 'after': "    async function query(action,payload){\n        if(action==='christmasConfig')return Christmas.config(db);"}, {'before': "            if(action==='saveMerchantConfig'){", 'after': "            if(action==='saveChristmasConfig'){\n                const ref=db.doc(Christmas.CONFIG),old=await t.get(ref);requireVersion(old.data(),payload.expectedRevision);\n                before=old.data()||null;after={...await Christmas.validate(payload.config),revision:(old.data()?.revision||0)+1,updatedAt:stamp,updatedBy:uid};target=ref.path;\n                commit=()=>t.set(ref,after);response={revision:after.revision};\n            }else if(action==='saveMerchantConfig'){"}], 'farm-recovery.cjs': [{'before': 'const WRITES=new Set([', 'after': "const WRITES=new Set(['christmasClaim','christmasBless','christmasDecorate',"}]}, 'targetFiles': {'gameOpsFarmTransaction': ['farm-transactions.cjs', 'management.cjs', 'farm-recovery.cjs'], 'gameOpsAdmin': ['management.cjs']}, 'newFiles': {'christmas-event.cjs': "/** Seasonal progress/claims share the canonical farm transaction. No client-supplied progress or outcomes. */\nconst D=require('./domain.cjs'),Chests=require('./chests.cjs');\nconst CONFIG='ops_game_config/christmas-event',DAY=86400000;\nconst load=()=>import('./game/christmas-core.js');\nconst scope=a=>D.hash(JSON.stringify([a.uid,a.groupId,a.accountId]));\nconst statePath=(a,id)=>`ops_farm_christmas/${scope(a)}/seasons/${id}`;\nconst decorPath=a=>`ops_farm_decorations/${scope(a)}`;\nconst count=v=>Number.isSafeInteger(v)&&v>=0?v:0;\nasync function defaults(){const C=await load();return{schema:1,eventId:C.CHRISTMAS_ID,title:'咕咕暖心聖誕季',enabled:false,startsAt:C.CHRISTMAS_TIME.start,endsAt:C.CHRISTMAS_TIME.end,claimUntil:C.CHRISTMAS_TIME.end+3*DAY,milestones:C.CHRISTMAS_REWARDS.map(r=>({id:r.id,stars:r.stars})),chest:{dropRate:100,coins:{enabled:true,min:80,max:160},items:[]},revision:0};}\nasync function validate(raw){const C=await load();if(raw?.eventId!==C.CHRISTMAS_ID||typeof raw.enabled!=='boolean')D.fail('invalid-argument','聖誕季識別或開關格式不正確');\n const startsAt=D.integer(raw.startsAt,0,8640000000000000),endsAt=D.integer(raw.endsAt,0,8640000000000000),claimUntil=D.integer(raw.claimUntil,0,8640000000000000);\n if(endsAt<=startsAt||endsAt-startsAt>366*DAY||claimUntil<endsAt||claimUntil-endsAt>30*DAY)D.fail('invalid-argument','活動結束須晚於開始；領獎期限須介於結束後 0～30 天');\n if(!Array.isArray(raw.milestones)||raw.milestones.length!==C.CHRISTMAS_REWARDS.length)D.fail('invalid-argument','累積獎勵不完整');\n let last=-1;const milestones=C.CHRISTMAS_REWARDS.map((base,i)=>{const r=raw.milestones[i];if(r?.id!==base.id)D.fail('invalid-argument','獎勵識別不可變更');const stars=D.integer(r.stars,0,100000);if(i===0&&stars!==0||i>0&&stars<=last)D.fail('invalid-argument','星光門檻須依序遞增，首次參與為 0');last=stars;return{id:base.id,stars};});\n const chest=await Chests.validate({...raw.chest,dropRate:100});if(chest.items.length){const products=await Chests.catalog();for(const row of chest.items){const item=products.find(p=>p.id===row.itemId);if(item?.kind!=='stock'||!item.inventoryKey||item.inventoryKey==='refinementStones')D.fail('invalid-argument','活動寶箱第一版僅支援金幣與既有一般消耗／庫存物品，武器、雞隻、圖鑑與精煉材料需另行審查');}}\n return{schema:1,eventId:C.CHRISTMAS_ID,title:D.text(raw.title||'咕咕暖心聖誕季',40),enabled:raw.enabled,startsAt,endsAt,claimUntil,milestones,chest};\n}\nasync function config(db,t){const r=(await(t?t.get(db.doc(CONFIG)):db.doc(CONFIG).get())).data();return r?{...await validate(r),revision:count(r.revision)}:defaults();}\nfunction seed(stamp){return{schema:1,joinedAt:stamp,stars:0,days:{},claimed:{},totalTasks:0,blessDays:[],bonuses:{}};}\nfunction dayRow(s,key){return s.days[key]||=( {progress:{},completed:[],blessTargets:[],chestClaimed:false} );}\nfunction addBonuses(s){if(s.totalTasks>=10&&!s.bonuses.tasks10){s.bonuses.tasks10=true;s.stars+=20;}if(s.blessDays.length>=3&&!s.bonuses.bless3){s.bonuses.bless3=true;s.stars+=20;}if(s.decorated&&!s.bonuses.decorate){s.bonuses.decorate=true;s.stars+=20;}}\nfunction progress(s,C,key,kind,target){const task=C.CHRISTMAS_TASKS.find(r=>r.id===kind);if(!task)return;const day=dayRow(s,key);if(kind==='bless'){if(day.blessTargets.includes(target)||day.blessTargets.length>=2)return;day.blessTargets.push(target);if(!s.blessDays.includes(key))s.blessDays.push(key);}\n day.progress[kind]=Math.min(task.target,count(day.progress[kind])+1);if(day.progress[kind]>=task.target&&!day.completed.includes(kind)&&day.completed.length<3){day.completed.push(kind);s.stars+=10;s.totalTasks++;}addBonuses(s);\n}\nfunction view(s,c,C,stamp,decor){const today=C.christmasDay(stamp),d=s?.days?.[today]||{progress:{},completed:[],chestClaimed:false};return{config:{eventId:c.eventId,title:c.title,enabled:c.enabled,startsAt:c.startsAt,endsAt:c.endsAt,claimUntil:c.claimUntil,revision:c.revision},phase:C.christmasPhase(c,stamp),day:today,nextResetAt:C.christmasReset(stamp),stars:s?.stars||0,joined:!!s,tasks:C.CHRISTMAS_TASKS.map(r=>({...r,progress:count(d.progress[r.id]),rewarded:d.completed.includes(r.id)})),completed:d.completed.length,dailyStars:d.completed.length*10,rewards:C.CHRISTMAS_REWARDS.map((r,i)=>({...r,stars:c.milestones[i].stars,claimed:!!s?.claimed[r.id]})),pendingDaily:Object.entries(s?.days||{}).filter(([,r])=>r.completed.length>=3&&!r.chestClaimed).map(([day])=>day).sort(),bonuses:{tasks:Math.min(10,s?.totalTasks||0),blessDays:Math.min(3,s?.blessDays?.length||0),decorated:!!s?.decorated,...s?.bonuses},decorations:decor||{owned:{},slots:{},fixed:{}}};}\nasync function awardBoxes({db,t,actor,farm,patch,settings,stamp,key,quantity}){const refs=Array.from({length:quantity},(_,i)=>db.doc(Chests.ownerPath(actor)+'/'+D.hash('christmas:'+scope(actor)+':'+key+':'+i)));const old=await Promise.all(refs.map(r=>t.get(r)));if(old.some(r=>r.exists))D.fail('failed-precondition','活動寶箱收據需要核對，未重複發放');const chestCount=patch['farm.chestCount']??farm.chestCount??0;D.integer(chestCount,0,Number.MAX_SAFE_INTEGER-quantity);patch['farm.chestCount']=chestCount+quantity;return()=>{for(const ref of refs)t.create(ref,{id:ref.id,uid:actor.uid,groupId:actor.groupId,accountId:actor.accountId,monster:'christmas',source:'christmas-event',droppedAt:stamp,status:'unopened',configRevision:settings.revision,snapshot:structuredClone(settings.chest)});};}\nasync function prepare({db,t,actor,farm,stamp,action,p={},target=null}){\n const C=await load(),c=await config(db,t),ref=db.doc(statePath(actor,c.eventId)),dref=db.doc(decorPath(actor)),[ss,ds]=await Promise.all([t.get(ref),t.get(dref)]);let s=ss.data()||null,decor=ds.data()||{owned:{},slots:{},fixed:{}},patch={},boxWrite=null,dirty=false,decorDirty=false;\n const active=c.enabled&&stamp>=c.startsAt&&stamp<c.endsAt,claiming=c.enabled&&stamp>=c.startsAt&&stamp<c.claimUntil;\n if(p.eventId&&p.eventId!==c.eventId)D.fail('failed-precondition','活動已變更，請重新開啟');\n if(action==='getChristmasEvent'){if(active&&!s){s=seed(stamp);dirty=true;}}\n else if(action==='christmasBless'){\n  if(!active)D.fail('failed-precondition','目前不在活動期間');if(!target?.allowed||target.groupId===actor.groupId&&target.accountId===actor.accountId)D.fail('permission-denied','請拜訪其他可進入的農莊送祝福');s||=seed(stamp);const before=JSON.stringify(s);progress(s,C,C.christmasDay(stamp),'bless',D.hash(JSON.stringify([target.groupId,target.accountId])));dirty=before!==JSON.stringify(s);\n }else if(action==='christmasClaim'){\n  if(!claiming||!s)D.fail('failed-precondition','目前沒有可領取的活動獎勵');const id=D.text(p.rewardId,64);let quantity=0;\n  if(id.startsWith('daily:')){const key=id.slice(6),day=s.days[key];if(!day||day.completed.length<3)D.fail('failed-precondition','尚未完成三個心願');if(!day.chestClaimed){day.chestClaimed=true;quantity=1;dirty=true;}}\n  else{const i=C.CHRISTMAS_REWARDS.findIndex(r=>r.id===id);if(i<0)D.fail('invalid-argument','未知活動獎勵');const reward=C.CHRISTMAS_REWARDS[i];if(s.stars<c.milestones[i].stars)D.fail('failed-precondition','累積星光尚未達標');if(!s.claimed[id]){s.claimed[id]={at:stamp,revision:c.revision};dirty=true;quantity=reward.boxes||0;if(reward.item){decor.owned[reward.item]=decor.owned[reward.item]||{at:stamp,source:c.eventId};if(reward.item==='deluxe_tree')decor.owned.classic_tree||={at:stamp,source:c.eventId};decorDirty=true;}}}\n  if(quantity)boxWrite=await awardBoxes({db,t,actor,farm,patch,settings:c,stamp,key:c.eventId+':'+id,quantity});\n }else if(action==='christmasDecorate'){\n  const id=D.enumValue(p.item,Object.keys(C.CHRISTMAS_DECORATIONS)),item=C.CHRISTMAS_DECORATIONS[id];if(!decor.owned[id])D.fail('permission-denied','尚未擁有這件飾品');\n  if(item.fixed){if(typeof p.visible!=='boolean')D.fail('invalid-argument','請確認顯示狀態');decor.fixed[id]=p.visible;}\n  else{const slot=p.slot===null?null:D.enumValue(p.slot,Object.keys(C.CHRISTMAS_SLOTS));if(slot&&decor.slots[slot]&&C.CHRISTMAS_DECORATIONS[decor.slots[slot]].kind!==item.kind)D.fail('failed-precondition','該位置已放置其他飾品');for(const [key,value]of Object.entries(decor.slots))if(C.CHRISTMAS_DECORATIONS[value].kind===item.kind)delete decor.slots[key];if(slot)decor.slots[slot]=id;}\n  decorDirty=true;if(active&&(item.fixed?p.visible:p.slot!==null)){s||=seed(stamp);s.decorated=true;addBonuses(s);dirty=true;}\n }else D.fail('invalid-argument','未知聖誕季操作');\n if(decorDirty){decor={...decor,revision:count(decor.revision)+1};patch['farm.seasonalDecorations']={slots:decor.slots,fixed:decor.fixed};}\n const result=view(s,c,C,stamp,decor);return{patch,result,commit:()=>{if(dirty)t.set(ref,s);if(decorDirty)t.set(dref,decor);boxWrite?.();}};\n}\n/** Called only for server-produced outcomes before writes; the parent transaction receipt provides deduplication. */\nasync function track({db,t,actor,stamp,event,result,action}){\n const kinds=[];if(event?.type==='COLLECT_EGG_ACTION'&&event.collected>0)kinds.push('harvest');if(event?.type==='HELP_CLEAN_OTHER')kinds.push('clean');if(event?.type==='DEFEAT_MONSTER')kinds.push('battle');\n const steal=action==='stealEgg'?result:action==='visitEncounter'?result?.steal:null;if(steal?.success===true&&steal.totalEggs>0)kinds.push('theft');if(!kinds.length)return null;\n const C=await load(),c=await config(db,t);if(!c.enabled||stamp<c.startsAt||stamp>=c.endsAt)return null;const ref=db.doc(statePath(actor,c.eventId)),snap=await t.get(ref),s=snap.data()||seed(stamp),before=JSON.stringify(s);\n for(const kind of kinds)progress(s,C,C.christmasDay(stamp),kind);if(before===JSON.stringify(s))return null;const commit=()=>t.set(ref,s),v=view(s,c,C,stamp,null);commit.progress=Object.fromEntries(['stars','day','nextResetAt','tasks','completed','dailyStars','pendingDaily','bonuses','rewards'].map(k=>[k,v[k]]));return commit;\n}\nmodule.exports={CONFIG,load,defaults,validate,config,scope,statePath,decorPath,prepare,track};\n", 'game/christmas-core.js': "/** Shared presentation rules; rewards and ownership are always enforced by the server. */\nexport const CHRISTMAS_ID='christmas-2026';\nexport const CHRISTMAS_TIME={start:Date.parse('2026-12-12T00:00:00+08:00'),end:Date.parse('2026-12-25T00:00:00+08:00'),graceDays:3};\nexport const CHRISTMAS_TASKS=[{id:'harvest',name:'聖誕收蛋日',help:'收取自家雞蛋 3 次',target:3,icon:'egg'},{id:'theft',name:'聖誕小冒險',help:'成功偷蛋 2 次',target:2,icon:'theft'},{id:'battle',name:'村落守護者',help:'擊敗任意怪物 2 隻',target:2,icon:'battle'},{id:'clean',name:'暖心好鄰居',help:'協助其他農莊清潔 2 次',target:2,icon:'broom'},{id:'bless',name:'聖誕送祝福',help:'向 2 個不同農莊送祝福',target:2,icon:'bless'}];\nexport const CHRISTMAS_DECORATIONS={ribbon:{name:'聖誕紅緞帶組',fixed:true,frame:0},wreath:{name:'雞舍聖誕花圈',fixed:true,frame:1},candy_lamps:{name:'糖果拐杖路燈組',fixed:true,frame:2},roof_lights:{name:'暖光屋簷燈串',fixed:true,frame:3},gifts:{name:'聖誕禮物堆',fixed:true,frame:4},snowman:{name:'圍巾雪人',fixed:false,kind:'snowman',frame:5},classic_tree:{name:'經典聖誕樹',fixed:false,kind:'tree',frame:6},deluxe_tree:{name:'星光豪華聖誕樹',fixed:false,kind:'tree',frame:7}};\nexport const CHRISTMAS_REWARDS=[{id:'welcome',stars:0,item:'ribbon'},{id:'wreath',stars:20,item:'wreath'},{id:'box1',stars:40,boxes:1},{id:'roof_lights',stars:60,item:'roof_lights'},{id:'gifts',stars:80,item:'gifts'},{id:'classic_tree',stars:120,item:'classic_tree'},{id:'snowman',stars:150,item:'snowman'},{id:'candy_lamps',stars:180,item:'candy_lamps'},{id:'box2',stars:220,boxes:2},{id:'deluxe_tree',stars:270,item:'deluxe_tree'},{id:'box3',stars:330,boxes:2}];\nexport const CHRISTMAS_SLOTS={A:{x:180,y:700},B:{x:550,y:700},C:{x:360,y:700}};\nexport const CHRISTMAS_FIXED={ribbon:{x:540,y:900,width:92},wreath:{x:370,y:405,width:55},roof_lights:{x:370,y:375,width:210},candy_lamps:{x:600,y:885,width:75},gifts:{x:100,y:590,width:80}};\nexport const christmasDay=stamp=>new Date(stamp+2*3600000).toISOString().slice(0,10);\nexport const christmasReset=stamp=>(Math.floor((stamp+2*3600000)/86400000)+1)*86400000-2*3600000;\nexport function christmasPhase(config,stamp){return !config.enabled?'paused':stamp<config.startsAt?'upcoming':stamp<config.endsAt?'active':stamp<config.claimUntil?'claiming':'ended';}\nexport const decorationName=id=>CHRISTMAS_DECORATIONS[id]?.name||id;\n"}, 'playerFiles': {'assets/farm/cache-manifest.json': 'beec9b1ba99a04b62aafb6c2b6f49c37582718454b9312ea24d2d9e01d34a486', 'assets/farm/christmas/v1/atlas.json': '76a386e1ff3559e122748f18df5969f724b02eb1a90e94fdb642d717105ef90f', 'assets/farm/christmas/v1/decorations.webp': 'd9bdbaea9f1da63a84cae22320e6bda4c2468e00117498782860bdc5811d3727', 'assets/farm/christmas/v1/manifest.json': '54b932062e90748e03286287d8f2e9ceba3ecb4c6cbcb9491742ffc0c5a22970', 'assets/farm/christmas/v1/santa-hat.svg': '3a053b78b1cc9cd24bbe5b3355f4c1e906718469acd0aa0848526704cbe0fd01', 'assets/farm/christmas/v1/starlight.webp': '5bcda961190f0d2525541c66aaecf08da81800ecdd7d9eccf31325fcf2216536', 'css/farm-christmas.css': 'a3760f29f6cd8073b9682a642928cf4fc1218589fe20153473fe6eba7468fb9f', 'farmgame.html': 'ae2af414613136338e36e5f00b1cbdf1bca3db9c204d51d5293f7b242f704fac', 'js/farm/MyFarmScene.js': '65960a85d8be3dd633e5f4c13e1720faa027e048dd77bb6fd8563fc456bf051b', 'js/farm/VisitScene.js': 'fe823b4480c2d2d7c43e42913714ad73eae6a6c69cf40463aa268e3e68d62cbf', 'js/farm/art-cache-revision.js': '5ebd9549a7004244fad3e9948537c4fa047312a999f5f41d224a41ae4ac67c82', 'js/farm/asset-manifest.js': '8dc90b2594fe2e33d6124fff338cab6bb2d2d71cae15e2de312842a18b622eca', 'js/farm/backend-client.js': 'e4552a1c5fa3acbf35845db93c2b5d77c3e188499dbd94799dcf89b8483f28fc', 'js/farm/christmas-controller.js': 'ae42fd98c709822f039144421153f37f227289ad02c381ceb736800aea73f35d', 'js/farm/christmas-core.js': '59b8ad9b074dc0794877bfd24bc715280db8b8262f7dce084cd49b5b2f573418', 'js/farm/christmas-ui.js': 'c5e13d5a72a5bed26bc184f61510e2ba71beaf64fe8b99e2ba56b88ca9690b43', 'js/farm/christmas-world.js': 'bf42314e6d993d8d897e021b34d7107ec3ac087cfd0cfcef1a47d53583147a58', 'js/farm/client-release.js': '832c0361a92f029bdd5e9f4201d194a4ff50584926f79c760607ce6b86f1cc69', 'js/farm/hud-ui.js': 'db74a7865a5ba52f8358d02e2fcfec369df7da3932979b32eb01c0c74956de95', 'js/farm/transaction-journal.js': '8f8b6b8e7994beac0974bc01e0f50be95ed72454f313e5569a1cbf226bb7ea5f'}, 'rulesSha256': '7a11f36306c195c659426b8e01641dc984ebbcb4c6c994710f80bae9cd693a3b', 'verification': {'eventTestsPassed': 16, 'adminTestsPassed': 2, 'firestoreEmulatorPassed': True, 'phaserMobileWidths': [320, 390], 'noIdlePolling': True}}

PLAYER_FILES=SPEC['playerFiles']
class Stop(ValueError):pass

HOSTING_SOURCE='#!/usr/bin/env python3\n"""Raven direct-drop policy: bounded three-file Admin Hosting overlay; preserve all other live files and Hosting configuration."""\nimport argparse, datetime, gzip, hashlib, json, os, re, subprocess, time\nimport urllib.error, urllib.parse, urllib.request\nfrom pathlib import Path\nPROJECT = \'homebasedb\'\nBASE = \'https://firebasehosting.googleapis.com/v1beta1/\'\nCOMMIT=\'__CHRISTMAS_CANDIDATE__\'\nFILES = {}\nADMIN_MODULE="/** Admin-only seasonal controls; uses the existing authenticated, audited management API/editor. */\\nexport function mountChristmasSettings({parent,api,node,button,edit,formatTime,wallTime,utc}){\\n const card=node(\'section\',undefined,\'card management-card\');card.append(node(\'h2\',\'咕咕暖心聖誕季\'),node(\'p\',\'活動時間、星光門檻與活動寶箱獨立管理。修改時間不會重置進度，也不會重新發放已領獎品。\',\'muted\'));const body=node(\'div\');body.textContent=\'正在讀取聖誕季設定…\';card.append(body);parent.append(card);\\n const input=(form,name,label,type,value)=>{const wrap=node(\'label\',label),c=node(type===\'textarea\'?\'textarea\':type===\'select\'?\'select\':\'input\');c.name=name;c.required=true;c.setAttribute(\'aria-label\',label);if(type===\'select\')for(const [v,t]of [[\'false\',\'暫停活動\'],[\'true\',\'啟用活動\']]){const o=node(\'option\',t);o.value=v;c.append(o);}else if(type!==\'textarea\')c.type=type;if(type===\'datetime-local\')c.step=\'60\';c.value=value;wrap.append(c);form.append(wrap);return c;};\\n api(\'christmasConfig\',{}).then(config=>{if(!card.isConnected)return;body.replaceChildren();body.append(node(\'p\',`${config.enabled?\'已啟用\':\'尚未啟用／暫停\'} · ${formatTime(config.startsAt)} ～ ${formatTime(config.endsAt)}（台灣時間）`),node(\'p\',`領獎期限：${formatTime(config.claimUntil)} · revision ${config.revision}`,\'muted\'),button(\'設定聖誕季\',()=>{\\n  edit(\'聖誕季活動設定\',fields=>{\\n   fields.append(node(\'p\',\'每日 06:00 重置。結束時間不包含該時刻；12/25 00:00 表示 12/24 晚間結束。活動識別固定，不會因改期建立新一輪領獎。\',\'full muted\'));\\n   input(fields,\'title\',\'活動名稱\',\'text\',config.title);input(fields,\'enabled\',\'活動開關\',\'select\',String(config.enabled));\\n   input(fields,\'startsAt\',\'開始時間（台灣）\',\'datetime-local\',wallTime(config.startsAt));input(fields,\'endsAt\',\'結束時間（台灣，不含）\',\'datetime-local\',wallTime(config.endsAt));input(fields,\'claimUntil\',\'已達標獎勵領取期限（台灣）\',\'datetime-local\',wallTime(config.claimUntil));\\n   const labels={welcome:\'首次參與紅緞帶\',wreath:\'花圈\',box1:\'寶箱 ×1\',roof_lights:\'屋簷燈串\',gifts:\'禮物堆\',classic_tree:\'經典聖誕樹\',snowman:\'雪人\',candy_lamps:\'拐杖路燈\',box2:\'寶箱 ×2\',deluxe_tree:\'豪華聖誕樹\',box3:\'最後寶箱 ×2\'};\\n   for(const r of config.milestones){const n=input(fields,\'stars_\'+r.id,labels[r.id]+\'・累積星光\',\'number\',r.stars);n.min=\'0\';n.max=\'100000\';n.step=\'1\';if(r.id===\'welcome\')n.readOnly=true;}\\n   const min=input(fields,\'coinMin\',\'活動寶箱最少金幣\',\'number\',config.chest.coins.min),max=input(fields,\'coinMax\',\'活動寶箱最多金幣\',\'number\',config.chest.coins.max);for(const c of [min,max]){c.min=\'0\';c.max=\'1000000000\';c.step=\'1\';}\\n   const items=input(fields,\'items\',\'活動寶箱物品（JSON，沿用可安全交付商品）\',\'textarea\',JSON.stringify(config.chest.items));items.required=false;items.oninput=()=>{try{if(!Array.isArray(JSON.parse(items.value||\'[]\')))throw Error();items.setCustomValidity(\'\');}catch{items.setCustomValidity(\'請輸入有效的物品 JSON 陣列\');}};input(fields,\'reason\',\'本次變更原因\',\'textarea\',\'\');\\n  },v=>({action:\'saveChristmasConfig\',value:{expectedRevision:config.revision,reason:v.reason,config:{...config,title:v.title,enabled:v.enabled===\'true\',startsAt:utc(v.startsAt),endsAt:utc(v.endsAt),claimUntil:utc(v.claimUntil),milestones:config.milestones.map(r=>({id:r.id,stars:Number(v[\'stars_\'+r.id])})),chest:{dropRate:100,coins:{enabled:Number(v.coinMax)>0,min:Number(v.coinMin),max:Number(v.coinMax)},items:JSON.parse(v.items||\'[]\')}}}}),\'確認更新聖誕季？既有進度、收藏及領獎收據將保留。\');},\'primary\'));}).catch(e=>{if(card.isConnected)body.textContent=e.message||\'無法讀取聖誕季，請重新整理後再試。\';});return card;\\n}\\n"\nPATCHES={}\n\nclass Stop(ValueError): pass\nclass NoRedirect(urllib.request.HTTPRedirectHandler):\n def redirect_request(self, *args): return None\nOPENER = urllib.request.build_opener(NoRedirect())\ndef sha(data): return hashlib.sha256(data).hexdigest()\ndef canonical(value): return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(\',\', \':\')).encode()\ndef save(path, value): path.write_bytes(canonical(value)+b\'\\n\')\ndef reserve(path, value):\n with path.open(\'x\') as f:\n  json.dump(value, f); f.flush(); os.fsync(f.fileno())\ndef read(url, limit=4*1024*1024):\n request=urllib.request.Request(url, headers={\'Cache-Control\':\'no-cache\',\'Accept-Encoding\':\'identity\'})\n with OPENER.open(request, timeout=45) as response: data=response.read(limit+1)\n if len(data)>limit: raise Stop(\'RESPONSE_TOO_LARGE\')\n return data\ndef api(path, body=None, method=None, raw=False):\n url=path if path.startswith(\'https://\') else BASE+path\n host=urllib.parse.urlparse(url).hostname\n if host not in [\'firebasehosting.googleapis.com\',\'upload-firebasehosting.googleapis.com\']: raise Stop(\'UNEXPECTED_API_HOST\')\n token=subprocess.run([\'gcloud\',\'auth\',\'print-access-token\',\'--quiet\'], capture_output=True, text=True, check=True).stdout.strip()\n if not token: raise Stop(\'GCLOUD_LOGIN_REQUIRED\')\n data=body if raw else None if body is None else canonical(body)\n request=urllib.request.Request(url, data=data, method=method or (\'POST\' if data is not None else \'GET\'),\n  headers={\'Authorization\':\'Bearer \'+token,\'X-Goog-User-Project\':PROJECT,\'Content-Type\':\'application/octet-stream\' if raw else \'application/json\'})\n try:\n  with OPENER.open(request, timeout=90) as response: result=response.read(8*1024*1024+1)\n except urllib.error.HTTPError as error: raise Stop(\'HOSTING_API_HTTP_\'+str(error.code)) from None\n if len(result)>8*1024*1024: raise Stop(\'API_RESPONSE_TOO_LARGE\')\n return json.loads(result) if result.strip() else {}\ndef live():\n rows=api(\'sites/\'+PROJECT+\'/releases?pageSize=1\').get(\'releases\',[])\n if len(rows)!=1 or rows[0].get(\'type\')!=\'DEPLOY\': raise Stop(\'LIVE_RELEASE_NOT_CONFIRMED\')\n return rows[0]\ndef version_name(name):\n if not isinstance(name,str) or not re.fullmatch(\'sites/homebasedb/versions/[A-Za-z0-9_-]+\',name): raise Stop(\'VERSION_IDENTITY_MISMATCH\')\n return name\ndef file_map(name):\n version_name(name); rows={}; token=\'\'\n for _ in range(30):\n  result=api(name+\'/files?pageSize=1000\'+(\'&pageToken=\'+urllib.parse.quote(token,safe=\'\') if token else \'\'))\n  for row in result.get(\'files\',[]):\n   path=row.get(\'path\'); digest=row.get(\'hash\')\n   if not isinstance(path,str) or not path.startswith(\'/\') or path in rows or not re.fullmatch(\'[a-f0-9]{64}\',digest or \'\'): raise Stop(\'INVALID_VERSION_FILE\')\n   rows[path]=digest\n  token=result.get(\'nextPageToken\')\n  if not token: return rows\n raise Stop(\'FILE_PAGE_LIMIT\')\ndef public(name): return read(\'https://homebasedb.web.app/\'+name+\'?christmas_festival=\' +str(time.time_ns()))\ndef apply_patch(name,before):\n if name==\'christmas.js\':\n  if before:raise Stop(\'CHRISTMAS_ADMIN_MODULE_ALREADY_PRESENT\')\n  return ADMIN_MODULE.encode()\n text=before.decode(\'utf-8\')\n if name==\'management.js\':\n  if \'mountChristmasSettings\' in text:raise Stop(\'CHRISTMAS_ADMIN_ALREADY_PATCHED\')\n  marker=\'    function events(){\'\n  if text.count(marker)!=1:raise Stop(\'CHRISTMAS_ADMIN_EVENTS_CONTEXT_CHANGED\')\n  text="import {mountChristmasSettings} from \'./christmas.js?v=20261212-christmas-v1\';\\n"+text.replace(marker,marker+\'\\n        mountChristmasSettings({parent:root,api,node,button,edit,formatTime,wallTime,utc});\',1)\n elif name==\'app.js\':\n  text,count=re.subn(r"from [\'\\"]\\./management\\.js(?:\\?[^\'\\"]*)?[\'\\"]", "from \'./management.js?v=20261212-christmas-v1\'",text)\n  if count!=1:raise Stop(\'LIVE_MANAGEMENT_IMPORT_CONTEXT_CHANGED\')\n elif name==\'index.html\':\n  text,count=re.subn(r\'src="app\\.js(?:\\?[^\\"]*)?"\',\'src="app.js?v=20261212-christmas-v1"\',text)\n  if count!=1:raise Stop(\'LIVE_APP_SCRIPT_CONTEXT_CHANGED\')\n else:raise Stop(\'HOSTING_SCOPE_INVALID\')\n return text.encode()\n\ndef validate(out):\n plan=json.loads((out/\'plan.private.json\').read_text())\n if plan.get(\'candidate\')!=COMMIT or plan.get(\'toolHash\')!=sha(Path(__file__).read_bytes()) or sha(canonical(plan))!=(out/\'plan.sha256\').read_text().strip(): raise Stop(\'ADMIN_PLAN_OR_TOOL_CHANGED\')\n global FILES\n FILES=plan[\'changedFiles\']\n if set(FILES)!={\'management.js\',\'app.js\',\'index.html\',\'christmas.js\'}:raise Stop(\'ADMIN_SCOPE_CHANGED\')\n for name, hashes in FILES.items():\n  before=(out/\'before\'/name).read_bytes();after=(out/\'after\'/name).read_bytes()\n  if sha(before)!=hashes[\'before\'] or apply_patch(name,before)!=after or sha(after)!=hashes[\'after\']: raise Stop(\'ADMIN_ASSET_CHANGED:\'+name)\n  zipped=(out/\'gzip\'/name).read_bytes()\n  if sha(zipped)!=plan[\'files\'][\'/\'+name] or gzip.decompress(zipped)!=after: raise Stop(\'ADMIN_GZIP_BINDING_CHANGED\')\n return plan\n\ndef prepare(out):\n if any(out.iterdir()): raise Stop(\'NEW_EMPTY_ADMIN_OUTPUT_REQUIRED\')\n import shutil\n if shutil.disk_usage(out).free<64*1024*1024:raise Stop(\'LOCAL_DISK_FREE_BELOW_64MB\')\n current=live();base=version_name(current.get(\'version\',{}).get(\'name\'));version=api(base)\n if version.get(\'status\')!=\'FINALIZED\':raise Stop(\'LIVE_NOT_FINALIZED\')\n files=file_map(base);changed={}\n for folder in [\'before\',\'after\',\'gzip\']:(out/folder).mkdir()\n for name in [\'management.js\',\'app.js\',\'index.html\',\'christmas.js\']:\n  if name==\'christmas.js\' and \'/\'+name in files:raise Stop(\'CHRISTMAS_ADMIN_MODULE_ALREADY_PRESENT\')\n  if name!=\'christmas.js\' and \'/\'+name not in files:raise Stop(\'ADMIN_FILE_MISSING:\'+name)\n  before=b\'\' if name==\'christmas.js\' else public(name);after=apply_patch(name,before)\n  changed[name]={\'before\':sha(before),\'after\':sha(after)}\n  (out/\'before\'/name).write_bytes(before);(out/\'after\'/name).write_bytes(after)\n  zipped=gzip.compress(after,compresslevel=9,mtime=0);(out/\'gzip\'/name).write_bytes(zipped);files[\'/\'+name]=sha(zipped)\n if live()!=current:raise Stop(\'ADMIN_CHANGED_DURING_PREPARE\')\n plan={\'candidate\':COMMIT,\'toolHash\':sha(Path(__file__).read_bytes()),\'createdAt\':time.time(),\'baselineRelease\':current,\'baselineVersion\':base,\'config\':version.get(\'config\',{}),\'files\':files,\'changedFiles\':changed}\n save(out/\'baseline-version.private.json\',version);save(out/\'plan.private.json\',plan);(out/\'plan.sha256\').write_text(sha(canonical(plan))+\'\\n\')\n validate(out)\n\ndef postcheck(out):\n plan=validate(out); attempt=json.loads((out/\'attempt.json\').read_text()); name=version_name(attempt[\'version\'])\n current=live(); version=api(name)\n checks={\'liveVersionMatches\':current.get(\'version\',{}).get(\'name\')==name,\'finalized\':version.get(\'status\')==\'FINALIZED\',\'hostingConfigPreserved\':version.get(\'config\',{})==plan[\'config\'],\'allHostedFilesMatch\':file_map(name)==plan[\'files\'],\'publicArtifactsMatch\':all(sha(public(n))==v[\'after\'] for n,v in FILES.items())}\n passed=all(checks.values())\n report={\'status\':\'CHRISTMAS_DROP_ADMIN_HOSTING_VERIFIED\' if passed else \'CHRISTMAS_DROP_ADMIN_POSTCHECK_REQUIRED_NO_RESUBMIT\',\'checks\':checks,\'changedFiles\':list(FILES),\'version\':name,\'rollbackVersion\':plan[\'baselineVersion\'],\'functionsDeploymentExecuted\':False,\'iamChangedByTool\':False,\'playerDataWrites\':False,\'featureActivation\':False,\'automaticRetry\':False,\'automaticRollback\':False,\'manualBrowserAcceptance\':\'PENDING\',\'output\':str(out)}\n save(out/\'postcheck.json\',report); print(json.dumps(report,ensure_ascii=False,indent=2)); return passed\n\ndef execute(out):\n plan=validate(out)\n if time.time()-plan[\'createdAt\']>86400 or live()!=plan[\'baselineRelease\']: raise Stop(\'BASELINE_CHANGED_OR_PLAN_EXPIRED\')\n # Reserve before any Hosting mutation. An uncertain request is never automatically sent again.\n reserve(Path.home()/\'.nexus-christmas-hosting-v1-attempt.json\',{\'output\':str(out),\'candidate\':COMMIT})\n save(out/\'attempt-started.json\',{\'startedAt\':datetime.datetime.now(datetime.timezone.utc).isoformat()})\n print(\'建立單次 Hosting 版本；保留其他檔案與現行安全設定\',flush=True)\n version=api(\'sites/\'+PROJECT+\'/versions\',{\'config\':plan[\'config\']}); name=version_name(version.get(\'name\')); save(out/\'attempt.json\',{\'version\':name})\n result=api(name+\':populateFiles\',{\'files\':plan[\'files\']}); required=result.get(\'uploadRequiredHashes\',[])\n blobs={sha((out/\'gzip\'/n).read_bytes()):(out/\'gzip\'/n).read_bytes() for n in FILES}\n if not isinstance(required,list) or set(required)-set(blobs): raise Stop(\'UNEXPECTED_OLD_FILE_UPLOAD_REQUIRED_NO_RELEASE\')\n upload=result.get(\'uploadUrl\',\'\')\n for digest in required: api(upload.rstrip(\'/\')+\'/\'+digest,blobs[digest],raw=True)\n api(name+\'?updateMask=status\',{\'status\':\'FINALIZED\'},method=\'PATCH\')\n if file_map(name)!=plan[\'files\'] or api(name).get(\'config\',{})!=plan[\'config\']: raise Stop(\'FINAL_VERSION_NOT_VERIFIED_NO_RELEASE\')\n if live()!=plan[\'baselineRelease\']: raise Stop(\'LIVE_CHANGED_NO_RELEASE\')\n reserve(out/\'release-attempt.json\',{\'version\':name,\'automaticRetry\':False})\n api(\'sites/\'+PROJECT+\'/releases?versionName=\'+urllib.parse.quote(name,safe=\'\'),{\'message\':\'蝕月烏鴉直接掉落月光石；保留其他營運功能\'})\n for _ in range(12):\n  if all(sha(public(n))==v[\'after\'] for n,v in FILES.items()): break\n  print(\'等待公開檔案更新；僅唯讀核對，不重送部署\',flush=True);time.sleep(5)\n return postcheck(out)\n'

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
 tree=w.git(repo,'write-tree',env=env);commit=w.git(repo,'commit-tree',tree,'-p',PLAYER_BASE,env=env,data=b'Publish Christmas festival, configurable rewards and decorations\n')
 if sorted(w.git(repo,'diff','--name-only',PLAYER_BASE,commit).splitlines())!=sorted(PLAYER_FILES):raise Stop('PLAYER_PUBLICATION_SCOPE_MISMATCH')
 w.git(repo,'update-ref','refs/nexus-prepared/christmas-festival-'+commit,commit)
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
 print('台灣兩個Functions及營運中心後檢通過；發布聖誕季玩家介面及飾品',flush=True)
 w.git(Path(p['repo']),'push',REMOTE,p['publicationCommit']+':refs/heads/main')
 if main_ref(w)!=p['publicationCommit']:raise Stop('PLAYER_PUSH_READBACK_NOT_VERIFIED_POSTCHECK_ONLY')

def source_contract(out,repo,w,prefix,archive):
 node=shutil.which('node');fallback=Path.home()/'.nexus-test-tools/node_modules/node/bin/node'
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
 suites=['christmas-event.test.cjs'] if prefix.endswith('gameOpsFarmTransaction') else ['christmas-admin.test.cjs']
 for name in suites+['memory-db.cjs']:(tests/name).write_bytes(w.run(['git','-C',str(repo),'show',COMMIT+':game-admin/tests/'+name]))
 env=os.environ.copy();env['CHRISTMAS_FUNCTIONS']=str(functions)
 for name in SPEC['targetFiles'][prefix.rsplit('-',1)[-1]]:
  w.run([node,'--check',str(functions/name)])
 result=subprocess.run([node,'--test',*[str(tests/n) for n in suites]],capture_output=True,text=True,env=env)
 w.save(folder/'test-result.json',{'exitCode':result.returncode,'stdout':result.stdout,'stderr':result.stderr,'productionReads':False,'productionWrites':False})
 if result.returncode:raise Stop('LIVE_SOURCE_CONTRACT_FAILED:'+prefix+':'+str(folder/'test-result.json'))
 print('既有來源增量套用與對應入口離線測試通過：'+prefix,flush=True)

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
 w.save(out/'summary.json',{'status':'CHRISTMAS_PREPARED_NOT_EXECUTED','planHash':w.digest(plan),'functions':len(TARGETS),'publicationCommit':player,'playerFiles':list(PLAYER_FILES),'changedSourceFilesByFunction':{n:files+list(SPEC['newFiles']) for n,files in SPEC['targetFiles'].items()},'existingFeatureGatesPreserved':True,'frontendPublished':False,'existingMerchantEnabled':bool((control['documents'].get('ops_game_config/merchant-orders') or {}).get('fields',{}).get('enabled',{}).get('booleanValue',False)),'merchantConfigWrites':False,'output':str(out)})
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
   request=urllib.request.Request('https://duncanyen.github.io/kids-checkin/'+rel+'?christmas_festival='+COMMIT+'&at='+str(time.time_ns()),headers={'Cache-Control':'no-cache','Accept-Encoding':'identity'})
   with opener.open(request,timeout=30) as r:data=r.read(4*1024*1024+1)
   rows.append({'path':rel,'matches':len(data)<=4*1024*1024 and sha(data)==h})
  except Exception:rows.append({'path':rel,'matches':False})
 return rows

def execute(out,postcheck_only=False):
 p,w=bindings(out);cloud=cloud_client(w)
 if postcheck_only:return postcheck(out,p,w,cloud)
 if os.environ.get('NEXUS_CHRISTMAS_APPROVAL')!='APPROVE_CHRISTMAS_TWO_TAIWAN_FUNCTIONS_ADMIN_THEN_PLAYER_FILES':raise Stop('EXACT_OPERATION_APPROVAL_REQUIRED')
 if time.time()-p['createdAt']>86400:raise Stop('PLAN_EXPIRED_READ_ONLY_REVIEW_REQUIRED')

 admin_validate(out);rows=cloud.inventory()
 if protected(rows,w)!=p['protected'] or set(rows)!=(set(p['protected'])|{w.identity(*x) for x in TARGETS}) or cloud.hosting()!=p['hosting'] or controls(cloud,w)!=p['controls'] or main_ref(w)!=p['main']:raise Stop('PROTECTED_BASELINE_CHANGED')
 for x in p['targets']:
  current=rows.get(w.identity(x['region'],x['function']),{});target(current,x['region'],x['function'],w)
  if w.digest(w.canonical(current))!=x['metadataHash'] or w.policy(current)!=x['policyHash']:raise Stop('TARGET_CHANGED_SINCE_PREPARATION')
 w.reserve(Path.home()/'.nexus-christmas-festival-v1-attempt.json',{'output':str(out),'planHash':w.digest(p),'automaticRetry':False})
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
 path=out/'merchant-hosting-helper.py';expected=HOSTING_SOURCE.replace('__CHRISTMAS_CANDIDATE__',COMMIT).encode()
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
 if not a.postcheck and (Path.home()/'.nexus-christmas-festival-v1-attempt.json').exists():raise Stop('PRIOR_CHRISTMAS_ATTEMPT_POSTCHECK_ONLY')
 if a.prepare:prepare(out,a.repo)
 else:
  if not execute(out,a.postcheck):raise SystemExit(2)

def controls(cloud,w):
 names=['ops_refinement_release/current','ops_game_config/refining','ops_game_config/refinement-stones','ops_game_config/refinement-reset','ops_game_config/combat','ops_game_config/cards','ops_game_config/chests','ops_game_config/encounters','ops_game_config/merchant-orders','ops_game_config/christmas-event']
 docs={name:read_control(cloud,'https://firestore.googleapis.com/v1/projects/'+PROJECT+'/databases/(default)/documents/'+name,optional=i>=5) for i,name in enumerate(names)}
 return {'documents':docs,'projectIamHash':project_policy(w),'firestoreRules':rules_evidence(cloud)}

def postcheck(out,p,w,cloud):
 checks,scope,_=backend_checks(out,p,w,cloud);hosting=admin_postcheck(out);unchanged=controls(cloud,w)==p['controls'];published=main_ref(w)==p['publicationCommit'];artifacts=public_check(w) if published else []
 passed=all(x['verified'] for x in checks) and scope and hosting and unchanged and published and len(artifacts)==len(PLAYER_FILES) and all(x['matches'] for x in artifacts)
 report={'status':'CHRISTMAS_RELEASE_VERIFIED' if passed else 'CHRISTMAS_POSTCHECK_REQUIRED_NO_REDEPLOY','functionsVerified':sum(x['verified'] for x in checks),'checks':checks,'otherFunctionsUnchanged':scope,'adminHostingVerified':hosting,'controlsAndProjectIamUnchanged':unchanged,'mainPublished':published,'publicationCommit':p['publicationCommit'],'publicArtifactsVerified':published and len(artifacts)==len(PLAYER_FILES) and all(x['matches'] for x in artifacts),'publicArtifacts':artifacts,'playerDataWritesByTool':False,'automaticRetry':False,'automaticRollback':False,'christmasRules':{'resetHourTaipei':6,'classicTree':120,'snowman':150,'deluxeTree':270,'finalChest':330,'settingsEditableInAdmin':True},'existingConfigurationsUnchanged':unchanged,'existingMerchantEnabled':bool((p['controls']['documents'].get('ops_game_config/merchant-orders') or {}).get('fields',{}).get('enabled',{}).get('booleanValue',False)),'christmasActivation':'ENABLE_VIA_OPERATIONS_CENTER_AFTER_RELEASE','featureActivationByTool':False,'christmasEnabled':bool((p['controls']['documents'].get('ops_game_config/christmas-event') or {}).get('fields',{}).get('enabled',{}).get('booleanValue',False)),'verification':SPEC['verification'],'manualBrowserAcceptance':'PENDING','output':str(out)}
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
