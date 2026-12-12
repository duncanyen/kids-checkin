/** Shared presentation rules; rewards and ownership are always enforced by the server. */
export const CHRISTMAS_ID='christmas-2026';
export const CHRISTMAS_TIME={start:Date.parse('2026-12-12T00:00:00+08:00'),end:Date.parse('2026-12-25T00:00:00+08:00'),graceDays:3};
export const CHRISTMAS_TASKS=[{id:'harvest',name:'聖誕收蛋日',help:'收取自家雞蛋 3 次',target:3,icon:'egg'},{id:'theft',name:'聖誕小冒險',help:'成功偷蛋 2 次',target:2,icon:'theft'},{id:'battle',name:'村落守護者',help:'擊敗任意怪物 2 隻',target:2,icon:'battle'},{id:'clean',name:'暖心好鄰居',help:'協助其他農莊清潔 2 次',target:2,icon:'broom'},{id:'bless',name:'聖誕送祝福',help:'向 2 個不同農莊送祝福',target:2,icon:'bless'}];
export const CHRISTMAS_DECORATIONS={ribbon:{name:'聖誕紅緞帶組',fixed:true,frame:0},wreath:{name:'雞舍聖誕花圈',fixed:true,frame:1},candy_lamps:{name:'糖果拐杖路燈組',fixed:true,frame:2},roof_lights:{name:'暖光屋簷燈串',fixed:true,frame:3},gifts:{name:'聖誕禮物堆',fixed:true,frame:4},snowman:{name:'圍巾雪人',fixed:false,kind:'snowman',frame:5},classic_tree:{name:'經典聖誕樹',fixed:false,kind:'tree',frame:6},deluxe_tree:{name:'星光豪華聖誕樹',fixed:false,kind:'tree',frame:7}};
export const CHRISTMAS_REWARDS=[{id:'welcome',stars:0,item:'ribbon'},{id:'wreath',stars:20,item:'wreath'},{id:'box1',stars:40,boxes:1},{id:'roof_lights',stars:60,item:'roof_lights'},{id:'gifts',stars:80,item:'gifts'},{id:'classic_tree',stars:120,item:'classic_tree'},{id:'snowman',stars:150,item:'snowman'},{id:'candy_lamps',stars:180,item:'candy_lamps'},{id:'box2',stars:220,boxes:2},{id:'deluxe_tree',stars:270,item:'deluxe_tree'},{id:'box3',stars:330,boxes:2}];
export const CHRISTMAS_SLOTS={A:{x:180,y:700},B:{x:550,y:700},C:{x:360,y:700}};
export const CHRISTMAS_FIXED={ribbon:{x:540,y:900,width:92},wreath:{x:370,y:405,width:55},roof_lights:{x:370,y:375,width:210},candy_lamps:{x:600,y:885,width:75},gifts:{x:100,y:590,width:80}};
export const christmasDay=stamp=>new Date(stamp+2*3600000).toISOString().slice(0,10);
export const christmasReset=stamp=>(Math.floor((stamp+2*3600000)/86400000)+1)*86400000-2*3600000;
export function christmasPhase(config,stamp){return !config.enabled?'paused':stamp<config.startsAt?'upcoming':stamp<config.endsAt?'active':stamp<config.claimUntil?'claiming':'ended';}
export const decorationName=id=>CHRISTMAS_DECORATIONS[id]?.name||id;

// Stable map-relative anchors: independent of screen pixels, orientation and theme art.
export function christmasPlacement(value){
 if(!value||typeof value!=='object'||Array.isArray(value))throw new TypeError('Invalid decoration placement');
 const {x,y,scale=1}=value;
 if(!Number.isFinite(x)||!Number.isFinite(y)||!Number.isFinite(scale)||x<0||x>1||y<0||y>1||scale<.5||scale>2)throw new TypeError('Invalid decoration placement');
 const round=n=>Math.round(n*10000)/10000;return{x:round(x),y:round(y),scale:round(scale)};
}
export function christmasDecorationAnchor(id,placement){const p=christmasPlacement(placement);return{x:p.x*720,y:p.y*1280,width:(CHRISTMAS_FIXED[id]?.width||110)*p.scale};}
/** Legacy slots/fixed anchors stay visible until that specific decoration is moved. */
export function christmasPlacedItems(value){
 const placed={};
 for(const [slot,id]of Object.entries(value?.slots||{})){const a=CHRISTMAS_SLOTS[slot];if(a&&CHRISTMAS_DECORATIONS[id]&&!CHRISTMAS_DECORATIONS[id].fixed)placed[id]={x:a.x/720,y:a.y/1280,scale:1};}
 for(const [id,visible]of Object.entries(value?.fixed||{})){const a=CHRISTMAS_FIXED[id];if(visible&&a)placed[id]={x:a.x/720,y:a.y/1280,scale:1};}
 for(const [id,p]of Object.entries(value?.placements||{}))if(CHRISTMAS_DECORATIONS[id]){try{placed[id]=christmasPlacement(p);}catch{/* Ignore malformed display data; server rejects it on write. */}}
 return placed;
}
