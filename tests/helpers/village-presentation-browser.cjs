const assert=require('node:assert/strict'),fs=require('node:fs');
exports.run=async({page,calls,db,errors,enter})=>{
 const out='/tmp/nexus-village-presentation';fs.mkdirSync(out,{recursive:true});const requests=[];
 page.on('request',r=>{const p=new URL(r.url()).pathname;if(p.startsWith('/assets/farm/'))requests.push(p);});
 await page.evaluate(()=>{window.__entryFrames=[];window.__longFrames=[];try{new PerformanceObserver(list=>{for(const e of list.getEntries())window.__longFrames.push(e.duration);}).observe({type:'longtask',buffered:false});}catch{}});
 const hook=async key=>page.evaluate(key=>{const s=window.__farmGame.scene.getScene(key);s.events.once('create',()=>s.game.events.once('postrender',()=>{const image=s.children.list.find(o=>o.getData?.('farmSceneId'));window.__entryFrames.push({key,group:s.targetGroupId,id:s.displayedFarmSceneId,texture:image?.texture?.key,hens:s.hensGroup?.length,garden:s.gardenPlants?.length});}));},key);
 const back=async key=>{
  if(key==='VisitScene'){await page.getByRole('button',{name:'離開',exact:true}).click();await page.waitForFunction(()=>window.__farmGame.scene.isActive('LobbyScene')&&window.__farmGame.scene.getScene('LobbyScene').farms?.length);return;}
  const p=await page.evaluate(()=>{const s=window.__farmGame.scene.getScene('LobbyScene'),o=s.children.list.find(o=>o.input&&o.x===42&&o.y===50),p=s.cameras.main.matrix.transformPoint(o.x-s.cameras.main.scrollX,o.y-s.cameras.main.scrollY),r=s.game.canvas.getBoundingClientRect();return{x:r.x+p.x/s.scale.width*r.width,y:r.y+p.y/s.scale.height*r.height};});await page.mouse.click(p.x,p.y);await page.waitForFunction(()=>window.__farmGame.scene.isActive('MyFarmScene')&&window.__farmGame.scene.getScene('MyFarmScene').entryChecked);
 };
 let release,notice;const gate=new Promise(r=>release=r),requested=new Promise(r=>notice=r);
 await page.route('**/scenes/hallstatt-v2-portrait.webp',async r=>{notice();await gate;await r.continue();});
 await hook('VisitScene');await enter('C',false);await requested;await page.waitForTimeout(250);
 assert.equal(await page.evaluate(()=>window.__farmGame.scene.isActive('LobbyScene')),true);
 assert.equal(await page.evaluate(()=>window.__farmGame.scene.isActive('VisitScene')),false);
 assert.equal(await page.locator('[data-farm-loading]').isVisible(),true);
 await page.screenshot({path:out+'/target-theme-loading.png'});release();
 await page.waitForFunction(()=>{const s=window.__farmGame.scene.getScene('VisitScene');return s.entryChecked&&s.displayedFarmSceneId==='hallstatt';});
 await page.waitForFunction(()=>window.__entryFrames.length===1);assert.equal((await page.evaluate(()=>window.__entryFrames))[0].id,'hallstatt');
 assert.equal((await page.evaluate(()=>window.__entryFrames))[0].texture,'scene_hallstatt_portrait');
 await page.screenshot({path:out+'/target-first-frame.png'});
 await back('VisitScene');await hook('MyFarmScene');await back('LobbyScene');
 const rounds=[],seenGroups=new Set(['C']);
 for(const group of ['B','C','B','C']){await hook('VisitScene');const start=Date.now(),before=requests.length;await enter(group);await page.waitForTimeout(40);rounds.push({group,readyMs:Date.now()-start,artRequests:requests.length-before});if(seenGroups.has(group))assert.equal(requests.length,before,'cached visits must not redownload art: '+requests.slice(before).join(','));seenGroups.add(group);await back('VisitScene');await hook('MyFarmScene');await back('LobbyScene');}
 const frames=await page.evaluate(()=>window.__entryFrames);for(const frame of frames){assert.equal(frame.id,frame.key==='MyFarmScene'?'fuji':frame.group==='C'?'hallstatt':'default');assert.equal(frame.garden,42);assert.equal(frame.hens,frame.key==='MyFarmScene'?1:frame.group==='B'?2:1);}
 assert.equal(requests.some(p=>/raven-sheet|dragon-sheet|eagle-sheet|gorilla-sheet|hornet-sheet|guard-.*sheet/.test(p)),false,'no unused monster/dog atlas download on clear entry');
 assert.equal(requests.some(p=>/bresse-sheet|onagadori-sheet/.test(p)),false,'visits do not preload absent breeds');
 // Failed scenery must stay in the list and must not start the server battle clock.
 const beforeFailedVisit=calls.filter(c=>c.action==='visitEncounter').length;
 const target=db.data.get('groups/C/users/carol').farm;target.ownedSceneIds=['arctic'];target.activeSceneId='arctic';
 let failedRequested;const failedImage=new Promise(r=>failedRequested=r);
 await page.route('**/scenes/arctic-aurora-v1-portrait.webp',r=>{failedRequested();return r.fulfill({status:503,body:'isolated missing scenery'});});
 await enter('C',false);await failedImage;await page.waitForFunction(()=>!window.__farmGame.scene.getScene('LobbyScene').entering);
 assert.equal(await page.evaluate(()=>window.__farmGame.scene.isActive('LobbyScene')),true);
 assert.equal(calls.filter(c=>c.action==='visitEncounter').length,beforeFailedVisit);
 await page.unroute('**/scenes/arctic-aurora-v1-portrait.webp');target.ownedSceneIds=['hallstatt'];target.activeSceneId='hallstatt';
 await hook('MyFarmScene');await back('LobbyScene');
 // The original settlement flow remains separate: only its upper countdown overlay changes.
 const countdown=await page.evaluate(async()=>{const {BattleCountdown}=await import('/js/farm/battle-countdown.js'),s=window.__farmGame.scene.getScene('MyFarmScene');let now=1000;const c=new BattleCountdown(s,{battle:{id:'presentation-fixture',startedAt:0,deadline:10000},kind:'eagle',durationMs:10000,now:()=>now});const before=!c.root.hidden;c.stop();const after=c.root.hidden,text=c.root.textContent;c.unconfirmed();const failureStillVisible=!c.root.hidden&&c.root.textContent.includes('結果尚未確認');c.destroy();return{before,after,text,failureStillVisible};});
 assert.equal(countdown.before,true);assert.equal(countdown.after,true);assert.ok(!countdown.text.includes('確認戰鬥結果'));assert.equal(countdown.failureStillVisible,true);
 assert.equal(calls.filter(c=>['collectEggs','stealEgg','cleanOwn','helpClean','buyScene','setScene'].includes(c.action)).length,0);assert.deepEqual(errors,[]);
 // New live breed waits for its art, blocks farm actions, and cannot overwrite a newer snapshot.
 await enter('C');let releaseBreed,breedRequested;const breedGate=new Promise(r=>releaseBreed=r),breedStart=new Promise(r=>breedRequested=r);
 await page.route('**/bresse-sheet.png',async r=>{breedRequested();await breedGate;await r.continue();});
 await page.evaluate(()=>{const s=__farmGame.scene.getScene('VisitScene'),farm=structuredClone(s.targetFarmData);farm.hensState=[{id:'live-bresse',breed:'bresse',laidAt:Date.now()}];s.applyTargetSnapshot(farm,{path:'groups/C/users/carol'});});await breedStart;
 assert.equal(await page.evaluate(async()=>{const {farmActionsBlocked}=await import('/js/farm/entry-encounter.js');return farmActionsBlocked(__farmGame.scene.getScene('VisitScene'));}),true);
 await page.evaluate(()=>{const s=__farmGame.scene.getScene('VisitScene'),farm=structuredClone(s.targetFarmData);farm.coins=8765;s.applyTargetSnapshot(farm,{path:'groups/C/users/carol'});});releaseBreed();
 await page.waitForFunction(()=>__farmGame.textures.exists('bresse'));await page.waitForTimeout(80);
 assert.equal(await page.evaluate(()=>__farmGame.scene.getScene('VisitScene').targetFarmData.coins),8765);
 assert.equal(await page.evaluate(()=>__farmGame.scene.getScene('VisitScene').hensGroup[0].hState.breed),'hen');
 const loader=await page.evaluate(async()=>{const assets=__farmGame.scene.getScene('FarmAssetScene');let rejected=false;try{await assets.ensure(['not-a-farm-asset']);}catch{rejected=true;}await assets.ensure(['coin']);return{rejected,running:assets.runningJob};});assert.deepEqual(loader,{rejected:true,running:false});
 const loaderRecovery=await page.evaluate(async()=>{const assets=__farmGame.scene.getScene('FarmAssetScene'),start=assets.load.start;let rejected=false;assets.load.start=()=>{throw Error('isolated loader start failure');};try{await assets.ensure(['katana']);}catch{rejected=true;}finally{assets.load.start=start;}await assets.ensure(['katana']);return{rejected,ready:assets.textures.exists('katana'),running:assets.runningJob};});assert.deepEqual(loaderRecovery,{rejected:true,ready:true,running:false});
 await back('VisitScene');await back('LobbyScene');
 const long=await page.evaluate(()=>window.__longFrames);const metrics={passed:true,firstFrames:frames,warmVisits:rounds,longTasks:long.length,maxLongTaskMs:Math.max(0,...long),unusedBattleArtLoaded:false,slowTargetRemainsInLobby:true,failedThemeDoesNotStartBattle:true,endedCountdownHidden:true,productionWrites:false};
 fs.writeFileSync(out+'/summary.json',JSON.stringify(metrics,null,2));await page.screenshot({path:out+'/returned-own-fuji.png'});console.log('PASS village presentation '+JSON.stringify(metrics));
};
