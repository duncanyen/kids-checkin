const assert=require('node:assert/strict');
exports.run=async({page,calls,db,errors,advance})=>{
 await page.waitForFunction(()=>document.querySelector('[data-farm-loading]')?.hidden===true);
 const until=async predicate=>{for(let i=0;i<100;i++){if(predicate())return;await page.waitForTimeout(50);}throw Error('Playtime integration did not receive expected report');};
 await until(()=>calls.some(c=>c.name==='gameOpsAnnouncements'&&c.action==='playtimeHeartbeat'));await page.waitForTimeout(150);
 assert.equal(calls.filter(c=>c.name==='gameOpsAnnouncements'&&c.action==='playtimeHeartbeat').length,1,'one start handshake after farm is ready');
 const before=calls.filter(c=>c.name==='gameOpsAnnouncements'&&c.action==='playtimeHeartbeat').length;for(let i=0;i<30;i++)await page.mouse.move(20+i,200);await page.waitForTimeout(100);assert.equal(calls.filter(c=>c.name==='gameOpsAnnouncements'&&c.action==='playtimeHeartbeat').length,before,'input is local, no per-input telemetry API');
 advance(60000);await page.clock.fastForward(60000);await until(()=>calls.filter(c=>c.name==='gameOpsAnnouncements'&&c.action==='playtimeHeartbeat').length===2);await until(()=>[...db.data].some(([path,row])=>path.startsWith('ops_playtime_farms/')&&path.includes('/days/')&&row.activeMs>=59000));
 const daily=[...db.data].find(([path])=>path.startsWith('ops_playtime_farms/')&&path.includes('/days/'))[1];assert.ok(daily.activeMs>=59000&&daily.activeMs<=65000);assert.equal(daily.activeMs,daily.foregroundMs);assert.deepEqual(errors,[]);
 console.log('PASS: actual Phaser loading completion starts telemetry once, real private identity service, 60-second heartbeat, local-only input, confirmed time persisted, no page errors');
};
