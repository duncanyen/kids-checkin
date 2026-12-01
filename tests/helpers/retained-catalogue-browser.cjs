const assert=require('node:assert/strict');
exports.run=async({page,calls,db,errors,setReplyDelay})=>{
 const own=()=>db.data.get('groups/A/users/alice').farm;
 const {ASSET_MANIFEST}=await import('../../js/farm/asset-manifest.js');
 const art=new Set(Object.values(ASSET_MANIFEST).flatMap(s=>[s.image,s.json].filter(Boolean)).map(file=>'/assets/farm/'+file));
 const requests=[];page.on('request',request=>{if(art.has(new URL(request.url()).pathname))requests.push(request.url());});
 await page.evaluate(()=>{
  window.__catalogueCreates={ShopScene:0,WarehouseScene:0};window.__catalogueRefs={};
  for(const key of Object.keys(window.__catalogueCreates)){const s=window.__farmGame.scene.getScene(key),create=s.create;s.create=function(...args){window.__catalogueCreates[key]++;return create.apply(this,args);};}
 });
 const ready=key=>page.waitForFunction(key=>{const s=window.__farmGame.scene.getScene(key);return s.sys.isActive()&&(key!=='MyFarmScene'||s.entryChecked)&&window.__farmGame.scene.getScenes(true).filter(s=>['MyFarmScene','ShopScene','WarehouseScene'].includes(s.scene.key)).length===1;},key);
 const enter=async(key)=>{
  if(await page.evaluate(()=>window.__farmGame.scene.isActive('MyFarmScene')))await page.locator('.farm-hud-bottom button[aria-label="'+(key==='ShopScene'?'商店':'倉庫')+'"]').click();
  else await page.evaluate(async key=>{const {navigateFarmScene}=await import('/js/farm/assets.js');const from=window.__farmGame.scene.getScenes(true).find(s=>['ShopScene','WarehouseScene'].includes(s.scene.key));await navigateFarmScene(from,key);},key);
  await ready(key);
 };
 const back=async(key)=>{
  const p=await page.evaluate(key=>{const s=window.__farmGame.scene.getScene(key),q=s.cameras.main.matrix.transformPoint(55-s.cameras.main.scrollX,60-s.cameras.main.scrollY),r=s.game.canvas.getBoundingClientRect();return{x:r.x+q.x/s.scale.width*r.width,y:r.y+q.y/s.scale.height*r.height};},key);
  await page.mouse.click(p.x,p.y);await ready('MyFarmScene');
 };
 await enter('ShopScene');
 await page.evaluate(()=>{const s=window.__farmGame.scene.getScene('ShopScene');__catalogueRefs.shop={asset:s.assetText,container:s.buyContainer,card:s.shopItems.buy.get('hen').objects[0]};s.shopMode='sell';s.selectShopCategory('eggs');});
 // Confirmations and guides are transient even though the underlying scene is kept.
 await page.evaluate(()=>{const s=window.__farmGame.scene.getScene('ShopScene');s.openTradeModal('buy','medicine','咕咕活力散',10);s.weaponGuide.setVisible(true);});
 await page.evaluate(async()=>{const {navigateFarmScene}=await import('/js/farm/assets.js');await navigateFarmScene(window.__farmGame.scene.getScene('ShopScene'),'WarehouseScene');});await ready('WarehouseScene');
 assert.equal(await page.evaluate(()=>window.__farmGame.scene.getScene('ShopScene').sys.isSleeping()),true);
 await page.evaluate(()=>{const s=window.__farmGame.scene.getScene('WarehouseScene');__catalogueRefs.warehouse={hen:s.hen,panel:s.itemsPanel,card:s.warehouseCards.get('bird:hen').bg};});
 await back('WarehouseScene');
 const beforeWarm=requests.length,initialChecks=calls.filter(c=>c.action==='homeEncounter').length;
 const listenerCounts=[],resizeCounts=[];
 for(let i=0;i<6;i++){
  Object.assign(own(),{coins:12345+i*10,worms:10+i});await page.evaluate(()=>window.__privateEmitAll());
  await enter('ShopScene');
  const shop=await page.evaluate(()=>{const s=window.__farmGame.scene.getScene('ShopScene');return{same:s.assetText===__catalogueRefs.shop.asset&&s.buyContainer===__catalogueRefs.shop.container&&s.shopItems.buy.get('hen').objects[0]===__catalogueRefs.shop.card,coins:s.farmData.coins,category:s.shopCategory,mode:s.shopMode,dialog:s.dialogContainer.visible,guide:s.weaponGuide.visible,listeners:s.registry.events.listenerCount('changedata-myFarmData'),wake:s.events.listenerCount('wake'),resize:s.scale.listenerCount('resize')};});
  assert.ok(shop.same);assert.equal(shop.coins,own().coins);assert.equal(shop.mode,'sell');assert.equal(shop.category,'eggs');assert.equal(shop.dialog,false);assert.equal(shop.guide,false);assert.equal(shop.wake,1);listenerCounts.push(shop.listeners);resizeCounts.push(shop.resize);
  await enter('WarehouseScene');
  const warehouse=await page.evaluate(()=>{const s=window.__farmGame.scene.getScene('WarehouseScene');return{same:s.hen===__catalogueRefs.warehouse.hen&&s.itemsPanel===__catalogueRefs.warehouse.panel&&s.warehouseCards.get('bird:hen').bg===__catalogueRefs.warehouse.card,worms:s.farmData.worms,shopAsleep:window.__farmGame.scene.getScene('ShopScene').sys.isSleeping(),wake:s.events.listenerCount('wake')};});
  assert.ok(warehouse.same);assert.equal(warehouse.worms,own().worms);assert.equal(warehouse.shopAsleep,true);assert.equal(warehouse.wake,1);
  await back('WarehouseScene');
 }
 assert.equal(new Set(listenerCounts).size,1,'registry subscriptions do not accumulate');assert.equal(new Set(resizeCounts).size,1,'resize subscriptions do not accumulate');assert.equal(requests.length,beforeWarm,'warm wake needs no new art downloads');
 assert.ok(calls.filter(c=>c.action==='homeEncounter').length>=initialChecks+6,'returning home preserves server entry checks');
 for(const size of [{width:320,height:568},{width:430,height:932},{width:390,height:844}]){
  await page.setViewportSize(size);await page.waitForFunction(width=>window.__farmGame.scale.width===width,size.width);
  for(const key of ['ShopScene','WarehouseScene']){
   await enter(key);
   const zoom=await page.evaluate(async key=>{const s=window.__farmGame.scene.getScene(key),{farmView}=await import('/js/farm/viewport.js');return{actual:s.cameras.main.zoom,expected:farmView(s).zoom,overflow:document.documentElement.scrollWidth>innerWidth};},key);
   assert.ok(Math.abs(zoom.actual-zoom.expected)<.001);assert.equal(zoom.overflow,false);await back(key);
  }
 }

 await enter('ShopScene');
 setReplyDelay(1500);
 const beforeCatalog=calls.filter(c=>c.name==='gameOpsGuardDog').length;
 await page.evaluate(()=>{window.__oldCataloguePopup=import('/js/farm/guard-dog-ui.js').then(({openGuardDogRental})=>openGuardDogRental(window.__farmGame.scene.getScene('ShopScene'),'corgi'));});
 await page.waitForFunction(()=>!!window.__farmGame.scene.getScene('ShopScene').guardCatalogueLoading);
 await back('ShopScene');await enter('ShopScene');
 await page.evaluate(()=>window.__oldCataloguePopup);
 assert.ok(calls.filter(c=>c.name==='gameOpsGuardDog').length>beforeCatalog);assert.equal(await page.locator('[data-guard-dog-dialog]').count(),0,'a late read from the previous visit cannot reopen a rental dialog after wake');
 await page.evaluate(()=>{const s=window.__farmGame.scene.getScene('ShopScene');s.shopMode='buy';s.selectShopCategory('dogs');});
 await page.waitForFunction(()=>window.__farmGame.scene.getScene('ShopScene').guardDogCatalogue?.corgi?.dayPrice===100);
 await page.evaluate(()=>{window.__retainedDogCard=window.__farmGame.scene.getScene('ShopScene').shopItems.buy.get('guard:corgi').objects[0];});
 await back('ShopScene');
 db.data.set('ops_game_config/guard-dogs',{guardDogs:{corgi:{dayPrice:110,weekPrice:550,rentable:true}},revision:2});
 await enter('ShopScene');
 await page.waitForFunction(()=>window.__farmGame.scene.getScene('ShopScene').guardDogCatalogue?.corgi?.dayPrice===110);
 assert.equal(await page.evaluate(()=>{const s=window.__farmGame.scene.getScene('ShopScene');return s.shopItems.buy.get('guard:corgi').objects[0]===window.__retainedDogCard&&s.shopItems.buy.get('guard:corgi').objects[2].text.includes('550');}),true,'wake refreshes published rental prices in the same card');
 const coins=own().coins,beforeBuy=calls.filter(c=>c.action==='buyMedicine').length;
 setReplyDelay(350);
 await page.evaluate(()=>{window.__pendingCatalogueBuy=window.__farmGame.scene.getScene('ShopScene').executeBuyMedicine(1);});
 await page.waitForFunction(()=>window.__farmGame.scene.getScene('ShopScene').isProcessing);
 const refused=await page.evaluate(async()=>{const {navigateFarmScene}=await import('/js/farm/assets.js');return navigateFarmScene(window.__farmGame.scene.getScene('ShopScene'),'WarehouseScene');});assert.equal(refused,false,'do not park a scene with an unresolved write');
 await page.evaluate(()=>window.__pendingCatalogueBuy);assert.equal(own().coins,coins-10);assert.equal(calls.filter(c=>c.action==='buyMedicine').length,beforeBuy+1);
 await enter('WarehouseScene');
 own().mace=1;await page.evaluate(()=>window.__privateEmitAll());
 setReplyDelay(350);
 await page.evaluate(()=>{window.__pendingCatalogueEquip=window.__farmGame.scene.getScene('WarehouseScene').toggleEquipWeapon('mace',false);});
 await page.waitForFunction(()=>window.__farmGame.scene.getScene('WarehouseScene').isProcessing);
 assert.equal(await page.evaluate(async()=>{const {navigateFarmScene}=await import('/js/farm/assets.js');return navigateFarmScene(window.__farmGame.scene.getScene('WarehouseScene'),'ShopScene');}),false);
 await page.evaluate(()=>window.__pendingCatalogueEquip);assert.equal(own().equippedWeapon,'mace');
 await enter('ShopScene');await enter('WarehouseScene');assert.equal(await page.evaluate(()=>window.__farmGame.scene.getScene('WarehouseScene').farmData.equippedWeapon),'mace');
 setReplyDelay(350);const beforeDiscard=own().worms;
 await page.evaluate(()=>{window.__pendingCatalogueDiscard=window.__farmGame.scene.getScene('WarehouseScene').discardItem('worms');});
 await page.waitForFunction(()=>window.__farmGame.scene.getScene('WarehouseScene').isProcessing);
 assert.equal(await page.evaluate(async()=>{const {navigateFarmScene}=await import('/js/farm/assets.js');return navigateFarmScene(window.__farmGame.scene.getScene('WarehouseScene'),'ShopScene');}),false);
 await page.evaluate(()=>window.__pendingCatalogueDiscard);assert.equal(own().worms,beforeDiscard-1);
 setReplyDelay(350);const beforeFeed=own().worms,beforeFeedCalls=calls.filter(c=>c.action==='feedPoultry').length;
 await page.evaluate(()=>{window.__pendingCatalogueFeed=window.__farmGame.scene.getScene('WarehouseScene').feedItem('worms','hen');});
 await page.waitForFunction(()=>window.__farmGame.scene.getScene('WarehouseScene').isFeeding);
 assert.equal(await page.evaluate(async()=>{const {navigateFarmScene}=await import('/js/farm/assets.js');return navigateFarmScene(window.__farmGame.scene.getScene('WarehouseScene'),'ShopScene');}),false);
 await page.evaluate(()=>window.__pendingCatalogueFeed);assert.equal(own().worms,beforeFeed-1);assert.equal(calls.filter(c=>c.action==='feedPoultry').length,beforeFeedCalls+1);
 await enter('ShopScene');await enter('WarehouseScene');
 assert.equal(await page.evaluate(()=>window.__farmGame.scene.getScene('WarehouseScene').hen.y),180,'sleep clears the transient feeding jump');
 assert.deepEqual(await page.evaluate(()=>__catalogueCreates),{ShopScene:1,WarehouseScene:1});
 assert.deepEqual(errors,[]);
 require('node:fs').writeFileSync('/tmp/gugu-retained-catalogue.json',JSON.stringify({environment:'local Chromium + real Phaser + actual service/MemoryDB; no production requests',sceneCreateCounts:await page.evaluate(()=>__catalogueCreates),nativeReturnLoops:6,viewportWidths:[320,390,430],samePresentationObjects:true,warmArtRequests:requests.length-beforeWarm,registryListenerCounts:listenerCounts,resizeListenerCounts:resizeCounts,lateOldPopupPrevented:true,pricesRefreshed:true,pendingBuyFeedEquipDiscardNavigationBlocked:true,serverHomeEntryChecksPreserved:true},null,2));
 await page.screenshot({path:'/tmp/gugu-retained-catalogue.png'});
 console.log('PASS retained scenes: 6 native returns + cross-menu wakes, same text/buttons/cards/preview, one create each, fresh snapshots, bounded listeners, closed confirmations, no new art, 320/390/430px wakes, home server checks, fresh published prices and equipment, late popup rejected, pending buy/feed/equip/discard navigation blocked, one charge each');
};
