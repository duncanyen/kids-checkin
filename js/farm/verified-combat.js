/** Version 1 deterministic input/physics protocol. Pure; no SDK, clocks, DOM or random(). */
import {ravenBodies} from './raven-core.js';
import {arrowPoint,launchVelocity,GRAVITY} from './archery-core.js';
import {aerialPatrolPoint} from './aerial-patrol.js';
import {hornetPosition} from './hornet-core.js';
import {moleCells,nextMoleCells} from './mole-rules.js';
import {hitResult,battleAttackAvailable} from './combat-damage.js';
export const INPUT_PROTOCOL=1;
export const INPUT_LIMITS=Object.freeze({batch:64,total:4096,physicsMs:10,maxLagMs:3000,futureMs:100,meleePerSecond:20,meleeBurst:4,bowIntervalMs:250,arrowLifetimeMs:2500,maxArrows:12});
export const ARENA=Object.freeze({width:390,height:844,scale:844/1280,offsetX:195-360*844/1280,coop:{x:195+10*844/1280,top:210*844/1280,bottom:435*844/1280,left:195-120*844/1280},garden:{left:195-215*844/1280,right:195+236*844/1280,top:900*844/1280,bottom:1194*844/1280},bow:{x:195,y:844*.76}});
const hitboxes={capybara:[.04,.04,.92,.92],wolf:[24/256,16/256,208/256,224/256],tiger:[24/256,16/256,208/256,224/256],gorilla:[12/314,12/314,290/314,290/314],mole:[12/314,12/314,290/314,290/314],cobra:[12/256,12/256,232/256,232/256],giant:[12/224,12/224,200/224,200/224]};
const sizes={capybara:208,wolf:192,tiger:192,dragon:176,eagle:160,hornet:104,gorilla:208,cobra:160,giant:208};
function fail(reason){const e=Error(reason);e.reason=reason;e.code='invalid-argument';throw e;}
function number(n){if(!Number.isFinite(n))fail('INPUT_NUMBER');return n;}
const lerp=(a,b,t)=>a+(b-a)*t,clamp=(n,a,b)=>Math.max(a,Math.min(b,n));
function hash(s){let h=2166136261;for(const c of s){h^=c.charCodeAt(0);h=Math.imul(h,16777619);}return h>>>0;}
function predatorArea(){const g=ARENA.garden,bottom=g.top-24,top=Math.min(bottom,ARENA.coop.bottom+90);return{left:Math.max(84,g.left+32),right:Math.min(306,g.right-32),y:lerp(top,bottom,.55)};}
function holes(seed,cycle){let cells=[];for(let i=0;i<=cycle;i++){let n=0;cells=nextMoleCells(cells,(min,max)=>min+hash(seed+'|'+i+'|'+n++)%(max-min+1));}return cells;}
function pausedTime(intervals,from,to){const rows=intervals.filter(r=>r.end>from&&r.start<to).map(r=>({start:Math.max(from,r.start),end:Math.min(to,r.end)})).sort((a,b)=>a.start-b.start);let total=0,end=from;for(const r of rows){total+=Math.max(0,r.end-Math.max(end,r.start));end=Math.max(end,r.end);}return total;}
export function monsterBodies(b,at,state=b.inputState){
 if(b.kind==='raven')return ravenBodies(b,at);
 const start=b.startedAt,elapsed=Math.max(0,at-start),arrival=b.approachEndsAt-start,t=Math.max(0,(at-b.approachEndsAt)/1000),kind=b.kind,a=ARENA,c=a.coop,g=a.garden,p=predatorArea();let x=c.x,y=c.bottom+10,flip=false,pose='idle';
 if(kind==='mole'){const cells=moleCells(g),indices=holes(b.damageSeed,Math.floor(elapsed/1400));return indices.map((n,index)=>{const cell=cells[n];return{index,cellId:n,x:cell.x,y:cell.y+cell.height*.45,width:cell.width*.95,height:cell.height*1.35,originY:1,hitbox:hitboxes.mole,flip:false,pose:elapsed%1400<800?'walk':b.deadline-at<10000?'angry':'idle'};});}
 if(kind==='wolf'||kind==='tiger'){
  const destination=kind==='wolf'?p.right:p.left,from=kind==='wolf'?486:-96;
  if(elapsed<5000)x=lerp(from,destination,elapsed/5000);else{const pauses=[...(state?.pauses||[])];if(b.inputRules.hasHens)for(let k=1;k<=Math.floor((elapsed-5000)/5000);k++)pauses.push({start:start+5000+k*5000,end:start+5000+k*5000+1000/3});const walk=Math.max(0,elapsed-5000-pausedTime(pauses,start+5000,at))/1000*90,span=p.right-p.left,phase=span?walk%(2*span):0;x=kind==='wolf'?p.right-(phase<=span?phase:2*span-phase):p.left+(phase<=span?phase:2*span-phase);flip=(kind==='wolf')===(phase<=span);}y=p.y;pose=elapsed<5000?'walk':b.inputRules.hasHens&&(elapsed-5000)%5000<1000/3&&elapsed>=10000?'attack':'walk';
 }else if(kind==='dragon'||kind==='eagle'){
  const dest={x:c.x+75,y:c.top+70};if(elapsed<arrival){const q=1-(1-clamp(elapsed/arrival,0,1))**3;x=lerp(335,dest.x,q);y=lerp(704,dest.y,q);}else{const q=aerialPatrolPoint(t,c.x,c.top);x=q.x;y=q.y;flip=kind==='dragon'?!q.flipX:q.flipX;pose=q.dive&&kind==='eagle'?'dive':'fly';}if(elapsed<arrival)pose='fly';
 }else if(kind==='hornet'){const q=hornetPosition(elapsed,{coop:c,view:{left:0,top:0,width:390,height:844},hen:b.inputRules.henTarget});x=q.x;y=q.y;pose=q.phase==='dive'?'attack':'fly';}
 else if(kind==='gorilla'){const q=1-(1-clamp(elapsed/arrival,0,1))**3;x=lerp(94,Math.max(94,c.left-22),q);y=lerp(704,c.bottom+10,q);pose=elapsed<arrival?'run':'attack';}
 else if(kind==='capybara'){const speed=b.capybaraMotionVersion===2?3:1,walkTime=t*speed,center=(p.left+p.right)/2;if(elapsed<arrival){x=lerp(470,center,elapsed/arrival);y=p.y;flip=true;pose='run';}else{const phase=walkTime%5;x=center+Math.sin(walkTime*1.05)*(p.right-p.left)/2;y=p.y+(phase>=4?Math.sin((phase-4)*Math.PI)*65:0);flip=Math.cos(walkTime*1.05)<0;pose=phase>=4?'attack':'run';}}
 else if(kind==='cobra'){const center=(p.left+p.right)/2;if(elapsed<arrival){x=lerp(470,center,elapsed/arrival);y=p.y;}else{x=center+Math.sin(t*1.05)*(p.right-p.left)/2;const phase=t%5;y=p.y+(phase>=4?Math.sin((phase-4)*Math.PI)*65:0);pose=phase>=4?(Math.floor(t/5)%2?'sweep':'poison'):Math.cos(t*1.05)<0?'back':'walk';}if(elapsed<arrival)pose='walk';}
 else if(kind==='giant'){const area={x:(g.left+g.right)/2,y:(c.bottom+g.top)/2,r:Math.min(55,(g.right-g.left)/4)};if(elapsed<arrival){x=lerp(500,area.x,elapsed/arrival);y=lerp(110,area.y,elapsed/arrival);}else{const phase=t%8;x=area.x+Math.sin(t*.8)*area.r+(phase>=7.3?Math.sin((phase-7.3)/.7*Math.PI)*18:0);y=area.y;flip=Math.cos(t*.8)<0;pose=phase<4?'walk':phase>=4.8&&phase<5.8?'smash':phase>=6.3&&phase<7.3?'throw':'idle';}if(elapsed<arrival)pose='walk';}
 else fail('MONSTER_MODEL_UNKNOWN');
 return[{index:0,x,y,width:sizes[kind],height:sizes[kind],originY:kind==='hornet'?.5:.875,hitbox:hitboxes[kind]||[.05,.05,.9,.9],flip,pose}];
}
export function bodyOnScreen(body){const left=body.x-body.width/2,top=body.y-body.height*body.originY;return left<ARENA.width&&left+body.width>0&&top<ARENA.height&&top+body.height>0;}
export function tapContains(body,p){const left=body.x-body.width/2,top=body.y-body.height*body.originY;const [x,y,w,h]=body.hitbox;return p.x>=left+body.width*x&&p.x<=left+body.width*(x+w)&&p.y>=top+body.height*y&&p.y<=top+body.height*(y+h);}
export function arrowCollision(from,to,oldBody,body){if(body.cellId!==undefined&&oldBody.cellId!==body.cellId)oldBody=body;if(body.coreOpen===false)return false;const rx=body.width*(body.coreOpen===undefined?.36:.5),ry=body.height*(body.coreOpen===undefined?.36:.5),cx=body.x,cy=body.y+body.height*(.5-body.originY),oldCy=oldBody.y+oldBody.height*(.5-oldBody.originY),ax=(from.x-oldBody.x)/rx,ay=(from.y-oldCy)/ry,dx=(to.x-body.x)/rx-ax,dy=(to.y-cy)/ry-ay,t=clamp(-(ax*dx+ay*dy)/(dx*dx+dy*dy||1),0,1);return(ax+dx*t)**2+(ay+dy*t)**2<=1;}
export function inputSnapshot(b,hasHens=false){return{...b,inputProtocol:1,inputRules:{version:1,limits:{...INPUT_LIMITS},arenaVersion:1,hasHens:!!hasHens,henTarget:{x:ARENA.coop.x,y:predatorArea().y}},inputState:{nextSeq:0,upToAt:b.startedAt,simAt:b.startedAt,lastInputAt:b.startedAt,nextBowAt:b.startedAt,meleeAt:b.startedAt,meleeTokens:4,arrows:[],pauses:[]}};}
// Historical completion uses the same physics and rate checks, never client damage.
export const COMPLETION_GRACE_MS=30*60*1000;
export function evaluateInputs(b,p,serverNow){return evaluateCore(b,p,serverNow,false);}
export function evaluateCompletedInputs(b,p,serverNow){
 if(b.completionProtocol!==1)fail('COMPLETION_PROTOCOL');
 if(!Number.isFinite(serverNow)||serverNow>b.deadline+COMPLETION_GRACE_MS)fail('COMPLETION_EXPIRED');
 return evaluateCore(b,p,serverNow,true);
}
function evaluateCore(b,p,serverNow,completed){
 if(b.inputProtocol!==1||b.inputRules?.version!==1||b.inputRules.arenaVersion!==1)fail('INPUT_PROTOCOL');
 if(!p||Object.keys(p).some(k=>!['firstInputSeq','events','endAt'].includes(k))||!Number.isInteger(p.firstInputSeq)||p.firstInputSeq!==b.inputState.nextSeq||!Array.isArray(p.events)||p.events.length>(completed?INPUT_LIMITS.total:INPUT_LIMITS.batch))fail('INPUT_SEQUENCE');
 const endAt=number(p.endAt),limits=b.inputRules.limits;if(JSON.stringify(limits)!==JSON.stringify(INPUT_LIMITS))fail('INPUT_RULES');
 if(endAt<b.inputState.upToAt||endAt>number(serverNow)+limits.futureMs||!completed&&serverNow-endAt>limits.maxLagMs||endAt>=b.deadline)fail('INPUT_TIME_WINDOW');
 const next=structuredClone(b),s=next.inputState,hits=[];next.attacks={...b.attacks};next.chainState=b.chainState||{mode:null,critical:false,streak:0};
 const hit=(mode,at,body)=>{if(!next.baseDamage[mode])fail('INPUT_WEAPON');if(next.health<=0)return;let r=hitResult(next,mode,next.attacks[mode]||0,undefined,undefined,next.chainState);if(next.kind==='raven'&&next.ravenRulesVersion>=3){r={...r,damage:body.hitZone==='body'?Math.max(1,Math.floor(r.damage/3)):r.damage,hitZone:body.hitZone};}next.attacks[mode]=(next.attacks[mode]||0)+1;next.actionCount=next.attacks.melee+next.attacks.ranged;next.health=Math.max(0,next.health-r.damage);next.chainState=next.damageVersion===5?{mode,critical:r.critical,streak:r.streak}:{mode:null,critical:false,streak:0};next.lastAttackAt=at;hits.push({mode,at,body:body.index,hitIndex:next.attacks[mode]-1,healthAfter:next.health,...r});if(['wolf','tiger'].includes(next.kind)){const last=s.pauses.at(-1);if(last&&last.end>=at)last.end=Math.max(last.end,at+500);else s.pauses.push({start:at,end:at+500});}if(next.health===0)next.chainState={mode:null,critical:false,streak:0};};
 const advance=to=>{if(!s.arrows.length){s.simAt=b.startedAt+Math.floor((to-b.startedAt)/limits.physicsMs)*limits.physicsMs;s.upToAt=to;return;}while(s.simAt+limits.physicsMs<=to){const at=s.simAt+limits.physicsMs,bodyNow=monsterBodies(next,at,s),bodyBefore=monsterBodies(next,s.simAt,s);s.arrows=s.arrows.filter(a=>{const last=Math.max(s.simAt,a.at),time=Math.min(at,a.at+limits.arrowLifetimeMs);if(time<last)return true;const from=arrowPoint(a.origin,a.velocity,(last-a.at)/1000),point=arrowPoint(a.origin,a.velocity,(time-a.at)/1000);if(next.health>0&&battleAttackAvailable(next,at)){
 const collisions=bodyNow.map((body,i)=>bodyOnScreen(body)&&arrowCollision(from,point,bodyBefore[i],body));
 if(next.kind==='raven'&&next.ravenRulesVersion>=3){
  if(collisions[0]){hit('ranged',at,bodyNow[0]);return false;}
  // Defer a peripheral contact until the arrow exits, so a later core hit wins.
  if(collisions[1])a.ravenBodyContact=true;
  if(a.ravenBodyContact&&(!collisions[1]||at>=a.at+limits.arrowLifetimeMs||at+limits.physicsMs>=next.deadline-1)){hit('ranged',at,bodyNow[1]);return false;}
 }else if(collisions.some(Boolean)){hit('ranged',at,bodyNow[collisions.findIndex(Boolean)]);return false;}
 }return at<a.at+limits.arrowLifetimeMs;});s.simAt=at;}s.upToAt=to;};
 for(const e of p.events){if(!e||e.seq!==s.nextSeq||!Number.isInteger(e.seq)||e.seq>=limits.total)fail('INPUT_EVENT_SEQUENCE');const at=number(e.at);if(at<s.lastInputAt||at<b.inputState.upToAt||at>endAt||!completed&&serverNow-at>limits.maxLagMs||!battleAttackAvailable(next,at))fail('INPUT_EVENT_TIME');advance(at);if(next.health<=0)fail('INPUT_AFTER_VICTORY');
  if(e.type==='tap'){if(Object.keys(e).some(k=>!['type','seq','at','x','y'].includes(k)))fail('INPUT_TAP_FIELDS');const x=number(e.x),y=number(e.y);if(x<0||x>390||y<0||y>844||!next.baseDamage.melee)fail('INPUT_TAP_POINT');s.meleeTokens=Math.min(limits.meleeBurst,s.meleeTokens+(at-s.meleeAt)/1000*limits.meleePerSecond);s.meleeAt=at;if(s.meleeTokens<1-1e-8)fail('INPUT_MELEE_RATE');s.meleeTokens-=1;const body=monsterBodies(next,at,s).find(body=>bodyOnScreen(body)&&tapContains(body,{x,y}));if(body)hit('melee',at,body);
  }else if(e.type==='shoot'){if(Object.keys(e).some(k=>!['type','seq','at','origin','pull'].includes(k))||!next.baseDamage.ranged)fail('INPUT_SHOOT_FIELDS');for(const v of [e.origin,e.pull])if(!v||Object.keys(v).sort().join(',')!=='x,y')fail('INPUT_SHOOT_POINT');if(Math.hypot(number(e.origin.x)-ARENA.bow.x,number(e.origin.y)-ARENA.bow.y)>.001||number(e.pull.x)<0||e.pull.x>390||number(e.pull.y)<0||e.pull.y>844)fail('INPUT_SHOOT_ORIGIN');if(at<s.nextBowAt||s.arrows.length>=limits.maxArrows)fail('INPUT_BOW_RATE');const velocity=launchVelocity(e.origin,e.pull);if(!velocity)fail('INPUT_SHORT_PULL');s.nextBowAt=at+limits.bowIntervalMs;s.arrows.push({id:e.seq,at,origin:{...e.origin},velocity});
  }else if(e.type==='switch'){if(Object.keys(e).some(k=>!['type','seq','at','mode'].includes(k))||!['melee','ranged'].includes(e.mode)||e.mode==='ranged'&&!next.weapons.ranged)fail('INPUT_SWITCH');next.chainState={mode:e.mode,critical:false,streak:0};}
  else fail('INPUT_TYPE');s.nextSeq++;s.lastInputAt=at;
 }
 advance(endAt);return{battle:next,hits,damage:b.health-next.health};
}
export function tapPoint(b,at,index=0){const body=monsterBodies(b,at)[index];return{x:body.x,y:body.y+body.height*(.5-body.originY)};}
