// Real DOM and the shared table contract; only the read-only Admin API is mocked.
const assert=require('node:assert/strict'),{chromium}=require('playwright');
const base=process.env.ADMIN_BASE_URL||'http://127.0.0.1:8072';
(async()=>{const browser=await chromium.launch({executablePath:'/usr/bin/chromium',headless:true,args:['--no-sandbox']});try{
 const page=await browser.newPage({viewport:{width:1440,height:900}}),calls=[],errors=[];page.on('pageerror',e=>errors.push(e.message));
 const make=(accountId,activeMs,foregroundMs,profileActiveMs)=>({accountId,activeMs,foregroundMs,profileActiveMs,groupId:'A',profileId:accountId,status:'offline',lastStartedAt:1,lastSeenAt:2,lastActivityAt:3,scope:accountId,history:[]});
 let emptyMode=false;
 const first=[make('alice',62000,600000,10000),make('bob',600000,20000,900000),make('charlie',3600000,30000,20000),make('dana',0,0,0),make('unknown',null,null,null),make('equal',62000,600000,10000)];
 await page.exposeFunction('__api',async(action,payload)=>{calls.push({action,payload});if(action==='playtimeSessions')return{rows:[],nextCursor:null};if(emptyMode)return{rows:[],nextCursor:null,asOf:Date.now()};return{rows:payload.cursor?[make('page2-long',90000,2000,4000),make('page2-short',1000,1000,2000)]:first,nextCursor:payload.cursor?null:'page2',asOf:Date.now()};});
 await page.route('**/playtime-sort-review.html',r=>r.fulfill({contentType:'text/html',body:'<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><link rel="stylesheet" href="/game-admin/site/styles.css"><main id="review" style="min-width:0;padding:12px"></main><p id="status"></p>'}));
 await page.goto(base+'/playtime-sort-review.html');
 await page.evaluate(async()=>{
  const{createPlaytimeUI}=await import('/game-admin/site/playtime.js');
  const node=(tag,text,className)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(className)n.className=className;return n;};
  const button=(text,fn)=>{const b=node('button',text);b.type='button';b.onclick=fn;return b;};
  const table=(headers,rows)=>{if(!rows.length)return node('p','目前沒有符合條件的資料。','empty');const t=node('table'),head=node('thead'),tr=node('tr');for(const h of headers)tr.append(node('th',h));head.append(tr);t.append(head);const body=node('tbody');for(const row of rows){const tr=node('tr');for(const value of row){const td=node('td');value instanceof Node?td.append(value):td.textContent=String(value??'—');tr.append(td);}body.append(tr);}t.append(body);return t;};
  window.__ui=createPlaytimeUI({root:document.querySelector('#review'),api:window.__api,node,button,table,formatTime:n=>String(n||'—'),status:text=>document.querySelector('#status').textContent=text});await window.__ui.open();
 });
 const rows=()=>page.locator('#review tbody tr td:first-child').allTextContents();
 const header=n=>page.locator('#review thead th').nth(n);
 assert.deepEqual(await rows(),['charlie','bob','alice','equal','dana','unknown']);assert.equal(await header(7).getAttribute('aria-sort'),'descending');
 await page.locator('[name=accountId]').fill('pending-unsent-filter');await header(7).getByRole('button').click();
 assert.deepEqual(await rows(),['dana','alice','equal','bob','charlie','unknown']);assert.equal(await header(7).getAttribute('aria-sort'),'ascending');assert.equal(await page.locator('[name=accountId]').inputValue(),'pending-unsent-filter');
 await header(8).getByRole('button').focus();await page.keyboard.press('Enter');assert.deepEqual(await rows(),['alice','equal','charlie','bob','dana','unknown']);assert.equal(await header(8).getAttribute('aria-sort'),'descending');assert.equal(await header(7).getAttribute('aria-sort'),'none');
 await header(9).getByRole('button').click();assert.deepEqual(await rows(),['bob','charlie','alice','equal','dana','unknown']);await header(9).getByRole('button').click();assert.deepEqual(await rows(),['dana','alice','equal','charlie','bob','unknown']);
 assert.equal(calls.length,1,'header sorting never calls the API');
 await page.getByLabel('本頁排序欄位',{exact:true}).selectOption('activeMs');await page.getByLabel('排序方向',{exact:true}).selectOption('desc');assert.deepEqual(await rows(),['charlie','bob','alice','equal','dana','unknown']);assert.equal(calls.length,1);
 for(const width of [320,390,1440]){await page.setViewportSize({width,height:900});assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));}
 await page.getByRole('button',{name:'下一頁',exact:true}).click();await page.waitForFunction(()=>document.querySelector('#review tbody td')?.textContent==='page2-long');assert.equal(await page.getByLabel('本頁排序欄位',{exact:true}).inputValue(),'activeMs');assert.equal(await page.getByLabel('排序方向',{exact:true}).inputValue(),'desc');assert.equal(calls.length,2);assert.equal(calls[1].payload.cursor,'page2');assert.equal(calls[1].payload.accountId,undefined);
 await page.getByRole('button',{name:'明細',exact:true}).first().click();await page.getByRole('heading',{name:'page2-long · 遊玩明細'}).waitFor();assert.equal(calls.at(-1).action,'playtimeSessions');
 // Empty responses use the existing empty-state component and must not access missing headers.
 emptyMode=true;await page.evaluate(async()=>{await window.__ui.open();});assert.equal(await page.locator('#review thead').count(),0);assert.match(await page.locator('#review').innerText(),/目前沒有符合條件的資料/);await page.evaluate(()=>window.__ui.deactivate());assert.deepEqual(errors,[]);
 console.log('PASS: numeric sorting for three durations, ascending/descending, ties, missing values last, keyboard, zero additional reads, dropdown sync, unsent filters, cursor/sort preservation, details and 320/390/1440 layouts.');
 }finally{await browser.close();}})().catch(e=>{console.error(e);process.exitCode=1});
