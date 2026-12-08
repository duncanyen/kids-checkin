/** Server-owned card counts and rewards. No player-selected outcomes or client card writes. */
const D=require('./domain.cjs'),crypto=require('node:crypto');
const CONFIG_PATH='ops_game_config/cards';
const ownerPath=actor=>'ops_farm_cards/'+D.hash(JSON.stringify([actor.uid,actor.groupId,actor.accountId]));
let model;const catalog=()=>model||=import('./game/card-catalog.js');
const DEFAULTS=Object.freeze({enabled:false,drops:{harvest_hen:{chanceBp:500,tierWeights:[9000,900,100,0,0]}}});
const MAX_COPIES=1000000000;
async function validateConfig(value,{snapshot=false}={}){
 const {CARD_TYPES}=await catalog();
 if(!value||typeof value.enabled!=='boolean'||!value.drops||typeof value.drops!=='object'||Array.isArray(value.drops)||Object.keys(value.drops).some(id=>!CARD_TYPES[id]))D.fail('invalid-argument','圖鑑卡設定格式不正確');
 const selection=value.selection??'independent';if(!['independent','shared'].includes(selection))D.fail('invalid-argument','圖鑑抽選模式無效');
 const drops={};
 for(const id of snapshot?Object.keys(value.drops):Object.keys(CARD_TYPES)){
  // Adding a new card never adds it to old snapshots or silently enables it in saved settings.
  const row=value.drops[id]||{chanceBp:0,tierWeights:[10000,0,0,0,0]};
  const chanceBp=D.integer(row.chanceBp,0,10000),weights=row.tierWeights;
  if(!Array.isArray(weights)||weights.length!==5)D.fail('invalid-argument','卡片階級權重須有五項');
  const tierWeights=weights.map(n=>D.integer(n,0,10000));
  if(tierWeights.reduce((a,b)=>a+b,0)!==10000||tierWeights[3]||tierWeights[4])D.fail('invalid-argument','階級占比須合計 100%，白金及鑽石僅能合成');
  drops[id]={chanceBp,tierWeights};
 }
 if(selection==='shared'&&Object.values(drops).reduce((sum,row)=>sum+row.chanceBp,0)>10000)D.fail('invalid-argument','共用卡池總機率不得超過100%');
 return{enabled:value.enabled,selection,drops};
}
async function config(db,t){const snap=await t.get(db.doc(CONFIG_PATH)),raw=snap.data();return{...await validateConfig(raw||DEFAULTS),revision:D.integer(raw?.revision??0,0,Number.MAX_SAFE_INTEGER-1)};}
async function dropSnapshot(db,t){const settings=await config(db,t);return settings.enabled?{schema:settings.selection==='shared'?2:1,catalogVersion:1,configRevision:settings.revision,drops:settings.drops}:null;}
async function randomRolls(boxes,randomInt=crypto.randomInt){
 if(!boxes)return[];
 const {CARD_TYPES}=await catalog(),size=Object.keys(CARD_TYPES).length;
 if(size>32)D.fail('failed-precondition','圖鑑目錄超出單箱安全上限');
 return Array.from({length:boxes},()=>Array.from({length:size},()=>[randomInt(10000),randomInt(10000)]));
}
async function draw(snapshot,rolls){
 if(!snapshot)return[];
 if(![1,2].includes(snapshot.schema)||snapshot.catalogVersion!==1)D.fail('failed-precondition','寶箱圖鑑獎勵版本不支援');
 const settings=await validateConfig({enabled:true,selection:snapshot.schema===2?'shared':'independent',drops:snapshot.drops},{snapshot:true}),rewards=[];
 for(const [index,[id,row]]of Object.entries(settings.drops).entries()){
  const pair=rolls?.[snapshot.schema===2?0:index];if(!Array.isArray(pair)||pair.length!==2||pair.some(n=>!Number.isInteger(n)||n<0||n>=10000))D.fail('internal','圖鑑卡亂數格式無效');
  const lower=snapshot.schema===2?Object.values(settings.drops).slice(0,index).reduce((sum,r)=>sum+r.chanceBp,0):0;
  if(pair[0]<lower||pair[0]>=lower+row.chanceBp)continue;
  let ticket=pair[1],tier=0;for(;tier<4;tier++){if(ticket<row.tierWeights[tier])break;ticket-=row.tierWeights[tier];}
  rewards.push({cardId:id,tier,quantity:1});
 }
 return rewards;
}
async function state(t,db,actor){
 const raw=(await t.get(db.doc(ownerPath(actor)))).data(),{CARD_TYPES}=await catalog();
 if(raw&&(raw.uid!==actor.uid||raw.groupId!==actor.groupId||raw.accountId!==actor.accountId||raw.schema!==1||raw.catalogVersion!==undefined&&raw.catalogVersion!==1))D.fail('failed-precondition','圖鑑卡歸屬或版本異常');
 if(raw&&(!raw.cards||typeof raw.cards!=='object'||Array.isArray(raw.cards)))D.fail('failed-precondition','圖鑑卡持有紀錄格式異常');
 const cards={},unlocked={};
 for(const id of Object.keys(CARD_TYPES)){
  const counts=raw&&Object.hasOwn(raw.cards,id)?raw.cards[id]:[0,0,0,0,0];
  if(!Array.isArray(counts)||counts.length!==5)D.fail('failed-precondition','圖鑑卡持有數量異常');
  cards[id]=counts.map(n=>D.integer(n,0,MAX_COPIES));
  unlocked[id]=Array.from({length:5},(_,i)=>!!raw?.unlocked?.[id]?.[i]||counts[i]>0);
 }
 if(raw?.cards&&Object.keys(raw.cards).some(id=>!CARD_TYPES[id]))D.fail('failed-precondition','圖鑑目錄版本過舊，請更新服務');
 return{schema:1,catalogVersion:1,uid:actor.uid,groupId:actor.groupId,accountId:actor.accountId,cards,unlocked,revision:D.integer(raw?.revision??0,0,Number.MAX_SAFE_INTEGER-1)};
}
async function trustedFarm(t,db,actor,farm){
 if(!farm||typeof farm!=='object')return farm;
 const current=await state(t,db,actor),{cardEffects}=await catalog(),effects=cardEffects(current.cards),rate=effects.productionSpeedBp,dirt=effects.dirtReductionBp;
 // The farm projection is only for display. Every server transaction reads canonical counts.
 if(!rate&&!dirt&&!Object.hasOwn(farm,'cardProductionSpeedBp')&&!Object.hasOwn(farm,'cardDirtReductionBp'))return farm;
 return{...farm,cardProductionSpeedBp:rate,cardDirtReductionBp:dirt};
}
async function list(t,db,actor){const current=await state(t,db,actor),m=await catalog(),settings=await config(db,t);return{...current,catalogVersion:1,types:Object.values(m.CARD_TYPES),rarities:m.CARD_RARITIES,effects:m.cardEffects(current.cards),dropConfig:settings};}
async function change({db,t,actor,farm,stamp,rewards,merge}){
 const current=await state(t,db,actor),m=await catalog(),next=structuredClone(current),oldEffects=m.cardEffects(current.cards),oldRate=oldEffects.productionSpeedBp;
 if(merge){
  const type=m.CARD_TYPES[merge.cardId];if(!type)D.fail('invalid-argument','未知圖鑑卡');
  const tier=D.integer(merge.tier,0,3),revision=D.integer(merge.expectedRevision,0,Number.MAX_SAFE_INTEGER);
  if(revision!==current.revision)D.fail('failed-precondition','圖鑑卡已更新，請重新讀取後再合成');
  const cost=m.CARD_RARITIES[tier].mergeCost;
  if(next.cards[type.id][tier]<cost)D.fail('failed-precondition','合成素材不足，卡片未消耗');
  next.cards[type.id][tier]-=cost;next.cards[type.id][tier+1]++;next.unlocked[type.id][tier+1]=true;
 }else{
  for(const reward of rewards||[]){
   if(!m.CARD_TYPES[reward.cardId])D.fail('failed-precondition','卡片獎勵種類異常');
   const tier=D.integer(reward.tier,0,2),quantity=D.integer(reward.quantity,1,20);
   next.cards[reward.cardId][tier]+=quantity;next.unlocked[reward.cardId][tier]=true;
  }
 }
 if(Object.values(next.cards).some(counts=>counts.some(n=>!Number.isSafeInteger(n)||n>MAX_COPIES)))D.fail('resource-exhausted','圖鑑卡數量已達上限，未消耗素材或寶箱');
 const newEffects=m.cardEffects(next.cards),newRate=newEffects.productionSpeedBp,P=await import('./game/poultry.js');
 const patch=oldRate===newRate&&oldEffects.dirtReductionBp===newEffects.dirtReductionBp?{}:{...P.changeProductionSpeed({...farm,cardProductionSpeedBp:oldRate,cardDirtReductionBp:oldEffects.dirtReductionBp},newRate,stamp),'farm.cardDirtReductionBp':newEffects.dirtReductionBp};
 next.revision++;next.updatedAt=stamp;
 return{patch,result:{...next,effects:m.cardEffects(next.cards)},commit:()=>{const saved=structuredClone(next);if(saved.cards.clean_hen?.every(n=>n===0)&&!saved.unlocked.clean_hen?.some(Boolean)){delete saved.cards.clean_hen;delete saved.unlocked.clean_hen;}t.set(db.doc(ownerPath(actor)),saved);}};
}
async function adminRead(db){return db.runTransaction(async t=>{const settings=await config(db,t),m=await catalog();return{...settings,types:Object.values(m.CARD_TYPES),rarities:m.CARD_RARITIES};});}
async function adminSave({db,uid,payload,requestId,stamp}){
 const expected=D.integer(payload.expectedRevision,0,Number.MAX_SAFE_INTEGER-1),reason=D.text(payload.reason,500),value=await validateConfig(payload.config);
 if(!reason.trim())D.fail('invalid-argument','請填寫設定原因');
 return db.runTransaction(async t=>{
  const receipt=db.doc('ops_card_config_requests/'+D.hash(uid+':'+requestId)),prior=await t.get(receipt),fingerprint=D.fingerprint(payload);
  if(prior.exists){if(prior.data().fingerprint!==fingerprint)D.fail('already-exists','設定請求編號已用於其他內容');return{...prior.data().response,replayed:true};}
  const before=await config(db,t);if(before.revision!==expected)D.fail('failed-precondition','圖鑑設定版本已變更，請重新讀取');
  const after={...value,revision:expected+1,updatedAt:stamp,updatedBy:uid},response={revision:after.revision};
  t.set(db.doc(CONFIG_PATH),after);t.create(receipt,{fingerprint,response,createdAt:stamp});t.create(db.doc('ops_audit/cards-'+D.hash(uid+':'+requestId)),{action:'saveCardConfig',adminUid:uid,createdAt:stamp,before,after,reason,requestId,result:'success'});return response;
 });
}
module.exports={ownerPath,DEFAULTS,MAX_COPIES,validateConfig,config,dropSnapshot,randomRolls,draw,state,trustedFarm,list,change,adminRead,adminSave};
