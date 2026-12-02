import test from 'node:test';
import assert from 'node:assert/strict';
import { farmActionsBlocked } from '../js/farm/entry-encounter.js';
test('進場確認、所有怪物種類與結算期間攔住農場物件；結算完成才開放',()=>{
 assert.equal(farmActionsBlocked({entryChecked:false}),true);
 for(const flag of ['checkingEntry','resumingPendingBattle','preparingEncounter','preparingGiant','preparingCobra','preparingMole'])assert.equal(farmActionsBlocked({entryChecked:true,[flag]:true}),true);
 for(const key of ['giantEncounter','moleEncounter','cobraEncounter','eagleEncounter','dragonEncounter','gorillaEncounter']){
  const scene={entryChecked:true,[key]:{settled:false}};assert.equal(farmActionsBlocked(scene),true);scene[key].settled=true;assert.equal(farmActionsBlocked(scene),false);
 }
 for(const key of ['wolf','tiger']){let resolved=false;const scene={entryChecked:true,[key]:{active:true,getData:()=>resolved}};assert.equal(farmActionsBlocked(scene),true);resolved=true;assert.equal(farmActionsBlocked(scene),false);}
 assert.equal(farmActionsBlocked({entryChecked:true},true),true,'等候後端戰鬥結算仍需鎖住其他物件');
 assert.equal(farmActionsBlocked({entryChecked:true}),false);
});

test('進場確認期間 HUD 隱藏導覽；一般交易不被誤認為怪物',async()=>{
 const {hasFarmHudEncounter}=await import('../js/farm/hud-ui.js');
 assert.equal(hasFarmHudEncounter({entryChecked:false}),true);
 assert.equal(hasFarmHudEncounter({entryChecked:true,checkingEntry:true}),true);
 assert.equal(hasFarmHudEncounter({entryChecked:true,isHarvesting:true}),false);
});

test('plain entry retries one transient authorization failure, but never permission/update or departed scenes',async()=>{
 const{confirmEntryEncounter}=await import('../js/farm/entry-encounter.js');
 for(const code of ['ops/timeout','functions/unauthenticated','functions/unavailable','functions/deadline-exceeded']){let calls=0;const result=await confirmEntryEncounter(async()=>{if(++calls===1)throw Object.assign(Error('temporary'),{code});return{kind:null};},{wait:async()=>{}});assert.equal(calls,2);assert.equal(result.kind,null);}
 for(const code of ['functions/permission-denied','functions/failed-precondition','ops/update-required','ops/other-tab']){let calls=0;await assert.rejects(confirmEntryEncounter(async()=>{calls++;throw Object.assign(Error('stop'),{code});},{wait:async()=>{}}));assert.equal(calls,1);}
 let calls=0;await assert.rejects(confirmEntryEncounter(async()=>{calls++;throw Object.assign(Error('offline'),{code:'functions/unavailable'});},{wait:async()=>{}}));assert.equal(calls,2,'no unbounded retries');
 let active=true;calls=0;await assert.rejects(confirmEntryEncounter(async()=>{calls++;throw Object.assign(Error('offline'),{code:'functions/unavailable'});},{isActive:()=>active,wait:async()=>{active=false;}}));assert.equal(calls,1,'a departed scene never resends');
});
