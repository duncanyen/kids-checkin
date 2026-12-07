// Real Phaser/DOM/service; only the MemoryDB fixture is seeded for visual examples.
const assert=require('node:assert/strict'),fs=require('node:fs');
exports.run=async({page,calls,db,errors})=>{
 const before=process.env.DAILY_PANEL_BEFORE==='1',out=process.env.DAILY_PANEL_OUTPUT||'/tmp/daily-panel-review';fs.mkdirSync(out,{recursive:true});
 const farm=()=>db.data.get('groups/A/users/alice').farm,coins=farm().coins,stones=farm().refinementStones;
 await page.locator('.farm-hud-side button[aria-label="每日任務"]').click();
 await page.waitForFunction(()=>document.querySelector('.farm-daily-claim')?.textContent==='立即簽到');
 // Same server-owned fixture day, completed mission, no claim operation is sent.
 for(const [path,row] of db.data)if(path.startsWith('ops_daily_days/')&&row.type==='mission'){
  row.day=3;row.progress=Object.fromEntries(row.tasks.map(t=>[t.type,t.target]));
 }
 await page.locator('.farm-daily-close').click();await page.evaluate(()=>__farmGame.events.emit('dailyChallengeChanged'));
 await page.locator('.farm-hud-side button[aria-label="每日任務"]').click();await page.getByRole('tab',{name:'每日任務',exact:true}).click();
 await page.waitForFunction(()=>document.querySelector('.farm-daily-claim')?.textContent==='領取獎勵'&&!document.querySelector('.farm-daily-claim').disabled);
 assert.deepEqual(await page.locator('.farm-daily-count').allTextContents(),['3/3','3/3','3/3']);
 assert.match(await page.locator('.farm-daily-reward-amount').textContent(),/600 金幣.*1 精煉石/);
 for(const [width,height]of [[320,568],[390,844],[430,932],[768,1024],[1280,900],[844,390]]){
  await page.setViewportSize({width,height});await page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))));
  await page.locator('.farm-daily-panel img').evaluateAll(nodes=>Promise.all(nodes.map(n=>n.decode().catch(()=>{}))));
  const metrics=await page.locator('.farm-daily-panel').evaluate(panel=>{
   const r=panel.getBoundingClientRect(),table=panel.querySelector('.farm-daily-missions').getBoundingClientRect(),reward=panel.querySelector('.farm-daily-reward-panel').getBoundingClientRect(),footer=panel.querySelector('.farm-daily-footer').getBoundingClientRect();
   const bounds=n=>({x:Math.round(n.x),y:Math.round(n.y),width:Math.round(n.width),height:Math.round(n.height),right:Math.round(n.right),bottom:Math.round(n.bottom)});
   return{body:bounds(panel.querySelector('.farm-daily-body').getBoundingClientRect()),panel:bounds(r),table:bounds(table),reward:bounds(reward),footer:bounds(footer),stoneIcon:!!panel.querySelector('.farm-daily-material-icon'),horizontalOverflow:panel.scrollWidth>panel.clientWidth+1,innerLeft:r.left+r.width*.09,innerRight:r.right-r.width*.08,innerBottom:r.bottom-r.height*.09};
  });
  fs.writeFileSync(`${out}/${before?'before':'after'}-${width}x${height}.json`,JSON.stringify(metrics,null,2));
  if(!before){
   assert.equal(metrics.horizontalOverflow,false,'no panel overflow '+width);
   if(height>=560)assert.ok(metrics.table.bottom<=metrics.body.bottom+1,'all three mission rows visible inside body '+width);
   assert.ok(metrics.table.x>=metrics.innerLeft-1&&metrics.table.right<=metrics.innerRight+1,'mission frame stays inside wood '+width);
   assert.ok(metrics.reward.x>=metrics.innerLeft-1&&metrics.reward.right<=metrics.innerRight+1&&metrics.reward.bottom<=metrics.innerBottom+1,'reward stays inside wood '+width);
   assert.equal(metrics.stoneIcon,true);
   assert.equal(await page.locator('.farm-daily-material-reward').evaluate(n=>{const a=n.getBoundingClientRect(),b=n.closest('.farm-daily-reward-panel').getBoundingClientRect();return a.left>=b.left&&a.right<=b.right+1&&a.top>=b.top&&a.bottom<=b.bottom+1;}),true,'material including icon fits reward panel '+width);
   assert.equal(await page.locator('.farm-daily-material-icon').evaluate(n=>n.complete&&n.naturalWidth>0),true);
  }
  await page.screenshot({path:`${out}/${before?'before':'after'}-mission-${width}x${height}.png`});
 }
 await page.setViewportSize({width:390,height:844});await page.getByRole('tab',{name:'每日簽到',exact:true}).click();
 if(!before)assert.equal(await page.locator('.farm-daily-material-icon').count(),1,'check-in extra material also uses icon');
 await page.screenshot({path:`${out}/${before?'before':'after'}-checkin-390.png`});
 await page.locator('.farm-daily-close').click();assert.equal(await page.evaluate(()=>__farmGame.scene.getScene('MyFarmScene').input.enabled),true);
 assert.equal(calls.filter(x=>x.name==='gameOpsDailyChallenges'&&x.action==='claim').length,0,'preview never sends a reward claim');assert.equal(farm().coins,coins);assert.equal(farm().refinementStones,stones);assert.deepEqual(errors,[]);
 console.log('PASS daily panel '+(before?'baseline captured':'mission/reward inside wood, real stone icon, six viewport sizes, check-in and input restored; zero claims or production requests'));
};
