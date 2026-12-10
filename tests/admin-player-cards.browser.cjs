const assert=require('node:assert/strict'),fs=require('node:fs'),{chromium}=require('playwright');
const {fixture}=require('../game-admin/tests/fixture.cjs'),Cards=require('../game-admin/functions/cards.cjs');
(async()=>{
 const f=await fixture(),calls=[],errors=[],browser=await chromium.launch({executablePath:'/usr/bin/chromium',headless:true,args:['--no-sandbox']});
 const out='/workspace/admin-player-cards-review';fs.mkdirSync(out,{recursive:true});
 try{
  const page=await browser.newPage({viewport:{width:1280,height:900},locale:'zh-TW'});page.on('pageerror',e=>errors.push(e.message));page.on('dialog',d=>d.accept());
  await page.route('**/game-admin/site/runtime.js*',r=>r.fulfill({contentType:'text/javascript',body:`export const observe=fn=>queueMicrotask(()=>fn({uid:'admin'}));export const identity=async()=>({uid:'admin',admin:true,email:'admin@example.test'});export const logout=async()=>{};export async function api(action,payload,requestId){const r=await window.__adminCardApi({action,payload,requestId});if(r.error)throw Error(r.error);return r.data;}`}));
  await page.exposeFunction('__adminCardApi',async data=>{calls.push(data);try{return{data:await f.service.adminAPI({auth:f.adminAuth,data})};}catch(e){return{error:e.message};}});
  await page.goto((process.env.FARM_BASE_URL||'http://127.0.0.1:8070')+'/game-admin/site/index.html');await page.locator('#app').waitFor({state:'visible'});
  await page.click('[data-view=players]');
  const open=async()=>{await page.locator('#managementView tr').filter({hasText:'alice'}).getByRole('button',{name:'查看／管理',exact:true}).click();await page.locator('#managementEditor').getByRole('button',{name:'圖鑑卡現況／修改'}).first().click();await page.locator('#managementEditor h2').filter({hasText:'圖鑑卡 · alice'}).waitFor();};
  await open();const modal=page.locator('#managementEditor');await modal.locator('[name=cardId]').selectOption('clean_hen');await modal.locator('[name=tier4]').fill('2');await modal.locator('[name=reason]').fill('測試營運調整圖鑑卡');await modal.getByRole('button',{name:'確認儲存',exact:true}).click();await modal.waitFor({state:'hidden'});
  assert.equal(f.db.data.get(Cards.ownerPath({uid:'alice',groupId:'A',accountId:'alice'})).cards.clean_hen[4],2);assert.equal(f.db.data.get('groups/A/users/alice').farm.cardDirtReductionBp,3000);
  await open();assert.match(await modal.innerText(),/產蛋髒亂 −30%/);
  for(const width of [390,320]){await page.setViewportSize({width,height:844});assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);await page.screenshot({path:out+'/player-cards-'+width+'.png'});}
  await modal.getByRole('button',{name:'取消',exact:true}).click();await page.setViewportSize({width:1280,height:900});await page.click('[data-view=gifts]');await page.click('#createButton');
  const editor=page.locator('#editor');await editor.locator('[name=name]').fill('鑽石圖鑑卡禮包');await editor.locator('[name=description]').fill('測試圖鑑卡禮包');await editor.locator('[name=code]').fill('CARDPACK2026');
  const reward=editor.locator('.reward-row').first();await reward.getByLabel('獎勵種類').selectOption('card');await reward.getByLabel('獎勵項目').selectOption('harvest_hen');await reward.getByLabel('圖鑑卡階級').selectOption('4');await reward.getByLabel('獎勵數量').fill('3');
  for(const width of [390,320]){await page.setViewportSize({width,height:844});assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);await page.screenshot({path:out+'/gift-cards-'+width+'.png'});}
  await editor.getByRole('button',{name:'儲存並套用狀態',exact:true}).click();await editor.waitFor({state:'hidden'});
  const gift=[...f.db.data.entries()].find(([key,value])=>key.startsWith('ops_gifts/')&&value.name==='鑽石圖鑑卡禮包');assert.ok(gift);assert.deepEqual(gift[1].rewards,[{kind:'card',cardId:'harvest_hen',tier:4,amount:3}]);
  assert.deepEqual(errors,[]);console.log('PASS real Admin UI: scoped card read/write, diamond quantity/effects, card gift type/tier/count serialization,320/390 layouts, no page errors');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
