import test from 'node:test';import assert from 'node:assert/strict';
import {FARM_CLIENT_RELEASE} from '../js/farm/client-release.js';
import{createTransactionJournal,farmScope,recoverableCommand}from'../js/farm/transaction-journal.js';import{createFarmTabCoordinator}from'../js/farm/tab-coordinator.js';import{refreshFarmModules}from'../js/farm/safe-update.js';import{requiresFarmUpdate,staleFarmPage}from'../js/farm/safety-runtime.js';
function memory(){const m=new Map();return{get length(){return m.size;},key:i=>[...m.keys()][i],getItem:k=>m.get(k)||null,setItem:(k,v)=>m.set(k,v),removeItem:k=>m.delete(k)};}
const context=()=>({user:{docId:'profile'},accountId:'alice',groupId:'A'});
test('journal persists exact economic request across reload; same payload cannot mint a new ID',()=>{const storage=memory(),session=memory(),j=createTransactionJournal({storage,session,context}),p={item:'mace',quantity:1};j.begin('buyWeapon',p,'operation-one');const next=createTransactionJournal({storage,session,context});assert.equal(next.find('buyWeapon',{quantity:1,item:'mace'}).id,'operation-one');assert.throws(()=>next.begin('buyWeapon',p,'operation-two'));next.begin('cleanOwn',{},'operation-two');next.remove(next.find('cleanOwn',{}));next.remove(next.list()[0]);assert.equal(j.list().length,0);});
test('journal imports only scoped legacy economic commands; pure combat is never recovered',()=>{const storage=memory(),session=memory();for(const [a,g,action,p]of[['alice','A','buyWeapon',{item:'mace',quantity:1}],['alice','B','buyWeapon',{item:'mace',quantity:1}],['alice','A','battleAttack',{}]])session.setItem('nexus.farm.pending:'+JSON.stringify([a,g,action,p]),'operation-one');const j=createTransactionJournal({storage,session,context});assert.equal(j.importLegacy().length,1);assert.equal(j.list()[0].action,'buyWeapon');assert.equal(recoverableCommand('battleSettle'),false);assert.equal(recoverableCommand('homeEncounter',{}),false);assert.equal(recoverableCommand('homeEncounter',{collectWhenClear:true}),true);});
test('account/group scope, corrupted or unavailable durable storage never become an implicit successful recovery',()=>{const storage=memory(),session=memory(),j=createTransactionJournal({storage,session,context});const row=j.begin('cleanOwn',{},'operation-one');const other=createTransactionJournal({storage,session,context:()=>({...context(),groupId:'B'})});assert.equal(other.list().length,0);assert.throws(()=>other.remove(row));storage.setItem('nexus.farm.journal.v1:'+farmScope(context())+':bad-entry','broken');assert.throws(()=>j.list());const bad=createTransactionJournal({storage:{...memory(),setItem(){throw Error('quota');}},session,context});assert.throws(()=>bad.begin('cleanOwn',{},'operation-one'));});
function lockManager(){const holders=new Set();return{async request(name,_,fn){if(holders.has(name))return fn(null);holders.add(name);try{return await fn({name});}finally{holders.delete(name);}}};}
test('two tabs cannot own the same farm; different farm scopes remain independent',async()=>{const locks=lockManager(),a=createFarmTabCoordinator({scope:'A',locks}),b=createFarmTabCoordinator({scope:'A',locks}),c=createFarmTabCoordinator({scope:'B',locks});await a.acquire();await assert.rejects(b.acquire(),{code:'ops/other-tab'});await c.acquire();a.close();c.close();await new Promise(r=>setTimeout(r,0));await b.acquire();b.close();});
test('explicit handoff waits for current request and pauses old tab before releasing its lock',async()=>{const locks=lockManager(),channel={close(){},onmessage:null};let release,done=false;const a=createFarmTabCoordinator({scope:'A',locks,channel,onYield:async()=>{done=true;}}),b=createFarmTabCoordinator({scope:'A',locks});await a.acquire();const work=a.run(()=>new Promise(r=>release=r));await new Promise(r=>setTimeout(r,0));channel.onmessage({data:{type:'request-yield',scope:'A'}});await assert.rejects(a.run(async()=>{}),{code:'ops/other-tab'});await assert.rejects(b.acquire(),{code:'ops/other-tab'});assert.equal(done,false);release();await work;await new Promise(r=>setTimeout(r,0));assert.equal(done,true);await b.acquire();b.close();a.close();});
test('missing Web Locks fails closed instead of treating a localStorage lease as atomic ownership',async()=>{const a=createFarmTabCoordinator({scope:'A',locks:null});await assert.rejects(a.acquire(),{code:'ops/tab-unsupported'});});
test('safe updater revalidates same-origin code graph, handles cycles, excludes SDK/assets/API and never clears storage',async()=>{const requested=[],files={'/game/js/farm/client-release.js':"export const FARM_CLIENT_RELEASE='test-v1';",'/game/farmgame.html':'<script src="js/start.js"></script>','/game/js/start.js':'','/game/js/farm/main.js':"import './a.js';import 'https://example.test/sdk.js';",'/game/js/farm/a.js':"export {x} from './main.js'; import('../../outside.js');"};const result=await refreshFarmModules({base:new URL('http://localhost/game/farmgame.html'),fetcher:async(url,options)=>{const u=new URL(url);assert.equal(u.origin,'http://localhost');assert.equal(options.cache,u.pathname.endsWith('client-release.js')?'no-store':'reload');requested.push(u.pathname);return{ok:Object.hasOwn(files,u.pathname),text:async()=>files[u.pathname]};}}).catch(e=>e);assert.ok(result instanceof Error,'a referenced missing local module must prevent reload');assert.equal(requested.filter(p=>p.endsWith('main.js')).length,1);assert.equal(requested.some(p=>p.includes('assets')),false);});
test('updater failure or too-large graph aborts update; protocol classifier does not mislabel a gameplay precondition',async()=>{await assert.rejects(refreshFarmModules({fetcher:async()=>({ok:false})}));assert.equal(requiresFarmUpdate({code:'functions/failed-precondition',message:'請先完成怪物戰鬥結算'}),false);assert.equal(requiresFarmUpdate({code:'functions/failed-precondition',message:'請更新遊戲後再開始戰鬥'}),true);assert.equal(staleFarmPage({code:'functions/failed-precondition',message:'目前遊戲頁面已失效，請重新載入'}),true);});

