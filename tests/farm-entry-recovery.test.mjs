import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {confirmEntryEncounter} from '../js/farm/entry-encounter.js';
import {battleAttackAvailable} from '../js/farm/combat-damage.js';
import {independentBattleCommand} from '../js/farm/transaction-journal.js';
import {createFarmSafetyRuntime} from '../js/farm/safety-runtime.js';

const pending=()=>Object.assign(Error('pending receipt'),{code:'ops/recovery-pending'});
const memory=()=>{const m=new Map();return{get length(){return m.size;},key:i=>[...m.keys()][i],getItem:k=>m.get(k)||null,setItem:(k,v)=>m.set(k,v),removeItem:k=>m.delete(k)};};
function fixture(request,context=()=>({user:{docId:'profile'},accountId:'alice',groupId:'group'})){
 const events=new EventTarget(),storage=memory();
 const runtime=createFarmSafetyRuntime({context,storage,session:memory(),events,
  locks:{request:async(_name,_options,run)=>run({})},channelFactory:()=>({close(){}}),page:{close(){}},ui:{show(){},sync(){}},fetcher:async()=>({ok:false}),request});
 return{runtime,events,close:()=>events.dispatchEvent(new Event('pagehide'))};
}

test('entry authorizes independently; completed economic receipts are still recovered without replay',async()=>{
 const calls=[];let status='unknown',authorizations=0;
 const f=fixture(async(action,payload)=>{calls.push({action,payload});return{result:{status}};});
 try{
  f.runtime.journal.begin('buyWeapon',{item:'katana',quantity:1},'purchase-original');
  const request=()=>f.runtime.execute('homeEncounter',{},'entry-original',async()=>{authorizations++;return{kind:null};});
  const result=await confirmEntryEncounter(request);
  status='completed';await f.runtime.recover();
  assert.deepEqual(result,{kind:null});assert.equal(authorizations,1);
  assert.ok(calls.every(c=>['getFarmTransactionResult','resolveFarmTransaction'].includes(c.action)&&c.payload.transactionId==='purchase-original'));
  assert.equal(f.runtime.journal.list().length,0);assert.equal(f.runtime.blocked,null);
 }finally{f.close();}
});

test('unknown receipt does not block server-authorized entry, attacks or settlement; unrelated economic writes proceed',async()=>{
 const calls=[];let authorizations=0;
 const f=fixture(async action=>{calls.push(action);return{result:{status:'unknown'}};});
 try{
  f.runtime.journal.begin('buyWeapon',{item:'katana',quantity:1},'purchase-original');
  for(const [action,payload] of [['homeEncounter',{}],['visitEncounter',{targetGroupId:'B',targetAccountId:'bob'}],['claimEncounter',{}],['battleAttack',{battleId:'battle-original'}],['battleSettle',{battleId:'battle-original'}]]){
   await f.runtime.execute(action,payload,'battle-command-'+authorizations,async()=>{authorizations++;return{authorized:true};});
  }
  assert.equal(authorizations,5);assert.equal(f.runtime.blocked,'recovery');assert.equal(f.runtime.combatBlocked,false);
  assert.equal(f.runtime.journal.list()[0].id,'purchase-original');
  let spent=0;
  for(const [action,payload] of [['buyMedicine',{}],['refineWeapon',{}],['collectEggs',{}],['stealEgg',{}],['homeEncounter',{collectWhenClear:true}],['visitEncounter',{stealWhenClear:true}]]){
   await f.runtime.execute(action,payload,'another-purchase-'+spent,async()=>spent++);
  }
  assert.equal(spent,6);assert.ok(calls.every(a=>['getFarmTransactionResult','resolveFarmTransaction'].includes(a)));assert.equal(f.runtime.journal.list().length,1);
 }finally{f.close();}
});

test('economic encounter flags must be absent or strictly false to proceed during recovery',()=>{
 for(const [action,key]of [['homeEncounter','collectWhenClear'],['visitEncounter','stealWhenClear']]){
  assert.equal(independentBattleCommand(action,{}),true);assert.equal(independentBattleCommand(action,{[key]:false}),true);
  for(const value of [true,'false',0,null])assert.equal(independentBattleCommand(action,{[key]:value}),false);
 }
 for(const action of ['refineWeapon','mergeCards','buyWeapon','collectEggs','stealEgg','readMail','unknown'])assert.equal(independentBattleCommand(action,{}),false);
});

test('update and stale-page blocks still prevent pure battle commands',async()=>{
 for(const error of [Object.assign(Error('請更新遊戲'),{code:'ops/update-required'}),Object.assign(Error('舊頁面'),{code:'ops/battle-page-closed'})]){
  const f=fixture(async()=>({result:{status:'unknown'}}));
  try{f.runtime.notify(error);assert.equal(f.runtime.combatBlocked,true);let sent=0;await assert.rejects(f.runtime.execute('homeEncounter',{},'entry-original',async()=>sent++));assert.equal(sent,0);}finally{f.close();}
 }
});

test('a changed farm scope cannot authorize entry',async()=>{
 let groupId='A';const f=fixture(async()=>({result:{status:'unknown'}}),()=>({user:{docId:'profile'},accountId:'alice',groupId}));
 try{groupId='B';let sent=0;await assert.rejects(f.runtime.execute('homeEncounter',{},'entry-original',async()=>sent++),{code:'ops/safety-paused'});assert.equal(sent,0);}finally{f.close();}
});

