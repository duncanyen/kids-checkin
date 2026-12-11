/** Raven moonstones are fixed victory loot; existing chest snapshots stay immutable. */
const D=require('./domain.cjs');
function assertNewChestItems(monster,items){
 if(monster==='raven'&&items.some(row=>row?.itemId==='moonstones'))D.fail('invalid-argument','月光石已改為擊敗蝕月烏鴉直接取得 1 顆，不可再加入其寶箱獎勵');
}
/** Input must first pass the ordinary chest validator. Never writes stored config. */
function newChestConfig(monster,value){
 if(monster!=='raven'||!value.items.some(row=>row.itemId==='moonstones'))return value;
 const items=value.items.filter(row=>row.itemId!=='moonstones');
 // A legacy moonstone-only chest becomes unnecessary; do not create empty boxes.
 const hasReward=items.length>0||(value.coins.enabled&&value.coins.max>0);
 return{...value,items,dropRate:hasReward?value.dropRate:0};
}
module.exports={assertNewChestItems,newChestConfig};
