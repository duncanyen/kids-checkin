import {createTransactionJournal,farmScope,readOnlyCommand,independentBattleCommand,uncertainTransaction} from './transaction-journal.js';
import {createFarmTabCoordinator} from './tab-coordinator.js';
import {createFarmSafetyUI} from './safety-ui.js';
import {refreshFarmModules} from './safe-update.js';
import {FARM_CLIENT_RELEASE} from './client-release.js';
const failure=(code,message)=>Object.assign(Error(message),{code});
export function requiresFarmUpdate(e){return e?.code==='ops/update-required'||/failed-precondition$/.test(e?.code||'')&&/請更新遊戲|戰鬥已更新|戰鬥頁面協定不符|更新遊戲.*支援|精煉武器.*更新遊戲|新版戰鬥輸入|重新進入新版遊戲/.test(e.message||'');}
export function staleFarmPage(e){return e?.code==='ops/battle-page-closed'||/failed-precondition$/.test(e?.code||'')&&/目前遊戲頁面已失效|舊戰鬥已作廢/.test(e.message||'');}
export function createFarmSafetyRuntime({context,request,page,storage=localStorage,session=sessionStorage,events=window,locks=navigator.locks,channelFactory=name=>new BroadcastChannel(name),ui=createFarmSafetyUI(),fetcher=fetch,reload=url=>location.replace(url),onPause=()=>{}}){
 const activeIds=new Set(),initialScope=farmScope(context()),journal=createTransactionJournal({storage,session,context}),scope=()=>{if(initialScope!==farmScope(context()))throw failure('ops/safety-paused','帳號或群組已變更，請重新進入村落');};
 let initialized=null,blocked=null,lastTabState=null,restoring=null,updating=false,releaseChecked=false,recoveryTimer=null,recoveryAttempts=0,closed=false,lastWake=0;
 // A missing receipt is not proof that a payment was never committed. Poll reads only.
 const recoveredResults=new Map(),recoveryDelays=[0,2000,8000];
 const raw=(action,payload,id=crypto.randomUUID())=>{scope();return request(action,payload,id);};
 const coordinator=createFarmTabCoordinator({scope:initialScope,locks,channel:typeof BroadcastChannel==='undefined'?null:channelFactory('nexus-farm-pages-v1'),onState(state){if(state===lastTabState)return;lastTabState=state;if(state==='other-tab')showOther();if(['yielding','yielded'].includes(state)){blocked='other-tab';onPause();ui.show('已暫停此分頁','操作權正在交給另一分頁。未完成交易已保留，請在另一分頁確認。',[{label:'在此分頁繼續',run:takeover}]);}if(state==='unsupported'){blocked='unsupported';ui.show('請更新瀏覽器','目前瀏覽器不支援安全分頁協調。請使用新版 Safari 或 Chrome，或關閉此頁後再開啟。');}},onYield:async()=>{page.close();}});
 function showOther(){blocked='other-tab';ui.show('遊戲已在另一分頁開啟','為避免操作互相覆蓋，目前分頁暫停。可回原分頁遊玩，或明確移到這裡；原分頁的戰鬥將結束且不採計。',[{label:'在此分頁繼續',run:takeover}]);}
 function clearRecoveryTimer(){if(recoveryTimer!==null){clearTimeout(recoveryTimer);recoveryTimer=null;}}
 function scheduleRecovery(){
  if(closed||recoveryTimer!==null||recoveryAttempts>=recoveryDelays.length||blocked!=='recovery')return;
  recoveryTimer=setTimeout(async()=>{recoveryTimer=null;if(closed||blocked!=='recovery')return;recoveryAttempts++;
   try{await recover();}catch(error){notify(error);}
   if(blocked==='recovery')scheduleRecovery();
  },recoveryDelays[recoveryAttempts]);recoveryTimer?.unref?.();
 }
 function showRecovery(){
  if(closed||blocked&&blocked!=='recovery')return;
  if(blocked!=='recovery')recoveryAttempts=0;blocked='recovery';
  // Receipt checks are background work, not a persistent homepage loading state.
  scheduleRecovery();
 }
 function recoveryFinished(){
  clearRecoveryTimer();recoveryAttempts=0;ui.sync?.(null);
  if(blocked==='recovery'){blocked=null;initialized=null;events.dispatchEvent(new CustomEvent('nexus-farm-sync-ready'));}
 }
 function showUpdate(){blocked='update';onPause();ui.show('遊戲需要更新','請先更新遊戲程式再繼續。未完成交易會保留原編號；不會清除登入、存檔或自動建立新交易。',[{label:'檢查並更新',run:update}]);}
 function notify(error){if(closed)return;if(requiresFarmUpdate(error))showUpdate();else if(staleFarmPage(error)){blocked='stale';onPause();ui.show('此遊戲頁面已失效','其他分頁或裝置已開啟遊戲。舊戰鬥不會恢復，也不會補發獎勵。未完成的操作會在背景確認。',[{label:'重新進入遊戲',run:update}]);}else if(error?.code==='ops/recovery-pending')showRecovery();}
 async function recover(){
  if(closed)return false;
  if(restoring)return restoring;
  restoring=(async()=>{
   // Do not recover requests that this page is still legitimately executing.
   scope();const rows=journal.importLegacy().filter(row=>!activeIds.has(row.id));if(rows.length>100)throw Error('待同步資料過多，請保留資料並聯絡管理員');
   const errors=[];
   for(const row of rows){
    try{
     const response=await raw('getFarmTransactionResult',{transactionId:row.id,originalAction:row.action,originalPayload:row.payload});if(closed)return false;scope();
     if(!['completed','rejected','pending','unknown'].includes(response.result?.status))throw Error('暫時無法取得同步結果，請稍後再試');
     if(['completed','rejected'].includes(response.result.status)){
      journal.remove(row);recoveredResults.set(row.id,response.result);
      if(recoveredResults.size>100)recoveredResults.delete(recoveredResults.keys().next().value);
      events.dispatchEvent(new CustomEvent('nexus-farm-transaction-recovered',{detail:{action:row.action,status:response.result.status}}));
     }
    }catch(error){
     // A bad/unavailable receipt must not prevent confirmed receipts behind it from clearing.
     // Ownership/version failures still stop the whole page immediately.
     if(requiresFarmUpdate(error)||staleFarmPage(error)||['ops/safety-paused','ops/other-tab','functions/unauthenticated','functions/permission-denied','functions/resource-exhausted'].includes(error?.code))throw error;
     errors.push(error);
    }
   }
   if(errors.length)throw errors[0];
   if(journal.list().some(row=>!activeIds.has(row.id))){showRecovery();return false;}
   recoveryFinished();return true;
  })().catch(error=>{showRecovery();throw error;}).finally(()=>{restoring=null;});return restoring;
 }
 function reloadFresh(){const url=new URL(location.href);url.searchParams.set('farm_update',String(Date.now()));reload(url.href);}
 async function takeover(){await coordinator.takeover();blocked=null;initialized=null;await initialize();reloadFresh();}
 async function update(){if(updating)return;updating=true;blocked='updating';onPause();try{await coordinator.drain();await recover();const fetchUpdate=(url,options)=>fetcher(url,{...options,signal:AbortSignal.timeout(15000)});await refreshFarmModules({fetcher:fetchUpdate});const registration=await navigator.serviceWorker?.getRegistration(new URL('../../farmgame.html',import.meta.url));if(registration)await registration.update();page.close();coordinator.close();reloadFresh();}catch(error){blocked='update';throw error;}finally{updating=false;}}
 async function initialize({allowPendingRecovery=false}={}){
  scope();if(blocked&&blocked!=='recovery')throw failure(blocked==='other-tab'?'ops/other-tab':'ops/safety-paused','請先完成畫面上的更新或重新連線');
  if(!initialized)initialized=(async()=>{
   await coordinator.acquire();
   if(!releaseChecked){releaseChecked=true;let text;try{const r=await fetcher(new URL('./client-release.js',import.meta.url),{cache:'no-store',signal:AbortSignal.timeout(5000)});if(r.ok)text=await r.text();}catch{}
    const version=text?.match(/FARM_CLIENT_RELEASE\s*=\s*['"]([a-zA-Z0-9_-]+)['"]/)?.[1];if(version&&version!==FARM_CLIENT_RELEASE){showUpdate();throw failure('ops/update-required','遊戲版本已更新');}}
   journal.importLegacy();
  })().catch(error=>{initialized=null;throw error;});
  await initialized;
  if(journal.list().some(row=>!activeIds.has(row.id))){
   if(allowPendingRecovery){showRecovery();return;}
   if(!await recover())throw failure('ops/recovery-pending','資料仍在同步，請稍候再操作');
  }
 }
 const wake=()=>{if(closed||blocked!=='recovery'||Date.now()-lastWake<2000)return;lastWake=Date.now();clearRecoveryTimer();recoveryAttempts=0;scheduleRecovery();};
 events.addEventListener('online',wake);events.addEventListener('focus',wake);
 events.addEventListener('pagehide',()=>{closed=true;clearRecoveryTimer();ui.sync?.(null);events.removeEventListener('online',wake);events.removeEventListener('focus',wake);coordinator.close();});
 return{journal,coordinator,notify,recover,update,get blocked(){return blocked;},get combatBlocked(){return blocked!==null&&blocked!=='recovery';},async execute(action,payload,id,work,{prepare}={}){
  try{await initialize({allowPendingRecovery:readOnlyCommand(action)||independentBattleCommand(action,payload)});}catch(error){notify(error);if(!blocked){blocked='verification';ui.show('暫時無法確認遊戲狀態','連線或遊戲資料尚未確認，請保留瀏覽器資料並重新檢查。',[{label:'重新檢查',run:async()=>{blocked=null;initialized=null;await initialize();reloadFresh();}}]);}throw error;}
  scope();const old=journal.find(action,payload);if(old&&old.id!==id){showRecovery();throw failure('ops/recovery-pending','資料仍在同步，請稍候再操作');}
  let row,started=false;
  try{
   // Resolve Auth and battle-page setup before recording an economic request.
   // A preflight timeout cannot mean this purchase/harvest was submitted.
   await prepare?.();scope();
   row=journal.begin(action,payload,id,{concurrentIds:[...activeIds]});if(row)activeIds.add(row.id);
   return await coordinator.run(async()=>{scope();started=true;const value=await work();scope();if(row)journal.remove(row);return value;});
  }catch(error){
   if(row)activeIds.delete(row.id);
   if(row&&(!started&&!old||!uncertainTransaction(error)&&!requiresFarmUpdate(error)&&!staleFarmPage(error)))journal.remove(row);
   notify(error);
   if(row&&started&&uncertainTransaction(error)&&!blocked){
    showRecovery();
    try{await recover();const confirmed=recoveredResults.get(row.id);if(confirmed?.status==='completed'&&Object.hasOwn(confirmed,'result')){recoveredResults.delete(row.id);return confirmed.result;}}catch(queryError){notify(queryError);}
   }
   throw error;
  }finally{if(row)activeIds.delete(row.id);}
 }};
}
