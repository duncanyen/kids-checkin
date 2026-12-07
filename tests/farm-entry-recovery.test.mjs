import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {confirmEntryEncounter} from '../js/farm/entry-encounter.js';
import {createFarmSafetyRuntime} from '../js/farm/safety-runtime.js';

const pending=()=>Object.assign(Error('pending receipt'),{code:'ops/recovery-pending'});
const memory=()=>{const m=new Map();return{get length(){return m.size;},key:i=>[...m.keys()][i],getItem:k=>m.get(k)||null,setItem:(k,v)=>m.set(k,v),removeItem:k=>m.delete(k)};};
function fixture(request){
 const events=new EventTarget(),storage=memory();
 const runtime=createFarmSafetyRuntime({context:()=>({user:{docId:'profile'},accountId:'alice',groupId:'group'}),storage,session:memory(),events,
  locks:{request:async(_name,_options,run)=>run({})},channelFactory:()=>({close(){}}),page:{close(){}},ui:{show(){},sync(){}},fetcher:async()=>({ok:false}),request});
 return{runtime,events,close:()=>events.dispatchEvent(new Event('pagehide'))};
}

test('entry recovers a committed old receipt and authorizes without replaying its purchase',async()=>{
 const calls=[];let status='unknown',authorizations=0;
 const f=fixture(async(action,payload)=>{calls.push({action,payload});return{result:{status}};});
 try{
  f.runtime.journal.begin('buyWeapon',{item:'katana',quantity:1},'purchase-original');
  const request=()=>f.runtime.execute('homeEncounter',{},'entry-original',async()=>{authorizations++;return{kind:null};});
  const result=await confirmEntryEncounter(request,{recover:async()=>{status='completed';return f.runtime.recover();}});
  assert.deepEqual(result,{kind:null});assert.equal(authorizations,1);
  assert.ok(calls.every(c=>c.action==='getFarmTransactionResult'&&c.payload.transactionId==='purchase-original'));
  assert.equal(f.runtime.journal.list().length,0);assert.equal(f.runtime.blocked,null);
 }finally{f.close();}
});

test('unknown receipts remain durable and prevent entry/economic writes; retry is bounded',async()=>{
 const calls=[];let authorizations=0;
 const f=fixture(async action=>{calls.push(action);return{result:{status:'unknown'}};});
 try{
  f.runtime.journal.begin('buyWeapon',{item:'katana',quantity:1},'purchase-original');
  await assert.rejects(confirmEntryEncounter(()=>f.runtime.execute('homeEncounter',{},'entry-original',async()=>authorizations++),{recover:()=>f.runtime.recover()}),{code:'ops/recovery-pending'});
  assert.equal(authorizations,0);assert.equal(f.runtime.journal.list()[0].id,'purchase-original');
  assert.equal(calls.length,2);assert.ok(calls.every(a=>a==='getFarmTransactionResult'));
  let spent=0;await assert.rejects(f.runtime.execute('buyMedicine',{},'another-purchase',async()=>spent++));assert.equal(spent,0);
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
