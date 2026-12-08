/** Shared, versioned definitions. New card kinds add a definition; inventory, UI and recipes are generic. */
export const CARD_CATALOG_VERSION=1;
export const CARD_RARITIES=Object.freeze([
 {id:'normal',name:'普卡',frame:'wood',mergeCost:3},
 {id:'silver',name:'銀卡',frame:'silver',mergeCost:3},
 {id:'gold',name:'金卡',frame:'gold',mergeCost:3},
 {id:'platinum',name:'白金卡',frame:'platinum',mergeCost:2},
 {id:'diamond',name:'鑽石卡',frame:'diamond',mergeCost:null}
].map(Object.freeze));
export const CARD_TYPES=Object.freeze({harvest_hen:Object.freeze({id:'harvest_hen',name:'豐收母雞卡',description:'溫暖雞舍裡的豐收祝福，讓母雞更快產蛋。',image:'assets/farm/cards/v1/harvest-hen.webp',effect:'productionSpeedBp',effectLabel:'產蛋速度',values:Object.freeze([100,200,300,500,1000])}),clean_hen:Object.freeze({id:'clean_hen',name:'愛乾淨母雞卡',description:'泡泡與星光守護雞舍，減少產蛋帶來的髒亂。',image:'assets/farm/cards/clean-v1/normal.webp',effect:'dirtReductionBp',effectLabel:'產蛋髒亂',values:Object.freeze([1000,1500,2000,2500,3000])})});
export const highestCardTier=counts=>{for(let i=4;i>=0;i--)if(counts?.[i]>0)return i;return -1;};
/** One best tier per kind, strongest effect per category; explicitly bounded for future cards. */
export function cardEffects(cards={}){
 const effects={productionSpeedBp:0,dirtReductionBp:0};
 for(const type of Object.values(CARD_TYPES)){
  const tier=highestCardTier(cards[type.id]);
  if(tier>=0)effects[type.effect]=Math.max(effects[type.effect]||0,type.values[tier]);
 }
 effects.productionSpeedBp=Math.min(1000,effects.productionSpeedBp);
 effects.dirtReductionBp=Math.min(3000,effects.dirtReductionBp);
 return effects;
}
export const cardEffectText=(type,tier)=>`${type.effectLabel} ${type.effect==='dirtReductionBp'?'−':'+'}${type.values[tier]/100}%`;