test('actual bow readiness predicate allows recovery but still enforces deadlines and stale pages',async()=>{
 const backend=readFileSync(new URL('../js/farm/backend-client.js',import.meta.url),'utf8');
 const expression=backend.match(/export const canAttackBackendBattle=([^;]+);/)[1];
 const f=fixture(async()=>({result:{status:'unknown'}}));
 try{
  const canAttack=new Function('farmSafety','battleAttackAvailable','farmNow',`return (${expression});`)(f.runtime,battleAttackAvailable,()=>100);
  f.runtime.journal.begin('buyWeapon',{item:'katana',quantity:1},'purchase-original');
  await f.runtime.execute('homeEncounter',{},'entry-original',async()=>({kind:null}));
  assert.equal(f.runtime.blocked,'recovery');assert.equal(canAttack({startedAt:0,deadline:200}),true);
  assert.equal(canAttack({startedAt:101,deadline:200}),false);assert.equal(canAttack({startedAt:0,deadline:100}),false);
  f.runtime.notify(Object.assign(Error('stale page'),{code:'ops/battle-page-closed'}));assert.equal(canAttack({startedAt:0,deadline:200}),false);
 }finally{f.close();}
});

test('no recovery retries after scene exit or on an unrelated authorization rejection',async()=>{
 let calls=0,recoveries=0,active=true;
 await assert.rejects(confirmEntryEncounter(async()=>{calls++;throw pending();},{recover:async()=>{recoveries++;active=false;return true;},isActive:()=>active}),{code:'ops/recovery-pending'});
 assert.equal(calls,1);assert.equal(recoveries,1);
 const denied=Object.assign(Error('permission'),{code:'functions/permission-denied'});
 await assert.rejects(confirmEntryEncounter(async()=>{throw denied;},{recover:async()=>{recoveries++;}}),denied);
 assert.equal(recoveries,1);
});

test('existing transient retry stays bounded and respects inactive scene',async()=>{
 let calls=0,waits=0;
 assert.deepEqual(await confirmEntryEncounter(async()=>{if(++calls===1)throw Object.assign(Error('timeout'),{code:'ops/timeout'});return{kind:null};},{wait:async()=>waits++}),{kind:null});
 assert.equal(calls,2);assert.equal(waits,1);
});

// Exercise the actual scene method without importing Phaser/Firebase into Node.
const source=readFileSync(new URL('../js/farm/MyFarmScene.js',import.meta.url),'utf8');
const method=source.slice(source.indexOf('    async startEntryEncounter()'),source.indexOf('    isSaveReady()'));
function sceneFixture(command,safety={blocked:null,recover:async()=>true}){
 const errors=[],progress=[],warnings=[],loading={progress:(...x)=>progress.push(x),error:(...x)=>errors.push(x),complete(){}};
 const scene={farmData:{},farmSceneToken:Symbol(),sys:{isActive:()=>true},registry:{remove(){}},entryChecked:false,checkingEntry:false,updateEggCountdown(){}};
 const make=new Function('FARM_BACKEND_ENABLED','confirmEntryEncounter','farmCommand','farmSafety','farmLoading','routeBackendChallenge','console',`return {${method}}.startEntryEncounter;`);
 scene.startEntryEncounter=make(true,confirmEntryEncounter,command,safety,loading,()=>true,{warn:(...x)=>warnings.push(x)}).bind(scene);
 return{scene,errors,progress,warnings};
}

test('unresolved entry displays a working retry instead of a permanent 100% progress state',async()=>{
 let resolved=false,calls=0;
 const f=sceneFixture(async()=>{calls++;if(!resolved)throw pending();return{kind:null};},{blocked:'recovery',recover:async()=>resolved});
 await f.scene.startEntryEncounter();
 assert.equal(f.scene.entryChecked,false);assert.equal(f.scene.checkingEntry,false);assert.equal(f.errors.length,1);
 assert.match(f.errors[0][0],/原交易已保留/);assert.equal(typeof f.errors[0][1],'function');
 resolved=true;await f.errors[0][1]();assert.equal(f.scene.entryChecked,true);assert.equal(calls,2);
});

test('sync-ready during authorization is not lost while the first attempt unwinds',async()=>{
 let calls=0;
 const f=sceneFixture(async()=>{if(++calls===1){f.scene.entrySyncReady=true;throw pending();}return{kind:null};},{blocked:'recovery',recover:async()=>false});
 await f.scene.startEntryEncounter();
 await new Promise(resolve=>setImmediate(resolve));
 assert.equal(calls,2);assert.equal(f.scene.entryChecked,true);assert.equal(f.scene.entrySyncReady,false);
});

test('queued resume never enters a scene that was shut down',async()=>{
 let calls=0;
 const f=sceneFixture(async()=>{calls++;f.scene.entrySyncReady=true;f.scene.sys.isActive=()=>false;throw pending();},{blocked:'recovery',recover:async()=>false});
 await f.scene.startEntryEncounter();await new Promise(resolve=>setImmediate(resolve));assert.equal(calls,1);assert.equal(f.scene.entryChecked,false);
});
