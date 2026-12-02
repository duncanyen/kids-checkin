const assert=require('node:assert/strict'),fs=require('node:fs');
exports.run=async({page,calls,db,errors,setLoseReply})=>{const out='/tmp/nexus-pwa-safety/game';fs.mkdirSync(out,{recursive:true});const own=()=>db.data.get('groups/A/users/alice').farm;own().coins=100000;await page.evaluate(()=>window.__privateEmitAll());const before=own().coins;
 // Normal game entry and existing shop purchase entry, with only its reply lost.
 await page.evaluate(()=>window.__farmGame.scene.getScene('MyFarmScene').scene.start('ShopScene'));await page.waitForFunction(()=>window.__farmGame.scene.getScene('ShopScene')?.farmData);setLoseReply();await page.evaluate(async()=>{await window.__farmGame.scene.getScene('ShopScene').executeBuyWeapon('mace',1);});assert.equal(await page.getByRole('heading',{name:'交易結果確認中'}).count(),0);assert.equal(await page.getByRole('button',{name:'以原請求重試',exact:true}).count(),0);assert.equal(own().coins,before-2000);const id=calls.filter(c=>c.action==='buyWeapon').at(-1).requestId;await page.screenshot({path:out+'/shop-background-recovery-390.png'});await page.evaluate(()=>window.__farmGame.scene.getScene('ShopScene').scene.start('MyFarmScene'));await page.waitForFunction(()=>window.__farmGame?.scene.getScene('MyFarmScene')?.entryChecked);assert.equal(calls.filter(c=>c.action==='buyWeapon').length,1);assert.equal(own().coins,before-2000);assert.equal(await page.evaluate(async()=>(await import('/js/farm/backend-client.js')).farmSafety.journal.list().length),0);await page.screenshot({path:out+'/resumed-village-390.png'});
 // A committed transaction may remain temporarily unknown: background polling must resolve it without user buttons.
 await page.evaluate(()=>window.__farmGame.scene.getScene('MyFarmScene').scene.start('ShopScene'));
 await page.waitForFunction(()=>window.__farmGame.scene.getScene('ShopScene')?.farmData);
 const secondBefore=own().coins;setLoseReply(2);
 await page.evaluate(async()=>{await window.__farmGame.scene.getScene('ShopScene').executeBuyWeapon('mace',1);});
 await page.locator('.farm-sync-status:not([hidden])').waitFor();
 assert.equal(await page.locator('.farm-safety-overlay:not([hidden])').count(),0);
 assert.equal(await page.locator('.farm-sync-status').evaluate(el=>getComputedStyle(el).pointerEvents),'none');
 await page.setViewportSize({width:320,height:568});await page.screenshot({path:out+'/nonmodal-sync-320.png'});
 await page.evaluate(async()=>{window.__syncSafety=(await import('/js/farm/backend-client.js')).farmSafety;});await page.waitForFunction(()=>window.__syncSafety.blocked===null);
 assert.equal(own().coins,secondBefore-2000);assert.equal(calls.filter(c=>c.action==='buyWeapon').length,2);
 assert.equal(await page.evaluate(async()=>(await import('/js/farm/backend-client.js')).farmSafety.journal.list().length),0);
 // Reload with a legacy pending pointer to an already committed purchase: startup queries its receipt and resumes itself.
 const secondId=calls.filter(c=>c.action==='buyWeapon').at(-1).requestId;
 await page.evaluate(id=>sessionStorage.setItem('nexus.farm.pending:'+JSON.stringify(['alice','A','buyWeapon',{item:'mace',quantity:1}]),id),secondId);
 await page.reload({waitUntil:'domcontentloaded'});
 await page.waitForFunction(()=>window.__farmGame?.scene.getScene('MyFarmScene')?.entryChecked);
 assert.equal(calls.filter(c=>c.action==='buyWeapon').length,2);assert.equal(own().coins,secondBefore-2000);
 assert.equal(await page.locator('.farm-safety-overlay:not([hidden])').count(),0);
 assert.equal(await page.evaluate(async()=>(await import('/js/farm/backend-client.js')).farmSafety.journal.list().length),0);
 // Exercise the same blocking DOM layer over a real Phaser scene (protocol error is test-injected).
 await page.evaluate(async()=>{const api=await import('/js/farm/backend-client.js');api.farmSafety.notify(Object.assign(Error('請更新遊戲後再開始戰鬥'),{code:'functions/failed-precondition'}));});await page.getByRole('heading',{name:'遊戲需要更新'}).waitFor();await page.setViewportSize({width:320,height:568});await page.screenshot({path:out+'/game-update-320.png'});assert.equal(await page.evaluate(async()=>(await import('/js/farm/backend-client.js')).canAttackBackendBattle({startedAt:0,approachEndsAt:0,deadline:Date.now()+60000})),false);fs.writeFileSync(out+'/summary.json',JSON.stringify({passed:true,realPhaser:true,actualGameEntry:true,actualShopPurchase:true,replyLostAfterCommit:true,queryOnlyRecovery:true,sameTransactionId:id,oneDebit:true,protocolErrorInjectedForUI:true,memoryDB:true,physicalIPhone:false,errors},null,2));console.log('PASS actual game/shop lost-response recovery, one debit, automatic background recovery without modal, resumed village and blocking update at320px');};
