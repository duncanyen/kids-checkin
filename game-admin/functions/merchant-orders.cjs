/** Daily merchant orders. All reads finish before the returned commit is called. */
const D=require('./domain.cjs'),Chests=require('./chests.cjs'),crypto=require('node:crypto');
const Bonus=require('./merchant-chest-bonus.cjs');
const CONFIG='ops_game_config/merchant-orders';
const load=()=>Promise.all([import('./game/merchant-core.js'),import('./game/poultry.js')]);
const scope=a=>D.hash(JSON.stringify([a.uid,a.groupId,a.accountId]));
const count=v=>Number.isSafeInteger(v)&&v>=0?v:0;
async function validateConfig(value){
 if(typeof value?.enabled!=='boolean')D.fail('invalid-argument','商人開關格式不正確');
 const chestCount=D.integer(value.chestCount,0,5);
 const chest=await Chests.validate({...value.chest,dropRate:chestCount?100:0});
 return {enabled:value.enabled,chestCount,chest,bonus:Bonus.validate(value.bonus)};
}
async function config(db,t){const s=await (t?t.get(db.doc(CONFIG)):db.doc(CONFIG).get());const v=s.data();return v?{...await validateConfig(v),revision:count(v.revision)}:{enabled:false,chestCount:0,chest:{dropRate:0,coins:{enabled:false,min:0,max:0},items:[]},revision:0,bonus:Bonus.validate()};}
async function prepare({db,t,actor,farm,stamp,action,p={},session,stoneRewards=null}){
 const [M,P]=await load(),day=M.merchantDay(stamp),ref=db.doc(`ops_farm_merchant_orders/${scope(actor)}/days/${day}`),snap=await t.get(ref);
 let order=snap.data(),patch={},write=()=>{};
 if(action!=='getMerchantOrder'&&p.day!==day)D.fail('failed-precondition','商人任務已換日，請重新查看今日任務');
 if(farm.weaponMigrationState==='staging')D.fail('failed-precondition','武器移轉中，請稍後再找商人');
 if(!order){
  if(action!=='getMerchantOrder')D.fail('failed-precondition','請先查看今日商人任務');
  const c=await config(db,t),breeds=M.ownedMerchantBreeds(farm,stamp).filter(b=>P.BREEDS[b]);
  if(!c.enabled||breeds.length<3)return {patch,result:{order:null},commit:write};
  const selected=breeds.sort((a,b)=>D.hash(scope(actor)+day+a).localeCompare(D.hash(scope(actor)+day+b))).slice(0,3);
  // Old cached clients need a refresh before a new quote; existing orders above remain usable.
  if(p.quoteProtocol!==2)D.fail('failed-precondition','小商人已更新，請重新進入村落再接新任務');
  const multiplier=2;
  const requirements=selected.map(breed=>{const b=P.BREEDS[breed];return {breed,eggKey:b.eggKey,name:b.eggName,icon:b.eggIcon,quantity:crypto.randomInt(2,6),unitPrice:b.eggPrice};});
  const coins=requirements.reduce((n,r)=>n+r.unitPrice*r.quantity*multiplier,0);
  if(!Number.isSafeInteger(coins)||coins<=0)D.fail('failed-precondition','雞蛋收購價格未確認');
  order={day,merchantId:M.merchantAt(stamp).id,status:'offered',priceMultiplier:multiplier,requirements,coins,chestCount:c.chestCount,chest:c.chest,configRevision:c.revision,createdAt:stamp,expiresAt:M.merchantExpires(stamp)};
  write=()=>t.create(ref,order);
 }
 if(stamp>=order.expiresAt)D.fail('failed-precondition','商人任務已過期，請重新查看');
 if(action==='acceptMerchantOrder'||action==='deliverMerchantOrder'){
  if(session?.targetGroupId!==actor.groupId||session?.targetAccountId!==actor.accountId)D.fail('failed-precondition','請回到自家村落再與商人交易');
 }
 if(action==='acceptMerchantOrder'&&order.status==='offered'){
  if(M.ownedMerchantBreeds(farm,stamp).filter(b=>P.BREEDS[b]).length<3)D.fail('failed-precondition','請先擁有三種不同的雞，再來找我吧！');
  order={...order,status:'accepted',acceptedAt:stamp,eligibleEggs:{},homeEggs:{},stolenEggs:{}};patch={'farm.merchantOrderDay':day,'farm.merchantOrderStatus':'accepted','farm.merchantOrderEligibleEggs':{}};write=()=>t.set(ref,order);
 }
 if(action==='deliverMerchantOrder'){
  if(order.status==='offered')D.fail('failed-precondition','請先接受今日任務');
  if(order.status==='accepted'){
   if(order.requirements.some(r=>!Number.isSafeInteger(farm[r.eggKey])||farm[r.eggKey]<r.quantity||count(order.eligibleEggs?.[r.eggKey])<r.quantity))D.fail('failed-precondition',M.MERCHANT_DIALOGUE.short);
   if(farm.chestCount!==undefined&&!Number.isSafeInteger(farm.chestCount)||farm.chestCount<0||!Number.isSafeInteger(farm.coins)||!Number.isSafeInteger(farm.coins+order.coins)||!Number.isSafeInteger(count(farm.chestCount)+order.chestCount))D.fail('failed-precondition','農場資產數值異常');
   const bonusConfig=order.chestCount?await config(db,t):null;
   const captured=bonusConfig?await Bonus.capture({db,t,actor,stamp,config:bonusConfig.bonus,stoneRewards}):null;
   const bonusSnapshot=captured?{...captured,configRevision:bonusConfig.revision}:null;
   const boxes=Array.from({length:order.chestCount},(_,i)=>{const id=D.hash(scope(actor)+':'+day+':'+i);return db.doc(Chests.ownerPath(actor)+'/'+id);});
   const existing=await Promise.all(boxes.map(r=>t.get(r)));
   if(existing.some(s=>s.exists))D.fail('failed-precondition','商人寶箱收據需要核對，未重複發放');
   const eligibleEggs={...order.eligibleEggs};
   for(const r of order.requirements){patch['farm.'+r.eggKey]=farm[r.eggKey]-r.quantity;eligibleEggs[r.eggKey]-=r.quantity;}
   patch['farm.merchantOrderEligibleEggs']=eligibleEggs;
   patch['farm.coins']=farm.coins+order.coins;patch['farm.chestCount']=count(farm.chestCount)+order.chestCount;
   patch['farm.merchantOrderDay']=day;patch['farm.merchantOrderStatus']='completed';
   order={...order,eligibleEggs,status:'completed',completedAt:stamp,boxIds:boxes.map(r=>r.id)};
   write=()=>{t.set(ref,order);for(const r of boxes)t.create(r,{id:r.id,uid:actor.uid,groupId:actor.groupId,accountId:actor.accountId,monster:'merchant',source:'merchant-order',merchantId:order.merchantId,orderDay:day,droppedAt:stamp,configRevision:order.configRevision,status:bonusSnapshot?Bonus.UNOPENED:'unopened',snapshot:order.chest,...(bonusSnapshot?{merchantBonus:Bonus.forBox(bonusSnapshot,stamp)}:{})});};
  }
 }
 // Do not disclose chest contents or private reward snapshots to the client.
 const {chest,bonusSnapshot,...publicOrder}=order;
 return {patch,result:{order:publicOrder},commit:write};
}
/** Track only server-confirmed gains, and clamp eligible stock when eggs are spent.
 * Old/unqualified stock is spent first. No extra read for unrelated actions or gains.
 * The private order and farm projection commit with the original economic transaction.
 */
