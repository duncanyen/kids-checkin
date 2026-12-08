/** Foreground operational analytics. No timers or game dependencies. */
export const IDLE_MS=180000,HEARTBEAT_MS=60000,WINDOW_MS=90000;
const union=rows=>{const out=[];for(const [a,b]of rows){if(b<=a)continue;const last=out.at(-1);if(last&&a<=last[1])last[1]=Math.max(last[1],b);else out.push([a,b]);}return out;};
export function createPlaytimeClock({now=()=>performance.now(),visible=true}={}){
 const origin=now();let last=0,lastInput=0,foreground=[],active=[],shown=visible,focused=visible;
 const elapsed=()=>Math.max(last,Math.floor(now()-origin));
 function sample(){const at=elapsed();if(shown){foreground=union([...foreground,[last,at]]);if(focused)active=union([...active,[last,Math.min(at,lastInput+IDLE_MS)]]);}last=at;return at;}
 function activity(){sample();if(shown){focused=true;lastInput=last;}}
 function visibility(value){sample();shown=value;if(!shown)focused=false;}
 function packet(){const end=sample(),start=Math.max(0,end-WINDOW_MS),clip=rows=>union(rows.map(([a,b])=>[Math.max(a,start),Math.min(b,end)]));foreground=clip(foreground).slice(-64);active=union(clip(active).flatMap(([a,b])=>foreground.map(([x,y])=>[Math.max(a,x),Math.min(b,y)]).filter(([a,b])=>b>a))).slice(-64);return{elapsedMs:end,lastInputMs:lastInput,foreground:foreground.map(r=>[...r]),active:active.map(r=>[...r]),state:!shown?'background':focused&&end-lastInput<IDLE_MS?'active':'idle'};}
 function acknowledge(at){foreground=foreground.map(([a,b])=>[Math.max(a,at),b]).filter(([a,b])=>b>a);active=active.map(([a,b])=>[Math.max(a,at),b]).filter(([a,b])=>b>a);}
 return{activity,visibility,packet,acknowledge};
}
