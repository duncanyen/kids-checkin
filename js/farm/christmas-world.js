import {CHRISTMAS_DECORATIONS as DECOR,christmasPlacedItems,christmasDecorationAnchor} from './christmas-core.js';
import {getFarmMapLayout} from './scenery.js';
import {onSceneExit} from './scene-cleanup.js';
export function christmasCoordinates(scene,anchor){
 const map=getFarmMapLayout(scene),p=map.point(anchor.x,anchor.y),canvas=scene.game.canvas.getBoundingClientRect(),camera=scene.cameras.main;
 const screen=camera.matrix.transformPoint(p.x,p.y),cos=Math.cos(camera.rotation),sin=Math.sin(camera.rotation),sx=(camera.scrollX*cos-camera.scrollY*sin)*camera.zoomX,sy=(camera.scrollX*sin+camera.scrollY*cos)*camera.zoomY;
 return{x:canvas.left+(screen.x-sx)*canvas.width/scene.scale.width,y:canvas.top+(screen.y-sy)*canvas.height/scene.scale.height,width:(anchor.width||110)*map.scale*camera.zoomX*canvas.width/scene.scale.width,height:(anchor.width||110)*4/3*map.scale*camera.zoomY*canvas.height/scene.scale.height};
}
export function christmasPlacementFromScreen(scene,x,y){
 const canvas=scene.game.canvas.getBoundingClientRect(),camera=scene.cameras.main;
 const p=camera.getWorldPoint((x-canvas.left)*scene.scale.width/canvas.width,(y-canvas.top)*scene.scale.height/canvas.height),ref=getFarmMapLayout(scene).reference(p.x,p.y);
 return{x:Math.max(0,Math.min(1,ref.x/720)),y:Math.max(0,Math.min(1,ref.y/1280))};
}
/** Reads existing farm snapshots only; dragging is a local preview, with no database traffic. */
export function mountChristmasDecorations(scene){
 let alive=true,lastValue=null,lastJSON='',sprites=[],generation=0,editing=null;
 const farm=()=>scene.sys.settings.key==='VisitScene'?scene.targetFarmData:scene.registry.get('myFarmData');
 const clear=()=>{for(const s of sprites)s.destroy();sprites=[];};
 const visibility=()=>{for(const s of sprites){const id=s.getData('christmasDecorationId');s.setVisible(id!==editing&&!(editing&&DECOR[editing]?.kind&&DECOR[editing].kind===DECOR[id]?.kind));}};
 const preview=id=>{editing=id;visibility();};
 const paint=async(force=false)=>{
  const value=farm()?.seasonalDecorations;if(!force&&value===lastValue)return;lastValue=value;const json=JSON.stringify(value||{});if(!force&&json===lastJSON)return;lastJSON=json;const token=++generation;clear();const rows=Object.entries(christmasPlacedItems(value));if(!rows.length)return;
  try{if(!scene.textures.exists('christmas_decorations')){const {ensureAssets}=await import('./assets.js');await ensureAssets(scene,['christmas_decorations']);}}catch{return;}if(!alive||token!==generation)return;
  const map=getFarmMapLayout(scene);for(const [id,placement]of rows){const a=christmasDecorationAnchor(id,placement),p=map.point(a.x,a.y),width=a.width*map.scale;
   const image=scene.add.image(p.x,p.y,'christmas_decorations',id).setOrigin(.5,.94).setDisplaySize(width,width*4/3).setDepth(2).setData('christmasDecorationId',id);sprites.push(image);
  }visibility();
 };
 const update=()=>{void paint();},resize=()=>{void paint(true);};scene.events.on('update',update);scene.events.on('farm-viewport-resize',resize);scene.events.on('farm-theme-change',resize);scene.events.on('christmas-placement-preview',preview);scene.registry.events.on('changedata-myFarmData',update);void paint(true);
 onSceneExit(scene,()=>{alive=false;generation++;clear();scene.events.off('update',update);scene.events.off('farm-viewport-resize',resize);scene.events.off('farm-theme-change',resize);scene.events.off('christmas-placement-preview',preview);scene.registry.events.off('changedata-myFarmData',update);});return{refresh:resize,destroy:clear};
}
