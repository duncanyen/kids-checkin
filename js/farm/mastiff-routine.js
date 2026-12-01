// Display-only routine; server interception remains active during rest.
export const MASTIFF_ROUTINE=Object.freeze({patrolMs:60000,restMs:20000,walkFrameRate:6});
export function createMastiffRoutine(now){let startedAt=now,pausedAt=null;return{
 phase(time){if(pausedAt!==null)return{kind:'guard'};const position=Math.max(0,time-startedAt)%80000;return position<60000?{kind:'walk',elapsed:position,progress:position/60000}:{kind:'rest',elapsed:position-60000,remaining:80000-position};},
 pause(time){if(pausedAt===null)pausedAt=time;},resume(time){if(pausedAt!==null){startedAt+=Math.max(0,time-pausedAt);pausedAt=null;}}
};}
const sessions=new WeakMap();
export function mastiffRoutineFor(game,id,now){if(!sessions.has(game))sessions.set(game,new Map());const leases=sessions.get(game);if(!leases.has(id))leases.set(id,createMastiffRoutine(now));return leases.get(id);}
export function forgetMastiffRoutine(game,id){sessions.get(game)?.delete(id);}
/** One closed, slow circuit around the coop/garden, including departure and return home. */
export function mastiffRoute(home,coop,garden,viewport){
 const box=garden?{left:Math.min(coop.left,garden.left),right:Math.max(coop.right,garden.right),top:Math.min(coop.top,garden.top),bottom:Math.max(coop.bottom,garden.bottom)}:coop;
 const left=Math.max(viewport.left+50,box.left-32),right=Math.max(left+1,Math.min(viewport.right-50,box.right+32)),top=Math.max(viewport.top+84,box.top-24),bottom=Math.max(top+1,Math.min(viewport.bottom-16,box.bottom+26));
 // A rounded perimeter keeps paws outside the garden instead of cutting across ellipse corners.
 const clearance=Math.max(2,Math.min(box.left-left,right-box.right,box.top-top,bottom-box.bottom)),radius=Math.min(24,clearance,(right-left)/4,(bottom-top)/4),corners=[[right-radius,top+radius,-Math.PI/2],[right-radius,bottom-radius,0],[left+radius,bottom-radius,Math.PI/2],[left+radius,top+radius,Math.PI]],loop=[];
 for(let c=0;c<4;c++){const[x,y,a]=corners[c];for(let i=0;i<=8;i++)loop.push({x:x+Math.cos(a+i/8*Math.PI/2)*radius,y:y+Math.sin(a+i/8*Math.PI/2)*radius});const next=corners[(c+1)%4],end=loop.at(-1),target={x:next[0]+Math.cos(next[2])*radius,y:next[1]+Math.sin(next[2])*radius};for(let i=1;i<10;i++)loop.push({x:end.x+(target.x-end.x)*i/10,y:end.y+(target.y-end.y)*i/10});}
 let nearest=0;for(let i=1;i<loop.length;i++)if(Math.hypot(loop[i].x-home.x,loop[i].y-home.y)<Math.hypot(loop[nearest].x-home.x,loop[nearest].y-home.y))nearest=i;
 const ordered=[...loop.slice(nearest),...loop.slice(0,nearest)],points=[home,...ordered,ordered[0],home],lengths=points.slice(1).map((p,i)=>Math.hypot(p.x-points[i].x,p.y-points[i].y)),total=lengths.reduce((a,b)=>a+b,0);return{points,lengths,total};
}
export function mastiffRoutePoint(route,progress){let distance=Math.max(0,Math.min(1,progress))*route.total;for(let i=0;i<route.lengths.length;i++){const length=route.lengths[i];if(distance<=length&&length>0){const a=route.points[i],b=route.points[i+1],t=distance/length;return{x:a.x+(b.x-a.x)*t,y:a.y+(b.y-a.y)*t};}distance-=length;}return{...route.points.at(-1)};}
