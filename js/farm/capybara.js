import {BossEncounter} from './dragon.js';
import {predatorPatrolArea} from './predators.js';
import {farmView} from './viewport.js';
import {settleBackendBattle} from './backend-client.js';
export const CAPYBARA_CONFIG=Object.freeze({health:70000,durationMs:40000,flightMs:1667,coinPenalty:0});
export function registerCapybaraAnimations(scene){
 if(!scene.textures.exists('capybara'))return;
 for(const [action,row,repeat]of [['run',0,-1],['attack',1,-1],['hit',2,0],['dead',3,0]]){
  if(!scene.anims.exists('capybara_'+action))scene.anims.create({key:'capybara_'+action,frames:scene.anims.generateFrameNumbers('capybara',{start:row*4,end:row*4+3}),frameRate:action==='run'?24:action==='hit'?12:action==='dead'?6:8,repeat});
 }
}
export class CapybaraEncounter extends BossEncounter{
 constructor(scene){const area=predatorPatrolArea(scene),view=farmView(scene);super(scene,{key:'capybara',name:'暴走水豚王',config:CAPYBARA_CONFIG,size:208,frameSize:320,spawnPoint:()=>({x:view.left+view.width+80,y:area.y}),destination:()=>({x:(area.left+area.right)/2,y:area.y}),approachEase:'Linear',spawnFlipX:true,escapeRise:0,travel:'run',attack:'attack',attackPhase:'attack',movingLabel:'水豚走向雞舍中',attackLabel:'跺地威嚇中',reward:'水豚橘',salePrice:1000,settle:id=>settleBackendBattle(id)});}
}
