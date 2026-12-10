/** Internal transactional card grants/adjustments; no callable or client write path. */
const D=require('./domain.cjs'),Cards=require('./cards.cjs');
const catalog=()=>import('./game/card-catalog.js');
async function validate(rewards){
 const m=await catalog();
 for(const r of rewards.filter(r=>r.kind==='card')){
  if(!Object.hasOwn(m.CARD_TYPES,r.cardId))D.fail('invalid-argument','未知圖鑑卡');
  D.integer(r.tier,0,m.CARD_RARITIES.length-1);D.integer(r.amount,1,1000);
 }
}
async function prepare({db,t,actor,farm,stamp,rewards=[],set}){
 const m=await catalog(),current=await Cards.state(t,db,actor),next=structuredClone(current);
 if(set){
  if(!Object.hasOwn(m.CARD_TYPES,set.cardId))D.fail('invalid-argument','未知圖鑑卡');
  if(D.integer(set.expectedRevision,0,Number.MAX_SAFE_INTEGER-1)!==current.revision)D.fail('failed-precondition','圖鑑卡已變動，請重新讀取後再修改');
  if(!Array.isArray(set.counts)||set.counts.length!==m.CARD_RARITIES.length)D.fail('invalid-argument','請提供各階級完整數量');
  next.cards[set.cardId]=set.counts.map(n=>D.integer(n,0,Cards.MAX_COPIES));
 }else{
  await validate(rewards);
  for(const r of rewards.filter(r=>r.kind==='card'))next.cards[r.cardId][r.tier]+=r.amount;
 }
 if(Object.values(next.cards).some(counts=>counts.some(n=>!Number.isSafeInteger(n)||n>Cards.MAX_COPIES)))D.fail('resource-exhausted','圖鑑卡數量已達上限，操作未執行');
 for(const [id,counts]of Object.entries(next.cards))for(let tier=0;tier<counts.length;tier++)if(counts[tier]>0)next.unlocked[id][tier]=true;
 const beforeEffects=m.cardEffects(current.cards),afterEffects=m.cardEffects(next.cards),P=await import('./game/poultry.js');
 const changed=D.fingerprint(beforeEffects)!==D.fingerprint(afterEffects);
 const patch={...(changed?P.changeProductionSpeed({...farm,cardProductionSpeedBp:beforeEffects.productionSpeedBp,cardDirtReductionBp:beforeEffects.dirtReductionBp},afterEffects.productionSpeedBp,stamp):{}),'farm.cardProductionSpeedBp':afterEffects.productionSpeedBp,'farm.cardDirtReductionBp':afterEffects.dirtReductionBp};
 next.revision++;next.updatedAt=stamp;
 return{before:current,result:{...next,effects:afterEffects},patch,commit:()=>t.set(db.doc(Cards.ownerPath(actor)),next)};
}
async function grant(options){
 const rewards=options.rewards.filter(r=>r.kind==='card');
 if(!rewards.length)return{patch:{},commit:()=>{},result:null};
 return prepare({...options,rewards});
}
async function rewardCatalog(){const m=await catalog();return{cards:Object.values(m.CARD_TYPES).map(v=>({key:v.id,name:v.name,enabled:true})),cardRarities:m.CARD_RARITIES.map((v,tier)=>({tier,name:v.name}))};}
module.exports={validate,prepare,grant,rewardCatalog};
