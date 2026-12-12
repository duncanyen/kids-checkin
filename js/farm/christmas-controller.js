import {farmCommand,farmNow} from './backend-client.js';
import {readGameContext} from '../game-context.js';
import {openChristmasDialog,openChristmasPlacement} from './christmas-ui.js';

const regularGiftArt = 'assets/farm/reference-ui/gift.png';
const christmasGiftArt = 'assets/farm/christmas/v1/gift-button.webp';

export function createChristmasController(game,{request=farmCommand,context=readGameContext,now=farmNow}={}){
 let state=null,scope='',pending=null,dialog=null,dead=false,currentScene=null,lastRefresh=0,lastSceneSignature='',version=0,toastTimer=null,boundaryTimer=null;const giftButtons=new Set();
 const key=()=>{const c=context();return JSON.stringify([c.user?.docId||null,c.groupId,c.accountId]);};
 const bind=()=>{const next=key();if(next!==scope){scope=next;state=null;pending=null;version++;dialog?.close();dialog=null;}return next;};
 function entry() {
  const seasonal = ['upcoming', 'active', 'claiming'].includes(state?.phase);
  const source = seasonal ? christmasGiftArt : regularGiftArt;
  const unread = !!state && (state.pendingDaily.length > 0 || state.rewards.some(reward =>
   !reward.claimed && state.joined && state.stars >= reward.stars && ['active', 'claiming'].includes(state.phase)));
  for (const button of giftButtons) {
   const artwork = button.querySelector('.farm-hud-art--gift img');
   if (artwork && artwork.getAttribute('src') !== source) artwork.setAttribute('src', source);
   button.classList.toggle('christmas-entry-unread', unread);
  }
 }
 function schedule(){clearTimeout(boundaryTimer);if(!state||dead)return;const stamp=now(),times=[state.nextResetAt,state.config.startsAt,state.config.endsAt,state.config.claimUntil].filter(v=>Number.isFinite(v)&&v>stamp);if(!times.length)return;const delay=Math.min(...times)-stamp+100;boundaryTimer=setTimeout(()=>{if(document.hidden||dead)return;void load(true).then(value=>dialog?.update?.(value)).catch(()=>{});},Math.min(delay,2147483647));}
 function apply(next){if(dead)return;state=next;lastRefresh=now();const farm=game.registry.get('myFarmData');if(farm&&next.decorations){const projection={slots:next.decorations.slots||{},fixed:next.decorations.fixed||{},placements:next.decorations.placements||{}};if(JSON.stringify(farm.seasonalDecorations||{})!==JSON.stringify(projection))game.registry.set('myFarmData',{...farm,seasonalDecorations:projection});}entry();schedule();}
 async function load(force=false){const owner=bind();if(!force&&state)return state;if(pending)return pending;const token=version;const task=request('getChristmasEvent',{}).then(value=>{if(dead||owner!==key()||token!==version)throw Error('農莊已切換');apply(value);return value;}).finally(()=>{if(pending===task)pending=null;});pending=task;return task;}
 const sceneValid=scene=>!dead&&scene?.sys.isActive()&&['MyFarmScene','VisitScene'].includes(scene.sys.settings.key);
 function toast(text){document.querySelector('.christmas-toast')?.remove();const n=document.createElement('div');n.className='christmas-toast';n.textContent=text;n.setAttribute('role','status');document.body.append(n);clearTimeout(toastTimer);toastTimer=setTimeout(()=>n.remove(),3000);}
 async function open(scene=currentScene){if(!sceneValid(scene)||scene.sys.settings.key!=='MyFarmScene'||scene.eggResultDialog)return;try{const next=await load(true);if(!sceneValid(scene)||scene.eggResultDialog)return;dialog=openChristmasDialog(scene,{state:next,request,onState:apply,position:async(item,s)=>{const {christmasCoordinates,christmasPlacementFromScreen}=await import('./christmas-world.js');const {christmasDecorationAnchor}=await import('./christmas-core.js');if(!sceneValid(scene)||scene.eggResultDialog)return;dialog=openChristmasPlacement(scene,{item,state:s,request,onState:apply,coordinates:p=>christmasCoordinates(scene,christmasDecorationAnchor(item,p)),fromScreen:(x,y)=>christmasPlacementFromScreen(scene,x,y),onDone:()=>toast('裝飾完成！')});},onClose:()=>{dialog=null;entry();}});}catch(e){toast(e.message||'暫時無法讀取聖誕季，請稍後再試。');}}
 const progress=e=>{const c=context();if(e.detail?.groupId!==c.groupId||e.detail?.accountId!==c.accountId||!state)return;state={...state,...e.detail.progress};dialog?.update?.(state);entry();};window.addEventListener('nexus-farm-christmas-progress',progress);
 const visibility=()=>{if(!document.hidden&&state&&sceneValid(currentScene)&&now()-lastRefresh>30000)void load(true).then(value=>dialog?.update?.(value)).catch(()=>{});};document.addEventListener('visibilitychange',visibility);
 return{open,bindGift(button){giftButtons.add(button);button.setAttribute('aria-label','活動與聖誕季');button.onclick=()=>open();entry();},tick(scene){if(dead)return;bind();currentScene=scene;const ready=game.registry.get('farmLoadState')?.phase==='ready',signature=scope+':'+(scene?.sys.settings.key||'')+':'+ready;if(signature!==lastSceneSignature){lastSceneSignature=signature;entry();if(sceneValid(scene)&&ready&&(!state||now()-lastRefresh>30000))void load(true).catch(()=>{});}},destroy(){dead=true;version++;document.removeEventListener('visibilitychange',visibility);dialog?.close();window.removeEventListener('nexus-farm-christmas-progress',progress);clearTimeout(toastTimer);clearTimeout(boundaryTimer);document.querySelector('.christmas-toast')?.remove();giftButtons.clear();}};
}
