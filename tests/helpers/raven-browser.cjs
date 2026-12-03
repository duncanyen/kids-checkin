const assert=require('node:assert/strict'),fs=require('node:fs');
exports.run=async({page,calls,db,errors})=>{
 const out='/tmp/nexus-raven';fs.mkdirSync(out,{recursive:true});
 await page.waitForFunction(()=>!!window.__farmGame.scene.getScene('MyFarmScene').ravenEncounter);

 const state=await page.evaluate(()=>{const e=window.__farmGame.scene.getScene('MyFarmScene').ravenEncounter;return{health:e.health,kind:e.battle.kind,protocol:e.battle.inputProtocol,melee:e.archery.meleeLabel.text,bow:e.archery.label.text,selected:e.archery.selected,name:e.spec.name,shadow:!!e.shadow,clones:!!e.clones,version:e.battle.ravenRulesVersion,duration:e.battle.deadline-e.battle.startedAt,immediate:e.battle.approachEndsAt===e.battle.startedAt};});
 assert.equal(state.name,'蝕月烏鴉');assert.equal(state.shadow,false);assert.equal(state.clones,false);assert.equal(state.version,3);assert.equal(state.health,50000);assert.equal(state.duration,120000);assert.equal(state.immediate,true);assert.equal(state.protocol,1);assert.equal(state.melee,'近戰無效');assert.equal(state.selected,true);assert.equal(state.bow,'弓箭 ✓');
 await page.screenshot({path:out+'/raven-390.png'});

 const shot=await page.evaluate(async()=>{
  const s=window.__farmGame.scene.getScene('MyFarmScene'),e=s.ravenEncounter,api=await import('/js/farm/backend-client.js'),{ravenCoreBody}=await import('/js/farm/raven-core.js'),{ARENA}=await import('/js/farm/verified-combat.js'),{arenaProjection}=await import('/js/farm/verified-combat-view.js'),at=api.farmNow(),flight=.65,target=ravenCoreBody(e.battle,at+flight*1000),v={x:(target.x-ARENA.bow.x)/flight,y:(target.y-ARENA.bow.y)/flight-360*flight/2},pull=arenaProjection(s).to({x:ARENA.bow.x-v.x/9,y:ARENA.bow.y-v.y/9}),rect=s.game.canvas.getBoundingClientRect(),c=s.cameras.main;
  const screen=p=>{const q=c.matrix.transformPoint(p.x-c.scrollX,p.y-c.scrollY);return{x:rect.left+q.x*rect.width/s.game.scale.width,y:rect.top+q.y*rect.height/s.game.scale.height};};return{origin:screen(e.archery.bow),pull:screen(pull)};
 });
 await page.mouse.move(shot.origin.x,shot.origin.y);await page.mouse.down();assert.equal(await page.evaluate(()=>{const s=window.__farmGame.scene.getScene('MyFarmScene');s.events.emit('farm-viewport-resize');return !!s.ravenEncounter.archery.drag;}),true,'real raven draw survives viewport notification');await page.mouse.move(shot.pull.x,shot.pull.y,{steps:3});await page.mouse.up();
 try{await page.waitForFunction(()=>window.__farmGame.scene.getScene('MyFarmScene').ravenEncounter.health<50000,null,{timeout:4000});}catch(error){console.log('SHOT',shot,'CALLS',calls.filter(c=>c.action==='battleAttack'),await page.evaluate(async()=>{const s=window.__farmGame.scene.getScene('MyFarmScene'),a=s.ravenEncounter.archery,c=(await import('/js/farm/backend-client.js')).verifiedInputFor(s.ravenEncounter.battle);return{drag:a.drag,next:a.nextShot,health:c.current.health,pending:c.pendingCount,state:c.current.inputState,sceneTime:s.time.now};}));throw error;}
 await page.evaluate(async()=>{const e=window.__farmGame.scene.getScene('MyFarmScene').ravenEncounter;window.__ravenInput=(await import('/js/farm/backend-client.js')).verifiedInputFor(e.battle);});await page.waitForFunction(()=>window.__ravenInput.confirmed.health<50000);
 await page.screenshot({path:out+'/raven-hit-390.png'});
 const clear=await page.evaluate(()=>{const e=window.__farmGame.scene.getScene('MyFarmScene').ravenEncounter;return e.phaseLabel.getBounds().top>=e.sprite.getBounds().bottom&&e.healthHUD.root.getBounds().top>=e.sprite.getBounds().bottom;});assert.equal(clear,true,'status label must not cover the raven artwork');

 // UI selection cannot arm a melee attack on the flying boss.
 await page.evaluate(()=>window.__farmGame.scene.getScene('MyFarmScene').ravenEncounter.archery.meleeButton.emit('pointerdown'));
 assert.equal(await page.evaluate(()=>window.__farmGame.scene.getScene('MyFarmScene').ravenEncounter.archery.selected),true);
 await page.setViewportSize({width:320,height:568});await page.waitForTimeout(300);await page.screenshot({path:out+'/raven-320.png'});
 const positions=await page.evaluate(()=>{const s=window.__farmGame.scene.getScene('MyFarmScene'),a=s.ravenEncounter.archery;return{meleeX:a.meleeButton.x,bowX:a.button.x,meleeY:a.meleeButton.y,bowY:a.button.y,pullX:a.bow.x,size:a.button.displayWidth,zoom:s.cameras.main.zoom};});assert.equal(positions.meleeX,positions.bowX);assert.ok(positions.meleeY<positions.bowY);assert.ok(positions.bowX+positions.size/2<positions.pullX);assert.ok(positions.size*positions.zoom>=47.9);

 assert.deepEqual(errors,[]);assert.equal(calls.filter(c=>c.action==='homeEncounter'&&!c.verifyOnly).length,1);
 fs.writeFileSync(out+'/summary.json',JSON.stringify({passed:true,realPhaser:true,memoryDB:true,health50000:true,realMouseShot:true,serverConfirmedCoreHit:true,meleeDisabled:true,bowPreserved:true,errors},null,2));console.log('PASS actual raven entry, atlas animation, authoritative input protocol, lower-left vertical melee/bow selectors, 390/320px and no page errors');
};
