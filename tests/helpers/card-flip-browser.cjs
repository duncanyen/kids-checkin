const assert=require('node:assert/strict'),fs=require('node:fs');
exports.run=async({page,panel,calls,db,cardPath})=>{
 const out='/workspace/card-flip-review';fs.mkdirSync(out+'/frames',{recursive:true});
 const original=JSON.stringify(db.data.get(cardPath));
 const cardCalls=()=>calls.filter(c=>['listCards','mergeCards'].includes(c.action)).length,before=cardCalls();
 const cards=panel.locator('.collection-grid .collection-card'),waitTurn=async(card,back)=>page.waitForFunction(({index,back})=>{
  const node=document.querySelectorAll('.collection-grid .collection-card')[index],m=new DOMMatrixReadOnly(getComputedStyle(node).transform);return Math.abs(m.m11-(back?-1:1))<.001;
 },{index:await card.evaluate(n=>[...n.closest('.collection-grid').querySelectorAll('.collection-card')].indexOf(n)),back});
 await page.emulateMedia({reducedMotion:'no-preference'});await page.setViewportSize({width:1280,height:1000});await panel.locator('.collection-body').evaluate(n=>n.scrollTop=0);
 assert.equal(await cards.locator('.collection-card-rarity').count(),0);
 await panel.screenshot({path:out+'/front-desktop.png'});
 const first=cards.first(),clip=await first.locator('..').boundingBox();
 assert.notEqual(await first.evaluate(n=>getComputedStyle(n).transitionDuration),'0s');
 await first.locator('.collection-flip-trigger').evaluate(trigger=>trigger.addEventListener('click',()=>{
  const transition=trigger.closest('.collection-card').getAnimations().find(a=>a.transitionProperty==='transform');
  if(transition){transition.pause();window.__cardFlipPreviewTransition=transition;}
 },{once:true}));
 await first.getByRole('button',{name:'翻閱豐收母雞卡・普卡背面',exact:true}).click();
 assert.equal(await page.evaluate(()=>!!window.__cardFlipPreviewTransition),true,'real CSS flip transition exists');
 for(const [i,time]of [0,80,160,240,325,410,500,580,650].entries()){
  await page.evaluate(time=>{window.__cardFlipPreviewTransition.currentTime=time;},time);
  await page.screenshot({path:out+`/frames/flip-${i}.png`,clip});
 }
 await page.evaluate(()=>{window.__cardFlipPreviewTransition.finish();delete window.__cardFlipPreviewTransition;});
 await waitTurn(first,true);assert.equal(await first.getAttribute('data-face'),'back');
 assert.equal(await first.locator('.collection-card-front').getAttribute('aria-hidden'),'true');assert.equal(await first.locator('.collection-card-back').getAttribute('aria-hidden'),'false');
 await first.getByRole('button',{name:'返回卡面',exact:true}).click();await waitTurn(first,false);
 await first.getByRole('button',{name:'翻閱豐收母雞卡・普卡背面',exact:true}).focus();await page.keyboard.press('Enter');await waitTurn(first,true);
 await first.locator('.collection-card-back-title').click();await waitTurn(first,false);
 const breeds=['紅羽土雞','烏骨雞','布雷斯雞','日本長尾雞','梵天雞'],tiers=['普卡','銀卡','金卡','白金卡','鑽石卡'],rates=[1,2,3,5,10];
 for(let i=0;i<5;i++){
  const card=cards.nth(i);await card.locator('.collection-flip-trigger').click();await waitTurn(card,true);
  assert.equal(await card.locator('.collection-card-back-info dd').nth(0).textContent(),tiers[i]);assert.equal(await card.locator('.collection-card-back-info dd').nth(1).textContent(),breeds[i]);assert.equal(await card.locator('.collection-card-back-ability strong').textContent(),`產蛋速度 +${rates[i]}%`);
 }
 await panel.screenshot({path:out+'/back-desktop.png'});
 await page.setViewportSize({width:390,height:844});await panel.locator('.collection-body').evaluate(n=>n.scrollTop=0);await page.screenshot({path:out+'/back-mobile.png'});
 for(const width of [320,390,430,768,1280]){
  await page.setViewportSize({width,height:900});assert.equal(await panel.locator('.collection-body').evaluate(n=>n.scrollWidth<=n.clientWidth+1),true,'flipped collection fits '+width);
  assert.equal(await cards.first().locator('.collection-card-back').evaluate(n=>n.scrollWidth<=n.clientWidth+1),true,'lore never overflows the frame '+width);
 }
 await page.setViewportSize({width:390,height:844});await first.locator('.collection-card-back-info').evaluate(n=>n.scrollTop=0);
 const bounds=await first.locator('.collection-card-back-info').boundingBox(),touch=await page.context().newCDPSession(page),x=bounds.x+bounds.width/2;
 await touch.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{x,y:bounds.y+bounds.height-8,id:1}]});
 for(let i=1;i<=6;i++){await touch.send('Input.dispatchTouchEvent',{type:'touchMove',touchPoints:[{x,y:bounds.y+bounds.height-8-(bounds.height-16)*i/6,id:1}]});await page.waitForTimeout(16);}
 await touch.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
 assert.equal(await first.getAttribute('data-face'),'back','reading lore never flips or changes data');
 assert.equal(JSON.stringify(db.data.get(cardPath)),original);assert.equal(cardCalls(),before,'flipping never calls the backend');
 await page.emulateMedia({reducedMotion:'reduce'});assert.equal(await first.evaluate(n=>getComputedStyle(n).transitionDuration),'0s');
 await first.getByRole('button',{name:'返回卡面',exact:true}).click();assert.equal(await first.getAttribute('data-face'),'front');
 await page.screenshot({path:out+'/mixed-mobile.png'});
 console.log('PASS card flip: five lore pages and exact rates, locked cards inert, pointer/keyboard flip and return, animation/reduced-motion, mobile overflow bounds, zero card API or ownership changes');
};