test('multiple legitimate requests and abandoned unrelated receipts do not form a global write lock',()=>{const storage=memory(),j=createTransactionJournal({storage,session:memory(),context});j.begin('feedPoultry',{item:'earthworms'},'operation-one');j.begin('feedPoultry',{item:'worms'},'operation-two',{concurrentIds:['operation-one']});assert.equal(j.list().length,2);j.begin('buyWeapon',{item:'mace',quantity:1},'operation-three');assert.equal(j.list().length,3);});

test('completed common recovery clears only matching specialized weapon/refinement pointers',()=>{const storage=memory(),session=memory(),j=createTransactionJournal({storage,session,context}),payload={instanceId:'instance-one'},row=j.begin('equipWeapon',payload,'operation-one');session.setItem('nexus.weapon.pending:'+JSON.stringify(['profile','A','alice']),JSON.stringify({action:'equipWeapon',payload}));j.remove(row);assert.equal(session.length,0);const key='nexus.refinement.pending.v1:'+JSON.stringify(['profile','A','alice']);storage.setItem(key,JSON.stringify({schemaVersion:1,action:'refineWeapon',payload,requestId:'operation-two'}));assert.equal(j.importLegacy()[0].id,'operation-two');j.remove(j.list()[0]);assert.equal(storage.getItem(key),null);});

