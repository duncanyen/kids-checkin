// Display-only routine; server interception remains active during rest.
export const MASTIFF_ROUTINE=Object.freeze({patrolMs:60000,restMs:20000,walkFrameRate:6});
export function createMastiffRoutine(now){let startedAt=now,pausedAt=null,restStarted=null,restUntil=null,returning=false;return{
 phase(time){
  if(pausedAt!==null)return{kind:'guard'};
  if(restUntil!==null){if(time<restUntil)return{kind:'rest',elapsed:Math.max(0,time-restStarted),remaining:restUntil-time};restStarted=null;restUntil=null;returning=false;startedAt=time;}
  const elapsed=Math.max(0,time-startedAt);if(returning||elapsed>=MASTIFF_ROUTINE.patrolMs){returning=true;return{kind:'return'};}return{kind:'walk',elapsed,progress:elapsed/MASTIFF_ROUTINE.patrolMs};
 },
 arriveHome(time){if(returning&&restUntil===null){restStarted=time;restUntil=time+MASTIFF_ROUTINE.restMs;}},
 pause(time){if(pausedAt===null)pausedAt=time;},resume(time){if(pausedAt!==null){const duration=Math.max(0,time-pausedAt);startedAt+=duration;if(restUntil!==null){restStarted+=duration;restUntil+=duration;}pausedAt=null;}}
};}
/** Shared with the Great Pyrenees: patrol the coop-front strip, then return to the same home anchor. */
export function calmGuardDestination(area,home,random=Math.random){return{x:Math.max(area.left,Math.min(area.right,area.left+random()*(area.right-area.left))),y:home.y};}
// Optical display calibration: make the mastiff's visible body larger, keeping the same foot anchor.
export const MASTIFF_DISPLAY_SIZE=128;
const sessions=new WeakMap();
export function mastiffRoutineFor(game,id,now){if(!sessions.has(game))sessions.set(game,new Map());const leases=sessions.get(game);if(!leases.has(id))leases.set(id,createMastiffRoutine(now));return leases.get(id);}
export function forgetMastiffRoutine(game,id){sessions.get(game)?.delete(id);}
