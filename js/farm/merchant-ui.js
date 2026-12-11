import {createFarmDialog} from './farm-dialog.js';
import {MERCHANTS,MERCHANT_DIALOGUE as TEXT} from './merchant-core.js';
const el=(tag,cls,text)=>{const n=document.createElement(tag);if(cls)n.className=cls;if(text!==undefined)n.textContent=text;return n;};
const image=(src,cls,alt='')=>{const n=el('img',cls);n.src=src;n.alt=alt;return n;};
const eggImages={egg:'egg.png',silkie_egg:'silkie-egg.png',bresse_egg:'bresse-egg.png',araucana_egg:'araucana-egg.png'};
const btn=(text,run,cls='')=>{const b=el('button',cls,text);b.type='button';b.onclick=run;return b;};
export function merchantPortrait(id){const n=el('div','merchant-portrait'),row=Math.max(0,MERCHANTS.findIndex(m=>m.id===id));n.style.setProperty('--merchant-row',row);n.setAttribute('role','img');n.setAttribute('aria-label',MERCHANTS[row].name);return n;}
/** All interactions share the farm's wood/parchment dialog; never alert/confirm. */
export function openMerchantDialog(scene,{order,farm,submit,onOrder,completedClicks=0,now=Date.now,onClose=()=>{}}){
 if(scene.eggResultDialog)return null;
 const merchant=MERCHANTS.find(m=>m.id===order.merchantId)||MERCHANTS[0];
 const d=createFarmDialog(scene,{kind:'merchant',panelClass:'merchant-panel',label:merchant.name+'的收蛋委託'});
 const {panel}=d,header=el('header','merchant-header'),close=btn('×',()=>d.close(),'merchant-close');close.setAttribute('aria-label','關閉商人對話');
 header.append(el('span','merchant-kicker','咕咕村落 · 今日商人'),el('h2','',merchant.name+'的收蛋委託'),close);
 const hero=el('div','merchant-hero'),speech=el('p','merchant-speech');hero.append(merchantPortrait(merchant.id),speech);
 const content=el('div','merchant-content'),status=el('p','merchant-status'),actions=el('footer','merchant-actions');status.setAttribute('role','status');
 panel.append(header,hero,content,status,actions);d.protectScroll(panel);let busy=false,uncertain=false,phase='order';
 function render(){
  content.replaceChildren();actions.replaceChildren();status.textContent='';
  const completed=order.status==='completed';
  speech.textContent=phase==='reward'?TEXT.success:completed?TEXT.complete:order.status==='accepted'?TEXT.accepted:TEXT.offer;
  if(phase==='joke'){speech.textContent=merchant.joke;content.append(el('div','merchant-joke-mark','✦ 哈哈，明天見！ ✦'));actions.append(btn('謝謝你的笑話',()=>d.close(),'merchant-primary'));return;}
  if(completed&&phase!=='reward'){
   content.append(el('div','merchant-complete-seal','✓ 今日委託已完成'),el('p','merchant-note','明日 06:00 新委託 · 五位商人每日輪替'));
   if(completedClicks>3){speech.textContent=TEXT.joke;actions.append(btn('好呀，說來聽聽',()=>{phase='joke';render();},'merchant-primary'));}
   actions.append(btn('明天見',()=>d.close()));return;
  }
  if(phase!=='reward'){
   content.append(el('p','merchant-note','僅計入接單後自家收取或偷得的蛋；舊庫存、禮包及寶箱取得不計入。'));
   const rows=el('div','merchant-egg-list');
   for(const r of order.requirements){const row=el('div','merchant-egg-row'),icon=image('assets/farm/'+(eggImages[r.icon]||'egg.png'),'merchant-egg-icon'),texts=el('div','');texts.append(el('strong','',r.name),el('small','',`商店蛋價 ${r.unitPrice} × 3 倍`));const owned=Math.min(Math.max(0,Number(farm()?.[r.eggKey])||0),Math.max(0,Number(order.eligibleEggs?.[r.eggKey])||0)),qty=el('strong',owned>=r.quantity?'merchant-enough':'merchant-short',`可交 ${Math.min(owned,r.quantity)} / ${r.quantity}`);row.append(icon,texts,qty);rows.append(row);}content.append(rows);
   const remaining=Math.max(0,order.expiresAt-now()),minutes=Math.ceil(remaining/60000);content.append(el('p','merchant-note',`今日委託剩餘 ${Math.floor(minutes/60)} 小時 ${minutes%60} 分 · 每日 06:00 重置`));
  }
  const reward=el('section','merchant-reward'),title=el('h3','',phase==='reward'?'委託完成 · 收下這份謝禮':'完成收購可獲得');reward.append(title);
  const prizes=el('div','merchant-prizes'),coin=el('div','merchant-prize');coin.append(image('assets/farm/coin.png',''),el('span','',`${order.coins.toLocaleString('zh-TW')} 金幣`));prizes.append(coin);if(order.chestCount){const box=el('div','merchant-prize');box.append(image('assets/farm/chest/v1/chest_inventory_icon.png',''),el('span','',`商人寶箱 × ${order.chestCount}`));prizes.append(box);}reward.append(prizes,el('p','merchant-note',phase==='reward'?'金幣已入帳；商人寶箱已放入「我的寶箱」。':'收購金幣為商店蛋價的 3 倍；寶箱是額外獎勵。'));content.append(reward);
  if(phase==='reward'){actions.append(btn('收下，謝謝！',()=>d.close(),'merchant-primary'));return;}
  actions.append(btn('稍後再來',()=>d.close()),btn(order.status==='offered'?'接受委託':'繳交三種蛋，各三顆',()=>act(order.status==='offered'?'acceptMerchantOrder':'deliverMerchantOrder'),'merchant-primary'));
 }
 async function act(action){
  if(busy||uncertain)return;if(now()>=order.expiresAt){status.textContent='今日委託已換日，請關閉後查看新任務。';return;}busy=true;for(const b of actions.children)b.disabled=true;close.disabled=true;status.textContent=action==='deliverMerchantOrder'?'正在核對雞蛋與收購款…':'正在保存今日委託…';
  try{const result=await submit(action,{day:order.day});if(!d.isCurrent())return;order=result.order;onOrder(order);if(action==='deliverMerchantOrder')phase='reward';render();}
  catch(e){if(!d.isCurrent())return;uncertain=!e?.code||/timeout|unavailable|internal|unknown|recovery-pending|unauthenticated|cancelled|deadline-exceeded|resource-exhausted/.test(e.code);status.textContent=uncertain?'交易結果同步中，請稍後再查看；不會另開一筆交付。':e.message||'暫時無法確認，請稍後再試。';}
  finally{busy=false;close.disabled=false;if(d.isCurrent())for(const b of actions.children)b.disabled=uncertain;}
 }
 panel.addEventListener('keydown',e=>{if(e.key==='Escape'&&!busy){e.preventDefault();d.close();}if(e.key==='Tab'){const nodes=[...panel.querySelectorAll('button:not(:disabled)')];if(!nodes.length){e.preventDefault();return;}const first=nodes[0],last=nodes.at(-1);if(e.shiftKey&&[panel,first].includes(document.activeElement)){e.preventDefault();last.focus();}else if(!e.shiftKey&&document.activeElement===last){e.preventDefault();first.focus();}}});
 d.updateOrder=value=>{order=value;if(!busy&&phase==='order')render();};
 d.onClose=onClose;render();d.mount();return d;
}
