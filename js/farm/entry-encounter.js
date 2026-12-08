/** 進場確認與戰鬥期間只允許戰鬥操作，不能藉場景物件送出其他經濟交易。 */
export function farmActionsBlocked(scene, pendingBattle = false) {
    return pendingBattle || scene.targetAssetsPending || scene.entryChecked === false || scene.checkingEntry || scene.resumingPendingBattle ||
        scene.preparingEncounter || scene.preparingGiant || scene.preparingCobra || scene.preparingMole ||
        ['capybaraEncounter','ravenEncounter','hornetEncounter','giantEncounter','moleEncounter','cobraEncounter','eagleEncounter','dragonEncounter','gorillaEncounter'].some(key => scene[key] && !scene[key].destroyed && !scene[key].settled) ||
        ['wolf','tiger'].some(key => scene[key]?.active && !scene[key].getData('resolved'));
}

/** Only the plain entry authorization is retried; farmCommand preserves its original request ID. */
export async function confirmEntryEncounter(request,{isActive=()=>true,wait=ms=>new Promise(resolve=>setTimeout(resolve,ms)),recover}={}){
 try{return await request();}catch(error){
  if(!isActive())throw error;
  // Confirm old receipts only; never replay an economic mutation to unblock entry.
  if(error?.code==='ops/recovery-pending'){
   if(!recover||!await recover()||!isActive())throw error;
   return request();
  }
  if(!['ops/timeout','functions/unauthenticated','functions/unavailable','functions/deadline-exceeded'].includes(error?.code))throw error;
  await wait(600);if(!isActive())throw error;
  return request();
 }
}
