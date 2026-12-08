const assert=require('node:assert/strict');
exports.run=async({page,calls,db,errors})=>{
 await page.evaluate(()=>window.__farmGame.scene.getScene('MyFarmScene').scene.start('VisitScene',{targetGroupId:'B',targetAccountId:'bob',targetName:'Bob'}));
 await page.waitForFunction(()=>window.__farmGame.scene.getScene('VisitScene')?.visitEncounterReady&&!window.__farmGame.scene.getScene('VisitScene').visitEncounterPending);
 const point=await page.evaluate(()=>{const s=window.__farmGame.scene.getScene('VisitScene'),h=s.hensGroup[0];h.walkTimer?.remove();s.tweens.killTweensOf(h);h.setPosition(180,400);const p=s.cameras.main.matrix.transformPoint(h.x-s.cameras.main.scrollX,h.y-s.cameras.main.scrollY),r=s.game.canvas.getBoundingClientRect();return{x:r.x+p.x/s.scale.width*r.width,y:r.y+p.y/s.scale.height*r.height};});await page.mouse.click(point.x,point.y);
 const panel=page.locator('[data-result-kind=steal]');await panel.waitFor();await panel.getByLabel('額外獲得寶箱 × 1',{exact:true}).waitFor();assert.equal(db.data.get('groups/A/users/alice').farm.chestCount,1);assert.equal(await panel.locator('.farm-steal-result-chest').count(),1);
 for(const width of [390,320]){await page.setViewportSize({width,height:844});const outer=await panel.locator('.farm-steal-result-panel').boundingBox(),bonus=await panel.locator('.farm-steal-result-chest').boundingBox();assert.ok(bonus.x>=outer.x&&bonus.x+bonus.width<=outer.x+outer.width+1);assert.ok(bonus.y>=outer.y&&bonus.y+bonus.height<=outer.y+outer.height);}
 await panel.getByRole('button',{name:'確定',exact:true}).click();await panel.waitFor({state:'detached'});
 await page.evaluate(()=>window.__farmGame.scene.getScene('VisitScene').scene.start('WarehouseScene'));await page.waitForFunction(()=>window.__farmGame.scene.getScene('WarehouseScene')?.sys.isActive());
 await page.evaluate(async()=>{const s=window.__farmGame.scene.getScene('WarehouseScene');await (await import('/js/farm/chest-ui.js')).openChestInventory(s);});
 const chest=page.locator('.farm-chest-panel');await chest.getByText('偷蛋獲得',{exact:true}).waitFor();await chest.getByRole('button',{name:'開啟',exact:true}).click();await chest.getByRole('button',{name:'確定',exact:true}).waitFor();assert.equal(db.data.get('groups/A/users/alice').farm.chestCount,0);assert.ok(db.data.get('groups/A/users/alice').farm.coins>12345);assert.deepEqual(errors,[]);
 console.log('PASS: real Phaser successful steal gives chest once, 390/320 bonus stays within wood frame, chest source displayed and opened through existing backend, no browser errors');
};
