/** Called only after createService.admin verifies current Auth admin claims. */
const D=require('./domain.cjs'),Cards=require('./cards.cjs'),Adjust=require('./card-adjustments.cjs');
async function scope(t,db,payload){
 const profileId=D.id(payload.uid),groupId=D.id(payload.groupId);
 const profile=await t.get(db.doc('users/'+profileId));
 if(!profile.exists)D.fail('not-found','找不到玩家');
 const accountId=D.id(profile.data().accountId),group=await t.get(db.doc('groups/'+groupId));
 if(!group.exists||!group.data().members?.includes(accountId))D.fail('failed-precondition','玩家不在指定群組');
 const farmRef=db.doc(`groups/${groupId}/users/${accountId}`),owner=await t.get(farmRef);
 if(!owner.data()?.farm)D.fail('failed-precondition','指定群組尚無農場');
 return{actor:{uid:profileId,groupId,accountId},farm:owner.data().farm,farmRef,groupName:group.data().name||groupId};
}
async function read({db,payload}){
 return db.runTransaction(async t=>{
  const s=await scope(t,db,payload),current=await Cards.state(t,db,s.actor),m=await import('./game/card-catalog.js');
  return{...current,groupName:s.groupName,types:Object.values(m.CARD_TYPES),rarities:m.CARD_RARITIES,effects:m.cardEffects(current.cards),maxCopies:Cards.MAX_COPIES};
 });
}
async function write({db,uid,payload,requestId,stamp}){
 const reason=D.text(payload.reason,500),fingerprint=D.fingerprint({action:'setPlayerCardCounts',payload});
 return db.runTransaction(async t=>{
  const receipt=db.doc('ops_admin_requests/'+D.hash(uid+':'+requestId)),prior=await t.get(receipt);
  if(prior.exists){if(prior.data().fingerprint!==fingerprint)D.fail('invalid-argument','請求識別碼已用於其他操作');return{...prior.data().response,replayed:true};}
  const s=await scope(t,db,payload);
  const prepared=await Adjust.prepare({db,t,actor:s.actor,farm:s.farm,stamp,set:{cardId:payload.cardId,counts:payload.counts,expectedRevision:payload.expectedRevision}});
  const response={uid:s.actor.uid,accountId:s.actor.accountId,groupId:s.actor.groupId,cardId:payload.cardId,counts:prepared.result.cards[payload.cardId],revision:prepared.result.revision,effects:prepared.result.effects};
  prepared.commit();if(Object.keys(prepared.patch).length)t.update(s.farmRef,prepared.patch);
  t.create(db.doc('ops_audit/player-cards-'+D.hash(uid+':'+requestId)),{action:'setPlayerCardCounts',adminUid:uid,target:Cards.ownerPath(s.actor),createdAt:stamp,reason,requestId,result:'success',before:{cards:prepared.before.cards,revision:prepared.before.revision},after:response});
  t.create(receipt,{fingerprint,response,createdAt:stamp});return response;
 });
}
module.exports={read,write};
