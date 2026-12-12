/** Seasonal progress/claims share the canonical farm transaction. No client-supplied progress or outcomes. */
const D=require('./domain.cjs'),Chests=require('./chests.cjs');
const CONFIG='ops_game_config/christmas-event',DAY=86400000;
const load=()=>import('./game/christmas-core.js');
const scope=a=>D.hash(JSON.stringify([a.uid,a.groupId,a.accountId]));
const statePath=(a,id)=>`ops_farm_christmas/${scope(a)}/seasons/${id}`;
const decorPath=a=>`ops_farm_decorations/${scope(a)}`;
const count=v=>Number.isSafeInteger(v)&&v>=0?v:0;
async function defaults(){const C=await load();return{schema:1,eventId:C.CHRISTMAS_ID,title:'咕咕暖心聖誕季',enabled:false,startsAt:C.CHRISTMAS_TIME.start,endsAt:C.CHRISTMAS_TIME.end,claimUntil:C.CHRISTMAS_TIME.end+3*DAY,milestones:C.CHRISTMAS_REWARDS.map(r=>({id:r.id,stars:r.stars})),chest:{dropRate:100,coins:{enabled:true,min:80,max:160},items:[]},revision:0};}
async function validate(raw){const C=await load();if(raw?.eventId!==C.CHRISTMAS_ID||typeof raw.enabled!=='boolean')D.fail('invalid-argument','聖誕季識別或開關格式不正確');
 const startsAt=D.integer(raw.startsAt,0,8640000000000000),endsAt=D.integer(raw.endsAt,0,8640000000000000),claimUntil=D.integer(raw.claimUntil,0,8640000000000000);
 if(endsAt<=startsAt||endsAt-startsAt>366*DAY||claimUntil<endsAt||claimUntil-endsAt>30*DAY)D.fail('invalid-argument','活動結束須晚於開始；領獎期限須介於結束後 0～30 天');
 if(!Array.isArray(raw.milestones)||raw.milestones.length!==C.CHRISTMAS_REWARDS.length)D.fail('invalid-argument','累積獎勵不完整');
 let last=-1;const milestones=C.CHRISTMAS_REWARDS.map((base,i)=>{const r=raw.milestones[i];if(r?.id!==base.id)D.fail('invalid-argument','獎勵識別不可變更');const stars=D.integer(r.stars,0,100000);if(i===0&&stars!==0||i>0&&stars<=last)D.fail('invalid-argument','星光門檻須依序遞增，首次參與為 0');last=stars;return{id:base.id,stars};});
 const chest=await Chests.validate({...raw.chest,dropRate:100});if(chest.items.length){const products=await Chests.catalog();for(const row of chest.items){const item=products.find(p=>p.id===row.itemId);if(item?.kind!=='stock'||!item.inventoryKey||item.inventoryKey==='refinementStones')D.fail('invalid-argument','活動寶箱第一版僅支援金幣與既有一般消耗／庫存物品，武器、雞隻、圖鑑與精煉材料需另行審查');}}
 return{schema:1,eventId:C.CHRISTMAS_ID,title:D.text(raw.title||'咕咕暖心聖誕季',40),enabled:raw.enabled,startsAt,endsAt,claimUntil,milestones,chest};
}
async function config(db,t){const r=(await(t?t.get(db.doc(CONFIG)):db.doc(CONFIG).get())).data();return r?{...await validate(r),revision:count(r.revision)}:defaults();}
function seed(stamp){return{schema:1,joinedAt:stamp,stars:0,days:{},claimed:{},totalTasks:0,blessDays:[],bonuses:{}};}
function dayRow(s,key){return s.days[key]||=( {progress:{},completed:[],blessTargets:[],chestClaimed:false} );}
function addBonuses(s){if(s.totalTasks>=10&&!s.bonuses.tasks10){s.bonuses.tasks10=true;s.stars+=20;}if(s.blessDays.length>=3&&!s.bonuses.bless3){s.bonuses.bless3=true;s.stars+=20;}if(s.decorated&&!s.bonuses.decorate){s.bonuses.decorate=true;s.stars+=20;}}
function progress(s,C,key,kind,target){const task=C.CHRISTMAS_TASKS.find(r=>r.id===kind);if(!task)return;const day=dayRow(s,key);if(kind==='bless'){if(day.blessTargets.includes(target)||day.blessTargets.length>=2)return;day.blessTargets.push(target);if(!s.blessDays.includes(key))s.blessDays.push(key);}
 day.progress[kind]=Math.min(task.target,count(day.progress[kind])+1);if(day.progress[kind]>=task.target&&!day.completed.includes(kind)&&day.completed.length<3){day.completed.push(kind);s.stars+=10;s.totalTasks++;}addBonuses(s);
}
function view(s,c,C,stamp,decor){const today=C.christmasDay(stamp),d=s?.days?.[today]||{progress:{},completed:[],chestClaimed:false};return{config:{eventId:c.eventId,title:c.title,enabled:c.enabled,startsAt:c.startsAt,endsAt:c.endsAt,claimUntil:c.claimUntil,revision:c.revision},phase:C.christmasPhase(c,stamp),day:today,nextResetAt:C.christmasReset(stamp),stars:s?.stars||0,joined:!!s,tasks:C.CHRISTMAS_TASKS.map(r=>({...r,progress:count(d.progress[r.id]),rewarded:d.completed.includes(r.id)})),completed:d.completed.length,dailyStars:d.completed.length*10,rewards:C.CHRISTMAS_REWARDS.map((r,i)=>({...r,stars:c.milestones[i].stars,claimed:!!s?.claimed[r.id]})),pendingDaily:Object.entries(s?.days||{}).filter(([,r])=>r.completed.length>=3&&!r.chestClaimed).map(([day])=>day).sort(),bonuses:{tasks:Math.min(10,s?.totalTasks||0),blessDays:Math.min(3,s?.blessDays?.length||0),decorated:!!s?.decorated,...s?.bonuses},decorations:decor||{owned:{},slots:{},fixed:{},placements:{}}};}
async function awardBoxes({db,t,actor,farm,patch,settings,stamp,key,quantity}){const refs=Array.from({length:quantity},(_,i)=>db.doc(Chests.ownerPath(actor)+'/'+D.hash('christmas:'+scope(actor)+':'+key+':'+i)));const old=await Promise.all(refs.map(r=>t.get(r)));if(old.some(r=>r.exists))D.fail('failed-precondition','活動寶箱收據需要核對，未重複發放');const chestCount=patch['farm.chestCount']??farm.chestCount??0;D.integer(chestCount,0,Number.MAX_SAFE_INTEGER-quantity);patch['farm.chestCount']=chestCount+quantity;return()=>{for(const ref of refs)t.create(ref,{id:ref.id,uid:actor.uid,groupId:actor.groupId,accountId:actor.accountId,monster:'christmas',source:'christmas-event',droppedAt:stamp,status:'unopened',configRevision:settings.revision,snapshot:structuredClone(settings.chest)});};}
async function prepare({db,t,actor,farm,stamp,action,p={},target=null}){
 const C=await load(),c=await config(db,t),ref=db.doc(statePath(actor,c.eventId)),dref=db.doc(decorPath(actor)),[ss,ds]=await Promise.all([t.get(ref),t.get(dref)]);let s=ss.data()||null,decor={owned:{},slots:{},fixed:{},placements:{},...ds.data()},patch={},boxWrite=null,dirty=false,decorDirty=false;
 const active=c.enabled&&stamp>=c.startsAt&&stamp<c.endsAt,claiming=c.enabled&&stamp>=c.startsAt&&stamp<c.claimUntil;
 if(p.eventId&&p.eventId!==c.eventId)D.fail('failed-precondition','活動已變更，請重新開啟');
 if(action==='getChristmasEvent'){if(active&&!s){s=seed(stamp);dirty=true;}}
 else if(action==='christmasBless'){
  if(!active)D.fail('failed-precondition','目前不在活動期間');if(!target?.allowed||target.groupId===actor.groupId&&target.accountId===actor.accountId)D.fail('permission-denied','請拜訪其他可進入的農莊送祝福');s||=seed(stamp);const before=JSON.stringify(s);progress(s,C,C.christmasDay(stamp),'bless',D.hash(JSON.stringify([target.groupId,target.accountId])));dirty=before!==JSON.stringify(s);
 }else if(action==='christmasClaim'){
  if(!claiming||!s)D.fail('failed-precondition','目前沒有可領取的活動獎勵');const id=D.text(p.rewardId,64);let quantity=0;
  if(id.startsWith('daily:')){const key=id.slice(6),day=s.days[key];if(!day||day.completed.length<3)D.fail('failed-precondition','尚未完成三個心願');if(!day.chestClaimed){day.chestClaimed=true;quantity=1;dirty=true;}}
  else{const i=C.CHRISTMAS_REWARDS.findIndex(r=>r.id===id);if(i<0)D.fail('invalid-argument','未知活動獎勵');const reward=C.CHRISTMAS_REWARDS[i];if(s.stars<c.milestones[i].stars)D.fail('failed-precondition','累積星光尚未達標');if(!s.claimed[id]){s.claimed[id]={at:stamp,revision:c.revision};dirty=true;quantity=reward.boxes||0;if(reward.item){decor.owned[reward.item]=decor.owned[reward.item]||{at:stamp,source:c.eventId};if(reward.item==='deluxe_tree')decor.owned.classic_tree||={at:stamp,source:c.eventId};decorDirty=true;}}}
  if(quantity)boxWrite=await awardBoxes({db,t,actor,farm,patch,settings:c,stamp,key:c.eventId+':'+id,quantity});
 }else if(action==='christmasDecorate'){
  const id=D.enumValue(p.item,Object.keys(C.CHRISTMAS_DECORATIONS)),item=C.CHRISTMAS_DECORATIONS[id];if(!decor.owned[id])D.fail('permission-denied','尚未擁有這件飾品');
  let placed=false;
  const remove=(itemId)=>{delete decor.placements[itemId];delete decor.fixed[itemId];for(const [slot,value]of Object.entries(decor.slots))if(value===itemId)delete decor.slots[slot];};
  if(Object.hasOwn(p,'placement')){
   let position=null;if(p.placement!==null){try{position=C.christmasPlacement(p.placement);}catch{D.fail('invalid-argument','飾品位置或大小不正確，請在底圖重新選擇');}}
   remove(id);if(position){if(item.kind)for(const [other,spec]of Object.entries(C.CHRISTMAS_DECORATIONS))if(spec.kind===item.kind)remove(other);decor.placements[id]=position;placed=true;}
  }else if(item.fixed){
   if(typeof p.visible!=='boolean')D.fail('invalid-argument','請確認顯示狀態');
   if(!p.visible)remove(id);else if(!decor.placements[id])decor.fixed[id]=true;placed=p.visible;
  }else{
   const slot=p.slot===null?null:D.enumValue(p.slot,Object.keys(C.CHRISTMAS_SLOTS));if(slot&&decor.slots[slot]&&C.CHRISTMAS_DECORATIONS[decor.slots[slot]].kind!==item.kind)D.fail('failed-precondition','該位置已放置其他飾品');
   for(const [other,spec]of Object.entries(C.CHRISTMAS_DECORATIONS))if(spec.kind===item.kind)remove(other);if(slot)decor.slots[slot]=id;placed=slot!==null;
  }
  decorDirty=true;if(active&&placed){s||=seed(stamp);s.decorated=true;addBonuses(s);dirty=true;}
 }else D.fail('invalid-argument','未知聖誕季操作');
 if(decorDirty){decor={...decor,revision:count(decor.revision)+1};patch['farm.seasonalDecorations']={slots:decor.slots,fixed:decor.fixed,placements:decor.placements};}
 const result=view(s,c,C,stamp,decor);return{patch,result,commit:()=>{if(dirty)t.set(ref,s);if(decorDirty)t.set(dref,decor);boxWrite?.();}};
}
/** Called only for server-produced outcomes before writes; the parent transaction receipt provides deduplication. */
async function track({db,t,actor,stamp,event,result,action}){
 const kinds=[];if(event?.type==='COLLECT_EGG_ACTION'&&event.collected>0)kinds.push('harvest');if(event?.type==='HELP_CLEAN_OTHER')kinds.push('clean');if(event?.type==='DEFEAT_MONSTER')kinds.push('battle');
 const steal=action==='stealEgg'?result:action==='visitEncounter'?result?.steal:null;if(steal?.success===true&&steal.totalEggs>0)kinds.push('theft');if(!kinds.length)return null;
 const C=await load(),c=await config(db,t);if(!c.enabled||stamp<c.startsAt||stamp>=c.endsAt)return null;const ref=db.doc(statePath(actor,c.eventId)),snap=await t.get(ref),s=snap.data()||seed(stamp),before=JSON.stringify(s);
 for(const kind of kinds)progress(s,C,C.christmasDay(stamp),kind);if(before===JSON.stringify(s))return null;const commit=()=>t.set(ref,s),v=view(s,c,C,stamp,null);commit.progress=Object.fromEntries(['stars','day','nextResetAt','tasks','completed','dailyStars','pendingDaily','bonuses','rewards'].map(k=>[k,v[k]]));return commit;
}
module.exports={CONFIG,load,defaults,validate,config,scope,statePath,decorPath,prepare,track};
