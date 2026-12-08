const assert=require('node:assert/strict'),fs=require('node:fs');
exports.run=async({page,calls,db,errors,advance})=>{
 const out='/workspace/capybara-visit-review';fs.mkdirSync(out,{recursive:true});
 await page.evaluate(()=>__farmGame.scene.getScene('MyFarmScene').scene.start('VisitScene',{targetGroupId:'A',targetAccountId:'bob',targetName:'Bob'}));
 await page.waitForFunction(()=>!!window.__farmGame.scene.getScene('VisitScene').capybaraEncounter);
 await page.evaluate(async()=>{window.e=__farmGame.scene.getScene('VisitScene').capybaraEncounter;window.c=(await import('/js/farm/backend-client.js')).verifiedInputFor(e.battle);});
 assert.equal(await page.evaluate(()=>e.battle.health),70000);assert.equal(await page.evaluate(()=>e.battle.deadline-e.battle.startedAt),40000);assert.equal(await page.evaluate(()=>e.sprite.texture.key),'capybara');
 assert.equal(await page.evaluate(()=>e.sprite.texture.getFrameNames().length),16);
 await advance(2000);await page.waitForTimeout(100);const strides=[];
 for(let n=0;n<10;n++){await advance(40);await page.waitForTimeout(60);strides.push(await page.evaluate(()=>({frame:e.sprite.frame.name,animation:e.sprite.anims.currentAnim?.key,x:e.sprite.x})));}
 assert.ok(new Set(strides.filter(s=>s.animation==='capybara_run').map(s=>s.frame)).size>=3,'walking really cycles distinct leg frames');
 assert.ok(new Set(strides.map(s=>s.x)).size>=3,'walking position changes too');
 assert.equal(await page.evaluate(()=>e.scene.anims.get('capybara_run').frameRate),24);
 fs.writeFileSync(out+'/stride-evidence.json',JSON.stringify(strides,null,2));
 await page.screenshot({path:out+'/entry.png'});await advance(6000);await page.waitForTimeout(100);
 const screen=async target=>page.evaluate(async target=>{const s=e.scene,r=s.game.canvas.getBoundingClientRect(),cam=s.cameras.main,M=await import('/js/farm/verified-combat.js'),P=await import('/js/farm/verified-combat-view.js');let point;if(target==='monster')point=P.arenaProjection(s).to(M.tapPoint(c.current,Date.now()));else point=e.archery[target];const q=cam.matrix.transformPoint(point.x-cam.scrollX,point.y-cam.scrollY);return{x:r.left+q.x*r.width/s.game.scale.width,y:r.top+q.y*r.height/s.game.scale.height};},target);
 const before=calls.filter(x=>['battleAttack','battleSettle'].includes(x.action)).length,health=await page.evaluate(()=>c.current.health);const p=await screen('monster');await page.mouse.click(p.x,p.y);await page.waitForTimeout(100);assert.ok(await page.evaluate(()=>c.current.health)<health,'real melee tap damages capybara');
 await page.evaluate(()=>e.archery.button.emit('pointerdown'));await advance(350);await page.waitForTimeout(100);const seq=await page.evaluate(()=>c.current.inputState.nextSeq),cd=await page.context().newCDPSession(page);
 for(let n=0;n<3;n++){const origin=await screen('bow'),pull={x:origin.x,y:origin.y+100};await cd.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{...origin,id:1}]});await cd.send('Input.dispatchTouchEvent',{type:'touchMove',touchPoints:[{...pull,id:1}]});await cd.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});await advance(350);await page.waitForTimeout(80);}
 assert.equal(await page.evaluate(()=>c.current.inputState.nextSeq),seq+3,'three real touch pulls release three arrows');assert.equal(calls.filter(x=>['battleAttack','battleSettle'].includes(x.action)).length,before,'no live attack API');
 await page.screenshot({path:out+'/bow.png'});const beforeSteal=calls.filter(c=>c.action==='stealEgg').length;await page.evaluate(()=>e.scene.attemptSteal());assert.equal(calls.filter(c=>c.action==='stealEgg').length,beforeSteal);await page.evaluate(()=>e.scene.scene.stop());assert.equal(await page.evaluate(()=>e.destroyed),true);assert.deepEqual(errors,[]);console.log('PASS: real Phaser capybara entry, 16-frame atlas, melee tap, three real touch bow releases, no per-attack API or page errors.');
};
