import {merchantVisible,merchantDay,merchantExpires,MERCHANTS} from './merchant-core.js';
import {farmCommand,farmNow,hasPendingBackendBattle} from './backend-client.js';
import {ensureAssets} from './assets.js';
import {farmActionsBlocked} from './entry-encounter.js';
import {getFarmMapLayout} from './scenery.js';
import {onSceneExit} from './scene-cleanup.js';
import {openMerchantDialog} from './merchant-ui.js';
import {readGameContext} from '../game-context.js';
/** One cached order/day/scene; reuses existing farm watcher. No frame-loop network. */
export function mountMerchantNPC(scene,{request=farmCommand,now=farmNow,storage=sessionStorage}={}){
 let closed=false,sprite=null,label=null,order=null,loadedDay=null,pending=null,artPending=null,layoutKey='',timer=null,lastCheck=0,lastRow=-1,dialog=null;
 const getFarm=()=>scene.registry.get('myFarmData')||scene.farmData;
 const context=readGameContext(),identity=JSON.stringify([context.user?.docId,context.groupId,context.accountId]);
 const valid=()=>!closed&&scene.sys.isActive()&&JSON.stringify([readGameContext().user?.docId,readGameContext().groupId,readGameContext().accountId])===identity;
 const blocked=()=>farmActionsBlocked(scene,hasPendingBackendBattle())||!!scene.eggResultDialog;
 function schedule(){clearTimeout(timer);timer=setTimeout(()=>{order=null;loadedDay=null;void refresh();schedule();},Math.max(100,merchantExpires(now())-now()+100));timer?.unref?.();}
 async function refresh(force=false){
  if(!valid()||scene.entryChecked!==true||pending)return;
  const day=merchantDay(now()),farm=getFarm();
  if(!merchantVisible(farm,now())){sprite?.setVisible(false);label?.setVisible(false);return;}
  if(loadedDay===day&&!force){if(order)void show();return;}
  // Failed optional requests never block farm entry and are retried on focus/user demand only.
  loadedDay=day;
  pending=request('getMerchantOrder',{}).then(result=>{if(!valid()||day!==merchantDay(now()))return;order=result.order;if(order)void show();else{sprite?.setVisible(false);label?.setVisible(false);}}).catch(()=>{loadedDay=null;}).finally(()=>{pending=null;if(valid()&&day!==merchantDay(now()))void refresh();});
  await pending;
 }
 async function show(){
  if(!valid()||!order)return;
  if(!scene.textures.exists('egg_merchants')){if(!artPending)artPending=ensureAssets(scene,['egg_merchants']).finally(()=>{artPending=null;});try{await artPending;}catch{return;}}
  if(!valid()||!order)return;
  const row=MERCHANTS.findIndex(m=>m.id===order.merchantId);
  if(!sprite){
   sprite=scene.add.sprite(0,0,'egg_merchants','0').setOrigin(.5,1).setDepth(12).setInteractive({useHandCursor:true});sprite.on('pointerup',click);
   label=scene.add.text(0,0,'',{fontFamily:'sans-serif',fontSize:'12px',color:'#fff7d9',stroke:'#654020',strokeThickness:4}).setOrigin(.5,1).setDepth(13);
  }
  if(row!==lastRow){lastRow=row;const key='merchant_idle_'+row;if(!scene.anims.exists(key))scene.anims.create({key,frames:[{key:'egg_merchants',frame:String(row*6),duration:1400},{key:'egg_merchants',frame:String(row*6+1),duration:160},{key:'egg_merchants',frame:String(row*6),duration:900},{key:'egg_merchants',frame:String(row*6+2),duration:500}],frameRate:1000,repeat:-1});for(const [action,poses]of [['rise',[3,4]],['sit',[5,0]]]){const k='merchant_'+action+'_'+row;if(!scene.anims.exists(k))scene.anims.create({key:k,frames:poses.map(p=>({key:'egg_merchants',frame:String(row*6+p)})),frameRate:5,repeat:0});}sprite.play(key);}
  sprite.setVisible(true);label.setText(order.status==='completed'?'今日已完成':MERCHANTS[row].name+' · 收蛋中').setVisible(true);layoutKey='';reflow();
 }
 function reflow(){
  if(!sprite?.visible||!valid())return;
  const m=getFarmMapLayout(scene),p=m.point(135,509),scale=m.scale*.68,key=[p.x,p.y,scale].join(':');
  if(key!==layoutKey){layoutKey=key;sprite.setPosition(p.x,p.y).setScale(scale);label.setPosition(Math.max(label.width/2+6,p.x),p.y-144*scale);}
  sprite.input.enabled=!blocked();
 }
 function click(){
  if(!valid()||blocked()||!order||pending)return;
  if(order.day!==merchantDay(now())){order=null;loadedDay=null;void refresh(true);return;}
  let completedClicks=0;const key='gugu.merchant.talk:'+identity+':'+order.day;
  if(order.status==='completed'){try{completedClicks=Math.min(4,(Number(storage.getItem(key))||0)+1);storage.setItem(key,String(completedClicks));}catch{completedClicks=1;}}
  sprite.play('merchant_rise_'+lastRow);
  dialog=openMerchantDialog(scene,{order,farm:getFarm,now,completedClicks,submit:request,onOrder:value=>{order=value;label?.setText(order.status==='completed'?'今日已完成':MERCHANTS[lastRow].name+' · 收蛋中');},onClose:()=>{dialog=null;if(sprite?.active){sprite.play('merchant_sit_'+lastRow);sprite.once('animationcomplete',()=>{if(sprite?.active&&!dialog)sprite.play('merchant_idle_'+lastRow);});}}});
 }
 const changed=()=>{const f=getFarm();if(order?.status==='accepted'&&f?.merchantOrderDay===order.day){order={...order,eligibleEggs:f.merchantOrderEligibleEggs||{},status:f.merchantOrderStatus==='completed'?'completed':order.status};dialog?.updateOrder(order);}void refresh();};
 const wake=()=>{if(!valid())return;if(!order)loadedDay=null;void refresh();};
 const recovered=e=>{if(['acceptMerchantOrder','deliverMerchantOrder'].includes(e.detail?.action)){loadedDay=null;void refresh(true);}};
 // Only local layout/input checks run per frame. Network refresh is event/day driven.
 const tick=()=>{reflow();if(scene.entryChecked===true&&!lastCheck){lastCheck=1;void refresh();}};
 scene.events.on('postupdate',tick);scene.registry.events.on('changedata-myFarmData',changed);
 window.addEventListener('focus',wake);window.addEventListener('online',wake);window.addEventListener('nexus-farm-transaction-recovered',recovered);
 schedule();void refresh();
 return onSceneExit(scene,()=>{closed=true;clearTimeout(timer);scene.events.off('postupdate',tick);scene.registry.events.off('changedata-myFarmData',changed);window.removeEventListener('focus',wake);window.removeEventListener('online',wake);window.removeEventListener('nexus-farm-transaction-recovered',recovered);dialog?.close();sprite?.destroy();label?.destroy();});
}
