/** Shared raven motion and vulnerability. Only server-evaluated arrows can hit its core. */
export const RAVEN_RULES=Object.freeze({health:50000,durationMs:120000,arrivalMs:3000,rate:5,minLevel:3,coreRadius:19,moonstonePrice:1000});
export function ravenPose(battle,at){
 const immediate=battle.ravenRulesVersion>=2,elapsed=Math.max(0,at-battle.startedAt),phase2=battle.health<=battle.maxHealth/2;
 if(elapsed<RAVEN_RULES.arrivalMs){const t=elapsed/RAVEN_RULES.arrivalMs;return{x:205,y:90+110*(1-(1-t)**3),pose:'land',coreOpen:immediate,phase2:false,frame:Math.min(3,Math.floor(t*4))};}
 const t=(elapsed-RAVEN_RULES.arrivalMs)/1000,cycle=t%12;
 // Stable motion depends only on time; a health change cannot teleport the core.
 const angle=t*Math.PI/6,x=195+Math.sin(angle)*82,y=300-Math.cos(angle)*100;
 return{x,y,pose:cycle<3?'land':cycle<5?'expose':'fly',coreOpen:immediate||cycle>=3,phase2,frame:Math.floor(t*6)%4};
}
export function ravenCoreBody(battle,at){const p=ravenPose(battle,at);return{index:0,x:p.x,y:p.y-77,width:38,height:38,originY:.5,hitbox:[0,0,1,1],flip:false,pose:p.pose,coreOpen:p.coreOpen,visualX:p.x,visualY:p.y,phase2:p.phase2};}

// Only the actual raven has a body hit zone; visual phase-two decoys do not.
export function ravenBodies(battle,at){
 const core={...ravenCoreBody(battle,at),hitZone:'core'};
 if(!(battle.ravenRulesVersion>=3))return[core];
 return[core,{...core,index:1,width:210,height:180,coreOpen:true,hitZone:'body'}];
}
