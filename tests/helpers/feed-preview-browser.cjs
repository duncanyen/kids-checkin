const assert=require('node:assert/strict');
exports.run=async({page,calls,db,errors})=>{
 const own=()=>db.data.get('groups/A/users/alice').farm;
 const farm=own();
 const breeds=['hen','silkie','bresse','onagadori'];
 Object.assign(farm,{poultryVersion:2,hens:4,coopLevel:3,hensState:breeds.map(breed=>({id:'preview-'+breed,breed,laidAt:Date.now(),isSick:false})),readyEggs:{hen:0,silkie:0,bresse:0,onagadori:0},eggsReady:0,worms:10,earthworms:10});
 await page.evaluate(()=>window.__privateEmitAll());
 await page.locator('.farm-hud-bottom button[aria-label="倉庫"]').click();
 await page.waitForFunction(()=>window.__farmGame.scene.isActive('WarehouseScene')&&window.__farmGame.scene.getScene('WarehouseScene').farmData?.hens===4);
 const reuse=await page.evaluate(()=>{const s=window.__farmGame.scene.getScene('WarehouseScene'),bg=s.warehouseCards.get('bird:hen').bg,n=s.itemsPanel.list.length;for(let i=0;i<30;i++)s.renderWarehouseItems();return{same:bg===s.warehouseCards.get('bird:hen').bg,before:n,after:s.itemsPanel.list.length};});assert.equal(reuse.same,true);assert.equal(reuse.after,reuse.before,'inventory refresh must reuse existing cards');
 const results=[];
 for(const item of ['worms','earthworms']){
  for(const breed of breeds){
   const before=own()[item],callCount=calls.filter(c=>c.action==='feedPoultry').length;
   await page.evaluate(async({item,breed})=>{const s=window.__farmGame.scene.getScene('WarehouseScene');await s.feedItem(item,breed);await window.__privateEmitAll();},{item,breed});
   assert.equal(own()[item],before-1);assert.equal(calls.filter(c=>c.action==='feedPoultry').length,callCount+1);
   const result=await page.evaluate(()=>{const s=window.__farmGame.scene.getScene('WarehouseScene'),sprite=s.hen;sprite.anims.pause();sprite.setFrame(0);return{texture:sprite.texture.key,width:sprite.displayWidth,visibleHeight:sprite.frame.cutHeight*sprite.scaleY,animation:sprite.anims.currentAnim.key,isFeeding:s.isFeeding,message:s.msgText.text};});
   assert.equal(result.texture,breed);assert.equal(result.animation,breed+'_idle');assert.equal(result.isFeeding,false);assert.match(result.message,new RegExp(item==='worms'?'30':'60'));
   const expectedWidth=breed==='onagadori'?156:96;assert.ok(Math.abs(result.width-expectedWidth)<.01);
   results.push({item,breed,...result});
   await page.screenshot({path:`/tmp/gugu-feed-preview-${item}-${breed}.png`});
   await page.evaluate(()=>window.__farmGame.scene.getScene('WarehouseScene').hen.anims.resume());
  }
 }
 for(const item of ['worms','earthworms']){
  const group=results.filter(r=>r.item===item),hen=group.find(r=>r.breed==='hen'),longTail=group.find(r=>r.breed==='onagadori');
  assert.ok(longTail.visibleHeight/hen.visibleHeight>.95&&longTail.visibleHeight/hen.visibleHeight<1.05,'actual trimmed artwork body height must match the normal hen');
 }
 // Switching back from the larger long-tail frame must not enlarge the next normal hen.
 await page.evaluate(async()=>{const s=window.__farmGame.scene.getScene('WarehouseScene');await s.feedItem('worms','hen');});
 assert.ok(Math.abs(await page.evaluate(()=>window.__farmGame.scene.getScene('WarehouseScene').hen.displayWidth)-96)<.01);
 assert.equal(own().worms,5);assert.equal(own().earthworms,6);assert.deepEqual(errors,[]);
 console.log('PASS feed previews: four breeds x two feeds, matched trimmed body heights, actual service deductions, original acceleration and normal-hen size restored',JSON.stringify(results));
};
