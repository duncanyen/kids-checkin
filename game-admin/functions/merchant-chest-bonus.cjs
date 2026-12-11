/** Shared 5% pool: at most one card OR one stone. Existing reward services own all grants. */
const D=require('./domain.cjs'),crypto=require('node:crypto');
const UNOPENED='merchant-unopened-v1';
const DEFAULTS=Object.freeze({enabled:true,chanceBp:500,cardShareBp:5000});
function validate(value=DEFAULTS){
 if(!value||typeof value.enabled!=='boolean')D.fail('invalid-argument','商人寶箱額外獎勵開關無效');
 return{enabled:value.enabled,chanceBp:D.integer(value.chanceBp,0,10000),cardShareBp:D.integer(value.cardShareBp,0,10000)};
}
function sampler({randomInt=null,testEnvironment=false}={}){
 if(randomInt&&!testEnvironment)throw Error('Merchant bonus RNG override requires isolated tests');
 const cache=new Map();return(key,upper,seed)=>{const id=key+':'+upper+':'+(seed||'');if(!cache.has(id)){
  let value;if(randomInt)value=randomInt(upper);else if(seed){
   if(!/^[a-f0-9]{64}$/.test(seed))D.fail('failed-precondition','商人寶箱抽選紀錄無效');
   const max=1n<<256n,limit=max-max%BigInt(upper);let n;
   for(let i=0;i<16;i++){n=BigInt('0x'+crypto.createHmac('sha256',Buffer.from(seed,'hex')).update(key+':'+i).digest('hex'));if(n<limit){value=Number(n%BigInt(upper));break;}}
   if(value===undefined)D.fail('internal','商人寶箱抽選暫時無法完成');
  }else value=crypto.randomInt(upper);
  cache.set(id,D.integer(value,0,upper-1));}return cache.get(id);};
}
async function capture({db,t,actor,stamp,config,stoneRewards}){
 const settings=validate(config);if(!settings.enabled||!settings.chanceBp)return null;
 let card=null,stone=null;
 // Avoid loading a card engine when the source has never been enabled; do not bypass its switch.
 const raw=settings.cardShareBp>0?(await t.get(db.doc('ops_game_config/cards'))).data():null;
 if(raw?.enabled){
  const snapshot=await require('./cards.cjs').dropSnapshot(db,t);
  if(snapshot){const drops=Object.fromEntries(Object.entries(snapshot.drops).filter(([,r])=>r.chanceBp>0));if(Object.keys(drops).length)card={...snapshot,drops};}
 }
 if(settings.cardShareBp<10000&&stoneRewards&&await stoneRewards.isEnabled(t,actor)){
  const S=require('./refinement-stone-rewards.cjs'),active=await S.active(db,t,stamp);
  if(active)stone={schemaVersion:1,source:'chest',monster:'merchant',version:active.config.version,contentHash:active.contentHash,rule:S.rule('box-open',1,1,10000)};
 }
 if(!card&&!stone)return null;
 return{schema:1,...settings,card,stone};
}
function forBox(template,stamp){
 if(!template)return null;
 const value=structuredClone(template);
 if(value.stone){const body={...value.stone,lockedAt:stamp};value.stone={...body,snapshotHash:D.fingerprint(body)};}
 return{...value,seed:crypto.randomBytes(32).toString('hex'),lockedAt:stamp};
}
/** Called only after ownership, status and battle checks. The request-scoped draw survives transaction retries. */
function decorate(chest,draw){
 const value=chest.merchantBonus;if(!value)return chest;
 const settings=validate(value);
 if(value.schema!==1||chest.monster!=='merchant'||chest.source!=='merchant-order'||value.lockedAt!==chest.droppedAt||!/^[a-f0-9]{64}$/.test(value.seed||'')||chest.cardDropSnapshot||chest.refinementStoneReward)D.fail('failed-precondition','商人寶箱額外獎勵快照不一致，寶箱未消耗');
 if(!settings.enabled||!settings.chanceBp)return chest;
 if(typeof draw!=='function')D.fail('failed-precondition','商人寶箱需要新版結算服務，寶箱未消耗');
 const roll=(key,upper)=>D.integer(draw('merchant:'+chest.id+':'+key,upper,value.seed),0,upper-1);
 const cardWeight=value.card?settings.cardShareBp:0,stoneWeight=value.stone?10000-settings.cardShareBp:0,total=cardWeight+stoneWeight;
 if(!total||roll('chance',10000)>=settings.chanceBp)return chest;
 if(roll('kind',total)<cardWeight){
  const rows=Object.entries(value.card.drops||{});let sum=0;
  for(const [,row]of rows)sum+=D.integer(row.chanceBp,1,10000);
  if(!rows.length||rows.length>32)D.fail('failed-precondition','商人寶箱圖鑑卡池無效');
  let ticket=roll('card',sum),selected;
  for(const row of rows){if(ticket<row[1].chanceBp){selected=row;break;}ticket-=row[1].chanceBp;}
  const [id,row]=selected,weights=row.tierWeights;
  if(!Array.isArray(weights)||weights.length!==5||weights.some(n=>!Number.isSafeInteger(n)||n<0)||weights.reduce((a,b)=>a+b,0)!==10000||weights[3]||weights[4])D.fail('failed-precondition','商人寶箱卡片階級設定無效');
  let rarity=roll('tier',10000),tier=0;while(tier<4&&rarity>=weights[tier]){rarity-=weights[tier];tier++;}
  return{...chest,cardDropSnapshot:{...value.card,schema:2,drops:{[id]:{chanceBp:10000,tierWeights:weights.map((_,i)=>i===tier?10000:0)}}}};
 }
 return{...chest,refinementStoneReward:value.stone};
}
module.exports={UNOPENED,DEFAULTS,validate,sampler,capture,forBox,decorate};
