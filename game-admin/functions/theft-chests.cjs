/** Server-owned theft bonus. Fixed per-request draw, atomic with egg transfer and receipt. */
const D=require('./domain.cjs'),Chests=require('./chests.cjs'),Cards=require('./cards.cjs');
const RATE_BP=500,RULE_VERSION=1;
const SNAPSHOT=Object.freeze({dropRate:5,coins:Object.freeze({enabled:true,min:1,max:100}),items:Object.freeze([])});
const wins=roll=>D.integer(roll,0,9999)<RATE_BP;
async function prepareDrop({db,t,actor,farm,patch,result,receiptId,stamp,roll}){
 if(result?.success!==true||!Number.isSafeInteger(result.totalEggs)||result.totalEggs<1)return null;
 if(!wins(roll))return null;
 const id=D.hash('theft-chest:'+actor.uid+':'+actor.groupId+':'+receiptId),ref=db.doc(Chests.ownerPath(actor)+'/'+id),previous=await t.get(ref);
 if(previous.exists)D.fail('failed-precondition','偷蛋寶箱來源已存在，請確認原交易');
 const cardDropSnapshot=await Cards.dropSnapshot(db,t),count=patch['farm.chestCount']??farm.chestCount??0;D.integer(count,0,Number.MAX_SAFE_INTEGER-1);
 const chest={id,uid:actor.uid,accountId:actor.accountId,groupId:actor.groupId,monster:'theft',source:'theft',sourceTransactionId:receiptId,droppedAt:stamp,status:'unopened',configRevision:RULE_VERSION,snapshot:structuredClone(SNAPSHOT),...(cardDropSnapshot?{cardDropSnapshot}:{})};
 patch['farm.chestCount']=count+1;result.chest={id,source:'theft',quantity:1};
 return()=>t.create(ref,chest);
}
module.exports={RATE_BP,RULE_VERSION,SNAPSHOT,wins,prepareDrop};
