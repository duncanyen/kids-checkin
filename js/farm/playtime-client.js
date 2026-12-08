import {createPlaytimeClock,HEARTBEAT_MS} from './playtime-core.js';
/** Serial best-effort analytics; never joins the farm transaction journal. */
export function mountPlaytime({request,events=window,document=window.document,now=()=>performance.now(),setInterval=globalThis.setInterval,clearInterval=globalThis.clearInterval,sessionId=crypto.randomUUID()}={}){
 const newClock=()=>createPlaytimeClock({now,visible:document.visibilityState==='visible'});
 let clock=newClock(),pending=null,seq=0,busy=false,stopped=false,started=false,transitionQueued=false;
 async function flush(){
  if(stopped||busy)return;busy=true;
  try{
   pending||={sessionId,seq,...(started?clock.packet():{elapsedMs:0,lastInputMs:0,foreground:[],active:[],state:document.visibilityState==='visible'?'active':'background'})};
   const ack=await request(pending);if(stopped)return;
   if(!Number.isSafeInteger(ack?.seq)||!Number.isSafeInteger(ack?.elapsedMs))throw Error('Invalid playtime acknowledgement');
   if(!started){started=true;clock=newClock();}else clock.acknowledge(ack.elapsedMs);
   seq=ack.seq+1;pending=null;
  }catch{/* No modal, no economic recovery. Retry the same packet on the next heartbeat. */}
  finally{busy=false;if(transitionQueued&&!pending&&!stopped){transitionQueued=false;void flush();}}
 }
 const input=()=>{if(!stopped)clock.activity();};
 const transition=visible=>{clock.visibility(visible);if(busy)transitionQueued=true;else void flush();};
 const visibility=()=>transition(document.visibilityState==='visible'),pagehide=()=>transition(false),pageshow=()=>{if(document.visibilityState==='visible')transition(true);},online=()=>{if(!stopped&&document.visibilityState==='visible')void flush();};
 const inputOptions={passive:true,capture:true};
 for(const key of ['pointerdown','pointermove','keydown','wheel','touchstart'])events.addEventListener(key,input,inputOptions);
 document.addEventListener('visibilitychange',visibility);events.addEventListener('pagehide',pagehide);events.addEventListener('pageshow',pageshow);events.addEventListener('online',online);
 const timer=setInterval(()=>{if(document.visibilityState==='visible')void flush();},HEARTBEAT_MS);void flush();
 return{flush,destroy(){stopped=true;clearInterval(timer);for(const key of ['pointerdown','pointermove','keydown','wheel','touchstart'])events.removeEventListener(key,input,inputOptions);document.removeEventListener('visibilitychange',visibility);events.removeEventListener('pagehide',pagehide);events.removeEventListener('pageshow',pageshow);events.removeEventListener('online',online);}};
}
