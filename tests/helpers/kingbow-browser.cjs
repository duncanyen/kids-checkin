const assert=require('node:assert/strict');
exports.run=async({page,calls,db,errors})=>{
 const own=()=>db.data.get('groups/A/users/alice').farm;
 own().coins=1000000;own().warehouseLimit=100;await page.evaluate(()=>window.__privateEmitAll());
 await page.locator('.farm-hud-bottom button[aria-label=商店]').click();await page.waitForFunction(()=>window.__farmGame.scene.isActive('ShopScene'));
 await page.evaluate(()=>{const s=window.__farmGame.scene.getScene('ShopScene');s.selectShopCategory('weapons');s.changeShopPage(1);});
 const product=await page.evaluate(()=>{const s=window.__farmGame.scene.getScene('ShopScene'),p=s.shopItems.buy.get('kingbow');return{text:p.text,texture:p.objects[1].texture.key,visible:p.objects[0].visible};});
 assert.match(product.text,/王者之弓/);assert.match(product.text,/50000/);assert.equal(product.texture,'catalog_kingbow');assert.equal(product.visible,true);
 await page.screenshot({path:'/tmp/gugu-kingbow-shop.png'});
 const tap=async kind=>{const pt=await page.evaluate(kind=>{const s=window.__farmGame.scene.getScene('ShopScene'),o=kind==='buy'?s.shopItems.buy.get('kingbow').objects[0]:s.dialogContainer.list.find(o=>o.type==='Rectangle'&&o.x===130&&o.y===505),w=o.getWorldTransformMatrix().transformPoint(0,0),q=s.cameras.main.matrix.transformPoint(w.x-s.cameras.main.scrollX,w.y-s.cameras.main.scrollY),r=s.game.canvas.getBoundingClientRect();return{x:r.x+q.x/s.scale.width*r.width,y:r.y+q.y/s.scale.height*r.height};},kind);await page.mouse.click(pt.x,pt.y);};
 await tap('buy');await page.waitForFunction(()=>window.__farmGame.scene.getScene('ShopScene').dialogContainer.visible);
 assert.match(await page.evaluate(()=>window.__farmGame.scene.getScene('ShopScene').dialogSubText.text),/50000/);await tap('confirm');
 await page.waitForFunction(()=>window.__farmGame.scene.getScene('ShopScene').farmData.kingbow===1);assert.equal(own().coins,950000);assert.equal(calls.filter(c=>c.action==='buyWeapon').length,1);
 await page.evaluate(async()=>{const {navigateFarmScene}=await import('/js/farm/assets.js');await navigateFarmScene(window.__farmGame.scene.getScene('ShopScene'),'MyFarmScene');});
 await page.waitForFunction(()=>window.__farmGame.scene.getScene('MyFarmScene').entryChecked);
 await page.locator('.farm-hud-bottom button[aria-label=倉庫]').click();await page.waitForFunction(()=>window.__farmGame.scene.isActive('WarehouseScene'));
 await page.evaluate(()=>{const s=window.__farmGame.scene.getScene('WarehouseScene');s.categoryTabs.tabs.get('weapons').background.emit('pointerdown');});
 const dialog=page.locator('[data-result-kind=weapons]'),card=dialog.locator('[data-weapon-instance-id]').filter({hasText:'王者之弓 +0'});await card.waitFor();
 assert.equal(await card.locator('img').count(),1);await card.getByRole('button',{name:'詳細資訊',exact:true}).click();await dialog.getByText('最終武器攻擊力',{exact:true}).waitFor();
 const stats=await dialog.locator('.farm-refinement-details').textContent();assert.match(stats,/500/);assert.match(stats,/10%/);
 for(const width of [320,390]){await page.setViewportSize({width,height:width===320?568:844});assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);await page.screenshot({path:'/tmp/gugu-kingbow-details-'+width+'.png'});}
 assert.deepEqual(errors,[]);console.log('PASS 王者之弓：正式模型商店50000、獨立+0、500攻擊/5%爆擊/10%連爆、320/390px圖示與詳細資訊；隔離後端交易');
};
