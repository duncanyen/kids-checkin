const assert=require('node:assert/strict'),Cards=require('../../game-admin/functions/cards.cjs');
exports.run=async({page,calls,db,errors,loseReply,restoreConnection})=>{
 const actor={uid:'alice',groupId:'A',accountId:'alice'},path=Cards.ownerPath(actor),own=()=>db.data.get('groups/A/users/alice').farm;
 const launch=page.locator('.farm-hud-bottom button[aria-label="圖鑑"]'),panel=page.locator('[data-result-kind=cards]');
 const seed=counts=>db.data.set(path,{schema:1,...actor,cards:{harvest_hen:counts},unlocked:{harvest_hen:counts.map(n=>n>0)},revision:0});
 assert.equal(calls.filter(c=>c.action==='listCards').length,0,'no collection request during entry or update loop');
 await launch.tap();await panel.locator('.collection-entry').first().waitFor();
 assert.equal(await panel.locator('.collection-card').count(),5);assert.equal(await panel.getByRole('button',{name:'合成銀卡',exact:true}).isDisabled(),true);assert.match(await panel.innerText(),/不占物品倉庫/);
 assert.equal(await panel.locator('.collection-card.is-locked').count(),5);
 assert.equal(await panel.locator('.collection-card img').count(),0,'unknown tiers never reveal or load breed artwork');
 assert.equal(await panel.locator('.collection-card-question').count(),5);
 assert.match(await panel.locator('.collection-card-mystery').first().evaluate(n=>getComputedStyle(n).backgroundImage),/conic-gradient/);
 assert.equal(await panel.locator('.collection-card.is-locked').first().getAttribute('aria-label'),'未解鎖的圖鑑卡');
 await page.screenshot({path:'/tmp/gugu-cards-mystery.png'});
 assert.equal(await panel.locator('.collection-card-title,.collection-card-rarity,.collection-card-lock').count(),0,'unknown cards contain no redundant title, rarity badges or lock labels');
 await panel.locator('.collection-card').first().tap();assert.equal(await panel.locator('.is-flipped,.collection-flip-trigger').count(),0,'unknown cards cannot flip');

 assert.equal(await page.evaluate(()=>window.__farmGame.scene.getScene('MyFarmScene').input.enabled),false);
 await panel.getByRole('button',{name:'關閉',exact:true}).tap();assert.equal(await page.evaluate(()=>window.__farmGame.scene.getScene('MyFarmScene').input.enabled),true);
 seed([3,0,0,0,0]);await launch.tap();await panel.getByRole('button',{name:'合成銀卡',exact:true}).waitFor();
 const coins=own().coins;await panel.getByRole('button',{name:'合成銀卡',exact:true}).tap();await panel.getByRole('button',{name:'確認合成',exact:true}).tap();
 await page.waitForFunction(()=>document.querySelector('.collection-status')?.textContent.includes('合成成功'));
 assert.deepEqual(db.data.get(path).cards.harvest_hen,[0,1,0,0,0]);assert.equal(own().coins,coins);assert.equal(own().cardProductionSpeedBp,200);assert.equal(calls.filter(c=>c.action==='mergeCards').length,1);
 assert.match(await panel.locator('.collection-summary').innerText(),/銀卡.*2%/);
 assert.equal(await panel.locator('.collection-grid img').count(),2,'consumed normal tier stays revealed after synthesis');
 assert.equal(await panel.locator('.collection-grid img[alt="母雞"]').count(),1);
 assert.equal(await panel.locator('.collection-grid img[alt="烏骨雞"]').count(),1);
 assert.equal(await panel.locator('.collection-card.is-locked').count(),3,'higher tiers stay unknown');

 await panel.getByRole('button',{name:'繼續收藏',exact:true}).tap();
 for(const width of [320,390,768,1280]){
  await page.setViewportSize({width,height:width===320?640:900});await page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))));
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
  const fit=await panel.locator('.collection-body').evaluate(el=>el.scrollWidth<=el.clientWidth+1);assert.equal(fit,true,'card collection fits mobile viewport');
  await page.screenshot({path:'/tmp/gugu-cards-'+width+'.png',fullPage:true});
 }
 await page.setViewportSize({width:390,height:844});
 await panel.locator('.collection-body').evaluate(el=>el.scrollTop=0);
 const touch=await page.context().newCDPSession(page),bounds=await panel.locator('.collection-body').boundingBox(),x=bounds.x+bounds.width/2,start=bounds.y+bounds.height-60,end=bounds.y+90;
 await touch.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{x,y:start,id:1}]});
 for(let step=1;step<=6;step++){await touch.send('Input.dispatchTouchEvent',{type:'touchMove',touchPoints:[{x,y:start+(end-start)*step/6,id:1}]});await page.waitForTimeout(16);}
 await touch.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
 await page.waitForFunction(()=>document.querySelector('.collection-body').scrollTop>0);
 await panel.getByRole('button',{name:'關閉',exact:true}).tap();await page.setViewportSize({width:390,height:844});
 // Same scene after close/reopen retains server-owned collection and restores its input.
 seed([3,1,0,0,0]);await launch.tap();await panel.getByRole('button',{name:'合成銀卡',exact:true}).waitFor();
 loseReply();await panel.getByRole('button',{name:'合成銀卡',exact:true}).tap();await panel.getByRole('button',{name:'確認合成',exact:true}).tap();
 await panel.getByRole('button',{name:'確認原合成',exact:true}).waitFor();assert.deepEqual(db.data.get(path).cards.harvest_hen,[0,2,0,0,0]);
 await page.waitForFunction(()=>document.querySelector('.collection-status')?.textContent.includes('結果尚未確認'));
 restoreConnection();await panel.getByRole('button',{name:'確認原合成',exact:true}).tap();await page.waitForFunction(()=>document.querySelector('.collection-status')?.textContent.includes('合成成功'));
 assert.deepEqual(db.data.get(path).cards.harvest_hen,[0,2,0,0,0]);
 const mergeCalls=calls.filter(c=>c.action==='mergeCards');assert.equal(new Set(mergeCalls.slice(1).map(c=>c.requestId)).size,1,'lost reply preserves original merge request');
 await page.keyboard.press('Escape');assert.equal(await panel.count(),0);assert.equal(await page.evaluate(()=>window.__farmGame.scene.getScene('MyFarmScene').input.enabled),true);
 const Chests=require('../../game-admin/functions/chests.cjs'),box='card-ui-box';
 db.data.set(Chests.ownerPath(actor)+'/'+box,{id:box,...actor,monster:'eagle',status:'unopened',droppedAt:Date.now(),configRevision:1,snapshot:{dropRate:100,coins:{enabled:true,min:7,max:7},items:[]},cardDropSnapshot:{schema:1,catalogVersion:1,configRevision:1,drops:{harvest_hen:{chanceBp:10000,tierWeights:[10000,0,0,0,0]}}}});own().chestCount=1;
 await page.emulateMedia({reducedMotion:'reduce'});await page.evaluate(async()=>{const m=await import('/js/farm/chest-ui.js');m.openChestInventory(window.__farmGame.scene.getScene('MyFarmScene'));});
 const chest=page.locator('[data-result-kind=chest]');await chest.getByRole('button',{name:'開啟',exact:true}).waitFor();assert.match(await chest.innerText(),/豐收母雞卡 100%/);
 await chest.getByRole('button',{name:'開啟',exact:true}).tap();await chest.locator('.farm-chest-reward').filter({hasText:'豐收母雞卡・普卡'}).waitFor();
 assert.deepEqual(db.data.get(path).cards.harvest_hen,[1,2,0,0,0]);assert.equal(own().chestCount,0);await page.screenshot({path:'/tmp/gugu-cards-chest.png'});await chest.getByRole('button',{name:'確定',exact:true}).tap();
 seed([6,3,3,2,1]);await page.setViewportSize({width:1280,height:1000});await launch.tap();await panel.locator('.collection-grid img[alt="梵天雞"]').waitFor();
 const images=await panel.locator('.collection-grid img').evaluateAll(nodes=>nodes.map(n=>({alt:n.alt,src:n.getAttribute('src')})));
 assert.deepEqual(images.map(n=>n.alt),['母雞','烏骨雞','布雷斯雞','日本長尾雞','梵天雞']);
 assert.equal(new Set(images.map(n=>n.src)).size,5);
 await panel.locator('.collection-grid img').evaluateAll(nodes=>Promise.all(nodes.map(n=>n.decode())));
 await panel.screenshot({path:'/tmp/gugu-cards-breed-tiers.png'});
 await page.setViewportSize({width:390,height:844});
 assert.equal(await panel.locator('.collection-body').evaluate(n=>n.scrollWidth<=n.clientWidth+1),true);
 await page.screenshot({path:'/tmp/gugu-cards-breed-mobile.png'});
 await require('./card-flip-browser.cjs').run({page,panel,calls,db,cardPath:path});
 await panel.getByRole('button',{name:'關閉',exact:true}).tap();
 assert.deepEqual(errors,[]);console.log('PASS cards: real Phaser fourth dock, five frames, disabled insufficient material, guaranteed merge, highest-only production, 320/390/768 layout and lost committed reply recovery; zero production requests');
};