async function trackEggs({db,t,actor,farm,patch,stamp,action,source}){
 if(['acceptMerchantOrder','deliverMerchantOrder'].includes(action)||farm.merchantOrderStatus!=='accepted')return null;
 const [M,P]=await load(),day=M.merchantDay(stamp);
 if(farm.merchantOrderDay!==day)return null;
 const changes=Object.values(P.BREEDS).map(b=>b.eggKey).filter(key=>Object.hasOwn(patch,'farm.'+key));
 if(!changes.some(key=>patch['farm.'+key]<count(farm[key])||source&&patch['farm.'+key]>count(farm[key])))return null;
 const ref=db.doc(`ops_farm_merchant_orders/${scope(actor)}/days/${day}`),order=(await t.get(ref)).data();
 if(order?.status!=='accepted'||stamp<order.acceptedAt||stamp>=order.expiresAt)return null;
 const eligibleEggs={...order.eligibleEggs},homeEggs={...order.homeEggs},stolenEggs={...order.stolenEggs};let changed=false;
 for(const r of order.requirements){
  const key=r.eggKey;if(!changes.includes(key))continue;
  const next=patch['farm.'+key],previous=count(farm[key]);
  if(!Number.isSafeInteger(next)||next<0)D.fail('failed-precondition','雞蛋庫存數值異常');
  const delta=next-previous,earned=source&&delta>0?delta:0,old=count(eligibleEggs[key]);
  const balance=Math.min(next,Math.min(previous,old)+earned);
  if(earned){const totals=source==='home'?homeEggs:stolenEggs;totals[key]=count(totals[key])+earned;if(!Number.isSafeInteger(totals[key]))D.fail('failed-precondition','任務雞蛋數值異常');}
  if(balance!==old||earned){eligibleEggs[key]=balance;changed=true;}
 }
 if(!changed)return null;
 patch['farm.merchantOrderEligibleEggs']=eligibleEggs;
 return()=>t.set(ref,{...order,eligibleEggs,homeEggs,stolenEggs,progressUpdatedAt:stamp});
}
module.exports={CONFIG,config,validateConfig,prepare,trackEggs};