test('updater refuses a release that changes while its graph is downloaded',async()=>{let versions=0;await assert.rejects(refreshFarmModules({base:new URL('http://localhost/game/farmgame.html'),fetcher:async url=>({ok:true,text:async()=>String(url).endsWith('client-release.js')?`export const FARM_CLIENT_RELEASE='v${++versions}';`:''})}),/正在發布/);});

test('runtime timeout retains a durable original ID; query unknown never invokes the old mutation',async()=>{const {createFarmSafetyRuntime}=await import('../js/farm/safety-runtime.js'),storage=memory(),session=memory(),headings=[],requests=[];let complete=false,workCalls=0;const runtime=createFarmSafetyRuntime({context,storage,session,events:new EventTarget(),locks:lockManager(),channelFactory:()=>({close(){}}),ui:{show:h=>headings.push(h),hide(){}},fetcher:async()=>({ok:true,text:async()=>`export const FARM_CLIENT_RELEASE='${FARM_CLIENT_RELEASE}';`}),page:{close(){}},request:async(action,payload)=>{requests.push({action,payload});return{result:{status:complete?'completed':'unknown'}};}});await assert.rejects(runtime.execute('buyWeapon',{item:'mace',quantity:1},'operation-one',async()=>{workCalls++;throw Object.assign(Error('lost reply'),{code:'ops/timeout'});}));assert.equal(runtime.journal.list()[0].id,'operation-one');assert.equal(await runtime.recover(),false);assert.equal(workCalls,1);assert.ok(requests.every(r=>['getFarmTransactionResult','resolveFarmTransaction'].includes(r.action)));await assert.rejects(runtime.execute('buyWeapon',{item:'mace',quantity:1},'operation-two',async()=>workCalls++));complete=true;assert.equal(await runtime.recover(),true);assert.equal(runtime.journal.list().length,0);assert.deepEqual(headings,[]);runtime.coordinator.close();});

test('runtime stops a storage failure before transport and presents a recoverable safety message',async()=>{const {createFarmSafetyRuntime}=await import('../js/farm/safety-runtime.js'),storage=memory(),session=memory(),headings=[];storage.setItem('nexus.farm.journal.v1:'+farmScope(context())+':operation-one','corrupt');let sent=0;const runtime=createFarmSafetyRuntime({context,storage,session,events:new EventTarget(),locks:lockManager(),channelFactory:()=>({close(){}}),ui:{show:h=>headings.push(h),hide(){}},fetcher:async()=>({ok:false}),page:{close(){}},request:async()=>{sent++;}});await assert.rejects(runtime.execute('buyWeapon',{item:'mace',quantity:1},'operation-one',async()=>sent++));assert.equal(sent,0);assert.ok(headings.includes('暫時無法確認遊戲狀態'));runtime.coordinator.close();});

test('background receipt lookup routes update and stale errors without replaying a mutation',async()=>{
 const {createFarmSafetyRuntime}=await import('../js/farm/safety-runtime.js');
 for(const [code,message,title,blocked]of[
 ['ops/update-required','請更新遊戲','遊戲需要更新','update'],
 ['functions/failed-precondition','目前遊戲頁面已失效，請重新載入','此遊戲頁面已失效','stale']]){
  const storage=memory(),screens=[],sent=[],events=new EventTarget();
  const runtime=createFarmSafetyRuntime({context,storage,session:memory(),events,locks:lockManager(),channelFactory:()=>({close(){}}),ui:{show:heading=>screens.push(heading),sync(){}},fetcher:async()=>({ok:false}),page:{close(){}},request:async action=>{sent.push(action);throw Object.assign(Error(message),{code});}});
  await assert.rejects(runtime.execute('buyWeapon',{item:'mace',quantity:1},'operation-one',async()=>{throw Object.assign(Error('lost'),{code:'ops/timeout'});}));
  assert.equal(screens.at(-1),title);assert.equal(runtime.blocked,blocked);
  assert.deepEqual(sent,['getFarmTransactionResult']);assert.equal(runtime.journal.list()[0].id,'operation-one');
  let writes=0;await assert.rejects(runtime.execute('cleanOwn',{},'operation-two',async()=>writes++));assert.equal(writes,0);events.dispatchEvent(new Event('pagehide'));
 }
});

