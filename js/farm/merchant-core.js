/** Shared calendar and presentation rules. Rewards and eligibility are validated by the server. */
export const MERCHANTS=Object.freeze([
 {id:'squirrel',name:'小松',joke:'你知道什麼水果最燙........梨子，因為(離子燙)'},
 {id:'hedgehog',name:'小刺',joke:'我收蛋從來不抱太緊........我怕破'},
 {id:'panda',name:'小寶',joke:'今天收到好多蛋，開心開心！'},
 {id:'rabbit',name:'小兔',joke:'我一直提醒自己別把蛋當紅蘿蔔，還好今天沒有帶錯籃子。'},
 {id:'otter',name:'小乖',joke:'你問我為什麼一直坐在這裡？因為雞蛋還沒有收夠！'}
]);
export const MERCHANT_DIALOGUE=Object.freeze({offer:'今天想向你收購這三種雞蛋，數量都列在下方。準備好後，再來找我吧！',accepted:'任務完成了嗎？是否要繳交成果',short:'再加油一點，你很快就可以完成這項任務的。',success:'你表現的太棒了，我就知道你一定可以完成這項任務',complete:'今日任務已完成，明天請早',joke:'你是想要我講笑話是嗎？'});
const DAY=86400000,SHIFT=7200000,ANCHOR=Math.floor((Date.parse('2026-12-10T22:00:00Z')+SHIFT)/DAY);
export const merchantDay=now=>new Date(now+SHIFT).toISOString().slice(0,10);
export const merchantExpires=now=>(Math.floor((now+SHIFT)/DAY)+1)*DAY-SHIFT;
export const merchantAt=now=>MERCHANTS[((Math.floor((now+SHIFT)/DAY)-ANCHOR)%5+5)%5];
export function ownedMerchantBreeds(farm,now){return [...new Set((farm?.hensState||[]).slice(0,Math.max(0,Math.floor(farm.hens||0))).filter(h=>!(h.isSick&&h.sickTimestamp&&now-h.sickTimestamp>48*3600000)).map(h=>h.breed||'hen'))];}
export function merchantVisible(farm,now){return ownedMerchantBreeds(farm,now).length>=3||farm?.merchantOrderDay===merchantDay(now)&&['accepted','completed'].includes(farm.merchantOrderStatus);}
