import test from 'node:test';import assert from 'node:assert/strict';
import {createBattlePage} from '../js/farm/battle-page-client.js';
function fixture(request,entries=[]){
 const data=new Map(entries),events=new Map();let n=0,resumes=0;
 const storage={get length(){return data.size;},key:i=>[...data.keys()][i],removeItem:key=>data.delete(key)};
 const api=createBattlePage({request,storage,events:{addEventListener:(name,fn)=>events.set(name,fn)},uuid:()=>`page-fixture-${++n}`,resume:()=>resumes++});
 return{api,data,events,resumes:()=>resumes};
}
test('one page registration gates concurrent requests; pagehide closes once and bfcache resumes by reload',async()=>{
 const calls=[];let release;
 const f=fixture(async(action,payload,id)=>{calls.push({action,payload,id});if(action==='beginBattlePage'){await new Promise(r=>release=r);return{result:{protocolVersion:1,battlePageId:payload.battlePageId}};}return{result:{ok:true}};});
 const a=f.api.execute('homeEncounter',{},'one'),b=f.api.execute('ensureWelcome',{},'two');assert.equal(calls.length,1);release();await Promise.all([a,b]);assert.equal(calls.filter(c=>c.action==='beginBattlePage').length,1);assert.equal(calls[1].payload.battlePageId,calls[2].payload.battlePageId);
 f.events.get('pagehide')();f.events.get('pagehide')();assert.equal(calls.filter(c=>c.action==='abandonBattlePage').length,1);
 await assert.rejects(f.api.execute('battleAttack',{},'three'),{code:'ops/battle-page-closed'});f.events.get('pageshow')({persisted:true});assert.equal(f.resumes(),1);
});
test('legacy backend may fall back only on explicit unknown-action validation; other registration failures remain blocked',async()=>{
 const calls=[];const f=fixture(async(action,payload)=>{calls.push({action,payload});if(action==='beginBattlePage')throw Object.assign(Error('選項無效 [400]'),{code:'functions/invalid-argument'});return{result:{}};});await f.api.execute('homeEncounter',{},'one');assert.equal(calls[1].payload.battlePageId,undefined);
 const denied=fixture(async()=>{throw Object.assign(Error('denied'),{code:'functions/permission-denied'});});await assert.rejects(denied.api.execute('homeEncounter',{},'x'),{code:'functions/permission-denied'});
});
test('closing while registration is pending prevents the delayed gameplay request',async()=>{
 const calls=[];let release;const f=fixture(async(action,payload)=>{calls.push(action);await new Promise(r=>release=r);return{result:{protocolVersion:1,battlePageId:payload.battlePageId}};});const pending=f.api.execute('homeEncounter',{},'one');f.api.close();release();await assert.rejects(pending,{code:'ops/battle-page-closed'});assert.deepEqual(calls,['beginBattlePage']);
});

test('fresh page clears only pending pure battle commands and retains economic receipt recovery',()=>{
 const key=(action,payload={})=>'nexus.farm.pending:'+JSON.stringify(['alice','A',action,payload]);
 const entries=[['other-module','keep'],[key('battleAttack'),'drop'],[key('battleSettle'),'drop'],[key('homeEncounter'),'drop'],[key('visitEncounter'),'drop'],[key('claimEncounter'),'drop'],[key('homeEncounter',{collectWhenClear:true}),'keep'],[key('visitEncounter',{stealWhenClear:true}),'keep'],[key('stealEgg'),'keep'],[key('helpClean'),'keep']];
 const f=fixture(async()=>({result:{}}),entries);assert.deepEqual([...f.data.values()],['keep','keep','keep','keep','keep']);
});

