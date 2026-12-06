/** 共用交易核心。只接受操作意圖；價格、時間、身分與結果均由伺服器決定。 */
const crypto=require('node:crypto');
const D=require('./domain.cjs');
const Chests=require('./chests.cjs');
const Cards=require('./cards.cjs');
const {reuseTransactionReads}=require('./transaction-reads.cjs');
const {assertBattlePage,changeBattlePage}=require('./battle-page.cjs');
const pendingBattleOf=session=>session&&!session.result?{...session}:null;
function createFarmTransactions({db,player,verifiedInputEnabled=()=>false,now=Date.now,random=Math.random,enabled=()=>false,prepareProgress=null,cardRandomInt,weaponInstanceEnabled=()=>false,stoneRewards=null,allowRefinedSales=()=>true}){
 const weapons=require('./weapon-repository.cjs').createWeaponRepository({db,enabled:weaponInstanceEnabled,allowRefinedSales});
 let models;
 const load=()=>models||=Promise.all([import('./game/poultry.js'),import('./game/inventory-core.js'),import('./game/combat-rules.js'),import('./game/poultry-housing.js'),import('./game/gorilla-rules.js'),import('./game/giant-rules.js'),import('./game/cobra-rules.js'),import('./game/mole-rules.js'),import('./game/combat-progress.js'),import('./game/garden-core.js'),import('./game/guard-dog-core.js'),import('./game/ranking-core.js'),import('./game/save-core.js'),import('./game/farm-scenes-core.js'),import('./game/combat-damage.js')]);
 const positive=value=>D.integer(value,1,1000);
 const requireFarm=farm=>{if(!farm||typeof farm!=='object'||!Number.isSafeInteger(farm.coins)||farm.coins<0)D.fail('failed-precondition','農場存檔未確認');return farm;};
 async function handle(request,{admit}={}){
  let admission;
  const p=request.data||{},action=D.enumValue(p.action,['listCards','mergeCards','listWeapons','getWeapon','openChest','openChests','listChests','buyScene','buySceneAtPrice','setScene','beginBattlePage','abandonBattlePage','collectEggs','settlePoultry','cleanOwn','helpClean','tradePoultry','buyWeapon','buyMedicine','sellItem','upgradeCoop','expandWarehouse','feedPoultry','treatHen','setHousing','equipWeapon','discardItem','ensureFarm','settleTarget','searchGarden','stealEgg','homeEncounter','visitEncounter','claimEncounter','battleAttack','battleSettle','ensureWelcome','claimWelcome','readMail','deleteMail']);
  if(action==='buySceneAtPrice')D.integer(p.expectedPrice,0,Number.MAX_SAFE_INTEGER);
  if(action==='homeEncounter'&&p.collectWhenClear!==undefined&&typeof p.collectWhenClear!=='boolean')D.fail('invalid-argument','收蛋模式格式不正確');
  if(action==='visitEncounter'&&p.stealWhenClear!==undefined&&typeof p.stealWhenClear!=='boolean')D.fail('invalid-argument','偷蛋模式格式不正確');
  if(p.verifyOnly!==undefined&&typeof p.verifyOnly!=='boolean')D.fail('invalid-argument','進場驗證模式不正確');
  if(p.battlePageId!==undefined)D.requestId(p.battlePageId);
  if(['beginBattlePage','abandonBattlePage'].includes(action))D.requestId(p.battlePageId);
  const requestId=D.requestId(p.requestId),models=await load(),[P,inventory,combat,housing,,,,,,garden,dogs,ranking,save,scenes]=models;
  const qty=['tradePoultry','buyWeapon','buyMedicine','sellItem','expandWarehouse'].includes(action)?positive(p.quantity):null;
  // 交易重試沿用相同雞隻 ID／疾病亂數，避免 Firestore 重試重新抽獎。
  const ids=qty&&qty<=20?Array.from({length:qty},()=>crypto.randomUUID()):[];
  const cardRolls=await Cards.randomRolls(action==='openChest'?1:action==='openChests'?20:0,cardRandomInt);
  const rolls=Array.from({length:20},()=>random()),damageSeed=crypto.randomBytes(16).toString('hex');
  const stoneDraw=stoneRewards?.sampler();
  return db.runTransaction(async transaction=>{
   const t=reuseTransactionReads(transaction);
   if(!await enabled(t))D.fail('failed-precondition','共用交易正在維護');
   const actor=await player(request,t);
   // Invalid/revoked credentials cannot consume the current player's rate limit.
   // Admission is charged once per request; every retry still revalidates player().
   if(admit)await(admission ||= admit(actor));
   const stamp=now();let combatRollIndex=0;
   const receiptRef=db.doc('ops_farm_transactions/'+D.hash(actor.uid+':'+requestId));
   const fingerprint=D.hash((['beginBattlePage','abandonBattlePage'].includes(action)?p.battlePageId+':':'')+JSON.stringify(Object.fromEntries(Object.keys(p).filter(key=>!['requestId','battlePageId'].includes(key)).sort().map(key=>[key,p[key]]))));
   const receipt=await t.get(receiptRef);
   if(receipt.exists&&!['listChests','listWeapons','getWeapon'].includes(action)){
    if(receipt.data().fingerprint!==fingerprint)D.fail('already-exists','交易編號已用於其他操作');
    const response={...receipt.data().response,serverNow:stamp,replayed:true};
    if(!(action==='battleSettle'&&p.completionProtocol===1)&&['homeEncounter','visitEncounter','claimEncounter','battleAttack','battleSettle'].includes(action)&&!response.result?.harvest&&!response.result?.steal){const current=(await t.get(db.doc('ops_farm_active/'+D.hash(actor.uid+':'+actor.groupId)))).data();assertBattlePage(current,p.battlePageId);if(response.result?.challenge&&current?.id!==response.result.challenge.id)D.fail('failed-precondition','舊戰鬥已作廢，請重新進入村落');}
    // 通知準備的收據仍防重；戰鬥提示須讀取目前狀態，不能重播已結束的舊挑戰。
    if(action==='ensureWelcome')response.result={...response.result,pendingBattle:pendingBattleOf((await t.get(db.doc('ops_farm_active/'+D.hash(actor.uid+':'+actor.groupId)))).data())};
    if(['openChest','openChests','mergeCards'].includes(action))response.result={...response.result,farm:(await t.get(db.doc(`groups/${actor.groupId}/users/${actor.accountId}`))).data()?.farm};
    return response;
   }
   const farmRef=db.doc(`groups/${actor.groupId}/users/${actor.accountId}`),sessionRef=db.doc('ops_farm_active/'+D.hash(actor.uid+':'+actor.groupId));
   const [owner,sessionSnapshot]=await Promise.all([t.get(farmRef),action==='ensureFarm'?Promise.resolve(null):t.get(sessionRef)]);
   if(['beginBattlePage','abandonBattlePage'].includes(action)){
    const current=sessionSnapshot.data()||null;
    if(owner.data()?.farm?.weaponMigrationState==='staging')D.fail('failed-precondition','武器移轉中，請稍後進場');
    if(action==='abandonBattlePage')assertBattlePage(current,p.battlePageId);
    const next=changeBattlePage({farm:owner.data()?.farm,session:current,pageId:p.battlePageId,stamp,close:action==='abandonBattlePage'});
    next.session.completionClientProtocol=p.completionProtocol===1&&p.inputProtocol===1?1:0;
    next.session.ravenProtocol=p.ravenProtocol===1&&p.inputProtocol===1?1:0;
    next.session.combatProtocol=[2,4].includes(p.combatProtocol)?p.combatProtocol:0;
    next.session.damageProtocol=p.damageProtocol===4||p.combatProtocol===4?4:0;
    next.session.refinementDamageProtocol=p.refinementDamageProtocol===5?5:0;
    const inputAdmission=action==='beginBattlePage'&&await verifiedInputEnabled(t,actor),W=require('./weapon-repository.cjs'),header=action==='beginBattlePage'&&owner.data()?.farm?.weaponSchemaVersion===2?(await t.get(db.doc(W.ownerPath(actor)))).data():null;
    if(action==='abandonBattlePage'&&current?.inputProtocol===1){next.session.inputProtocol=1;next.session.inputClientProtocol=current.inputClientProtocol||0;}
    if(inputAdmission||header?.combatInputProtocol===1){W.assertOwner(actor,header);if(header.status!=='active')D.fail('failed-precondition','請先完成武器個體化');next.session.inputProtocol=1;next.session.inputClientProtocol=p.inputProtocol===1?1:0;if(header.combatInputProtocol!==1)t.update(db.doc(W.ownerPath(actor)),{combatInputProtocol:1});}
    if(Object.keys(next.patch).length)t.update(farmRef,next.patch);
    t.set(sessionRef,next.session);
    const response={result:{protocolVersion:1,completionProtocol:next.session.completionClientProtocol,battlePageId:p.battlePageId,abandoned:next.abandoned},serverNow:stamp};
    t.create(receiptRef,{uid:actor.uid,accountId:actor.accountId,groupId:actor.groupId,fingerprint,createdAt:stamp,response});return response;
   }
   if(action==='ensureFarm'){
    if(owner.exists){if(!save.isFarmSave(owner.data()?.farm))D.fail('failed-precondition','存檔資料不完整，停止自動初始化');const response={result:owner.data().farm,serverNow:stamp};t.create(receiptRef,{fingerprint,response,createdAt:stamp});return response;}
    const creation=db.doc(farmRef.path+'/farm_meta/creation');if(p.canCreate===false||(await t.get(creation)).exists)D.fail('failed-precondition','原有存檔遺失，禁止重建');
    const fresh=save.initialFarm(stamp),response={result:fresh,serverNow:stamp};t.create(farmRef,{farm:fresh});t.create(creation,{groupId:actor.groupId,accountId:actor.accountId,createdAt:stamp});t.create(receiptRef,{fingerprint,response,createdAt:stamp});return response;
   }
   const farm=await Cards.trustedFarm(t,db,actor,requireFarm(owner.data()?.farm)),session=sessionSnapshot.data()||null;
   if(['listWeapons','getWeapon'].includes(action)){const result=action==='listWeapons'?await weapons.list(t,actor,farm,{cursor:p.cursor,weaponId:p.weaponId||null,pageSize:p.pageSize??20}):await weapons.get(t,actor,farm,p.instanceId);return{serverNow:stamp,result};}
   if(farm.weaponMigrationState==='staging'&&['mergeCards','homeEncounter','visitEncounter','claimEncounter','battleAttack','battleSettle','equipWeapon','buyWeapon','sellItem','discardItem','openChest','openChests'].includes(action))D.fail('failed-precondition','武器移轉中，請稍後以原交易重試');
   if(action==='listCards')return{serverNow:stamp,result:await Cards.list(t,db,actor)};
   if(action==='listChests')return{serverNow:stamp,result:await Chests.list({db,t,actor,status:p.status,cursor:p.cursor})};
   if(!['openChest','openChests','mergeCards'].includes(action))assertBattlePage(session,p.battlePageId);
   if(!save.isFarmSave(farm))D.fail('failed-precondition','存檔資料不完整，停止交易');
   let patch={},result={},event=null,targetRef=null,targetPatch=null,targetFarm=null,nextSession=session;
   const mailWrites=[];let cardAwards=[];
   const apply=(old,changes)=>{const value=structuredClone(old);for(const [path,next]of Object.entries(changes)){const keys=path.split('.').slice(1);let at=value;for(const key of keys.slice(0,-1))at=at[key]||=( {} );at[keys.at(-1)]=next;}return value;};
   const combatActions=['homeEncounter','visitEncounter','claimEncounter','battleAttack','battleSettle'];
   if(session&&!session.result&&!combatActions.includes(action)&&!['openChest','openChests','settlePoultry','settleTarget','ensureWelcome','readMail','deleteMail'].includes(action))D.fail('failed-precondition','請先完成怪物戰鬥結算');
   const readTarget=async(groupId,accountId,battle=false)=>{
    D.id(groupId);D.id(accountId);const group=(await t.get(db.doc('groups/'+groupId))).data(),own=groupId===actor.groupId?group:(await t.get(db.doc('groups/'+actor.groupId))).data();
    const allowed=!!group?.members?.includes(accountId)&&!!own?.members?.includes(actor.accountId)&&(groupId===actor.groupId||group.farmVillageVisibility==='public'&&own.farmVillageVisibility==='public');
    if(!allowed&&!battle)D.fail('permission-denied','無法拜訪此村落');
    const ref=db.doc(`groups/${groupId}/users/${accountId}`);
    const [data,profiles]=await Promise.all([ref.path===farmRef.path?Promise.resolve(owner):t.get(ref),accountId!==actor.accountId?t.get(db.collection('users').where('accountId','==',accountId).limit(2)):Promise.resolve(null)]);
    // 自家目標名稱已由 player 驗證取得，不需要再做 accountId 查詢。
    let name=actor.name||accountId;
    if(profiles)name=profiles.size===1?profiles.docs[0].data().name:accountId;
    let targetFarm=battle&&!allowed?null:requireFarm(data.data()?.farm);
    if(targetFarm){
     const uid=accountId===actor.accountId?actor.uid:profiles?.size===1?profiles.docs[0].id:null;
     if(uid)targetFarm=await Cards.trustedFarm(t,db,{uid,groupId,accountId},targetFarm);
     else if(targetFarm.cardProductionSpeedBp)D.fail('failed-precondition','目標農場個人檔案不唯一或遺失，無法安全核對圖鑑加成');
    }
    if(targetFarm&&!save.isFarmSave(targetFarm))D.fail('failed-precondition','目標存檔資料不完整');
    return{groupId,accountId,name,group,actorGroup:own,ref,allowed,farm:targetFarm};
   };
   const spend=amount=>{if(!Number.isSafeInteger(amount)||amount<0||farm.coins<amount)D.fail('failed-precondition','金幣不足');patch['farm.coins']=farm.coins-amount;};
   const capacity=n=>{if(inventory.getUsedSpace(farm)+n>(farm.warehouseLimit||10))D.fail('failed-precondition','倉庫容量不足');};
   const collect=()=>{
    if(!nextSession||nextSession.harvested||nextSession.targetGroupId!==actor.groupId||nextSession.targetAccountId!==actor.accountId||!nextSession.harvestPermit&&nextSession.result?.outcome!=='win')D.fail('failed-precondition','請先確認雞舍狀態及完成怪物結算');
    const collected=P.collectPoultry(farm,stamp);if(!collected.total)D.fail('failed-precondition',collected.remaining?'倉庫空間不足':'沒有可收取的雞蛋');
    Object.assign(patch,collected.patch,{'farm.reportHarvestedEggs':(farm.reportHarvestedEggs||0)+collected.total});
    if(nextSession.result)nextSession={...nextSession,harvested:true};
    event={type:'COLLECT_EGG_ACTION',collected:collected.total};return collected;
   };
   // 直接偷蛋與確認後偷蛋共用相同交易邏輯，不接受客戶端指定成功、數量或冷卻。
   const steal=async(target,rollOffset=0)=>{
    const session=nextSession;let result;
    if(!session||session.targetGroupId!==target.groupId||session.targetAccountId!==target.accountId||!session.visitPermit&&!session.kind)D.fail('failed-precondition','請先進入此村落並完成怪物事件');
    // 農場以群組＋帳號識別；同一帳號在另一村落的雞舍是獨立存檔，仍適用跨村落偷蛋規則。
    if(target.groupId===actor.groupId&&target.accountId===actor.accountId)D.fail('invalid-argument','不能偷自己的蛋');
    const key=encodeURIComponent(JSON.stringify([target.groupId,target.accountId])).replaceAll('.', '%2E');
    if(stamp<dogs.stealBlockedUntil(farm,key,target.groupId===actor.groupId?target.accountId:null))D.fail('failed-precondition','這座雞舍仍在禁偷時間內');
    if(!(target.farm.eggsReady>0))D.fail('failed-precondition','手腳太慢，蛋不見了');capacity(1);
    const interception=dogs.guardDogInterception(target.farm,rolls[rollOffset],stamp),blockMs=interception?.breed.blockMs||3600000;
    patch={'farm.villageStealCooldowns':{...farm.villageStealCooldowns,[key]:stamp},'farm.villageStealBlockedUntil':{...farm.villageStealBlockedUntil,[key]:stamp+blockMs},'farm.moral':Math.max(0,(farm.moral??100)-5)};
    result={success:!interception,blockMs:interception?blockMs:0,blockedUntil:stamp+blockMs,transactionId:receiptRef.id,totalEggs:0,eggSources:[]};
    const notice=db.doc(target.ref.path+'/farm_notifications/'+(interception?'guard-':'visit-')+receiptRef.id);
    if(!interception){
     const egg=P.takePoultryEgg(target.farm,rolls[rollOffset+1],stamp),breed=P.BREEDS[egg.breed];targetRef=target.ref;targetFarm=target.farm;targetPatch=egg.patch;
     patch['farm.'+breed.eggKey]=(farm[breed.eggKey]||0)+1;Object.assign(patch,ranking.theftRankingPatch(farm,{now:stamp,publicVillage:(await t.get(db.doc('groups/'+actor.groupId))).data()?.farmVillageVisibility==='public'}));
     patch['farm.reportStolenEggs']=(farm.reportStolenEggs||0)+1;
     // 待收蛋只按品種存放，沒有蛋→母雞 ID 關聯；只能回傳實際品種，不能從雞群猜來源。
     result.eggName=breed.eggName;result.eggBreed=egg.breed;result.totalEggs=egg.quantity;result.eggSources=[{henId:null,breed:egg.breed,quantity:egg.quantity}];mailWrites.push(()=>t.create(notice,{type:'visitor',title:'訪客來訪',note:'訪客來偷蛋',createdAt:stamp,readAt:null}));
    }else{
     const body=`${target.name||target.accountId}的${interception.breed.name}成功攔截${actor.name||actor.accountId}偷蛋，保護了雞蛋！對方 ${blockMs/3600000} 小時內無法再偷這座雞舍。`;
     const config=(await t.get(db.doc('groups/'+target.groupId+'/settings/gameConfig'))).data(),roomRef=typeof config?.targetRoomId==='string'&&!config.targetRoomId.includes('/')?db.doc('rooms/'+config.targetRoomId):null,room=roomRef?await t.get(roomRef):null;
     mailWrites.push(()=>{t.create(notice,{type:'system',title:'護衛犬成功保護雞蛋',body,createdAt:stamp,readAt:null});if(room?.data()?.groupId===target.groupId){t.set(db.doc('messages/guard-'+receiptRef.id),{groupId:target.groupId,roomId:roomRef.id,sender:'村落廣播',text:body,timestamp:new Date(stamp),isSystem:true,time:new Intl.DateTimeFormat('zh-TW',{hour:'2-digit',minute:'2-digit',hour12:false,timeZone:'Asia/Taipei'}).format(stamp)});t.update(roomRef,{lastMessage:'村落廣播: '+body,lastMessageTime:new Date(stamp)});}});
    }
    return result;
   };
   if(action==='openChest'){
    const opened=await Chests.open({db,t,actor,farm,id:p.chestId,stamp,roll:rolls[19],cardRolls:cardRolls[0],stoneRewards,stoneDraw,blocked:!!session&&!session.result});patch=opened.patch;result=opened.result;cardAwards=opened.newCards||[];mailWrites.push(opened.commit);
   }else if(action==='openChests'){
    const opened=await Chests.openMany({db,t,actor,farm,ids:p.chestIds,stamp,rolls,cardRolls,stoneRewards,stoneDraw,blocked:!!session&&!session.result});patch=opened.patch;result=opened.result;cardAwards=opened.newCards||[];mailWrites.push(opened.commit);
   }else if(action==='mergeCards'){
    const changed=await Cards.change({db,t,actor,farm,stamp,merge:{cardId:p.cardId,tier:p.tier,expectedRevision:p.expectedRevision}});patch=changed.patch;result={...changed.result,merged:{cardId:p.cardId,fromTier:p.tier,toTier:p.tier+1}};mailWrites.push(changed.commit);
   }else if(combatActions.includes(action)){
    if(session?.inputProtocol===1&&session.inputClientProtocol!==1)D.fail('failed-precondition','請更新遊戲後再開始戰鬥；原經濟交易仍可確認');
    if(await verifiedInputEnabled(t,actor)&&session?.inputProtocol!==1)D.fail('failed-precondition','請重新進入遊戲以啟用新版戰鬥輸入');
    // 切換雞舍時仍可能需要先結算舊戰鬥；任何損失都必須使用原戰鬥目標，不能套到新雞舍。
    const target=session&&!session.result?await readTarget(session.targetGroupId,session.targetAccountId,true):action==='homeEncounter'&&p.collectWhenClear===true?await readTarget(actor.groupId,actor.accountId):await readTarget(p.targetGroupId||actor.groupId,p.targetAccountId||actor.accountId);
    if(farm.weaponSchemaVersion===2&&(!session||session.result)){const h=await weapons.owner(t,actor,farm);if(h.combatInputProtocol===1&&session?.inputProtocol!==1)D.fail('failed-precondition','請重新進入新版遊戲以開始戰鬥');const melee=await weapons.get(t,actor,farm,h.equippedMeleeInstanceId,h),bow=h.equippedBowInstanceId?await weapons.get(t,actor,farm,h.equippedBowInstanceId,h):null;if(melee.weaponId!==h.equippedWeapon||(bow?.weaponId||null)!==h.equippedBow)D.fail('failed-precondition','裝備個體與種類不一致');}
    const response=await require('./farm-combat.cjs').combatCommand({action,p,actor,farm,target,stamp,session,random:()=>rolls[combatRollIndex++%rolls.length],models,id:receiptRef.id,damageSeed,combatSettings:()=>require('./combat-balance.cjs').config(db,t),weaponAbilities:balance=>require('./weapon-abilities.cjs').equippedAbilities({db,t,actor,farm,balance}),encounterSettings:()=>require('./encounters.cjs').config(db,t)});
    patch=response.patch;result=response.result;event=response.event;nextSession=response.session;if(nextSession&&session?.combatProtocol!==undefined)nextSession={...nextSession,completionClientProtocol:session.completionClientProtocol||0,ravenProtocol:session.ravenProtocol||0,combatProtocol:session.combatProtocol,damageProtocol:session.damageProtocol??0,refinementDamageProtocol:session.refinementDamageProtocol??0,...(session.inputProtocol===1?{inputProtocol:1,inputClientProtocol:session.inputClientProtocol||0}:{})};
    // Only a newly verified victory contributes, in the same atomic settlement.
    // readTarget already loaded the actor village; do not add another read.
    if(event?.type==='DEFEAT_MONSTER')Object.assign(patch,ranking.monsterRankingPatch(farm,{now:stamp,publicVillage:target.actorGroup?.farmVillageVisibility==='public',monster:event.monster}));
    if(response.targetFarm){if(target.ref.path===farmRef.path)Object.assign(patch,{'farm.readyEggs':response.targetFarm.readyEggs,'farm.eggsReady':response.targetFarm.eggsReady,'farm.hensState':response.targetFarm.hensState,'farm.hens':response.targetFarm.hens,'farm.poultryVersion':response.targetFarm.poultryVersion,'farm.lastLayTime':response.targetFarm.lastLayTime,'farm.cleanliness':response.targetFarm.cleanliness});else{targetRef=target.ref;targetFarm=response.targetFarm;targetPatch={};}}
    // 僅將原本可直接收蛋的分支合併。未結束的怪物仍回傳 challenge；逾時／勝利補結算保留原流程及獨立事件。
    if(action==='homeEncounter'&&p.collectWhenClear===true&&result===null)result={kind:null,harvest:collect()};
    // 合併模式使用獨立亂數，避免「未抽到怪物」改變護衛犬攔截率或雞蛋種類分布。
    if(action==='visitEncounter'&&p.stealWhenClear===true&&result===null)result={kind:null,steal:await steal(target,18)};
   }else if(action==='settleTarget'){
    const target=await readTarget(p.targetGroupId,p.targetAccountId);targetRef=target.ref;targetFarm=target.farm;targetPatch=P.poultryPatch(P.settlePoultry(target.farm,stamp));
   }else if(action==='searchGarden'){
    if(p.targetAccountId)await readTarget(p.targetGroupId,p.targetAccountId);
    if(farm.moleChallenge)D.fail('failed-precondition','請先擊退地鼠');
    const found=garden.gardenFindForRoll(1+Math.floor(rolls[0]*garden.GARDEN_ROLL_SIZE));result={caught:false,foundType:found};
    if(found&&inventory.getUsedSpace(farm)<(farm.warehouseLimit||10)){patch['farm.'+found]=(farm[found]||0)+1;patch['farm.gardenCatchCount']=(farm.gardenCatchCount||0)+1;result.caught=true;}
   }else if(action==='stealEgg'){
    result=await steal(await readTarget(p.targetGroupId,p.targetAccountId));
   }else if(['ensureWelcome','claimWelcome','readMail','deleteMail'].includes(action)){
    const welcomeId='welcome-v1',reward={coins:1000,worms:8,earthworms:4},mail=owner.data().farmMail||{};
    if(action==='ensureWelcome'){
     // 只準備通知、不發獎；回傳目前頁面仍有效的戰鬥，新頁登記已先作廢上一頁會話。
     result={pendingBattle:pendingBattleOf(session)};
     if(!mail.welcomeCreatedAt&&!mail.welcomeClaimedAt)mailWrites.push(()=>{t.set(db.doc(farmRef.path+'/farm_notifications/'+welcomeId),{type:'system',title:'系統通知',body:'歡迎加入咕咕村落，若您有任何疑問，歡迎隨時與我們連絡，感謝您的支持，祝您遊戲愉快',reward,createdAt:stamp,claimedAt:null,readAt:null});t.update(farmRef,{farmMail:{...mail,welcomeCreatedAt:stamp}});});
    }else if(action==='claimWelcome'){
     const ref=db.doc(farmRef.path+'/farm_notifications/'+welcomeId),notice=(await t.get(ref)).data();if(!notice)D.fail('not-found','通知已刪除，無法領取');result=false;
     if(!mail.welcomeClaimedAt&&!notice.claimedAt){for(const [key,value]of Object.entries(reward))patch['farm.'+key]=(farm[key]||0)+value;mailWrites.push(()=>{t.update(ref,{claimedAt:stamp});t.update(farmRef,{farmMail:{...mail,welcomeClaimedAt:stamp}});});result=true;}
    }else{
     if(!Array.isArray(p.ids)||p.ids.length>100)D.fail('invalid-argument','一次最多處理 100 則通知');
     const refs=[...new Set(p.ids)].map(id=>db.doc(farmRef.path+'/farm_notifications/'+D.id(id))),snaps=await Promise.all(refs.map(ref=>t.get(ref)));
     mailWrites.push(()=>refs.forEach((ref,i)=>{if(action==='deleteMail')t.delete(ref);else if(snaps[i].exists&&!snaps[i].data().readAt)t.update(ref,{readAt:stamp});}));result=stamp;
    }
   }else if(action==='collectEggs'){
    result=collect();
   }else if(action==='settlePoultry'){
    const state=P.settlePoultry(farm,stamp),added=Object.values(state.ready).reduce((a,b)=>a+b,0)-(farm.eggsReady||0);
    const risk=state.cleanliness>80?.5:state.cleanliness>50?.2:0;
    if(added>0)state.hens.forEach((hen,i)=>{if(!hen.isSick&&rolls[i]<risk){hen.isSick=true;hen.sickTimestamp=stamp;}});
    patch=P.poultryPatch(state);
   }else if(action==='buyScene'||action==='buySceneAtPrice'||action==='setScene'){
    const id=D.enumValue(p.sceneId,Object.keys(scenes.FARM_SCENES));
    if(action==='buySceneAtPrice'&&p.expectedPrice!==scenes.FARM_SCENES[id].price)D.fail('failed-precondition','商店售價已更新，請重新整理後再購買');
    try{patch=action!=='setScene'?scenes.scenePurchasePatch(farm,id):scenes.sceneSelectionPatch(farm,id);}catch(error){D.fail('failed-precondition',error.message);}
    result={sceneId:id,ownedSceneIds:action!=='setScene'?scenes.ownedSceneIds({...farm,ownedSceneIds:patch['farm.ownedSceneIds']}):scenes.ownedSceneIds(farm),activeSceneId:action==='setScene'?id:scenes.activeSceneId(farm),coins:patch['farm.coins']??farm.coins};
   }else if(action==='cleanOwn'){
    if(!(farm.cleanliness>0))D.fail('failed-precondition','雞舍已經乾淨');patch={'farm.cleanliness':0};
   }else if(action==='helpClean'){
    const targetGroupId=D.id(p.targetGroupId),targetAccountId=D.id(p.targetAccountId);
    // 同帳號在不同群組有獨立雞舍；只有同群組同帳號才是自己的目前雞舍。
    if(targetGroupId===actor.groupId&&targetAccountId===actor.accountId)D.fail('invalid-argument','請在自家雞舍使用清潔功能');
    const group=(await t.get(db.doc('groups/'+targetGroupId))).data();
    const ownGroup=targetGroupId===actor.groupId?group:(await t.get(db.doc('groups/'+actor.groupId))).data();
    if(!group?.members?.includes(targetAccountId)||(targetGroupId!==actor.groupId&&(group.farmVillageVisibility!=='public'||ownGroup?.farmVillageVisibility!=='public')))D.fail('permission-denied','無法拜訪此村落');
    targetRef=db.doc(`groups/${targetGroupId}/users/${targetAccountId}`);
    const target=requireFarm((await t.get(targetRef)).data()?.farm);targetFarm=target;
    if(!(target.cleanliness>0))D.fail('failed-precondition','對方雞舍已經乾淨');
    targetPatch={'farm.cleanliness':Math.max(0,target.cleanliness-30)};
    patch={'farm.moral':Math.min(100,(farm.moral??100)+3)};
    // 任務仍要求其他玩家；跨群組清潔自己的雞舍不產生他人清潔事件。
    if(targetAccountId!==actor.accountId)event={type:'HELP_CLEAN_OTHER',targetGroupId,targetAccountId};
   }else if(action==='tradePoultry'){
    if(qty>20)D.fail('invalid-argument','雞隻交易數量不正確');
    patch=P.tradePoultry(farm,D.enumValue(p.breed,Object.keys(P.BREEDS)),qty,D.enumValue(p.direction,['buy','sell']),stamp,ids);
   }else if(action==='buyWeapon'||action==='buyMedicine'){
    const item=action==='buyMedicine'?'medicines':D.id(p.item),price=action==='buyMedicine'?10:(Object.hasOwn(combat.WEAPONS_CONFIG,item)?combat.WEAPONS_CONFIG[item].buyPrice:null);
    if(action==='buyWeapon'&&combat.WEAPONS_CONFIG[item]?.purchasable===false)D.fail('failed-precondition',`${combat.WEAPONS_CONFIG[item].name}尚未開賣`);
    if(!price)D.fail('invalid-argument','此商品不可購買');capacity(qty);spend(price*qty);patch['farm.'+item]=(farm[item]||0)+qty;
   }else if(action==='sellItem'){
    const item=D.id(p.item),weapon=Object.hasOwn(combat.WEAPONS_CONFIG,item)?combat.WEAPONS_CONFIG[item]:null,egg=Object.values(P.BREEDS).find(b=>b.eggKey===item);
    // 價格依現有 ShopScene／constants／boss rules，不接受客戶端 unitPrice。
    const otherPrices={moonstones:1000,honey:300,ancientStones:600,sweetPotatoes:300,cobraFangs:600,eagleFeathers:300,worms:1,earthworms:3,wolfFangs:20,tigerPelts:50,dragonScales:200,gorillaFangs:300};
    const price=weapon?.sellPrice??egg?.eggPrice??(Object.hasOwn(otherPrices,item)?otherPrices[item]:null);
    if(!price)D.fail('invalid-argument','此商品尚未接上後端出售');
    if(weapon&&farm.weaponSchemaVersion!==2&&(farm.equippedWeapon===item||farm.equippedBow===item))D.fail('failed-precondition','請先卸下武器');
    if((farm[item]||0)<qty)D.fail('failed-precondition','物品不足');patch={'farm.coins':farm.coins+price*qty,['farm.'+item]:farm[item]-qty};
   }else if(action==='upgradeCoop'){
    const level=D.integer(p.level,2,3);if((farm.coopLevel||1)>=level)D.fail('failed-precondition','已有更高級雞舍');spend(level===2?3000:10000);patch['farm.coopLevel']=level;
   }else if(action==='expandWarehouse'){spend(qty*100);patch['farm.warehouseLimit']=(farm.warehouseLimit||10)+qty*10;
   }else if(action==='feedPoultry'){
    patch=P.feedPoultry(farm,D.enumValue(p.item,['worms','earthworms']),D.enumValue(p.breed,Object.keys(P.BREEDS)),stamp);
   }else if(action==='treatHen'){
    patch=housing.treatmentPatch(farm,{...(p.henId?{id:D.id(p.henId)}:{}),roll:rolls[0],now:stamp});
   }else if(action==='setHousing'){
    const breed=D.enumValue(p.breed,Object.keys(P.BREEDS)),count=D.integer(p.outdoorCount,0,20);
    patch=housing.housingPatch(farm,{...housing.outdoorCounts(farm),[breed]:count});
   }else if(action==='equipWeapon'){
    const item=D.enumValue(p.item,Object.keys(combat.WEAPONS_CONFIG));
    if(!(farm[item]>0)&&!(farm.weaponSchemaVersion===2&&item==='club'))D.fail('failed-precondition','倉庫已沒有這把武器');
    const slot=combat.WEAPONS_CONFIG[item].ranged?'equippedBow':'equippedWeapon',equipped=farm[slot]===item;
    if(typeof p.currentlyEquipped!=='boolean'||farm.weaponSchemaVersion!==2&&p.currentlyEquipped!==equipped)D.fail('failed-precondition','裝備狀態已變更');
    patch['farm.'+slot]=equipped?(slot==='equippedBow'?null:'club'):item;
   }else if(action==='discardItem'){
    const item=D.enumValue(p.item,inventory.INVENTORY_KEYS);
    if(!(farm[item]>0))D.fail('failed-precondition','物品不足');patch['farm.'+item]=farm[item]-1;
    if(farm[item]===1){if(farm.equippedWeapon===item)patch['farm.equippedWeapon']='club';if(farm.equippedBow===item)patch['farm.equippedBow']=null;}
   }
   if(cardAwards.length){const changed=await Cards.change({db,t,actor,farm:apply(farm,patch),stamp,rewards:cardAwards});Object.assign(patch,changed.patch);mailWrites.push(changed.commit);}
   const chestWrite=await Chests.drop({db,t,actor,farm,patch,session:nextSession,event,stamp,roll:rolls[18],stoneRewards});if(chestWrite)mailWrites.push(chestWrite);
   const response={transactionId:receiptRef.id,action,serverNow:stamp,result};
   if(['openChest','openChests','mergeCards'].includes(action))response.result={...result,farm:apply(farm,patch)};
   const progressWrite=event&&prepareProgress?await prepareProgress(t,actor,{...event,id:receiptRef.id,producer:'farm-transactions-v1',occurredAt:stamp},stamp):null;
   if(progressWrite?.dailyProgress)response.dailyProgress=progressWrite.dailyProgress;
   const next=apply(farm,patch);
   const weaponWrite=await weapons.prepareChange({t,actor,before:farm,next,source:receiptRef.id,stamp,action,p});
   if(Object.keys(patch).length){if(!Number.isSafeInteger(next.coins)||next.coins<0||inventory.INVENTORY_KEYS.some(key=>key in next&&(!Number.isSafeInteger(next[key])||next[key]<0)))D.fail('failed-precondition','存檔數值不正確，未變更資源');t.update(farmRef,{farm:next});}if(targetRef)t.update(targetRef,{farm:apply(targetFarm,targetPatch)});
   if(['openChest','openChests','mergeCards'].includes(action))response.result={...result,farm:next};
   weaponWrite();
   if(nextSession!==session)t.set(sessionRef,nextSession);for(const write of mailWrites)write();progressWrite?.();
   t.create(receiptRef,{uid:actor.uid,accountId:actor.accountId,groupId:actor.groupId,fingerprint,createdAt:stamp,response});
   // 此流水與經濟變更原子提交，但在所有經濟欄位完成 Rules 保護前不啟用每日任務 consumer。
   if(event)t.create(db.doc('ops_verified_farm_events/'+receiptRef.id),{...event,...(event.type==='DEFEAT_MONSTER'?{analytics:{battleDurationMs:Math.max(0,stamp-nextSession.startedAt),battleRewardCoins:0,rewards:result?.rewards||[]}}:{}),uid:actor.uid,accountId:actor.accountId,groupId:actor.groupId,success:true,producer:'farm-transactions-v1',occurredAt:stamp});
   return response;
  });
 }
 return{handle};
}
module.exports={createFarmTransactions};