function runtimeFixture(request){
 const events=new EventTarget(),screens=[],sync=[],storage=memory();
 return import('../js/farm/safety-runtime.js').then(({createFarmSafetyRuntime})=>({events,screens,sync,runtime:createFarmSafetyRuntime({context,storage,session:memory(),events,locks:lockManager(),channelFactory:()=>({close(){}}),ui:{show:h=>screens.push(h),sync:t=>sync.push(t)},fetcher:async()=>({ok:false}),page:{close(){}},request})}));
}
test('lost committed reply is returned from its authoritative receipt without a popup or second debit',async()=>{
 const requests=[],result={coins:98000,purchased:1};let writes=0;
 const f=await runtimeFixture(async(action,payload)=>{requests.push({action,payload});return{result:{status:'completed',result}};});
 try{assert.deepEqual(await f.runtime.execute('buyWeapon',{item:'mace',quantity:1},'operation-one',async()=>{writes++;throw Object.assign(Error('lost'),{code:'ops/timeout'});}),result);
 assert.equal(writes,1);assert.equal(requests.length,1);assert.equal(requests[0].payload.transactionId,'operation-one');assert.equal(f.runtime.journal.list().length,0);assert.equal(f.runtime.blocked,null);assert.deepEqual(f.screens,[]);assert.equal(f.sync.at(-1),null);
 }finally{f.events.dispatchEvent(new Event('pagehide'));}
});
test('unknown receipt remains durable while reads and unrelated writes proceed without a modal',async()=>{
 const requests=[];let writes=0,reads=0;
 const f=await runtimeFixture(async action=>{requests.push(action);return{result:{status:'unknown'}};});
 try{await assert.rejects(f.runtime.execute('buyWeapon',{item:'mace',quantity:1},'operation-one',async()=>{writes++;throw Object.assign(Error('lost'),{code:'ops/timeout'});}));
 assert.equal(await f.runtime.execute('listWeapons',{},'read-request',async()=>{reads++;return'weapons';}),'weapons');
 await f.runtime.execute('cleanOwn',{},'operation-two',async()=>writes++);
 assert.equal(writes,2);assert.equal(reads,1);assert.equal(f.runtime.journal.list()[0].id,'operation-one');assert.deepEqual(f.screens,[]);assert.equal(f.sync.some(Boolean),false);assert.ok(requests.every(a=>['getFarmTransactionResult','resolveFarmTransaction'].includes(a)));
 }finally{f.events.dispatchEvent(new Event('pagehide'));}
});
test('parallel legitimate requests are not mistaken for abandoned transactions',async()=>{
 let finish;const f=await runtimeFixture(async()=>{throw Error('unexpected recovery');});
 try{const first=f.runtime.execute('cleanOwn',{},'operation-one',()=>new Promise(r=>finish=r));while(!finish)await new Promise(r=>setTimeout(r,0));
 await f.runtime.execute('buyWeapon',{item:'mace',quantity:1},'operation-two',async()=>({ok:true}));finish({ok:true});await first;assert.equal(f.runtime.journal.list().length,0);assert.deepEqual(f.screens,[]);
 }finally{f.events.dispatchEvent(new Event('pagehide'));}
});

