const assert=require('node:assert/strict'),{chromium}=require('playwright'),{fixture}=require('./fixture.cjs');
(async()=>{
 const f=await fixture(),calls=[],errors=[],browser=await chromium.launch({executablePath:'/usr/bin/chromium',headless:true,args:['--no-sandbox']});
 try{
  const page=await browser.newPage({viewport:{width:1440,height:1000},locale:'zh-TW'});page.on('pageerror',error=>errors.push(error.message));page.on('dialog',dialog=>dialog.accept());
  await page.route('**/game-admin/site/runtime.js*',r=>r.fulfill({contentType:'text/javascript',body:`export const observe=fn=>queueMicrotask(()=>fn({uid:'admin'}));export const identity=async()=>({uid:'admin',email:'admin@example.test',admin:true});export const logout=async()=>{};export async function api(action,payload,requestId){const r=await window.__cardsAdmin({action,payload,requestId});if(r.error)throw Error(r.error);return r.data;}`}));
  await page.exposeFunction('__cardsAdmin',async data=>{calls.push(data);try{return{data:await f.service.adminAPI({auth:f.adminAuth,data})};}catch(error){return{error:error.message};}});
  await page.goto((process.env.FARM_BASE_URL||'http://127.0.0.1:8032')+'/game-admin/site/index.html');await page.locator('#app').waitFor({state:'visible'});await page.click('[data-view=cards]');
  const main=page.locator('#managementView');await main.getByRole('heading',{name:'圖鑑卡掉落管理'}).waitFor();assert.match(await main.innerText(),/5%/);assert.match(await main.innerText(),/關閉/);
  await main.getByRole('button',{name:'編輯圖鑑卡掉落'}).click();const modal=page.locator('#managementEditor');
  await modal.locator('[name=enabled]').selectOption('true');await modal.locator('[name=harvest_hen-chance]').fill('7.5');
  for(const [tier,value]of [[0,'85'],[1,'10'],[2,'5']])await modal.locator(`[name=harvest_hen-${tier}]`).fill(value);
  await modal.locator('[name=reason]').fill('測試圖鑑掉落設定與占比');await modal.getByRole('button',{name:'確認儲存',exact:true}).click();await modal.waitFor({state:'hidden'});
  const config=(await f.db.doc('ops_game_config/cards').get()).data();assert.equal(config.enabled,true);assert.equal(config.revision,1);assert.equal(config.drops.harvest_hen.chanceBp,750);assert.deepEqual(config.drops.harvest_hen.tierWeights,[8500,1000,500,0,0]);assert.equal((await f.db.collection('ops_farm_cards').get()).size,0);
  await main.getByRole('button',{name:'編輯圖鑑卡掉落'}).click();await modal.locator('[name=reason]').fill('錯誤占比應拒絕');await modal.locator('[name=harvest_hen-0]').fill('90');await modal.getByRole('button',{name:'確認儲存',exact:true}).click();await modal.getByRole('alert').filter({hasText:'合計'}).waitFor();assert.equal((await f.db.doc('ops_game_config/cards').get()).data().revision,1);
  for(const width of [320,390,768]){await page.setViewportSize({width,height:900});assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);await page.screenshot({path:'/tmp/gugu-cards-admin-'+width+'.png',fullPage:true});}
  assert.deepEqual(errors,[]);console.log('PASS admin cards: real admin service, 5% default, edited rate and tier split, sum validation, audit/revision, 320/390/768 layout, no player grants');
 }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
