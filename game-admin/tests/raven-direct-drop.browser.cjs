const assert=require('node:assert/strict'),{chromium}=require('playwright'),{fixture}=require('./fixture.cjs');
const base=process.env.OPS_UI_BASE||'http://127.0.0.1:8073/game-admin/site';
(async()=>{const f=await fixture();f.clock(Date.now());const browser=await chromium.launch({executablePath:'/usr/bin/chromium',headless:true,args:['--no-sandbox']});try{
 const page=await browser.newPage({viewport:{width:1440,height:1000}}),errors=[];page.on('pageerror',e=>errors.push(e.message));page.on('dialog',d=>d.accept());
 const runtime="export const observe=fn=>queueMicrotask(()=>fn({uid:'admin'}));export const identity=async()=>({uid:'admin',email:'admin@example.test',admin:true});export const logout=async()=>{};export async function api(action,payload={},requestId){const r=await window.__api({action,payload,requestId});if(r.error)throw Error(r.error);return r.data;}";
 await page.route('**/game-admin/site/runtime.js*',r=>r.fulfill({contentType:'text/javascript',body:runtime}));
 await page.exposeFunction('__api',async data=>{try{return{data:await f.service.adminAPI({auth:f.adminAuth,data})};}catch(e){return{error:e.message};}});
 await page.goto(base+'/index.html');await page.locator('#app').waitFor({state:'visible'});await page.click('[data-view=balance]');await page.getByRole('heading',{name:'怪物寶箱 · 個別掉落與內容'}).waitFor();
 const ravenRow=page.locator('#managementView tr').filter({hasText:'蝕月烏鴉'}).filter({has:page.getByRole('button',{name:'編輯寶箱',exact:true})});await ravenRow.getByRole('button',{name:'編輯寶箱',exact:true}).click();
 const dialog=page.locator('#managementEditor');await dialog.waitFor({state:'visible'});assert.match(await dialog.innerText(),/勝利直接取得月光石 1 顆/);await dialog.getByRole('button',{name:'新增物品',exact:true}).click();assert.equal(await dialog.locator('option[value=moonstones]').evaluate(e=>e.disabled),true);
 await dialog.getByRole('button',{name:'取消',exact:true}).click();
 const wolfRow=page.locator('#managementView tr').filter({hasText:'大野狼'}).filter({has:page.getByRole('button',{name:'編輯寶箱',exact:true})});await wolfRow.getByRole('button',{name:'編輯寶箱',exact:true}).click();await dialog.getByRole('button',{name:'新增物品',exact:true}).click();assert.equal(await dialog.locator('option[value=moonstones]').evaluate(e=>e.disabled),false);assert.deepEqual(errors,[]);
 console.log('PASS: actual Admin UI and isolated service, raven direct-drop notice, disabled raven chest option, unchanged other-monster catalogue, no page errors.');
 }finally{await browser.close();}})().catch(e=>{console.error(e);process.exit(1)});
