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
   const runtime=f.runtime=createFarmSafetyRuntime({context:()=>({user:{docId:'fixture'},accountId:'alice',groupId:'A'}),events:f.events,ui:{show(){},sync(){}},page:{close(){}},fetcher:async()=>({ok:false}),request:async(action,payload)=>{f.calls.push({action,payload});return{result:{status:f.resolved?'completed':'unknown'}};}});
   runtime.journal.begin('buyWeapon',{item:'katana',quantity:1},'original-purchase');
   const command=()=>runtime.execute('homeEncounter',{},'entry-request',async()=>{f.entries++;return{kind:null};});
   const s=f.scene={farmData:{},farmSceneToken:Symbol(),sys:{isActive:()=>true},registry:{remove(){}},entryChecked:false,checkingEntry:false,updateEggCountdown(){}};
   const make=new Function('FARM_BACKEND_ENABLED','confirmEntryEncounter','farmCommand','farmSafety','farmLoading','routeBackendChallenge',`return {${method}}.startEntryEncounter;`);
   s.startEntryEncounter=make(true,confirmEntryEncounter,command,runtime,farmLoading,()=>true).bind(s);
   farmLoading.begin();await s.startEntryEncounter();
  },method);
  await page.getByRole('button',{name:'重試'}).waitFor({state:'visible'});
  assert.match(await page.locator('[data-loading-status]').textContent(),/先前操作仍在確認/);
  assert.equal(await page.evaluate(()=>fixture.entries),0);
  assert.equal(await page.evaluate(()=>fixture.runtime.journal.list().length),1);
  await page.evaluate(()=>{fixture.resolved=true;});
  await page.getByRole('button',{name:'重試'}).click();
  await page.locator('[data-farm-loading]').waitFor({state:'hidden'});
  assert.equal(await page.evaluate(()=>fixture.scene.entryChecked),true);
  assert.equal(await page.evaluate(()=>fixture.entries),1);
  assert.equal(await page.evaluate(()=>fixture.runtime.journal.list().length),0);
  assert.equal(await page.evaluate(()=>fixture.calls.every(c=>c.action==='getFarmTransactionResult'&&c.payload.transactionId==='original-purchase')),true);
  assert.deepEqual(errors,[]);
  await page.evaluate(()=>fixture.events.dispatchEvent(new Event('pagehide')));
  console.log('PASS: local mobile browser pending receipt -> visible retry -> authoritative confirmation -> entry completes; no purchase replay or uncaught errors.');
 }finally{await browser.close();await new Promise(r=>server.close(r));}
})().catch(e=>{console.error(e);process.exitCode=1;server.close();});
