import {ArcheryControls} from './archery.js';
import {battleHit} from './combat-feedback.js';
import {onSceneExit} from './scene-cleanup.js';
/** Adapts the two original sprite-based ground fights to the common weapon selector. */
export function predatorArchery(scene,kind,battle,hud){
 const sprite=scene[kind],adapter={scene,spec:{key:kind,name:kind==='wolf'?'大野狼':'老虎',archery:true},battle,sprite,
 get result(){return !sprite.active||sprite.getData('resolved')?'resolved':null;},
 arrowHit(weapon){if(this.result)return;const damage=battleHit(scene,battle,'ranged',weapon);if(!damage)return;scene[kind+'HitCount']+=damage;hud.damage(damage,sprite);hud.setHealth(Math.max(0,battle.maxHealth-scene[kind+'HitCount']));sprite.play(kind+'_hit');if(scene[kind+'HitCount']>=battle.maxHealth)scene[kind==='wolf'?'defeatWolf':'defeatTiger']();}};
 const controls=new ArcheryControls(adapter);onSceneExit(scene,()=>controls.destroy());return controls;
}
