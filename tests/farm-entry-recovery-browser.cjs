// Local-only browser harness: real entry method, safety runtime and loading shell.
const {chromium}=require('playwright');
const http=require('node:http'),fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const root=path.resolve(__dirname,'..');
const source=fs.readFileSync(path.join(root,'js/farm/MyFarmScene.js'),'utf8');
const method=source.slice(source.indexOf('    async startEntryEncounter()'),source.indexOf('    isSaveReady()'));
const html=`<!doctype html><meta charset="utf-8"><div data-farm-loading><div role="progressbar"></div><span data-loading-percent></span><p data-loading-status></p><button data-loading-retry hidden>重試</button><canvas hidden></canvas><span data-loading-hen-fallback></span></div>`;
const server=http.createServer((req,res)=>{
 if(req.url==='/'){res.setHeader('Content-Type','text/html');return res.end(html);}
 const file=path.resolve(root,'.'+req.url.split('?')[0]);
 if(!file.startsWith(root+path.sep)){res.writeHead(403);return res.end();}
 try{res.setHeader('Content-Type','text/javascript');res.end(fs.readFileSync(file));}catch{res.writeHead(404);res.end();}
});
(async()=>{
 await new Promise(r=>server.listen(0,'127.0.0.1',r));
 const browser=await chromium.launch({executablePath:'/usr/bin/chromium',args:['--no-sandbox']});
 try{
  const page=await browser.newPage({viewport:{width:390,height:844}}),errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.goto(`http://127.0.0.1:${server.address().port}`);
  await page.evaluate(async method=>{
   const {createFarmSafetyRuntime}=await import('/js/farm/safety-runtime.js');
   const {confirmEntryEncounter}=await import('/js/farm/entry-encounter.js');
   const {farmLoading}=await import('/js/farm/loading-ui.js');
   const f=window.fixture={resolved:false,calls:[],entries:0,events:new EventTarget()};
   const runtime=f.runtime=createFarmSafetyRuntime({context:()=>({user:{docId:'fixture'},accountId:'alice',groupId:'A'}),events:f.events,page:{close(){}},fetcher:async()=>({ok:false}),request:async(action,payload)=>{f.calls.push({action,payload});return{result:{status:f.resolved?'completed':'unknown'}};}});
   runtime.journal.begin('buyWeapon',{item:'katana',quantity:1},'original-purchase');
   const command=()=>runtime.execute('homeEncounter',{},'entry-request',async()=>{f.entries++;return{kind:null};});
   const s=f.scene={farmData:{},farmSceneToken:Symbol(),sys:{isActive:()=>true},registry:{remove(){}},entryChecked:false,checkingEntry:false,updateEggCountdown(){}};
   const make=new Function('FARM_BACKEND_ENABLED','confirmEntryEncounter','farmCommand','farmSafety','farmLoading','routeBackendChallenge',`return {${method}}.startEntryEncounter;`);
   s.startEntryEncounter=make(true,confirmEntryEncounter,command,runtime,farmLoading,()=>true).bind(s);
   farmLoading.begin();await s.startEntryEncounter();
  },method);
  await page.locator('[data-farm-loading]').waitFor({state:'hidden'});
  assert.equal(await page.evaluate(()=>fixture.scene.entryChecked),true);
  assert.equal(await page.evaluate(()=>fixture.entries),1);
  assert.equal(await page.evaluate(()=>fixture.runtime.journal.list().length),1);
  assert.equal(await page.evaluate(()=>fixture.runtime.blocked),'recovery');
  assert.equal(await page.evaluate(()=>fixture.runtime.combatBlocked),false);
  assert.equal(await page.locator('.farm-sync-status').count(),0);assert.equal(await page.locator('.farm-safety-overlay:not([hidden])').count(),0);
  const result=await page.evaluate(async()=>{
   const f=fixture;let attacks=0,settlements=0,spent=0;
   await f.runtime.execute('battleAttack',{battleId:'server-battle'},'attack-request',async()=>attacks++);
   await f.runtime.execute('battleSettle',{battleId:'server-battle'},'settlement-request',async()=>settlements++);
   let denied=false;try{await f.runtime.execute('buyMedicine',{},'new-purchase',async()=>spent++);}catch(e){denied=e.code==='ops/recovery-pending';}
   f.resolved=true;await f.runtime.recover();
   return{attacks,settlements,spent,denied,pending:f.runtime.journal.list().length,blocked:f.runtime.blocked,onlyLookups:f.calls.every(c=>['getFarmTransactionResult','resolveFarmTransaction'].includes(c.action)&&c.payload.transactionId==='original-purchase')};
  });
  assert.deepEqual(result,{attacks:1,settlements:1,spent:1,denied:false,pending:0,blocked:null,onlyLookups:true});
  assert.deepEqual(errors,[]);
  await page.evaluate(()=>fixture.events.dispatchEvent(new Event('pagehide')));
  const preflight=await page.evaluate(async()=>{
   const {createFarmSafetyRuntime}=await import('/js/farm/safety-runtime.js'),{createBattlePage}=await import('/js/farm/battle-page-client.js');let writes=0,registrations=0;const events=new EventTarget();
   const battle=createBattlePage({storage:sessionStorage,events,scope:()=> 'browser-preflight-fixture',request:async action=>{if(action==='beginBattlePage'){registrations++;throw Object.assign(Error('Auth preparation timeout'),{code:'ops/timeout'});}writes++;return{result:{ok:true}};}});
   const runtime=createFarmSafetyRuntime({context:()=>({user:{docId:'preflight-fixture'},accountId:'preflight-user',groupId:'B'}),events,page:battle,fetcher:async()=>({ok:false}),request:async()=>{throw Error('Unexpected receipt lookup');}});
   let code;try{await runtime.execute('buyMedicine',{quantity:1},'preflight-only',()=>battle.execute('buyMedicine',{quantity:1},'preflight-only'),{prepare:()=>battle.prepare()});}catch(e){code=e.code;}
   const result={code,writes,registrations,pending:runtime.journal.list().length,blocked:runtime.blocked};events.dispatchEvent(new Event('pagehide'));return result;
  });
  assert.deepEqual(preflight,{code:'ops/timeout',writes:0,registrations:1,pending:0,blocked:null});assert.equal(await page.locator('.farm-sync-status').count(),0);
  const resumed=await page.evaluate(async()=>{
   const {createFarmSafetyRuntime}=await import('/js/farm/safety-runtime.js');const events=new EventTarget(),receipts=new Map(),calls=[];let writes=0,coins=100;
   const runtime=createFarmSafetyRuntime({context:()=>({user:{docId:'resume-fixture'},accountId:'resume-user',groupId:'C'}),events,page:{close(){}},fetcher:async()=>({ok:false}),request:async(action,p)=>{calls.push(action);if(action==='resolveFarmTransaction')receipts.set(p.transactionId,'rejected');return{result:{status:receipts.get(p.transactionId)||'unknown'}};}});
   runtime.journal.begin('buyMedicine',{quantity:1},'aborted-browser-operation');let code;try{await runtime.execute('buyMedicine',{quantity:1},'aborted-browser-operation',async()=>writes++);}catch(e){code=e.code;}
   const firstWrites=writes;await runtime.execute('buyMedicine',{quantity:1},'fresh-browser-operation',async()=>{writes++;coins-=10;return{coins};});const result={code,firstWrites,writes,coins,pending:runtime.journal.list().length,calls};events.dispatchEvent(new Event('pagehide'));return result;
  });
  assert.deepEqual(resumed,{code:'ops/transaction-closed',firstWrites:0,writes:1,coins:90,pending:0,calls:['getFarmTransactionResult','resolveFarmTransaction']});assert.equal(await page.locator('.farm-sync-status').count(),0);


  console.log('PASS: pending receipt permits entry and server battle, permits unrelated spending, then recovers without purchase replay, homepage sync banner, phantom preflight receipt, global transaction lock or page errors.');
 }finally{await browser.close();await new Promise(r=>server.close(r));}
})().catch(e=>{console.error(e);process.exitCode=1;server.close();});
