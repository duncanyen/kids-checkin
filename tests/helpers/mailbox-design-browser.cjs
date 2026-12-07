// Actual mailbox DOM and service, isolated SDK/MemoryDB, no production connections.
const assert=require('node:assert/strict'),fs=require('node:fs');
exports.run=async({page,calls,db,errors})=>{
 const out=process.env.MAILBOX_REVIEW_OUTPUT||'/workspace/mailbox-review';fs.mkdirSync(out,{recursive:true});
 const wallet=()=>JSON.stringify(db.data.get('groups/A/users/alice').farm),before=wallet();
 const panel=page.locator('.farm-village-mailbox'),open=page.locator('.farm-mail-launcher');
 await open.click();await panel.getByRole('tab',{name:'訪客',exact:true}).waitFor();
 await panel.locator('.farm-mail-row').first().waitFor();
 const assets=async()=>panel.locator('img').evaluateAll(nodes=>Promise.all(nodes.filter(n=>{const r=n.getBoundingClientRect();return r.top<innerHeight&&r.bottom>0;}).map(n=>n.decode())));
 const fit=async()=>{
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
  assert.equal(await panel.evaluate(n=>n.scrollWidth<=n.clientWidth+1),true,'outer wooden frame never overflows horizontally');
  assert.equal(await panel.locator('.farm-mail-content').evaluate(n=>n.scrollWidth<=n.clientWidth+1),true,'letters/redeem form fit inner paper');
  assert.equal(await panel.getByRole('button',{name:'關閉',exact:true}).evaluate(n=>{const r=n.getBoundingClientRect();return r.width>=44&&r.height>=44&&r.top>=0&&r.bottom<=innerHeight;}),true);
 };
 for(const [width,height]of [[390,844],[1280,1000]]){
  await page.setViewportSize({width,height});
  for(const [name,key]of [['訪客','visitors'],['系統','system'],['公告','announcements'],['禮包兌換','redeem']]){
   await panel.getByRole('tab',{name,exact:true}).click();
   if(key==='announcements')await panel.locator('.farm-mail-summary').filter({hasText:'豐收的季節'}).waitFor();
   if(key==='system')await panel.locator('.farm-mail-summary').filter({hasText:'系統通知'}).waitFor();
   if(key==='redeem')await panel.getByRole('textbox',{name:'禮包兌換碼',exact:true}).waitFor();
   await assets();await fit();
   assert.equal(await panel.getByRole('tab',{name,exact:true}).getAttribute('aria-selected'),'true');
   await page.screenshot({path:`${out}/${key}-${width}.png`});
  }
 }
 for(const [width,height]of [[320,568],[430,932],[768,1024],[844,390]]){
  await page.setViewportSize({width,height});
  for(const name of ['訪客','系統','公告','禮包兌換']){await panel.getByRole('tab',{name,exact:true}).click();await fit();}
 }
 await page.setViewportSize({width:390,height:844});await panel.getByRole('tab',{name:'訪客',exact:true}).click();
 await panel.getByRole('button',{name:'全選',exact:true}).click();
 assert.equal(await panel.locator('.farm-mail-check:checked').count(),3);assert.equal(await panel.getByRole('button',{name:'刪除已選 (3)',exact:true}).isEnabled(),true);
 await panel.getByRole('button',{name:'取消全選',exact:true}).click();assert.equal(await panel.locator('.farm-mail-check:checked').count(),0);
 await panel.getByRole('tab',{name:'公告',exact:true}).click();
 await panel.locator('.farm-mail-summary').filter({hasText:'豐收的季節'}).click();await panel.locator('.farm-mail-body').waitFor();await assets();await fit();await page.screenshot({path:`${out}/letter-390.png`});
 await panel.getByRole('button',{name:'‹ 返回列表',exact:true}).click();
 await panel.getByRole('tab',{name:'系統',exact:true}).click();await panel.locator('.farm-mail-summary').filter({hasText:'系統通知'}).click();
 await panel.locator('.farm-mail-rewards').waitFor();assert.equal(await panel.getByRole('button',{name:'領取',exact:true}).isEnabled(),true);await fit();await page.screenshot({path:`${out}/attached-rewards-390.png`});
 await panel.getByRole('tab',{name:'禮包兌換',exact:true}).click();await panel.getByRole('textbox',{name:'禮包兌換碼',exact:true}).fill('PREVIEWONLY2026');
 await panel.getByRole('button',{name:'關閉',exact:true}).click();
 assert.equal(await page.evaluate(()=>window.__farmGame.scene.getScene('MyFarmScene').input.enabled),true);
 await open.click();await panel.getByRole('tab',{name:'禮包兌換',exact:true}).click();assert.equal(await panel.getByRole('textbox',{name:'禮包兌換碼',exact:true}).inputValue(),'PREVIEWONLY2026');
 await page.keyboard.press('Escape');assert.equal(await panel.isVisible(),false);
 assert.equal(wallet(),before,'visual preview never grants rewards');
 assert.equal(calls.filter(c=>c.name==='gameOpsRedeem'||c.action==='claimWelcome'||c.action==='deleteMail').length,0,'no redeem/claim/delete requests');
 assert.deepEqual(errors,[]);console.log('PASS village mailbox: four tabs, letters and attached rewards, six viewport sizes, redeem input retained, close/Escape unlock scene; zero reward/redemption/deletion or production requests');
};
