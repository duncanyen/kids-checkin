const assert=require('node:assert/strict'),crypto=require('node:crypto'),W=require('../../game-admin/functions/weapon-repository.cjs');
exports.run=async({page,calls,db,errors,auth,service,setRoll,setFailBefore,setReplyDelay})=>{
 const own=()=>db.data.get('groups/A/users/alice').farm,dialog=page.locator('[data-result-kind=weapons]'),actor={uid:'alice',groupId:'A',accountId:'alice'},call=async(action,p={})=>(await service.farmTransaction({auth,data:{action,groupId:'A',requestId:crypto.randomUUID(),...p}})).result;
 const count=action=>calls.filter(c=>c.action===action).length;
 const shot=async name=>page.screenshot({path:'/tmp/nexus-phase5/'+name+'.png'});
 const waitDetail=()=>dialog.getByRole('button',{name:'精煉',exact:true}).waitFor();
 const open=async()=>{await page.locator('.farm-hud-bottom button[aria-label=倉庫]').click();await page.waitForFunction(()=>window.__farmGame.scene.isActive('WarehouseScene'));const p=await page.evaluate(()=>{const s=window.__farmGame.scene.getScene('WarehouseScene'),o=s.categoryTabs.tabs.get('weapons').background,w=o.getWorldTransformMatrix().transformPoint(0,0),q=s.cameras.main.matrix.transformPoint(w.x-s.cameras.main.scrollX,w.y-s.cameras.main.scrollY),r=s.game.canvas.getBoundingClientRect();return{x:r.x+q.x/s.scale.width*r.width,y:r.y+q.y/s.scale.height*r.height};});await page.mouse.click(p.x,p.y);};
 const warehouseStart=Date.now();await open();await dialog.locator('[data-weapon-instance-id]').nth(3).waitFor();require('node:fs').writeFileSync('/tmp/nexus-phase5/warehouse-load.json',JSON.stringify({environment:'local headless Chromium + real Phaser + MemoryDB/isolated SDK; no actual Firebase network or physical iPhone',sampleCount:1,firstWarehouseToFourCardsMs:Date.now()-warehouseStart,renderedCards:4,serverPageLimit:20,listRpcCount:count('listWeapons'),capabilitiesRpcCount:count('getRefinementCapabilities'),perCardDetailRpcCount:count('getWeaponDetails')},null,2));const cards=dialog.locator('.farm-weapon-card').filter({hasText:'大鐵槌 +0'});assert.equal(await cards.count(),3);const ids=await cards.evaluateAll(n=>n.map(n=>n.dataset.weaponInstanceId));assert.equal(new Set(ids).size,3);
 // Measure tap targets after the existing modal entrance transform has finished.
 await page.evaluate(()=>Promise.all(document.getAnimations().filter(a=>a.effect?.getTiming().iterations!==Infinity).map(a=>a.finished.catch(()=>{}))));
 // Inventory controls remain equal-size and identifiers stay out of player-facing text.
 for(const [width,height] of [[320,568],[390,844],[402,874],[768,1024]]){
  await page.setViewportSize({width,height});
  const heading=await dialog.locator('.farm-weapon-header').evaluate(n=>({button:n.querySelector('button').getBoundingClientRect().toJSON(),title:n.querySelector('h2').getBoundingClientRect().toJSON()}));assert.ok(heading.button.right<=heading.title.x);
  const layout=await dialog.locator('.farm-weapon-card').evaluateAll(nodes=>nodes.map(card=>({text:card.textContent,title:card.querySelector('span').title,rect:card.getBoundingClientRect().toJSON(),buttons:[...card.querySelectorAll('.farm-weapon-actions button')].map(b=>({rect:b.getBoundingClientRect().toJSON(),fits:b.scrollWidth<=b.clientWidth}))})));
  for(const card of layout){assert.doesNotMatch(card.text,/系統綁定|編號/);assert.equal(card.title,'');assert.equal(card.buttons.length,3);for(const button of card.buttons){assert.ok(Math.abs(button.rect.width-card.buttons[0].rect.width)<1);assert.equal(button.rect.height,44);assert.ok(button.fits);assert.ok(button.rect.x>=card.rect.x&&button.rect.right<=card.rect.right);}}
  assert.ok(await page.evaluate(()=>window.__farmGame.textures.get('club').getSourceImage().width>100));
  await shot(`weapon-cards-${width}`);
 }
 await page.setViewportSize({width:390,height:844});
 if(process.env.WEAPON_CARD_UI_ONLY==='1'){
  assert.equal(await dialog.locator('.farm-weapon-card img').count(),await dialog.locator('.farm-weapon-card').count(),'all weapon cards retain their artwork with small catalogue textures');
  await dialog.locator('.farm-weapon-card').first().getByRole('button',{name:'詳細資訊'}).click();
  await dialog.getByRole('button',{name:'返回武器清單'}).waitFor();
  await dialog.locator('.farm-refinement-details').waitFor();
  assert.equal(await dialog.locator('.farm-refinement-heading img').count(),1,'details retain weapon artwork');
  assert.doesNotMatch(await dialog.innerText(),/伺服器戰鬥快照|暫停新精煉|系統綁定武器|新精煉與戰鬥能力尚未開放|沿用原有瞄準/);
  assert.equal(await dialog.getByRole('button',{name:'出售',exact:true}).count(),0);
  for(const [width,height] of [[320,568],[390,844],[402,874],[768,1024]]){
   await page.setViewportSize({width,height});
   const controls=await dialog.locator('.farm-chest-footer button').evaluateAll(nodes=>nodes.map(b=>({rect:b.getBoundingClientRect().toJSON(),fits:b.scrollWidth<=b.clientWidth})));
   for(const button of controls){assert.equal(button.rect.height,44);assert.ok(Math.abs(button.rect.width-controls[0].rect.width)<1);assert.ok(button.fits);}
   await shot(`weapon-details-${width}`);
  }
  await dialog.getByRole('button',{name:'返回武器清單'}).click();
  await dialog.locator('.farm-weapon-card').first().waitFor();
  await dialog.getByRole('button',{name:'關閉',exact:true}).click();
  assert.equal(await page.evaluate(()=>window.__farmGame.scene.getScene('WarehouseScene').input.enabled),true);
  assert.equal(count('equipWeapon')+count('sellItem')+count('discardItem')+count('refineWeapon')+count('resetRefinement'),0);
  assert.deepEqual(errors,[]);
  console.log('PASS weapon cards from actual warehouse: 320/390/402/768px equal 44px controls, no IDs/binding text, illustrated club texture, details with no technical/binding notes, equal footer controls, back/close, zero asset mutations.');return;
 }
 const selected=cards.filter({has:page.getByRole('button',{name:'裝備',exact:true})}).first(),id=await selected.getAttribute('data-weapon-instance-id');await selected.getByRole('button',{name:'詳細資訊'}).click();await waitDetail();await shot('weapon-details-390');assert.match(await dialog.textContent(),/原始攻擊力.*200/s);
 await dialog.getByRole('button',{name:'精煉',exact:true}).click();await dialog.getByRole('button',{name:'開始精煉'}).waitFor();assert.match(await dialog.textContent(),/100%/);assert.equal(await dialog.getByText(/保底/).count(),0);await shot('refinement-preview-390');
 await page.evaluate(()=>{const rows=document.querySelector('[data-result-kind=weapons] .farm-chest-inventory'),original=rows.animate.bind(rows);let first=true;rows.animate=(...args)=>{if(first){first=false;throw Error('isolated visual animation failure');}return original(...args);};});
 const coins=own().coins,stones=own().refinementStones,before=count('refineWeapon');await dialog.getByRole('button',{name:'開始精煉'}).dblclick();await dialog.getByText('精煉成功！+1',{exact:true}).waitFor();await dialog.getByRole('button',{name:'開始精煉'}).waitFor({state:'visible'});await page.waitForFunction(()=>!document.querySelector('[data-result-kind=weapons] button:disabled')||[...document.querySelectorAll('[data-result-kind=weapons] button')].some(b=>b.textContent==='開始精煉'&&!b.disabled));assert.equal(count('refineWeapon'),before+1);assert.equal(calls.filter(c=>c.action==='refineWeapon').at(-1).instanceId,id);assert.equal(own().coins,coins-1000);assert.equal(own().refinementStones,stones-1);
 assert.equal((await call('getWeapon',{instanceId:ids.find(v=>v!==id)})).refineLevel,0);await shot('refinement-success');
 setRoll(9999);await page.emulateMedia({reducedMotion:'reduce'});const beforeFailure=count('refineWeapon');await dialog.getByRole('button',{name:'開始精煉'}).dblclick();await dialog.getByText(/精煉失敗，仍為 \+1/).waitFor();await page.waitForFunction(()=>[...document.querySelectorAll('[data-result-kind=weapons] button')].some(b=>b.textContent==='開始精煉'&&!b.disabled));assert.equal(own().coins,coins-3000);await shot('refinement-failure');assert.equal(count('refineWeapon'),beforeFailure+1);await page.emulateMedia({reducedMotion:'no-preference'});setRoll(0);
 await dialog.getByRole('button',{name:'返回詳細資訊'}).click();await waitDetail();await dialog.getByRole('button',{name:'解除精煉',exact:true}).click();await dialog.getByRole('button',{name:'確認解除'}).waitFor();assert.match(await dialog.textContent(),/300 金幣、0 顆精煉石/);const resetBefore=count('resetRefinement'),beforeCancel=structuredClone(own());await shot('reset-confirmation');await dialog.getByRole('button',{name:'取消',exact:true}).click();assert.equal(count('resetRefinement'),resetBefore);assert.deepEqual(own(),beforeCancel);
 await dialog.getByRole('button',{name:'解除精煉',exact:true}).click();await dialog.getByRole('button',{name:'確認解除'}).dblclick();await dialog.getByText(/解除完成：返還 300 金幣/).waitFor();await waitDetail();assert.equal(count('resetRefinement'),resetBefore+1);assert.equal((await call('getWeapon',{instanceId:id})).refineLevel,0);await shot('reset-result');
 // The shared PWA journal owns completed receipt recovery after reload. It deliberately
 // removes the specialized pointer; waiting for its old confirmation button is invalid.
 const recovered=[];
 async function recoverCommitted(action,startButton,expectedLevel){
  const before=count(action),queriesBefore=count('getFarmTransactionResult'),money=own().coins,material=own().refinementStones;
  setReplyDelay(400);await page.evaluate(()=>window.__fixtureTimeoutMs=100);
  await dialog.getByRole('button',{name:startButton,exact:true}).click();
  await page.getByRole('heading',{name:'交易結果確認中',exact:true}).waitFor();
  const pending=calls.filter(c=>c.action===action).at(-1);
  assert.equal(count(action),before+1);
  const committedCoins=own().coins,committedStones=own().refinementStones;
  assert.equal(committedCoins,action==='refineWeapon'?money-1000:money+300);
  assert.equal(committedStones,action==='refineWeapon'?material-1:material);
  const pointer=await page.evaluate(()=>Object.keys(localStorage).filter(k=>k.startsWith('nexus.refinement.pending.v1:')).map(k=>JSON.parse(localStorage.getItem(k))));
  assert.equal(pointer.length,1);assert.equal(pointer[0].requestId,pending.requestId);
  await shot(action+'-timeout-before-reload');
  await page.reload({waitUntil:'domcontentloaded',timeout:30000});
  await page.waitForFunction(()=>window.__farmGame?.scene.getScene('MyFarmScene')?.entryChecked);
  const receipt=calls.filter(c=>c.action==='getFarmTransactionResult').slice(queriesBefore).find(c=>c.transactionId===pending.requestId);
  assert.ok(receipt,'startup must query the original receipt');assert.equal(receipt.originalAction,action);
  assert.equal(count(action),before+1,'receipt lookup must not resubmit the charge/refund');
  assert.equal(own().coins,committedCoins);assert.equal(own().refinementStones,committedStones);
  const stored=await page.evaluate(async()=>({pending:(await import('/js/farm/refinement-client.js')).pendingRefinement(),journal:(await import('/js/farm/backend-client.js')).farmSafety.journal.list()}));
  assert.equal(stored.pending,null);assert.deepEqual(stored.journal,[]);
  await open();const card=dialog.locator(`[data-weapon-instance-id="${id}"]`);await card.waitFor();assert.match(await card.textContent(),new RegExp('大鐵槌 \\+'+expectedLevel));
  await card.getByRole('button',{name:'詳細資訊',exact:true}).click();await waitDetail();
  assert.equal((await call('getWeapon',{instanceId:id})).refineLevel,expectedLevel);
  assert.equal(await dialog.getByRole('button',{name:'確認原交易結果'}).count(),0);
  await shot(action+'-recovered-original-transaction');
  recovered.push({action,originalIdQueried:true,mutationRequests:count(action)-before,coinsAfterCommitUnchanged:true,stonesAfterCommitUnchanged:true,expectedLevel,pendingCleared:true});
  setReplyDelay(0);await page.evaluate(()=>window.__fixtureTimeoutMs=undefined);
 }
 await dialog.getByRole('button',{name:'精煉',exact:true}).click();await dialog.getByRole('button',{name:'開始精煉'}).waitFor();
 await recoverCommitted('refineWeapon','開始精煉',1);
 await dialog.getByRole('button',{name:'解除精煉',exact:true}).click();await dialog.getByRole('button',{name:'確認解除'}).waitFor();
 await recoverCommitted('resetRefinement','確認解除',0);
 // If no receipt exists, neither startup nor query-only confirmation may charge.
 // Only the player's explicit original-request retry may submit that same ID.
 await dialog.getByRole('button',{name:'精煉',exact:true}).click();await dialog.getByRole('button',{name:'開始精煉'}).waitFor();
 const unknownCoins=own().coins,unknownStones=own().refinementStones,unknownBefore=count('refineWeapon');setFailBefore(true);
 await dialog.getByRole('button',{name:'開始精煉'}).click();await page.getByRole('heading',{name:'交易結果確認中',exact:true}).waitFor();
 const unknownId=calls.filter(c=>c.action==='refineWeapon').at(-1).requestId;
 assert.equal(own().coins,unknownCoins);assert.equal(own().refinementStones,unknownStones);
 await page.reload({waitUntil:'domcontentloaded',timeout:30000});await page.getByRole('heading',{name:'交易結果確認中',exact:true}).waitFor();
 const originalQueryCount=count('getFarmTransactionResult');await page.getByRole('button',{name:'確認原交易',exact:true}).click();
 await page.waitForFunction(()=>!document.querySelector('.farm-safety-actions button:disabled'));
 assert.ok(count('getFarmTransactionResult')>originalQueryCount);assert.equal(count('refineWeapon'),unknownBefore+1);assert.equal(own().coins,unknownCoins);assert.equal(own().refinementStones,unknownStones);
 await shot('refineWeapon-unknown-no-auto-charge');
 await Promise.all([page.waitForNavigation({waitUntil:'domcontentloaded'}),page.getByRole('button',{name:'以原請求重試',exact:true}).click()]);
 await page.waitForFunction(()=>window.__farmGame?.scene.getScene('MyFarmScene')?.entryChecked);
 assert.equal(count('refineWeapon'),unknownBefore+2);assert.equal(calls.filter(c=>c.action==='refineWeapon').at(-1).requestId,unknownId);
 assert.equal(own().coins,unknownCoins-1000);assert.equal(own().refinementStones,unknownStones-1);assert.equal((await call('getWeapon',{instanceId:id})).refineLevel,1);
 await open();await dialog.locator(`[data-weapon-instance-id="${id}"]`).getByRole('button',{name:'詳細資訊',exact:true}).click();await waitDetail();
 await dialog.getByRole('button',{name:'精煉',exact:true}).click();await dialog.getByRole('button',{name:'開始精煉'}).waitFor();
 recovered.push({action:'refineWeapon',scenario:'not-accepted-before-disconnection',queryOnlyDidNotCharge:true,explicitRetrySameId:true,actualDebits:1});
 require('node:fs').writeFileSync('/tmp/nexus-phase5/recovery-summary.json',JSON.stringify({passed:true,realPhaser:true,memoryDB:true,productionWrites:false,recovery:recovered},null,2));
 // Stale quote is rejected, without silently charging a newly generated proposal.
 await page.waitForFunction(()=>[...document.querySelectorAll('[data-result-kind=weapons] button')].some(b=>b.textContent==='開始精煉'&&!b.disabled));const snapshot=own().coins,statePath=W.statePath(actor,id);db.data.get(statePath).revision++;await dialog.getByRole('button',{name:'開始精煉'}).click();await dialog.getByText(/重新確認/).waitFor();await waitDetail();assert.equal(own().coins,snapshot);
 // Zero resources disables spending. Existing +9 inventory can still be read/reset.
 own().coins=0;await dialog.getByRole('button',{name:'精煉',exact:true}).click();await dialog.getByRole('button',{name:'開始精煉'}).waitFor();assert.equal(await dialog.getByRole('button',{name:'開始精煉'}).isDisabled(),true);await shot('insufficient-resources');await dialog.getByRole('button',{name:'返回詳細資訊'}).click();
 own().coins=1000000;await dialog.getByRole('button',{name:'精煉',exact:true}).click();await dialog.getByRole('button',{name:'開始精煉'}).click();await dialog.getByText('精煉成功！+2',{exact:true}).waitFor();await page.waitForFunction(()=>[...document.querySelectorAll('[data-result-kind=weapons] button')].some(b=>b.textContent==='開始精煉'&&!b.disabled));await dialog.getByRole('button',{name:'開始精煉'}).click();await dialog.getByRole('button',{name:'略過特效'}).waitFor();await dialog.getByRole('button',{name:'略過特效'}).click();await dialog.getByText('精煉成功！+3',{exact:true}).waitFor();await page.waitForFunction(()=>[...document.querySelectorAll('[data-result-kind=weapons] button')].some(b=>b.textContent==='開始精煉'&&!b.disabled));await shot('milestone-plus3');await dialog.getByRole('button',{name:'返回詳細資訊'}).click();
 await dialog.getByRole('button',{name:'返回武器清單'}).click();await dialog.locator(`[data-weapon-instance-id="${id}"][data-refine-tier="green"]`).waitFor();await shot('inventory-green-plus3');await dialog.locator(`[data-weapon-instance-id="${id}"]`).getByRole('button',{name:'詳細資訊'}).click();await waitDetail();
 for(let n=3;n<6;n++){const q=await call('previewRefinement',{instanceId:id});await call('refineWeapon',{instanceId:id,quoteId:q.quoteId,configVersion:q.configVersion,expectedLevel:q.currentLevel});}
 await dialog.getByRole('button',{name:'返回武器清單'}).click();await dialog.locator(`[data-weapon-instance-id="${id}"][data-refine-tier="blue"]`).waitFor();await shot('inventory-blue-plus6');await dialog.locator(`[data-weapon-instance-id="${id}"]`).getByRole('button',{name:'詳細資訊'}).click();await waitDetail();
 for(let n=6;n<9;n++){const q=await call('previewRefinement',{instanceId:id});await call('refineWeapon',{instanceId:id,quoteId:q.quoteId,configVersion:q.configVersion,expectedLevel:q.currentLevel});}
 await dialog.getByRole('button',{name:'返回武器清單'}).click();await dialog.locator(`[data-weapon-instance-id="${id}"][data-refine-tier="gold"]`).waitFor();await shot('inventory-gold-plus9');await dialog.locator(`[data-weapon-instance-id="${id}"]`).getByRole('button',{name:'詳細資訊'}).click();await waitDetail();assert.equal(await dialog.getByRole('button',{name:'精煉',exact:true}).isDisabled(),true);
 for(const [width,height]of [[320,568],[390,844],[402,874],[440,956],[768,1024]]){await page.setViewportSize({width,height});await page.waitForTimeout(120);await dialog.getByRole('button',{name:'解除精煉',exact:true}).click();await dialog.getByRole('button',{name:'確認解除'}).waitFor();assert.equal(await dialog.getByText('解除後能力與進度歸零，操作不可復原。',{exact:true}).isVisible(),true);assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);const rect=await dialog.getByRole('button',{name:'確認解除'}).boundingBox();assert.ok(rect.y>=0&&rect.y+rect.height<=height);await shot(`reset-plus9-${width}`);await dialog.getByRole('button',{name:'取消',exact:true}).click();}
 // Refined direct sale remains original 7500, with explicit loss warning and no refund.
 await dialog.getByRole('button',{name:'出售',exact:true}).click();await dialog.getByText(/直接出售不退精煉成本/).waitFor();const saleBefore=count('sellItem');await dialog.getByRole('button',{name:'取消',exact:true}).click();await waitDetail();assert.equal(count('sellItem'),saleBefore);await dialog.getByRole('button',{name:'出售',exact:true}).click();await dialog.getByText(/直接出售不退精煉成本/).waitFor();const money=own().coins,material=own().refinementStones;await shot('refined-sale-warning');await dialog.getByRole('button',{name:'確定',exact:true}).click();await dialog.getByText('操作完成',{exact:true}).waitFor();assert.equal(own().coins,money+7500);assert.equal(own().refinementStones,material);assert.equal(own().ironhammer,2);assert.equal(await dialog.locator(`[data-weapon-instance-id="${id}"]`).count(),0);assert.deepEqual(errors,[]);
 console.log('PASS Phase5 actual warehouse entry: independent instances/details/refinement success+failure, double click once, reset cancel+once, original ID recovery after reload, stale preview, insufficient resources, +9 gold frame, 320/390/402/440/768 layouts, unchanged direct-sale price with loss warning; no client asset writes.');
};