function durableFixture(request,data=new Map(),scope=()=> 'alice/A'){
 let n=0;const events=new Map(),storage={get length(){return data.size;},key:i=>[...data.keys()][i],getItem:k=>data.get(k)||null,setItem:(k,v)=>data.set(k,v),removeItem:k=>data.delete(k)};
 return{data,events,api:createBattlePage({request,storage,scope,events:{addEventListener:(name,fn)=>events.set(name,fn)},uuid:()=>`durable-page-${++n}`})};
}
const completionBody={battleId:'battle',completionProtocol:1,inputProtocol:1,combatVersion:2,damageVersion:4,firstInputSeq:0,events:[],endAt:1000};
test('lost completion reply survives page close/reload, recovers original page/payload/ID before new page registration and grants once',async()=>{
 const data=new Map(),calls=[],receipts=new Map();let lost=true,awards=0;
 const request=async(action,payload,id)=>{
  calls.push({action,payload:structuredClone(payload),id});
  if(action==='beginBattlePage')return{result:{protocolVersion:1,battlePageId:payload.battlePageId}};
  if(action==='battleSettle'){
   if(!receipts.has(id)){awards++;receipts.set(id,{result:{outcome:'win'}});}
   if(lost){lost=false;throw Object.assign(Error('lost'),{code:'ops/timeout'});}return receipts.get(id);
  }return{result:{}};
 };
 const first=durableFixture(request,data);await first.api.execute('homeEncounter',{},'entry-id');
 await assert.rejects(first.api.execute('battleSettle',completionBody,'original-settlement'));
 assert.ok(data.has('nexus.farm.completion.v1:alice/A'));first.events.get('pagehide')();
 assert.equal(calls.filter(c=>c.action==='abandonBattlePage').length,0,'pending final log must not be abandoned');
 const original=calls.find(c=>c.action==='battleSettle'),before=calls.length;
 const next=durableFixture(request,data);await next.api.execute('ensureFarm',{},'new-entry');
 assert.equal(calls[before].action,'battleSettle');assert.equal(calls[before].id,original.id);assert.deepEqual(calls[before].payload,original.payload);
 assert.equal(calls[before+1].action,'beginBattlePage');assert.equal(awards,1);assert.equal(data.has('nexus.farm.completion.v1:alice/A'),false);
});
test('offline completion retries only original body/ID; another farm cannot replay its scoped outbox',async()=>{
 const data=new Map(),calls=[];let offline=true;
 const f=durableFixture(async(a,p,id)=>{calls.push({a,p,id});if(a==='beginBattlePage')return{result:{protocolVersion:1,battlePageId:p.battlePageId}};if(a==='battleSettle'&&offline)throw Object.assign(Error('network'),{code:'functions/unknown'});return{result:{outcome:'win'}};},data);
 await assert.rejects(f.api.execute('battleSettle',completionBody,'same-id'));await assert.rejects(f.api.execute('battleSettle',completionBody,'other-id'),{code:'ops/recovery-pending'});
 offline=false;await f.api.execute('battleSettle',completionBody,'same-id');assert.deepEqual(calls.filter(c=>c.a==='battleSettle').map(c=>c.id),['same-id','same-id']);
 data.set('nexus.farm.completion.v1:alice/A',JSON.stringify({version:1,requestId:'old-id',payload:{...completionBody,battlePageId:'old-page'}}));
 const other=durableFixture(async(a,p)=>{assert.notEqual(a,'battleSettle');return{result:{protocolVersion:1,battlePageId:p.battlePageId}};},data,()=> 'bob/B');
 await other.api.execute('ensureFarm',{},'other-entry');assert.ok(data.has('nexus.farm.completion.v1:alice/A'));
});
test('outbox storage failure never sends an unprotected completion and definite rejection retains only bounded diagnostic metadata',async()=>{
 const calls=[],data=new Map(),f=durableFixture(async(a,p)=>{calls.push(a);if(a==='beginBattlePage')return{result:{protocolVersion:1,battlePageId:p.battlePageId}};throw Object.assign(Error('expired'),{code:'functions/failed-precondition'});},data);
 await assert.rejects(f.api.execute('battleSettle',completionBody,'reject-id'));
 assert.equal(data.has('nexus.farm.completion.v1:alice/A'),false);assert.deepEqual(JSON.parse(data.get('nexus.farm.completion.v1:alice/A:rejected')),{version:1,battleId:'battle',code:'functions/failed-precondition'});
});
test('completion-only recovery retries unknown/cancelled responses with the exact saved ID without resubmitting entry',async()=>{
 const data=new Map(),calls=[];let attempts=0,retries=0,n=0;
 const storage={get length(){return data.size;},key:i=>[...data.keys()][i],getItem:k=>data.get(k)||null,setItem:(k,v)=>data.set(k,v),removeItem:k=>data.delete(k)};
 const api=createBattlePage({storage,events:new EventTarget(),scope:()=> 'alice/A',uuid:()=>`auto-page-${++n}`,retryCompletion:async()=>{retries++;},request:async(a,p,id)=>{
  calls.push({a,p,id});if(a==='beginBattlePage')return{result:{protocolVersion:1,battlePageId:p.battlePageId}};
  if(++attempts<3)throw Object.assign(Error('transient'),{code:attempts===1?'functions/unknown':'functions/cancelled'});
  return{result:{outcome:'win'}};
 }});
 assert.equal((await api.execute('battleSettle',completionBody,'auto-original')).result.outcome,'win');assert.equal(retries,2);assert.equal(calls.filter(c=>c.a==='beginBattlePage').length,1);assert.deepEqual(calls.filter(c=>c.a==='battleSettle').map(c=>c.id),['auto-original','auto-original','auto-original']);
});
test('quota failure while saving completion prevents sending that settlement',async()=>{
 let settlements=0,n=0;const api=createBattlePage({storage:{length:0,key:()=>null,getItem:()=>null,setItem:()=>{throw Error('quota');},removeItem:()=>{}},events:new EventTarget(),uuid:()=>`quota-page-${++n}`,request:async(a,p)=>{if(a==='battleSettle')settlements++;return{result:{protocolVersion:1,battlePageId:p.battlePageId}};}});
 await assert.rejects(api.execute('battleSettle',completionBody,'quota-id'),/quota/);assert.equal(settlements,0);
});
