import {BossEncounter} from './dragon.js';
import {settleBackendBattle,farmNow,verifiedInputFor} from './backend-client.js';
import {arenaProjection} from './verified-combat-view.js';
import {ravenPose,RAVEN_RULES} from './raven-core.js';
import {onSceneExit} from './scene-cleanup.js';
export function registerRavenAnimations(scene){
 if(!scene.textures.exists('raven'))return;
 for(const [action,start,repeat]of[['land',0,0],['fly',8,-1],['turn',12,-1],['expose',16,0],['phase2',20,0],['hit',28,0],['dead',32,0]])
  if(!scene.anims.exists('raven_'+action))scene.anims.create({key:'raven_'+action,frames:Array.from({length:4},(_,n)=>({key:'raven',frame:String(start+n)})),frameRate:action==='dead'?5:8,repeat});
}
export class RavenEncounter extends BossEncounter{
 constructor(scene){
  super(scene,{key:'raven',flying:true,name:'蝕月鴉王',size:220,frameSize:256,config:{health:RAVEN_RULES.health,flightMs:3000,durationMs:RAVEN_RULES.durationMs},travel:'land',attack:'fly',attackPhase:'circle',reward:'鴉王寶箱',settle:id=>settleBackendBattle(id),lossText:'蝕月鴉王飛離了村落。',destination:()=>({x:205,y:200})});
  this.shadow=scene.add.sprite(195,400,'raven','4').setDisplaySize(190,90).setAlpha(.35).setDepth(20);
  this.clones=[-1,1].map(()=>scene.add.sprite(0,0,'raven','25').setDisplaySize(175,175).setAlpha(.32).setDepth(24).setVisible(false));
  this.core=scene.add.graphics().setDepth(29);this.phaseLabel=scene.add.text(195,140,'',{fontSize:'13px',color:'#fff1b6',backgroundColor:'#36263f',padding:{x:9,y:5}}).setOrigin(.5).setDepth(35);
  this.motion=()=>this.updateRaven();scene.events.on('postupdate',this.motion);onSceneExit(scene,()=>this.destroy());this.updateRaven();
 }
 startFire(){if(this.destroyed||this.result)return;this.phase='circle';this.flight.stop();}
 updateRaven(){
  if(this.destroyed||this.result)return;
  this.flight.stop();const current=verifiedInputFor(this.battle)?.current||this.battle,at=Math.min(farmNow(),this.battle.deadline-1),p=ravenPose(current,at),projection=arenaProjection(this.scene),point=projection.to(p),corePoint=projection.to({x:p.x,y:p.y-77});
  this.sprite.setPosition(point.x,point.y).setDisplaySize(220*projection.sx,220*projection.sy);
  if(!(this.sprite.anims.currentAnim?.key==='raven_hit'&&this.sprite.anims.isPlaying)){
   const offset=p.pose==='land'?0:p.pose==='expose'?16:8;
   this.sprite.stop().setFrame(String(offset+p.frame));
  }
  this.sprite.setTint(p.phase2?0xffc3b4:0xffffff);
  const shadow=projection.to({x:p.x,y:420});this.shadow.setPosition(shadow.x,shadow.y).setFrame(String(4+p.frame)).setScale(.7*projection.sx,.35*projection.sy);
  this.clones.forEach((clone,i)=>{const q=projection.to({x:195+Math.sin((at-this.battle.startedAt)/1000*.7+(i?2:-2))*120,y:340+Math.cos((at-this.battle.startedAt)/1000*.7)*45});clone.setVisible(p.phase2).setPosition(q.x,q.y).setFrame(String(i?26:25));});
  this.core.clear();if(p.coreOpen)this.core.lineStyle(2,0xffdf83,.7+.2*Math.sin(at/140)).strokeCircle(corePoint.x,corePoint.y,19*projection.sx);
  this.healthHUD.root.setPosition(195,116).setScale(2.4,2);
  this.phaseLabel.setText(p.coreOpen?(p.phase2?'蝕月鴉王・破冠｜瞄準發光核心':'蝕月鴉王｜僅弓箭可傷害月之核心'):'核心遮蔽中，準備瞄準');
 }
 resolve(outcome){this.core?.clear();this.phaseLabel?.setVisible(false);this.clones?.forEach(c=>c.setVisible(false));super.resolve(outcome);}
 destroy(){if(this.destroyed)return;this.scene.events.off('postupdate',this.motion);this.shadow?.destroy();this.core?.destroy();this.phaseLabel?.destroy();this.clones?.forEach(c=>c.destroy());super.destroy();}
}
