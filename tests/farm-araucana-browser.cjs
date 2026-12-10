// Isolated Phaser asset/animation check; never loads Firebase or accesses live players.
const assert=require('node:assert/strict'),fs=require('node:fs'),{chromium}=require('playwright');
const base=process.env.FARM_BASE_URL||'http://127.0.0.1:8071';
(async()=>{const browser=await chromium.launch({executablePath:'/usr/bin/chromium',headless:true,args:['--no-sandbox']});try{
 const page=await browser.newPage({viewport:{width:390,height:640}}),errors=[];page.on('pageerror',e=>errors.push(e.message));
 await page.route('**/araucana-review.html',r=>r.fulfill({contentType:'text/html',body:'<!doctype html><meta charset="utf-8"><style>body{margin:0;background:#edf0d9}</style><div id="game"></div>'}));
 await page.goto(base+'/araucana-review.html');await page.addScriptTag({content:fs.readFileSync('/tmp/kids-phaser.js','utf8')});
 await page.evaluate(async()=>{
  const {registerPoultryAnimations,addPoultrySprite}=await import('/js/farm/poultry-art.js');
  window.__frames=[];window.__ready=false;
  class Preview extends Phaser.Scene{
   preload(){for(const breed of ['araucana','bresse'])this.load.atlas(breed,`assets/farm/${breed}-sheet.png`,`assets/farm/${breed}-sheet.json`);this.load.image('araucana_egg','assets/farm/araucana-egg.png');}
   create(){registerPoultryAnimations(this);this.add.rectangle(195,320,390,640,0xe6f0cd);this.add.text(25,30,'阿勞肯雞 · 素材與步態測試',{fontSize:'22px',color:'#523820'});
    this.add.text(25,90,'布雷斯雞                 阿勞肯雞',{fontSize:'16px',color:'#523820'});
    addPoultrySprite(this,{breed:'bresse'},100,170).play('bresse_idle');this.bird=addPoultrySprite(this,{breed:'araucana'},280,170).play('araucana_walk');
    this.tweens.add({targets:this.bird,x:230,duration:2000,yoyo:true,repeat:-1});
    this.add.image(195,300,'araucana_egg').setDisplaySize(74,74);this.add.text(40,390,'購買 8,000 · 賣回 4,000\n蛋價 160 · 每 6 小時產蛋',{fontSize:'18px',lineSpacing:12,color:'#523820'});
    window.__ready=true;
   }
   update(){if(this.bird)window.__frames.push(this.bird.frame.name);}
  }
  window.__game=new Phaser.Game({type:Phaser.CANVAS,width:390,height:640,parent:'game',audio:{noAudio:true},scene:Preview});
 });
 await page.waitForFunction(()=>window.__ready);await page.waitForTimeout(1400);
 const frames=await page.evaluate(()=>[...new Set(window.__frames)]);assert.equal(frames.length,8);
 assert.deepEqual(frames.map(Number).sort((a,b)=>a-b),[8,9,10,11,12,13,14,15]);
 assert.deepEqual(errors,[]);const target=process.env.FARM_SCREENSHOT||'/tmp/araucana-phaser-390.png';await page.screenshot({path:target});
 console.log(JSON.stringify({phaserPassed:true,walkFrames:frames,consoleErrors:errors,screenshot:target}));
 }finally{await browser.close();}})().catch(e=>{console.error(e);process.exit(1)});
