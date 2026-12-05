// Real Phaser pointer input against production ArcheryControls; no Firebase or production data.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const http=require('node:http');
const {execFileSync}=require('node:child_process');
const {chromium}=require('playwright');
const root=path.resolve(__dirname,'..');
const phaser=fs.existsSync('/tmp/kids-phaser.js')?fs.readFileSync('/tmp/kids-phaser.js'):execFileSync('curl',['-fsSL','https://cdn.jsdelivr.net/npm/phaser@3.60.0/dist/phaser.min.js'],{maxBuffer:4*1024*1024});
const html=`<!doctype html><html><body style="margin:0"><script src="/phaser.js"></script><script type="module">
import {ArcheryControls} from '/js/farm/archery.js';
import {configureFarmViewport} from '/js/farm/viewport.js';
class Scene extends Phaser.Scene {
 preload(){for(const key of ['shortbow','huntingbow','paladinbow','kingbow','arrow'])this.load.image(key,'/assets/farm/'+key+'.png');this.load.image('ui_wood','/assets/farm/ui-wood.webp');}
 create(){
  configureFarmViewport(this);
  window.clock=1000;Object.defineProperty(this.time,'now',{get:()=>window.clock,set:()=>{},configurable:true});
  this.registry.set('farmLoadState',{phase:'ready'});
  this.farmData={shortbow:1,huntingbow:1,paladinbow:1,kingbow:1,equippedBow:'shortbow',equippedWeapon:'club'};
  this.gardenBounds={left:0,right:390,top:600,bottom:800};
  const addImage=this.add.image.bind(this.add);this.add.image=(x,y,key,...args)=>{if(key==='arrow')window.shots++;return addImage(x,y,key,...args);};
  window.scene=this;window.shots=0;window.hits=0;window.attackReady=true;
  window.start=(weapon,verified)=>{
   window.controls?.destroy();this.farmData.equippedBow=weapon;
   window.encounter={scene:this,spec:{archery:true,name:'測試飛行怪物'},result:null,sprite:this.add.rectangle(195,120,60,60),arrowHit:()=>window.hits++};
   if(verified)encounter.battle={id:'isolated',inputProtocol:1};
   window.controls=new ArcheryControls(encounter);controls.button.emit('pointerdown');
  };window.start('shortbow',false);
 }
}
new Phaser.Game({type:Phaser.CANVAS,width:390,height:844,scene:Scene,audio:{noAudio:true}});
</script></body></html>`;
(async()=>{
 const server=http.createServer((req,res)=>{
  const name=new URL(req.url,'http://localhost').pathname;
  if(name==='/'){res.writeHead(200,{'Content-Type':'text/html'});return res.end(html);}
  if(name==='/phaser.js'){res.writeHead(200,{'Content-Type':'text/javascript'});return res.end(phaser);}
  const file=path.resolve(root,'.'+name);
  if(!file.startsWith(root+path.sep)){res.writeHead(403);return res.end();}
  fs.readFile(file,(error,data)=>{res.writeHead(error?404:200,{'Content-Type':file.endsWith('.js')?'text/javascript':'application/octet-stream'});res.end(error?'missing':data);});
 });
 await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
 let browser;
 try{
  browser=await chromium.launch({executablePath:'/usr/bin/chromium',headless:true,args:['--no-sandbox']});
  const page=await browser.newPage({viewport:{width:390,height:844},hasTouch:true});
  const errors=[];page.on('pageerror',error=>errors.push(error.message));
  await page.route('**/js/farm/backend-client.js',route=>route.fulfill({contentType:'text/javascript',body:`
   export const farmNow=()=>Date.now();
   export const canAttackBackendBattle=()=>window.attackReady;
   export const recordBattleModeSwitch=()=>{};
   export const verifiedInputFor=()=>window.realInput||({shoot:(origin,pull)=>{if(!pull||pull.x<0||pull.x>390||pull.y<0||pull.y>844)throw Error('INVALID_ARENA_PULL');window.lastVerifiedPull=pull;window.shots++;return true;}});
  `}));
  await page.goto('http://127.0.0.1:'+server.address().port+'/');
  await page.waitForFunction(()=>window.controls);
  const touch=await page.context().newCDPSession(page);
  const point=()=>page.evaluate(()=>{const s=window.scene,b=controls.bow,c=s.cameras.main,r=s.game.canvas.getBoundingClientRect(),p=c.matrix.transformPoint(b.x-c.scrollX,b.y-c.scrollY);return{x:r.left+p.x*r.width/s.game.scale.width,y:r.top+p.y*r.height/s.game.scale.height};});
  let origin;
  async function down(kind){origin=await point();if(kind==='mouse'){await page.mouse.move(origin.x,origin.y);await page.mouse.down();}else await touch.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{...origin,id:1}]});}
  async function move(kind){const p={x:origin.x,y:origin.y+85};if(kind==='mouse')await page.mouse.move(p.x,p.y,{steps:2});else await touch.send('Input.dispatchTouchEvent',{type:'touchMove',touchPoints:[{...p,id:1}]});}
  async function up(kind,cancel=false){if(kind==='mouse')await page.mouse.up();else await touch.send('Input.dispatchTouchEvent',{type:cancel?'touchCancel':'touchEnd',touchPoints:[]});}
  const count=()=>page.evaluate(()=>shots);
  const results=[];
  for(const verified of [false,true])for(const weapon of ['shortbow','huntingbow','paladinbow','kingbow'])for(const kind of ['mouse','touch']){
   await page.evaluate(({weapon,verified})=>{scene.scale.resize(390,844);clock=1000;shots=0;start(weapon,verified);}, {weapon,verified});
   const geometry=await page.evaluate(()=>({width:controls.bow.displayWidth,height:controls.bow.displayHeight,hitWidth:controls.bow.input.hitArea.width,frameWidth:controls.bow.width}));assert.equal(geometry.width,88);assert.equal(geometry.height,88);assert.equal(geometry.hitWidth,geometry.frameWidth,'touch target covers the current bow texture');
   const pose=await page.evaluate(()=>({flip:controls.bow.flipX,rotation:controls.bow.rotation}));
   assert.equal(pose.flip,weapon==='kingbow','only kingbow combat art is mirrored');
   assert.ok(Math.abs(pose.rotation-(-Math.PI/2+(weapon==='kingbow'?Math.PI/8:0)))<1e-9,'idle bow faces the same shooting direction');
   await down(kind);await move(kind);
   if(!verified){const aim=await page.evaluate(()=>({rotation:controls.bow.rotation,angle:Math.atan2(controls.velocity.y,controls.velocity.x)}));assert.ok(Math.abs(aim.rotation-aim.angle-(weapon==='kingbow'?Math.PI/8:0))<1e-9,'draw tracks aim with only the artwork correction');}
   if(weapon==='kingbow'&&kind==='mouse'&&!verified)await page.screenshot({path:'/tmp/kingbow-corrected-draw.png'});
   await up(kind);assert.equal(await count(),1,'first arrow');
   assert.ok(Math.abs((await page.evaluate(()=>controls.bow.rotation))-pose.rotation)<1e-9,'release restores corrected idle orientation');
   // Begin the next draw just 10ms after release, hold through the cooldown, then fire.
   await page.evaluate(()=>clock=1010);await down(kind);
   assert.ok(await page.evaluate(()=>!!controls.drag),`${weapon}/${kind}/${verified}: cooldown must not discard the next draw`);
   await move(kind);assert.ok(await page.evaluate(()=>controls.path.commandBuffer.length>0),'immediate aim preview');
   await page.evaluate(()=>clock=1250);await up(kind);assert.equal(await count(),2,'held draw fires after 250ms without toggling modes');
   // A full quick draw must not bypass the existing shot interval.
   await page.evaluate(()=>clock=1260);await down(kind);await move(kind);await up(kind);assert.equal(await count(),2,'early release does not fire');
   for(let i=0;i<12;i++){
    await page.evaluate(i=>clock=1270+i*250,i);await down(kind);
    assert.ok(await page.evaluate(()=>!!controls.drag),'successive draw remains available');await move(kind);
    await page.evaluate(i=>clock=1500+i*250,i);await up(kind);
   }
   assert.equal(await count(),14,'12 more consecutive arrows without weapon switching');
   await page.evaluate(()=>clock=5000);await down(kind);await move(kind);
   await page.evaluate(()=>scene.events.emit('farm-viewport-resize'));
   assert.ok(await page.evaluate(()=>!!controls.drag),'a viewport notification must not cancel a held draw');await up(kind);assert.equal(await count(),15,'held draw must still release after viewport notification');
   await down(kind);await move(kind);await up(kind);assert.equal(await count(),15,'cooldown still prevents an immediate extra shot');
   await page.evaluate(()=>clock=5300);await down(kind);await move(kind);
   await page.evaluate(()=>scene.scale.resize(390,800));await page.waitForTimeout(30);
   assert.ok(await page.evaluate(()=>!!controls.drag),'actual canvas resize preserves a held draw');
   origin=await point();await move(kind);await up(kind);assert.equal(await count(),16,'arrow releases after actual canvas resize');
   await page.evaluate(()=>clock=5600);await down(kind);await move(kind);
   await page.evaluate(()=>{scene.input.emit('pointerupoutside',{id:999,event:{type:'touchend'}});scene.input.emit('gameout');});
   assert.ok(await page.evaluate(()=>!!controls.drag),'unrelated pointer and held gameout cannot cancel the active draw');
   await up(kind);assert.equal(await count(),17);
   await page.evaluate(()=>clock=5900);await down(kind);await move(kind);await page.evaluate(()=>{scene.game.events.emit('blur');scene.game.events.emit('focus');});
   assert.equal(await page.evaluate(()=>controls.drag),null,'losing focus safely cancels without auto-firing');await up(kind);assert.equal(await count(),17);
   await page.evaluate(()=>clock=6200);await down(kind);await move(kind);await up(kind);assert.equal(await count(),18,'new gesture works after focus returns');
   if(kind==='touch'){
    await page.evaluate(()=>clock=6500);await down(kind);await move(kind);await up(kind,true);assert.equal(await count(),18,'OS touchCancel must never shoot');
    // A canceled browser touch must not prevent subsequent real touch input.
    await page.evaluate(()=>clock=6800);await down(kind);assert.ok(await page.evaluate(()=>!!controls.drag));await move(kind);await up(kind);
   }
   await page.evaluate(()=>encounter.result='clear');await page.waitForFunction(()=>controls.destroyed);
   results.push({weapon,kind,verified,passed:true});
  }
  await page.evaluate(()=>{start('kingbow',false);scene.farmData.equippedBow='paladinbow';controls.refresh();});
  assert.equal(await page.evaluate(()=>controls.bow.flipX),false,'switching to another bow clears kingbow mirroring');
  assert.ok(Math.abs((await page.evaluate(()=>controls.bow.rotation))+Math.PI/2)<1e-9);
  // A finger may leave the canvas into the surrounding document while drawing.
  await page.setViewportSize({width:390,height:940});
  for(const verified of [false,true])for(const kind of ['mouse','touch']){
   await page.evaluate(verified=>{scene.scale.resize(390,844);clock=1000;shots=0;start('paladinbow',verified);},verified);await page.waitForTimeout(30);
   await down(kind);const outside={x:origin.x,y:890};
   if(kind==='mouse')await page.mouse.move(outside.x,outside.y,{steps:3});else await touch.send('Input.dispatchTouchEvent',{type:'touchMove',touchPoints:[{...outside,id:1}]});
   assert.ok(await page.evaluate(()=>!!controls.drag),'over-pull outside canvas remains armed until release');
   await up(kind);assert.equal(await count(),1,'outside release fires exactly one arrow');
   if(verified){const pull=await page.evaluate(()=>lastVerifiedPull);assert.ok(pull.x>=0&&pull.x<=390&&pull.y>=0&&pull.y<=844);}
   results.push({weapon:'paladinbow',kind,verified,outsideRelease:true,passed:true});
  }
  // Real touch + real deterministic raven client, including a lost committed reply.
  await page.evaluate(async()=>{
   const {createVerifiedInputClient}=await import('/js/farm/verified-input-client.js');
   const {inputSnapshot,evaluateInputs}=await import('/js/farm/verified-combat.js');
   const {makeCombatSnapshot}=await import('/js/farm/combat-damage.js');
   clock=110000;shots=0;window.inputIds=[];window.inputAttempt=0;
   let server=inputSnapshot({...makeCombatSnapshot({paladinbow:1,kingbow:1,equippedBow:'paladinbow'},'raven','isolated'),id:'isolated',kind:'raven',health:50000,attacks:{melee:0,ranged:0},startedAt:100000,approachEndsAt:100000,deadline:220000});
   const receipts=new Map();window.realInput=createVerifiedInputClient(server,{now:()=>clock,request:async(p,id)=>{
    inputIds.push(id);inputAttempt++;
    if(inputAttempt===2)throw Object.assign(Error('pending receipt'),{code:'ops/recovery-pending'});
    if(receipts.has(id))return receipts.get(id);
    const out=evaluateInputs(server,{firstInputSeq:p.firstInputSeq,events:p.events,endAt:p.endAt},clock);server=out.battle;
    const r={...server,hits:out.hits};receipts.set(id,r);
    if(inputAttempt===1)throw Object.assign(Error('lost reply'),{code:'ops/timeout'});return r;
   }});
   start('paladinbow',true);
  });
  await down('touch');await move('touch');await up('touch');
  assert.equal(await page.evaluate(()=>realInput.pendingCount),1);
  await page.evaluate(async()=>{try{await realInput.flush();}catch{}try{await realInput.flush();}catch{}clock+=4000;await realInput.flush();});
  assert.equal(await page.evaluate(()=>new Set(inputIds).size),1,'lost reply keeps its original ID');
  await down('touch');await move('touch');await up('touch');
  assert.equal(await page.evaluate(()=>realInput.pendingCount),1,'real touch fires after recovery without switching bows');
  await page.evaluate(async()=>{await realInput.flush();});
  assert.equal(await page.evaluate(()=>realInput.confirmed.inputState.nextSeq),2);
  await page.evaluate(()=>{realInput.destroy();realInput=null;controls.destroy();});
  assert.deepEqual(errors,[]);
  console.log(JSON.stringify({passed:true,realPhaser:true,realMouseAndTouch:true,scenarios:results.length,results,productionRequests:0}));
 }finally{await browser?.close();await new Promise(resolve=>server.close(resolve));}
})().catch(error=>{console.error(error);process.exitCode=1;});
