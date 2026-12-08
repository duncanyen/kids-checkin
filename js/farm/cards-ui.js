import {createFarmDialog} from './farm-dialog.js';
import {farmCommand} from './backend-client.js';
import {uncertainTransaction} from './transaction-journal.js';
import {readGameContext} from '../game-context.js';
import {CARD_RARITIES,CARD_TYPES,highestCardTier,cardEffectText} from './card-catalog.js';
import {cardArtwork,cardBackInfo} from './card-art.js';
const el=(tag,cls,text)=>{const n=document.createElement(tag);if(cls)n.className=cls;if(text!==undefined)n.textContent=text;return n;};
const button=(text,action,cls='')=>{const b=el('button',cls,text);b.type='button';b.onclick=action;return b;};
const scope=c=>JSON.stringify([c.user?.docId||null,c.groupId,c.accountId]);
const uncertain=e=>uncertainTransaction(e)||e?.code==='ops/recovery-pending';
export function cardFace(type,tier,{locked=false,compact=false}={}){
 const rarity=CARD_RARITIES[tier],card=el('article',`collection-card frame-${rarity.frame}${locked?' is-locked':''}${compact?' is-compact':''}`),front=el('div','collection-card-front');
 const art=cardArtwork(type,tier);card.dataset.face='front';if(type.id==='clean_hen')card.classList.add('collection-card-clean');
 card.setAttribute('aria-label',locked?'未解鎖的圖鑑卡':`${type.name}・${rarity.name}・${art.breed}`);
 if(locked){const space=el('span','collection-card-title-space');space.setAttribute('aria-hidden','true');front.append(space);}
 else front.append(el('h3','collection-card-title',type.name));
 let image;
 if(locked){
  image=el('div','collection-card-art collection-card-mystery');image.setAttribute('aria-hidden','true');image.append(el('span','collection-card-question','？'));
 }else{
  image=el('img','collection-card-art');image.src=art.image;image.alt=art.breed;image.draggable=false;image.decoding='async';image.loading='lazy';
 }
 front.append(image,el('p','collection-card-effect',locked?'取得後解鎖':cardEffectText(type,tier)));card.append(front);
 if(locked)return card;
 const lore=cardBackInfo(type,tier),back=el('section','collection-card-back'),info=el('dl','collection-card-back-info');
 info.tabIndex=0;info.setAttribute('aria-label',`${rarity.name}卡片介紹`);
 for(const [label,value]of [['卡片等級',rarity.name],[type.id==='clean_hen'?'卡面主題':'母雞類型',lore.breed],[type.id==='clean_hen'?'卡片故事':'母雞資訊',lore.description]]){
  const row=el('div',['母雞資訊','卡片故事'].includes(label)?'collection-card-lore-row is-description':'collection-card-lore-row'),term=el('dt','',label),description=el('dd','',value);row.append(term,description);info.append(row);
 }
 const returnButton=button('返回卡面',()=>flip(false),'collection-card-return');
 const ability=el('div','collection-card-back-ability');ability.append(el('span','','卡片能力'),el('strong','',cardEffectText(type,tier)));
 back.append(el('h3','collection-card-back-title',type.name),info,ability,returnButton);back.inert=true;back.setAttribute('aria-hidden','true');
 const trigger=button('',()=>flip(true),'collection-flip-trigger');trigger.setAttribute('aria-label',`翻閱${type.name}・${rarity.name}背面`);front.append(trigger);card.append(back);card.classList.add('can-flip');
 function flip(showBack){
  card.classList.toggle('is-flipped',showBack);card.dataset.face=showBack?'back':'front';
  front.inert=showBack;front.setAttribute('aria-hidden',String(showBack));back.inert=!showBack;back.setAttribute('aria-hidden',String(!showBack));
  (showBack?info:trigger).focus({preventScroll:true});
 }
 card.addEventListener('click',event=>{
  if(event.target.closest('button'))return;
  if(card.dataset.face==='back'&&!window.getSelection()?.toString())flip(false);
 });
 return card;
}
/** Opens on demand, reuses the active scene and its input lock, no new Phaser scene/listener. */
export function openFarmCards(scene,{request=farmCommand,context=readGameContext,storage=localStorage}={}){
 if(scene.eggResultDialog)return scene.eggResultDialog;
 const initial=context(),pendingKey='gugu.cards.merge.v1:'+scope(initial);
 const dialog=createFarmDialog(scene,{kind:'cards',panelClass:'farm-cards-panel',label:'圖鑑卡收藏',valid:()=>scope(context())===scope(initial)});
 let lastMerged=null;
 let data=null,selected=Object.keys(CARD_TYPES)[0],generation=0,busy=false,pending=null;
 try{pending=JSON.parse(storage.getItem(pendingKey)||'null');}catch{}
 const savePending=value=>{pending=value;if(value)storage.setItem(pendingKey,JSON.stringify(value));else storage.removeItem(pendingKey);};
 const {panel}=dialog,header=el('header','collection-header'),body=el('div','collection-body'),notice=el('p','collection-status');notice.setAttribute('role','status');
 const close=button('關閉',()=>dialog.close(),'collection-close');header.append(el('div','', '村落圖鑑'),close);panel.append(header,body,notice);
 const fail=message=>{notice.textContent=message;notice.classList.add('is-error');};
 function render(){
  const hadFocus=panel.contains(document.activeElement);
  body.replaceChildren();notice.classList.remove('is-error');if(!data)return;
  const types=data.types,type=types.find(t=>t.id===selected)||types[0];selected=type.id;
  const counts=data.cards[selected]||[0,0,0,0,0],best=highestCardTier(counts);
  const summary=el('section','collection-summary');summary.append(el('h2','',type.name),el('p','',best<0?'收集首張卡，啟用農場祝福':`目前生效：${CARD_RARITIES[best].name}・${cardEffectText(type,best)}`),el('p','collection-muted','同農場每種卡自動採用最高階；不同種類可同時生效，重複卡不疊加。不占物品倉庫。'));summary.append(el('p','collection-progress',`已收集 ${counts.filter((n,i)=>n>0||data.unlocked[type.id]?.[i]).length} / 5 階`));summary.append(el('p','collection-muted','點擊已收集的卡片，翻面查看卡片介紹。'));body.append(summary);
  if(types.length>1){const tabs=el('nav','collection-tabs');tabs.setAttribute('aria-label','圖鑑卡種類');for(const item of types){const tab=button(item.name,()=>{selected=item.id;render();});tab.setAttribute('aria-pressed',String(item.id===selected));tabs.append(tab);}body.append(tabs);}
  const grid=el('div','collection-grid');
  for(let tier=0;tier<5;tier++){
   const rarity=CARD_RARITIES[tier],entry=el('section','collection-entry'),known=counts[tier]>0||!!data.unlocked[type.id]?.[tier];entry.append(cardFace(type,tier,{locked:!known}),el('p','collection-owned',`持有 ${counts[tier].toLocaleString('zh-TW')} 張${tier===best?'・生效中':''}`));
   if(rarity.mergeCost){
    const cost=rarity.mergeCost,action=button(`合成${CARD_RARITIES[tier+1].name}`,()=>confirmMerge(type,tier),'collection-primary');action.disabled=busy||!!pending||counts[tier]<cost;
    entry.append(el('p','collection-recipe',`${counts[tier]}／${cost} 張${rarity.name} → 1 張${CARD_RARITIES[tier+1].name}`),action);
   }else entry.append(el('p','collection-recipe','最高階・無後續合成'));
   grid.append(entry);
  }
  body.append(grid);
  if(lastMerged){
   const success=el('section','collection-success');success.setAttribute('role','status');
   success.append(el('h3','','合成成功'),cardFace(types.find(t=>t.id===lastMerged.cardId)||CARD_TYPES[lastMerged.cardId],lastMerged.tier+1),el('p','',`已取得 1 張${CARD_RARITIES[lastMerged.tier+1].name}，收藏與效果已保存。`),button('繼續收藏',()=>{lastMerged=null;render();}));body.prepend(success);
  }
  const drops=data.dropConfig?.drops?.[type.id],details=el('details','collection-rules');
  details.append(el('summary','','取得方式與合成規則'),el('p','',data.dropConfig?.enabled?`新取得的合資格怪物寶箱，${(drops?.chanceBp||0)/100}% 機率取得本卡。`:'新寶箱圖鑑卡掉落目前尚未開放。'),el('p','collection-muted','無保底；每個寶箱獨立抽選；共用掉落池每箱最多一張卡。寶箱保留取得時的掉落設定，舊寶箱不追加新卡。'));
  if(data.dropConfig?.selection==='shared')details.append(el('p','collection-muted',`全部圖鑑卡合計 ${Object.values(data.dropConfig.drops).reduce((sum,r)=>sum+r.chanceBp,0)/100}%；每箱最多一張卡。`));
  if(drops){details.append(el('p','',`取得卡片後：${drops.tierWeights.map((weight,i)=>weight?`${CARD_RARITIES[i].name} ${weight/100}%`:null).filter(Boolean).join('、')}。`));}
  details.append(el('p','collection-muted',`合成 100% 成功、不收金幣。各階效果 ${type.values.map((_,tier)=>cardEffectText(type,tier)).join('／')}。`));
  if(type.effect==='dirtReductionBp')details.append(el('p','collection-muted','只減少生效後產蛋新增的髒亂值；不清除既有髒亂，也不治療生病的母雞。'));
  if(type.effect==='productionSpeedBp')details.append(el('p','collection-muted','升階保留既有產蛋進度，從生效後套用新速度。'));
  body.append(details,button('重新讀取',()=>load()));
  if(pending){const recovery=el('div','collection-recovery');recovery.append(el('p','','上次合成結果仍在確認，卡片不會重複消耗。'),button('確認原合成',()=>merge(pending.payload),'collection-primary'));body.prepend(recovery);}
  if(hadFocus&&!panel.contains(document.activeElement))panel.focus({preventScroll:true});
 }
 function confirmMerge(type,tier){
  if(busy||pending)return;
  const current=data.cards[type.id][tier],cost=CARD_RARITIES[tier].mergeCost,confirmation=el('section','collection-confirm');confirmation.setAttribute('role','alertdialog');confirmation.setAttribute('aria-label','確認圖鑑卡合成');
  confirmation.append(el('h3','','確認合成'),el('p','',`消耗 ${cost} 張${CARD_RARITIES[tier].name}，取得 1 張${CARD_RARITIES[tier+1].name}；成功率 100%。`),el('p','',`${cardEffectText(type,tier)} → ${cardEffectText(type,tier+1)}。素材剩餘 ${current-cost} 張。`));
  const confirm=button('確認合成',()=>merge({cardId:type.id,tier,expectedRevision:data.revision}),'collection-primary');confirmation.append(button('取消',()=>confirmation.remove()),confirm);body.prepend(confirmation);confirm.focus();
 }
 async function merge(payload){
  if(busy||!dialog.isCurrent())return;busy=true;const recovering=!!pending,attempt=pending||{payload,requestId:crypto.randomUUID()};savePending(attempt);render();for(const b of body.querySelectorAll('button'))b.disabled=true;notice.textContent='正在確認合成結果…';
  try{
   let result;
   if(recovering){
    const receipt=await request('getFarmTransactionResult',{transactionId:attempt.requestId,originalAction:'mergeCards',originalPayload:attempt.payload});
    if(receipt.status==='completed')result=receipt.result;
    else if(receipt.status==='rejected')throw Object.assign(Error(receipt.message||'原合成未完成，請重新讀取圖鑑'),{code:'functions/failed-precondition'});
   }
   if(!result)result=await request('mergeCards',attempt.payload,attempt.requestId);
   savePending(null);lastMerged=payload;
   if(scope(context())===scope(initial)&&result.farm)scene.registry.set('myFarmData',result.farm);
   if(!dialog.isCurrent())return;
   await load();notice.textContent='合成成功！卡片與產蛋加成已保存。';panel.dataset.mergedTier=String(payload.tier+1);
   if(!matchMedia('(prefers-reduced-motion: reduce)').matches)panel.animate([{filter:'brightness(1)'},{filter:'brightness(1.15)'},{filter:'brightness(1)'}],{duration:650});
  }catch(error){
   if(!uncertain(error)){savePending(null);if(dialog.isCurrent())await load();}
   if(dialog.isCurrent()){render();fail(pending?'結果尚未確認，請確認原合成；不會再次扣卡。':error.message||'合成未完成，素材保留。');}
  }finally{busy=false;if(dialog.isCurrent()){const message=notice.textContent,isError=notice.classList.contains('is-error');render();notice.textContent=message;notice.classList.toggle('is-error',isError);}}
 }
 async function load(){
  const token=++generation;notice.textContent='正在讀取圖鑑…';
  try{const result=await request('listCards');if(!dialog.isCurrent()||token!==generation)return;data=result;render();notice.textContent='';}
  catch(error){if(dialog.isCurrent()&&token===generation){body.replaceChildren(button('重新讀取',()=>load()));fail(error.message||'圖鑑載入失敗，請重試');}}
 }
 panel.addEventListener('keydown',event=>{
  if(event.key==='Escape'){event.preventDefault();dialog.close();}
  if(event.key==='Tab'){const items=[...panel.querySelectorAll('button:not(:disabled)')],first=items[0],last=items.at(-1);if(event.shiftKey&&document.activeElement===first){event.preventDefault();last?.focus();}else if(!event.shiftKey&&document.activeElement===last){event.preventDefault();first?.focus();}}
 });
 dialog.protectScroll(body);dialog.mount();void load();return dialog;
}
