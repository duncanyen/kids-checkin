import {onSceneExit} from './scene-cleanup.js';
/** Give scene entry/network/first paint priority over optional result-dialog art. */
export function warmOptionalSceneUI(scene,prepare,{delay=3000}={}){
 let timer=0,idle=0,closed=false;
 const active=()=>!closed&&scene.sys.isActive();
 const run=()=>{idle=0;if(!active())return;if(!scene.entryChecked||scene.checkingEntry||scene.visitEncounterPending||document.hidden){timer=setTimeout(schedule,500);return;}Promise.resolve().then(prepare).catch(()=>{});};
 const schedule=()=>{timer=0;if(!active())return;if(globalThis.requestIdleCallback)idle=requestIdleCallback(run,{timeout:2000});else timer=setTimeout(run,0);};
 timer=setTimeout(schedule,delay);
 onSceneExit(scene,()=>{closed=true;clearTimeout(timer);if(idle)globalThis.cancelIdleCallback?.(idle);});
}
