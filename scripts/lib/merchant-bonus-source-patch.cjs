/** Bounded adapter for the legacy repository and verified current card/stone-aware source. */
function replace(s,a,b){if(s.split(a).length!==2)throw Error('MERCHANT_BONUS_CONTEXT_REVIEW_REQUIRED:'+a);return s.replace(a,b);}
function patchFarm(s){
 if(s.includes("require('./merchant-chest-bonus.cjs')"))throw Error('MERCHANT_BONUS_ALREADY_PATCHED');
 s=replace(s,"const Merchant=require('./merchant-orders.cjs');","const Merchant=require('./merchant-orders.cjs');\nconst MerchantBonus=require('./merchant-chest-bonus.cjs');");
 s=replace(s,'prepareProgress=null','prepareProgress=null,merchantBonusTestEnvironment=false,merchantBonusRandomInt=null');
 if(!s.match(/function createFarmTransactions\([^\n]*stoneRewards=/))s=replace(s,'prepareProgress=null,','stoneRewards=null,prepareProgress=null,');
 s=replace(s,'  return db.runTransaction(async transaction=>{',"  const merchantDraw=MerchantBonus.sampler({randomInt:merchantBonusRandomInt,testEnvironment:merchantBonusTestEnvironment});\n  return db.runTransaction(async transaction=>{");
 if(s.split('Merchant.prepare({db,t,actor,farm,stamp,action,p,session})').length!==3)throw Error('MERCHANT_PREPARE_CONTEXT_REVIEW_REQUIRED');
 s=s.replaceAll('Merchant.prepare({db,t,actor,farm,stamp,action,p,session})','Merchant.prepare({db,t,actor,farm,stamp,action,p,session,stoneRewards})');
 s=replace(s,'Chests.open({db,t,actor,farm,','Chests.open({db,t,actor,farm,merchantDraw,');
 s=replace(s,'Chests.openMany({db,t,actor,farm,','Chests.openMany({db,t,actor,farm,merchantDraw,');return s;
}
function patchChests(s){
 if(s.includes("require('./merchant-chest-bonus.cjs')"))throw Error('MERCHANT_BONUS_ALREADY_PATCHED');
 s=replace(s,'const MONSTERS=',"const MerchantBonus=require('./merchant-chest-bonus.cjs');\nconst MONSTERS=");
 s=replace(s,'async function open({db,t,actor,farm,id,','async function open({db,t,actor,farm,id,merchantDraw=null,');
 s=replace(s,'async function openMany({db,t,actor,farm,ids,','async function openMany({db,t,actor,farm,ids,merchantDraw=null,');
 s=replace(s,'chest=snap.data();',"originalChest=snap.data();let chest=originalChest;if(chest?.status===MerchantBonus.UNOPENED){if(!chest.merchantBonus)D.fail('failed-precondition','新版商人寶箱資料不完整');chest={...chest,status:'unopened'};}");
 const marker=s.includes(' if(chest.refinementStoneReward&&!stoneRewards)')?' if(chest.refinementStoneReward&&!stoneRewards)':' const snapshot=await validate(chest.snapshot)';
 let inject=' chest=MerchantBonus.decorate(chest,merchantDraw);\n';
 if(!s.includes('const Cards='))inject+=" if(chest.merchantBonus&&(chest.cardDropSnapshot||chest.refinementStoneReward))D.fail('failed-precondition','商人寶箱需要新版卡片及材料結算服務，寶箱保留');\n";
 s=replace(s,marker,inject+marker);
 s=replace(s,'roll:rolls[index],','roll:rolls[index],merchantDraw,');
 s=replace(s,"{...chest,status:'opened'","{...originalChest,status:'opened'");
 s=replace(s,".where('status','==',status)",".where('status',status==='unopened'?'in':'==',status==='unopened'?['unopened',MerchantBonus.UNOPENED]:status)");
 s=replace(s,"snap.data().status!==status","!(status==='unopened'?['unopened',MerchantBonus.UNOPENED]:[status]).includes(snap.data().status)");
 s=replace(s,'status:value.status,',"status:value.status===MerchantBonus.UNOPENED?'unopened':value.status,");return s;
}
function patchManagement(s){return replace(s,'Merchant.validateConfig(payload.config)',"Merchant.validateConfig({...payload.config,bonus:payload.config?.bonus===undefined?old.data()?.bonus:payload.config?.bonus})");}
function patchAdminUI(s){
 s=replace(s,"調整不影響已開出的訂單。","收購報酬保留原委託內容；額外獎勵依寶箱取得時設定。");
 s=replace(s,"寶箱不附加圖鑑卡或精煉石。","額外獎勵每箱最多一種，圖鑑卡與精煉石不會同時附加；精煉石仍須符合農場准入。");
 s=replace(s,"            const rate=input(fields,'dropRate'","            if(merchant){\n                const bonus=data.merchant.bonus||{enabled:true,chanceBp:500,cardShareBp:5000};\n                input(fields,'bonusEnabled','額外圖鑑卡／精煉石','select',String(bonus.enabled),true,{true:'啟用合計抽選',false:'停用額外獎勵'});\n                const chance=input(fields,'bonusChance','每箱額外獎勵合計機率（%）','number',bonus.chanceBp/100);chance.min='0';chance.max='100';chance.step='0.01';\n                const share=input(fields,'bonusCardShare','中獎後圖鑑卡比例（%）','number',bonus.cardShareBp/100);share.min='0';share.max='100';share.step='0.01';\n                const hint=node('p',undefined,'full muted'),update=()=>{hint.textContent=`中獎後精煉石比例 ${100-Number(share.value)}%；每箱最多一張卡或一顆精煉石。僅從該農場已開放的來源抽選；若只開放一種，抽中後由該種類發放。卡種及階級沿用圖鑑設定；只套用新取得的寶箱；已發出的寶箱不補抽。`;};share.oninput=update;update();fields.append(hint);\n            }\n            const rate=input(fields,'dropRate'");
 return replace(s,"{enabled:v.merchantEnabled==='true',chestCount:Number(v.chestCount),chest}","{enabled:v.merchantEnabled==='true',chestCount:Number(v.chestCount),chest,bonus:{enabled:v.bonusEnabled==='true',chanceBp:Math.round(Number(v.bonusChance)*100),cardShareBp:Math.round(Number(v.bonusCardShare)*100)}}");
}
module.exports={patchFarm,patchChests,patchManagement,patchAdminUI};
