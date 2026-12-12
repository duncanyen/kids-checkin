import {createFarmDialog} from './farm-dialog.js';
import {CHRISTMAS_DECORATIONS as DECOR,christmasPlacedItems,christmasPlacement,decorationName} from './christmas-core.js';
const BASE='assets/farm/christmas/v1/';
const el=(tag,cls,text)=>{const n=document.createElement(tag);if(cls)n.className=cls;if(text!==undefined)n.textContent=text;return n;};
const button=(text,fn,cls='')=>{const b=el('button',cls,text);b.type='button';b.onclick=fn;return b;};
export function christmasProp(id,cls=''){const p=el('span','christmas-prop '+cls),frame=DECOR[id]?.frame??0;p.style.backgroundPosition=`${(frame%4)*100/3}% ${Math.floor(frame/4)*100}%`;p.setAttribute('role','img');p.setAttribute('aria-label',decorationName(id));return p;}
export function starlight(){const img=el('img','christmas-star');img.src=BASE+'starlight.webp';img.alt='星光';return img;}
const art=(src,cls='')=>{const img=el('img',cls);img.src=src;img.alt='';img.draggable=false;return img;};
const format=stamp=>new Intl.DateTimeFormat('zh-TW',{timeZone:'Asia/Taipei',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hour12:false}).format(stamp);
export function openChristmasDialog(scene,{state,request,onState=()=>{},position=()=>{},onClose=()=>{}}){
 if(scene.eggResultDialog)return null;const d=createFarmDialog(scene,{kind:'christmas',panelClass:'christmas-panel',label:state.config.title}),panel=d.panel;let tab='today',busy=false;
 const header=el('header','christmas-heading'),title=el('h2','',state.config.title),dismiss=button('關閉',()=>{if(!busy)d.close();},'christmas-close');dismiss.setAttribute('aria-label','關閉聖誕季');header.append(title,dismiss);
 const innerTabs=el('nav','christmas-tabs'),content=el('div','christmas-content'),status=el('p','christmas-status');status.setAttribute('role','status');panel.append(header,innerTabs,content,status);d.protectScroll(content);d.onClose=onClose;
 const apply=s=>{state=s;onState(s);};
 async function act(action,payload,message){if(busy)return;busy=true;status.textContent='正在確認…';panel.querySelectorAll('button').forEach(b=>b.disabled=true);try{const next=await request(action,{...payload,eventId:state.config.eventId});if(!d.isCurrent())return;apply(next);render();status.textContent=message;}catch(e){if(d.isCurrent())status.textContent=e.message||'結果同步中，請稍後再查看；不會另發一筆獎勵。';}finally{busy=false;if(d.isCurrent())renderButtons();}}
 function renderButtons(){for(const b of panel.querySelectorAll('button'))b.disabled=b.dataset.locked==='true';}
 function locked(b,value){b.dataset.locked=String(value);b.disabled=value;return b;}
 function render(){innerTabs.replaceChildren();content.replaceChildren();status.textContent='';
  for(const [id,label]of [['today','今日心願'],['rewards','聖誕收藏'],['decor','我的飾品']]){const b=button(label,()=>{if(busy)return;tab=id;render();});b.classList.toggle('selected',tab===id);innerTabs.append(b);}
  const dates=el('div','christmas-dates');dates.append(el('strong','','一起點亮村落'),el('span','',`${format(state.config.startsAt)} ～ ${format(state.config.endsAt)}`),el('small','','台灣時間・每日 06:00 重置'));content.append(dates);
  if(state.phase!=='active')content.append(el('p','christmas-phase',({paused:'活動尚未開放；已擁有的飾品可繼續布置。',upcoming:'活動即將開始。',claiming:`活動已結束，可領取已達標獎勵至 ${format(state.config.claimUntil)}。`,ended:'活動已結束，已取得的飾品永久保留。'})[state.phase]||''));
  if(tab==='today')today();else if(tab==='rewards')rewards();else decorations();renderButtons();}
 function today(){content.append(el('p','christmas-intro','每天任選三項，拿滿今日星光。'));const bar=el('div','christmas-progress');bar.append(el('strong','',`今日 ${state.completed} / 3 項`),starlight(),el('strong','',`${state.dailyStars} / 30`));content.append(bar);
  for(const task of state.tasks.filter(task=>task.id!=='bless')){const row=el('div','christmas-task'),icon=art(({harvest:'assets/farm/egg.png',theft:'assets/farm/daily-missions/v2/eggs.png',battle:'assets/farm/raven/v1/melee-button.png',clean:'assets/farm/daily-missions/v2/broom.png'})[task.id],'christmas-task-icon'),text=el('div');text.append(el('strong','',task.name),el('small','',task.help));const progress=el('div','christmas-task-progress');progress.append(el('span','',`${task.progress}/${task.target}`),el('small','',task.rewarded?'已完成':state.completed>=3?'今日已拿滿':'星光 +10'));row.append(icon,text,progress);content.append(row);}
  const pending=state.pendingDaily.length;const box=el('div','christmas-reward-strip');box.append(el('span','','🎁 完成任意三項，再領活動寶箱 ×1'));const b=button(pending?'領取每日寶箱':'尚未有可領取寶箱',()=>act('christmasClaim',{rewardId:'daily:'+state.pendingDaily[0]},'寶箱已送到「我的寶箱」。'),'christmas-primary');box.append(locked(b,!pending||!['active','claiming'].includes(state.phase)));content.append(box);
  const bonuses=el('div','christmas-bonuses');bonuses.append(el('h3','','整期心願・各獎勵 20 星光'),el('p','',`完成 10 個每日心願：${state.bonuses.tasks}/10`),el('p','',`擺放第一件飾品：${state.bonuses.decorated?'已完成':'未完成'}`));content.append(bonuses,el('p','christmas-note','每日最多三項計分；不要求全勤。'));}
 function rewards(){const bar=el('div','christmas-progress christmas-total');bar.append(starlight(),el('strong','',`累積星光 ${state.stars}`));content.append(bar,el('p','christmas-note','領取獎勵不扣除星光。'));
  for(const r of state.rewards){const row=el('div','christmas-reward-row'),icon=r.item?christmasProp(r.item):art('assets/farm/chest/v1/chest_inventory_icon.png','christmas-box-icon'),text=el('div');text.append(el('strong','',r.item?decorationName(r.item):`活動寶箱 ×${r.boxes}`),el('small','',r.id==='welcome'?'首次參與':`${r.stars} 星光`));const can=['active','claiming'].includes(state.phase)&&state.joined&&state.stars>=r.stars&&!r.claimed;const b=button(r.claimed?'已領取':can?'領取':'未達標',()=>act('christmasClaim',{rewardId:r.id},r.item?'飾品已加入收藏，可前往「我的飾品」布置。':'寶箱已送到「我的寶箱」。'),can?'christmas-primary':'');row.append(icon,text,locked(b,!can));content.append(row);}}
 function decorations(){content.append(el('p','christmas-intro','按「裝飾」在農場底圖自由拖曳、調整大小，確認後儲存。移位與收回免費。'));const grid=el('div','christmas-decor-grid'),placed=christmasPlacedItems(state.decorations);for(const [id,item]of Object.entries(DECOR)){const card=el('article','christmas-decor-card'),owned=!!state.decorations.owned[id];card.classList.toggle('locked',!owned);card.append(christmasProp(id),el('strong','',item.name),el('small','',owned?'已擁有':'尚未取得'));
   card.append(locked(button(placed[id]?'調整位置':'裝飾',()=>{if(busy)return;d.close();position(id,state);},'christmas-primary'),!owned));
   if(owned&&placed[id])card.append(button('收回',()=>act('christmasDecorate',{item:id,placement:null},'飾品已收回，收藏保留。')));grid.append(card);}content.append(grid);}
 panel.addEventListener('keydown',e=>{if(e.key==='Escape'&&!busy){e.preventDefault();d.close();}if(e.key==='Tab'){const nodes=[...panel.querySelectorAll('button:not(:disabled)')];if(!nodes.length){e.preventDefault();return;}const first=nodes[0],last=nodes.at(-1);if(e.shiftKey&&[panel,first].includes(document.activeElement)){e.preventDefault();last.focus();}else if(!e.shiftKey&&document.activeElement===last){e.preventDefault();first.focus();}}});
 d.update=value=>{apply(value);if(!busy)render();};render();d.mount();return d;
}
/** Full-size farm canvas stays visible; all pointer/size edits remain local until confirmation. */
export function openChristmasPlacement(scene,{item,state,request,coordinates,fromScreen,onState=()=>{},onDone=()=>{}}){
 if(scene.eggResultDialog)return null;
 const d=createFarmDialog(scene,{kind:'christmas-placement',panelClass:'christmas-placement-panel',label:'自由放置飾品'});d.root.classList.add('christmas-placement-overlay');
 let selected={...(christmasPlacedItems(state.decorations)[item]||{x:.5,y:.55,scale:1})},busy=false,pointer=null,offset={x:0,y:0},closed=false;
 const surface=el('div','christmas-placement-surface'),preview=christmasProp(item,'christmas-world-preview christmas-free-preview');surface.setAttribute('aria-label','農場飾品放置區');surface.append(preview);d.root.append(surface);
 const heading=el('h2','',`裝飾・${decorationName(item)}`),status=el('p','christmas-status','拖曳飾品或點選底圖，確認後儲存。'),sizeLabel=el('label','christmas-size-control'),size=el('input'),sizeText=el('output');
 size.type='range';size.min='.5';size.max='2';size.step='.05';size.value=String(selected.scale);size.setAttribute('aria-label','飾品大小');sizeLabel.append(el('span','','大小'),size,sizeText);
 const actions=el('div','christmas-placement-actions'),toggle=button('收起面板',()=>{d.panel.classList.toggle('christmas-tools-collapsed');toggle.textContent=d.panel.classList.contains('christmas-tools-collapsed')?'展開面板':'收起面板';},'christmas-tools-toggle');
 const layout=()=>{if(closed)return;const p=coordinates(selected);preview.style.left=p.x+'px';preview.style.top=p.y+'px';preview.style.width=p.width+'px';preview.style.height=p.height+'px';sizeText.textContent=Math.round(selected.scale*100)+'%';};
 const release=()=>{if(pointer!==null&&d.root.hasPointerCapture(pointer))d.root.releasePointerCapture(pointer);pointer=null;};
 const move=(x,y)=>{const p=fromScreen(x-offset.x,y-offset.y);selected={...selected,...p};layout();};
 d.root.addEventListener('pointerdown',e=>{if(busy||pointer!==null||!surface.contains(e.target)||!e.isPrimary||e.button!==0)return;const box=scene.game.canvas.getBoundingClientRect();if(e.clientX<box.left||e.clientX>box.right||e.clientY<box.top||e.clientY>box.bottom)return;e.preventDefault();pointer=e.pointerId;const anchor=coordinates(selected);offset=preview.contains(e.target)?{x:e.clientX-anchor.x,y:e.clientY-anchor.y}:{x:0,y:0};d.root.setPointerCapture(pointer);move(e.clientX,e.clientY);});
 d.root.addEventListener('pointermove',e=>{if(e.pointerId!==pointer||busy)return;e.preventDefault();move(e.clientX,e.clientY);});
 d.root.addEventListener('pointerup',e=>{if(e.pointerId===pointer){if(!busy)move(e.clientX,e.clientY);release();}});d.root.addEventListener('pointercancel',release);d.root.addEventListener('lostpointercapture',()=>{pointer=null;});
 size.oninput=()=>{if(busy)return;selected.scale=Number(size.value);layout();};
 const cancel=button('取消',()=>{if(!busy)d.close();});
 const confirm=button('確認放置',async()=>{if(busy)return;release();const placement=christmasPlacement(selected);busy=true;size.disabled=cancel.disabled=confirm.disabled=true;status.textContent='正在儲存位置…';
  try{const next=await request('christmasDecorate',{eventId:state.config.eventId,item,placement});if(!d.isCurrent())return;onState(next);d.close();onDone(next);}catch(e){if(d.isCurrent())status.textContent=e.message||'儲存結果同步中，請稍後查看。';}finally{busy=false;size.disabled=cancel.disabled=confirm.disabled=false;}
 },'christmas-primary');actions.append(cancel,confirm);d.panel.append(heading,status,sizeLabel,actions,toggle);
 d.root.addEventListener('keydown',e=>{if(e.key==='Escape'&&!busy){e.preventDefault();d.close();}if(e.key==='Tab'){const nodes=[...d.root.querySelectorAll('button:not(:disabled),input:not(:disabled)')].filter(n=>n.getClientRects().length),i=nodes.indexOf(document.activeElement);if(nodes.length){e.preventDefault();nodes[(i+(e.shiftKey?-1:1)+nodes.length)%nodes.length].focus();}}});
 const resize=()=>{scene.game.events.off('postrender',layout);scene.game.events.once('postrender',layout);};window.addEventListener('resize',resize);scene.events.on('farm-viewport-resize',resize);scene.events.on('farm-theme-change',resize);
 d.onClose=()=>{closed=true;release();scene.game.events.off('postrender',layout);window.removeEventListener('resize',resize);scene.events.off('farm-viewport-resize',resize);scene.events.off('farm-theme-change',resize);scene.events.emit('christmas-placement-preview',null);document.body.classList.remove('christmas-editing');};
 if(d.mount()){document.body.classList.add('christmas-editing');scene.events.emit('christmas-placement-preview',item);layout();}return d;
}
