// Real entry/main and Phaser sound manager; scenes and Firebase-dependent UI are isolated.
const assert=require('node:assert/strict'),fs=require('node:fs'),{chromium}=require('playwright');
const base=process.env.FARM_BASE_URL||'http://127.0.0.1:8032';
(async()=>{const browser=await chromium.launch({executablePath:'/usr/bin/chromium',args:['--no-sandbox','--autoplay-policy=user-gesture-required']});try{
 async function setup({enabled=false,failure='resume'}={}){
  const context=await browser.newContext({viewport:{width:390,height:844}}),page=await context.newPage(),alerts=[];page.on('dialog',async d=>{alerts.push(d.message());await d.dismiss();});
  await context.addInitScript(failure=>{window.__audioCreates=0;window.__audioResumes=0;const Native=window.AudioContext||window.webkitAudioContext;class FailingAudioContext extends Native{constructor(...args){window.__audioCreates++;if(failure==='constructor')throw new DOMException('Failed to start the audio device','InvalidStateError');super(...args);Object.defineProperty(this,'state',{get:()=> 'suspended'});}resume(){window.__audioResumes++;return Promise.reject(new DOMException('Failed to start the audio device','InvalidStateError'));}}window.AudioContext=FailingAudioContext;window.webkitAudioContext=FailingAudioContext;},failure);
  await context.route('https://cdn.jsdelivr.net/**',r=>r.fulfill({contentType:'text/javascript',body:fs.readFileSync('/tmp/kids-phaser.js','utf8')}));
  const sceneNames=['BootScene','MyFarmScene','LobbyScene','VisitScene','ShopScene','WarehouseScene'];for(const name of sceneNames)await context.route('**/js/farm/'+name+'.js',r=>r.fulfill({contentType:'text/javascript',body:`export default class extends Phaser.Scene {constructor(){super({key:'${name}'});}create(){window.__audioReady=true;}}`}));
  await context.route('**/js/farm/assets.js',r=>r.fulfill({contentType:'text/javascript',body:"export class FarmAssetScene extends Phaser.Scene{constructor(){super({key:'FarmAssetScene'});}}"}));
  for(const [file,name]of [['ranking-ui','mountFarmRankings'],['mail-ui','mountFarmMail'],['daily-ui','mountFarmDaily'],['hud-ui','mountFarmHud']])await context.route('**/js/farm/'+file+'.js',r=>r.fulfill({contentType:'text/javascript',body:`export function ${name}(){return {};}`}));
  await context.route('**/js/farm/constants.js',r=>r.fulfill({contentType:'text/javascript',body:"export const CURRENT_GROUP_ID='isolated',CURRENT_ACCOUNT_ID='isolated';"}));
  await context.route('**/js/farm/backend-client.js',r=>r.fulfill({contentType:'text/javascript',body:'export const hasPendingBackendBattle=()=>false;'}));
  await context.route('**/js/farm/public-art-cache.js',r=>r.fulfill({contentType:'text/javascript',body:'export const prepareFarmArtCache=()=>Promise.resolve(),artCacheStartup=async()=>{};'}));
  await context.route('**/js/farm/main.js',async r=>{const response=await r.fetch();let body=(await response.text()).replace('const game =','const game = window.__audioGame =');if(enabled){assert.ok(body.includes('audio: { noAudio: true }'));body=body.replace('audio: { noAudio: true }','audio: { noAudio: false }');}await r.fulfill({response,body});});
  await page.goto(base+'/farmgame.html');await page.waitForFunction(()=>window.__audioReady&&window.__audioGame?.sound);
  return{page,context,alerts};
 }
 // Negative control: reproduce real Phaser resume rejection with the prior default sound configuration.
 const before=await setup({enabled:true});await before.page.evaluate(()=>{__audioGame.sound.locked=false;__audioGame.sound.onFocus();});await before.page.waitForFunction(()=>document.querySelector('#farm-startup-error-details'));await before.page.waitForTimeout(50);assert.ok(before.alerts.some(s=>s.includes('Failed to start the audio device')&&s.includes('InvalidStateError')&&s.includes('代碼：11')&&s.includes('unhandledrejection')));assert.ok(await before.page.evaluate(()=>__audioCreates>0&&__audioResumes>0));await before.context.close();
 for(const failure of ['constructor','resume']){
  const f=await setup({failure});await f.page.mouse.click(80,80);await f.page.waitForTimeout(150);
  const state=await f.page.evaluate(()=>({creates:__audioCreates,resumes:__audioResumes,noAudio:__audioGame.sound instanceof Phaser.Sound.NoAudioSoundManager,ready:__audioReady,version:Phaser.VERSION}));assert.equal(state.creates,0);assert.equal(state.resumes,0);assert.equal(state.noAudio,true);assert.equal(state.ready,true);assert.equal(f.alerts.length,0);assert.equal(await f.page.locator('#farm-startup-error-details').count(),0);
  if(failure==='resume'){await f.page.evaluate(()=>{void Promise.reject(new Error('isolated non-audio startup failure'));});await f.page.waitForFunction(()=>document.querySelector('#farm-startup-error-details'));await f.page.waitForTimeout(50);assert.ok(f.alerts.some(s=>s.includes('isolated non-audio startup failure')),'unrelated startup errors remain visible');}
  await f.context.close();
 }
 console.log('PASS: prior Phaser audio resume rejection reproduced; noAudio prevents constructor/resume on unavailable devices; unrelated errors remain diagnosed');
 }finally{await browser.close();}})().catch(error=>{console.error(error);process.exitCode=1;});
