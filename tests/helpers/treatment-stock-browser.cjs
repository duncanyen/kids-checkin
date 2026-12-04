// Real mobile Phaser/UI + actual backend service; SDK and document store remain isolated.
const assert=require('node:assert/strict');
exports.run=async({page,calls,db,errors,setReplyGate})=>{
 const farm=()=>db.data.get('groups/A/users/alice').farm;
 const sync=()=>page.evaluate(()=>window.__privateEmitAll());
 const treat=page.getByRole('button',{name:'餵食咕咕活力飲',exact:true}),clean=page.getByRole('button',{name:'清理雞舍',exact:true}),close=page.getByRole('button',{name:'關閉',exact:true});
 const sick=()=>{farm().hens=2;farm().hensState=[0,1].map(i=>({id:'sick-'+i,breed:'hen',laidAt:Date.now(),isSick:true,sickTimestamp:Date.now()}));farm().readyEggs={hen:0,silkie:0,bresse:0,onagadori:0};farm().eggsReady=0;};
 sick();farm().medicines=0;await sync();await page.evaluate(()=>__farmGame.scene.getScene('MyFarmScene').askCleanMyFarm());await treat.waitFor();
 assert.equal(await treat.isDisabled(),true);assert.equal(await treat.evaluate(b=>getComputedStyle(b).backgroundColor),'rgb(236, 236, 236)');assert.equal(await clean.isEnabled(),true);assert.equal(await close.isEnabled(),true);
 const count=()=>calls.filter(c=>c.action==='treatHen').length,before=count();await treat.evaluate(b=>b.onclick());await page.evaluate(()=>__farmGame.scene.getScene('MyFarmScene').treatRandomSickHen());assert.equal(count(),before,'zero stock must not send a backend treatment request');assert.equal(await page.evaluate(()=>!!__farmGame.scene.getScene('MyFarmScene').isTreating),false);await page.screenshot({path:'/tmp/farm-treatment-zero-stock.png'});
 await close.tap();assert.equal(await page.evaluate(()=>__farmGame.scene.getScene('MyFarmScene').input.enabled),true);
 farm().medicines=1;await sync();await page.evaluate(()=>__farmGame.scene.getScene('MyFarmScene').askCleanMyFarm());await treat.waitFor();assert.equal(await treat.isEnabled(),true,'one dose permits one cure even with two sick hens');await treat.tap();await page.waitForFunction(()=>!__farmGame.scene.getScene('MyFarmScene').isTreating&&__farmGame.scene.getScene('MyFarmScene').farmData.medicines===0);
 assert.equal(farm().medicines,0);assert.equal(farm().hensState.filter(h=>h.isSick).length,1);assert.equal(count(),before+1);assert.equal(await treat.isDisabled(),true);assert.equal(await clean.isEnabled(),true);
 farm().medicines=1;await sync();await page.waitForFunction(()=>document.querySelector('[data-coop-treat]')?.disabled===false);
 // A pending request spends one dose, but the newly reopened dialog must remain locked until its reply.
 sick();farm().medicines=2;await sync();let release;setReplyGate(new Promise(r=>release=r));await treat.tap();await page.waitForFunction(()=>__farmGame.scene.getScene('MyFarmScene').farmData.medicines===1);assert.equal(await treat.isDisabled(),true);await close.tap();await page.evaluate(()=>__farmGame.scene.getScene('MyFarmScene').askCleanMyFarm());await treat.waitFor();assert.equal(await treat.isDisabled(),true);release();setReplyGate(null);await page.waitForFunction(()=>!__farmGame.scene.getScene('MyFarmScene').isTreating&&!document.querySelector('[data-coop-treat]').disabled);
 assert.equal(farm().medicines,1);assert.equal(farm().hensState.filter(h=>h.isSick).length,1);assert.equal(count(),before+2);await close.tap();assert.equal(await page.evaluate(()=>__farmGame.scene.getScene('MyFarmScene').input.enabled),true);assert.deepEqual(errors,[]);
 console.log('PASS treatment stock: real mobile disabled/grey zero-stock button; no backend requests at zero via UI/direct method; one dose for one of two sick hens; last dose stays disabled; restock unlocks; pending close/reopen waits then recovers; no production data');
};
