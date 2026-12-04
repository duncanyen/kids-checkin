const assert=require('node:assert/strict'),fs=require('node:fs');
exports.run=async({page,calls,db,errors,advance,loseReply})=>{
 const out='/tmp/nexus-completed-combat/browser';fs.mkdirSync(out,{recursive:true});
 await page.waitForFunction(()=>!!window.__farmGame.scene.getScene('MyFarmScene').ravenEncounter);
 await page.evaluate(async()=>{window.e=window.__farmGame.scene.getScene('MyFarmScene').ravenEncounter;window.c=(await import('/js/farm/backend-client.js')).verifiedInputFor(e.battle);});
 assert.equal(await page.evaluate(()=>e.battle.completionProtocol),1);assert.equal(await page.evaluate(()=>c.completion),true);
 const before=calls.filter(x=>['battleAttack','battleSettle'].includes(x.action)).length;
 const cd=await page.context().newCDPSession(page);
 for(let n=0;n<3;n++){
  const p=await page.evaluate(()=>{const s=e.scene,r=s.game.canvas.getBoundingClientRect(),cam=s.cameras.main;const xy=p=>{const q=cam.matrix.transformPoint(p.x-cam.scrollX,p.y-cam.scrollY);return{x:r.left+q.x*r.width/s.game.scale.width,y:r.top+q.y*r.height/s.game.scale.height};};return{origin:xy(e.archery.bow),pull:xy({x:e.archery.bow.x,y:e.archery.bow.y+100})};});
  await cd.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{...p.origin,id:1}]});await cd.send('Input.dispatchTouchEvent',{type:'touchMove',touchPoints:[{...p.pull,id:1}]});await cd.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});await advance(300);await page.waitForTimeout(280);
 }
 assert.equal(await page.evaluate(()=>c.current.inputState.nextSeq),3,'real touch always releases three arrows');
 // More than old maxLag and 64 pending events; all are local until the real victory.
 for(let n=0;n<70;n++){
  await advance(300);
  const result=await page.evaluate(async()=>{
   c.advance();const M=await import('/js/farm/verified-combat.js'),api=await import('/js/farm/backend-client.js');if(e.result)return false;
   return c.shoot({...M.ARENA.bow},{x:195,y:740});
  });assert.equal(result,true);
 }
 assert.equal(calls.filter(x=>['battleAttack','battleSettle'].includes(x.action)).length,before,'no combat API while playing');
 assert.equal(db.data.get('ops_farm_active/'+require('../../functions/identity-domain.cjs').hash('alice:A')).health,50000,'server has only opening snapshot');
 await page.screenshot({path:out+'/local-battle.png'});
 loseReply();
 for(let n=0;n<350;n++){
  if(await page.evaluate(()=>!!e.result))break;
  await advance(300);
  await page.evaluate(async()=>{
   c.advance();if(e.result)return;const M=await import('/js/farm/verified-combat.js'),api=await import('/js/farm/backend-client.js');
   const at=api.farmNow(),flight=.8,body=M.monsterBodies(c.current,at+flight*1000)[0],vx=(body.x-M.ARENA.bow.x)/flight,vy=(body.y-M.ARENA.bow.y-360*flight*flight/2)/flight;
   c.shoot({...M.ARENA.bow},{x:M.ARENA.bow.x-vx/9,y:M.ARENA.bow.y-vy/9});
  });
 }
 await page.waitForFunction(()=>e.settled===true,null,{timeout:20000});
 assert.equal(await page.evaluate(()=>e.result),'win');
 const completions=calls.filter(x=>x.action==='battleSettle');assert.equal(completions.length,2);assert.equal(completions[0].requestId,completions[1].requestId);
 assert.equal(calls.filter(x=>x.action==='battleAttack').length,0);
 assert.equal([...db.data].filter(([p,v])=>p.startsWith('ops_verified_farm_events/')&&v.type==='DEFEAT_MONSTER').length,1);
 assert.equal([...db.data].filter(([p])=>p.startsWith('ops_farm_chests/')&&p.includes('/boxes/')).length,1);
 assert.equal(await page.evaluate(()=>Object.keys(sessionStorage).filter(k=>k.startsWith('nexus.farm.completion.v1:')&&!k.endsWith(':rejected')).length),0);
 assert.deepEqual(errors,[]);
 fs.writeFileSync(out+'/summary.json',JSON.stringify({passed:true,realTouch:true,completionProtocol:1,inputsBeforeSettlement:73,combatCallsBeforeSettlement:0,battleAttackCalls:0,completionCalls:2,sameRequestId:true,lostCommittedReplyRecovered:true,delayMs:3500,rewardEvents:1,chests:1,errors},null,2));
 console.log('PASS completed raven: real touch, >64 local inputs, zero live combat calls, delayed/lost final reply recovers same ID, one reward/chest');
};
