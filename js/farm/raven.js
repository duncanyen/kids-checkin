import {BossEncounter} from './dragon.js';
import {settleBackendBattle,farmNow,verifiedInputFor} from './backend-client.js';
import {arenaProjection} from './verified-combat-view.js';
import {ravenPose,RAVEN_RULES} from './raven-core.js';
import {onSceneExit} from './scene-cleanup.js';
export function registerRavenAnimations(scene){
 if(!scene.textures.exists('raven'))return;
 for(const [action,start,repeat]of[['land',4,0],['fly',0,-1],['turn',0,-1],['expose',4,0],['phase2',0,-1],['hit',8,0],['dead',12,0]])
  if(!scene.anims.exists('raven_'+action))scene.anims.create({key:'raven_'+action,frames:Array.from({length:4},(_,n)=>({key:'raven',frame:String(start+n)})),frameRate:action==='dead'?5:8,repeat});
}
export class RavenEncounter extends BossEncounter{
 constructor(scene){
  super(scene,{key:'raven',flying:true,name:'蝕月烏鴉',size:220,frameSize:256,config:{health:RAVEN_RULES.health,flightMs:0,durationMs:RAVEN_RULES.durationMs},travel:'land',attack:'fly',attackPhase:'circle',reward:'蝕月烏鴉寶箱',settle:id=>settleBackendBattle(id),lossText:'蝕月烏鴉飛離了村落。',destination:()=>({x:205,y:200})});
  this.core=scene.add.graphics().setDepth(29);
  this.motion=()=>this.updateRaven();scene.events.on('postupdate',this.motion);onSceneExit(scene,()=>this.destroy());this.updateRaven();
 }
 startFire(){if(this.destroyed||this.result)return;this.phase='circle';this.flight.stop();}
 updateRaven(){
  if(this.destroyed||this.result)return;
  this.flight.stop();const current=verifiedInputFor(this.battle)?.current||this.battle,at=Math.min(farmNow(),this.battle.deadline-1),p=ravenPose(current,at),projection=arenaProjection(this.scene),point=projection.to(p),corePoint=projection.to({x:p.x,y:p.y-77});
  this.sprite.setPosition(point.x,point.y).setDisplaySize(220*projection.sx,220*projection.sy);
  if(!(this.sprite.anims.currentAnim?.key==='raven_hit'&&this.sprite.anims.isPlaying)){
   const offset=p.pose==='land'?4:p.pose==='expose'?4:0;
   this.sprite.stop().setFrame(String(offset+p.frame));
  }
  this.sprite.setTint(p.phase2?0xffc3b4:0xffffff);
  this.core.clear();if(p.coreOpen)this.core.lineStyle(2,0xffdf83,.7+.2*Math.sin(at/140)).strokeCircle(corePoint.x,corePoint.y,19*projection.sx);
  this.healthHUD.layout();
 }
 resolve(outcome){this.core?.clear();super.resolve(outcome);}
 destroy(){if(this.destroyed)return;this.scene.events.off('postupdate',this.motion);this.core?.destroy();super.destroy();}
}