test('Auth/page preflight timeout does not create a phantom economic receipt or homepage sync status',async()=>{
 let writes=0;const f=await runtimeFixture(async()=>{throw Error('unexpected lookup');});
 try{
  await assert.rejects(f.runtime.execute('buyMedicine',{quantity:1},'preflight-operation',async()=>writes++,{prepare:async()=>{throw Object.assign(Error('Auth setup timed out'),{code:'ops/timeout'});}}),{code:'ops/timeout'});
  assert.equal(writes,0);assert.equal(f.runtime.journal.list().length,0);assert.equal(f.runtime.blocked,null);assert.equal(f.sync.some(Boolean),false);
 }finally{f.events.dispatchEvent(new Event('pagehide'));}
});
test('no economic journal entry exists during page preparation; successful preparation sends the operation once',async()=>{
 let ready,preparing=false,writes=0;const f=await runtimeFixture(async()=>{throw Error('unexpected lookup');});
 try{
  const promise=f.runtime.execute('buyMedicine',{quantity:1},'prepared-operation',async()=>{writes++;return{coins:90};},{prepare:()=>{preparing=true;return new Promise(r=>ready=r);}});
  while(!preparing)await new Promise(r=>setTimeout(r,0));assert.equal(f.runtime.journal.list().length,0);ready();assert.deepEqual(await promise,{coins:90});assert.equal(writes,1);assert.equal(f.runtime.journal.list().length,0);
 }finally{f.events.dispatchEvent(new Event('pagehide'));}
});
test('one unqueryable receipt does not prevent another committed receipt from clearing; background recovery stays silent',async()=>{
 let broken=true;const calls=[];const f=await runtimeFixture(async(_action,p)=>{calls.push(p.transactionId);if(broken&&p.transactionId==='merchant-original')throw Object.assign(Error('unsupported receipt'),{code:'functions/invalid-argument'});return{result:{status:'completed',result:{ok:true}}};});
 try{
  f.runtime.journal.begin('deliverMerchantOrder',{day:'2026-12-12'},'merchant-original');f.runtime.journal.begin('buyMedicine',{quantity:1},'medicine-original',{concurrentIds:['merchant-original']});
  await assert.rejects(f.runtime.recover(),{code:'functions/invalid-argument'});assert.deepEqual(calls,['merchant-original','medicine-original']);assert.deepEqual(f.runtime.journal.list().map(r=>r.id),['merchant-original']);assert.equal(f.sync.some(Boolean),false);assert.deepEqual(f.screens,[]);
  broken=false;await f.runtime.recover();assert.equal(f.runtime.journal.list().length,0);assert.equal(f.runtime.blocked,null);
 }finally{f.events.dispatchEvent(new Event('pagehide'));}
});
test('a receipt response arriving after pagehide cannot re-open sync UI or mutate the next page journal',async()=>{
 let respond;const f=await runtimeFixture(()=>new Promise(r=>respond=r));
 f.runtime.journal.begin('buyMedicine',{quantity:1},'late-operation');const promise=f.runtime.recover();while(!respond)await new Promise(r=>setTimeout(r,0));f.events.dispatchEvent(new Event('pagehide'));respond({result:{status:'completed',result:{ok:true}}});assert.equal(await promise,false);assert.equal(f.runtime.journal.list().length,1);assert.equal(f.sync.some(Boolean),false);assert.deepEqual(f.screens,[]);
});

test('late failed receipt check cannot reopen update UI after pagehide',async()=>{
 let reject;const f=await runtimeFixture(()=>new Promise((_r,j)=>reject=j));f.runtime.journal.begin('buyMedicine',{quantity:1},'late-failed-operation');const promise=f.runtime.recover();while(!reject)await new Promise(r=>setTimeout(r,0));f.events.dispatchEvent(new Event('pagehide'));reject(Object.assign(Error('請更新遊戲'),{code:'ops/update-required'}));await assert.rejects(promise,{code:'ops/update-required'});f.runtime.notify({code:'ops/update-required'});assert.deepEqual(f.screens,[]);
});

