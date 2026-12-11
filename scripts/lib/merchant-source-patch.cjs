/** Bounded additions only: never replace a live Function with repository baseline. */
function replace(s,from,to){if(s.split(from).length!==2)throw Error('MERCHANT_SOURCE_CONTEXT_REQUIRES_REVIEW:'+from.slice(0,70));return s.replace(from,to);}
function patchFarm(s){
 s=replace(s,"const Chests=require('./chests.cjs');","const Chests=require('./chests.cjs');\nconst Merchant=require('./merchant-orders.cjs');");
 s=replace(s,"action=D.enumValue(p.action,[","action=D.enumValue(p.action,['getMerchantOrder','acceptMerchantOrder','deliverMerchantOrder',");
 s=replace(s,"   if(action==='listChests')",`   if(action==='getMerchantOrder'){const m=await Merchant.prepare({db,t,actor,farm,stamp,action,p,session});m.commit();return{serverNow:stamp,result:m.result};}\n   if(action==='listChests')`);
 s=replace(s,"   if(action==='openChest'){",`   if(['acceptMerchantOrder','deliverMerchantOrder'].includes(action)){\n    const m=await Merchant.prepare({db,t,actor,farm,stamp,action,p,session});patch=m.patch;result=m.result;mailWrites.push(m.commit);\n   }else if(action==='openChest'){`);
 s=replace(s,"const mailWrites=[];","const mailWrites=[];let merchantEggSource=null;");
 s=replace(s,"event={type:'COLLECT_EGG_ACTION',collected:collected.total};return collected;","merchantEggSource='home';event={type:'COLLECT_EGG_ACTION',collected:collected.total};return collected;");
 s=replace(s,"result.eggName=breed.eggName;","merchantEggSource='theft';result.eggName=breed.eggName;");
 s=replace(s,"   const response={transactionId:receiptRef.id,action,serverNow:stamp,result};","   const merchantEggWrite=await Merchant.trackEggs({db,t,actor,farm,patch,stamp,action,source:merchantEggSource});if(merchantEggWrite)mailWrites.push(merchantEggWrite);\n   const response={transactionId:receiptRef.id,action,serverNow:stamp,result};");
 return s;
}
function patchManagement(s){
 s=replace(s,"const Chests=require('./chests.cjs');","const Chests=require('./chests.cjs');\nconst Merchant=require('./merchant-orders.cjs');");
 s=replace(s,"const WRITE_ACTIONS=[","const WRITE_ACTIONS=['saveMerchantConfig',");
 s=replace(s,"return{combat:{...combat,maxHP:Combat.MAX_HP,maxAttack:Combat.MAX_ATTACK},encounters:{...await Encounters.config(db)","return{merchant:await Merchant.config(db),combat:{...combat,maxHP:Combat.MAX_HP,maxAttack:Combat.MAX_ATTACK},encounters:{...await Encounters.config(db)");
 s=replace(s,"            if(action==='savePlayerControl'||action==='adjustPlayerCoins'){",`            if(action==='saveMerchantConfig'){\n                const ref=db.doc(Merchant.CONFIG),old=await t.get(ref);requireVersion(old.data(),payload.expectedRevision);\n                before=old.data()||null;after={...await Merchant.validateConfig(payload.config),revision:(old.data()?.revision||0)+1,updatedAt:stamp,updatedBy:uid};target=ref.path;\n                commit=()=>t.set(ref,after);response={revision:after.revision};\n            }else if(action==='savePlayerControl'||action==='adjustPlayerCoins'){`);
 return s;
}
function patchAdminUI(s){
 s=replace(s,"        const chests=data.chests,value=chests.monsters[kind];",`        const merchant=kind==='merchant',chests=merchant?{...data.chests,names:{merchant:'商人寶箱'},revision:data.merchant.revision}:data.chests,value=merchant?{...data.merchant.chest,dropRate:100}:chests.monsters[kind];`);
 s=replace(s,"            const rate=input(fields,'dropRate'",`            if(merchant){input(fields,'merchantEnabled','新商人訂單','select',String(data.merchant.enabled),true,{true:'開放新訂單',false:'暫停新訂單'});const count=input(fields,'chestCount','完成委託額外發放寶箱數','number',data.merchant.chestCount);count.min='0';count.max='5';count.step='1';fields.append(node('p','每日 06:00 換日；三種蛋各自隨機收購 2～5 顆；收購款為商店蛋價的 2 倍。寶箱不附加圖鑑卡或精煉石。調整不影響已開出的訂單。','full muted'));}\n            const rate=input(fields,'dropRate'`);
 s=replace(s,"rate.min='0';rate.max='100';rate.step='0.01';", "rate.min='0';rate.max='100';rate.step='0.01';if(merchant){rate.disabled=true;rate.closest('label')?.setAttribute('hidden','');}");
 const oldSubmit="},(v,form)=>({action:'saveChestConfig',value:{monster:kind,expectedRevision:chests.revision,reason:v.reason,config:{dropRate:Number(v.dropRate),coins:{enabled:v.coinsEnabled==='true',min:Number(v.coinMin),max:Number(v.coinMax)},items:[...form.querySelectorAll('[data-chest-item-row]')].map(row=>({itemId:row.querySelector('[data-chest-item]').value,quantity:Number(row.querySelector('[data-chest-quantity]').value)}))}}})";
 const newSubmit="},(v,form)=>{const chest={dropRate:merchant?100:Number(v.dropRate),coins:{enabled:v.coinsEnabled==='true',min:Number(v.coinMin),max:Number(v.coinMax)},items:[...form.querySelectorAll('[data-chest-item-row]')].map(row=>({itemId:row.querySelector('[data-chest-item]').value,quantity:Number(row.querySelector('[data-chest-quantity]').value)}))};return{action:merchant?'saveMerchantConfig':'saveChestConfig',value:{...(merchant?{}:{monster:kind}),expectedRevision:chests.revision,reason:v.reason,config:merchant?{enabled:v.merchantEnabled==='true',chestCount:Number(v.chestCount),chest}:chest}};}";
 s=replace(s,oldSubmit,newSubmit);
 s=replace(s,"    function balance(){",`    function balance(){\n        if(data.merchant){const m=section('每日收蛋商人 · 獨立寶箱設定','訂單開出時固定蛋價與獎勵。暫停新訂單不會取消已開出的委託。');m.append(node('p',\`新訂單：\${data.merchant.enabled?'開放':'暫停'} · 每份委託額外 \${data.merchant.chestCount} 個商人寶箱\`),button('編輯商人與寶箱',()=>editChest('merchant')));}`);
 return s;
}
module.exports={patchFarm,patchManagement,patchAdminUI};