test('Auth or quota denial stops receipt iteration immediately instead of querying every queued record',async()=>{
 for(const code of ['functions/permission-denied','functions/unauthenticated','functions/resource-exhausted']){
  let queries=0;const f=await runtimeFixture(async()=>{queries++;throw Object.assign(Error('denied'),{code});});
  try{f.runtime.journal.begin('buyMedicine',{quantity:1},'denied-first');f.runtime.journal.begin('buyMedicine',{quantity:2},'denied-second',{concurrentIds:['denied-first']});await assert.rejects(f.runtime.recover(),{code});assert.equal(queries,1);assert.equal(f.runtime.journal.list().length,2);}finally{f.events.dispatchEvent(new Event('pagehide'));}
 }
});

test('an interrupted operation is server-closed, then the same action with a fresh ID and unrelated actions work',async()=>{
 const requests=[];let writes=0;const f=await runtimeFixture(async(action,p)=>{requests.push({action,p});return{result:{status:action==='resolveFarmTransaction'?'rejected':'unknown'}};});
 try{
  await assert.rejects(f.runtime.execute('buyMedicine',{quantity:1},'interrupted-buy',async()=>{throw Object.assign(Error('lost'),{code:'ops/timeout'});}),{code:'ops/transaction-closed'});
  assert.equal(f.runtime.journal.list().length,0);assert.deepEqual(requests.map(r=>r.action),['getFarmTransactionResult','resolveFarmTransaction']);
  await f.runtime.execute('buyMedicine',{quantity:1},'fresh-medicine',async()=>writes++);await f.runtime.execute('cleanOwn',{},'fresh-cleaning',async()=>writes++);assert.equal(writes,2);assert.equal(f.runtime.journal.list().length,0);assert.deepEqual(f.screens,[]);assert.equal(f.sync.some(Boolean),false);
 }finally{f.events.dispatchEvent(new Event('pagehide'));}
});
test('an old preflight ghost closes without sending its original mutation and cannot lock future transactions',async()=>{
 let writes=0;const ids=[];const f=await runtimeFixture(async(action,p)=>{ids.push(p.transactionId);return{result:{status:action==='resolveFarmTransaction'?'rejected':'unknown'}};});
 try{f.runtime.journal.begin('collectEggs',{},'old-preflight-ghost');await assert.rejects(f.runtime.execute('collectEggs',{},'old-preflight-ghost',async()=>writes++),{code:'ops/transaction-closed'});assert.equal(writes,0);assert.deepEqual(ids,['old-preflight-ghost','old-preflight-ghost']);assert.equal(f.runtime.journal.list().length,0);await f.runtime.execute('collectEggs',{},'fresh-harvest-id',async()=>writes++);assert.equal(writes,1);}finally{f.events.dispatchEvent(new Event('pagehide'));}
});
test('retrying an old committed operation returns its original result without another purchase',async()=>{
 let writes=0;const f=await runtimeFixture(async()=>({result:{status:'completed',result:{coins:90,medicines:1}}}));
 try{f.runtime.journal.begin('buyMedicine',{quantity:1},'committed-original');assert.deepEqual(await f.runtime.execute('buyMedicine',{quantity:1},'committed-original',async()=>writes++),{coins:90,medicines:1});assert.equal(writes,0);assert.equal(f.runtime.journal.list().length,0);}finally{f.events.dispatchEvent(new Event('pagehide'));}
});
test('losing a cancellation reply preserves the ID; a later rejected receipt clears it without blocking unrelated actions',async()=>{
 let closed=false,writes=0;const f=await runtimeFixture(async action=>{if(action==='resolveFarmTransaction'){closed=true;throw Object.assign(Error('reply lost'),{code:'functions/unavailable'});}return{result:{status:closed?'rejected':'unknown'}};});
 try{f.runtime.journal.begin('buyMedicine',{quantity:1},'cancel-reply-lost');await assert.rejects(f.runtime.recover(),{code:'functions/unavailable'});assert.equal(f.runtime.journal.list().length,1);await f.runtime.execute('cleanOwn',{},'new-independent-id',async()=>writes++);await f.runtime.recover();assert.equal(f.runtime.journal.list().length,0);assert.equal(writes,1);}finally{f.events.dispatchEvent(new Event('pagehide'));}
});
