// Permanent cosmetic ownership shares the existing group farm and coin balance.
export const FARM_SCENES = Object.freeze({
    tokyo: Object.freeze({ id:'tokyo', name:'東京鐵塔農莊', price:500000, purchasable:true, thumbnail:'assets/farm/scenes/tokyo-v1-thumb.webp', thumbTexture:'scene_tokyo_thumb', portrait:'scene_tokyo_day_portrait', landscape:'scene_tokyo_day_landscape', night:Object.freeze({portrait:'scene_tokyo_night_portrait',landscape:'scene_tokyo_night_landscape'}), schedule:'台灣時間 06:00 白天／18:00 夜晚' }),
    default: Object.freeze({ id:'default', name:'初始場景', price:0, thumbnail:'assets/farm/scenes/default-thumb.webp', thumbTexture:'scene_default_thumb', portrait:'farm_map', landscape:'farm_panorama' }),
    fuji: Object.freeze({ id:'fuji', name:'富士山農莊', price:100000, purchasable:true, thumbnail:'assets/farm/scenes/fuji-japanese-v2-thumb.webp', thumbTexture:'scene_fuji_thumb', portrait:'scene_fuji_portrait', landscape:'scene_fuji_landscape' }),
    arctic: Object.freeze({ id:'arctic', name:'北極極光農莊', price:100000, purchasable:true, thumbnail:'assets/farm/scenes/arctic-aurora-v1-thumb.webp', thumbTexture:'scene_arctic_thumb', portrait:'scene_arctic_day_portrait', landscape:'scene_arctic_day_landscape', night:Object.freeze({portrait:'scene_arctic_portrait',landscape:'scene_arctic_landscape'}), schedule:'台灣時間 06:00 白天／18:00 極光夜景' }),
    hallstatt: Object.freeze({ id:'hallstatt', name:'哈修塔特湖農莊', price:500000, purchasable:true, thumbnail:'assets/farm/scenes/hallstatt-v2-thumb.webp', thumbTexture:'scene_hallstatt_thumb', portrait:'scene_hallstatt_portrait', landscape:'scene_hallstatt_landscape' })
});
export function ownedSceneIds(farm) {
    return ['default', ...Object.keys(FARM_SCENES).filter(id=>id!=='default' && Array.isArray(farm?.ownedSceneIds) && farm.ownedSceneIds.includes(id))];
}
export function activeSceneId(farm) {
    return ownedSceneIds(farm).includes(farm?.activeSceneId) ? farm.activeSceneId : 'default';
}
export function scenePurchasePatch(farm, id) {
    const scene=FARM_SCENES[id];
    if(!scene || id==='default') throw Error('此場景無法購買');
    if(scene.purchasable===false) throw Error(`${scene.name}尚未開賣`);
    if(ownedSceneIds(farm).includes(id)) throw Error('已擁有此場景，無須再次購買');
    if(!Number.isSafeInteger(farm.coins) || farm.coins < scene.price) throw Error('金幣不足');
    return {'farm.coins':farm.coins-scene.price,'farm.ownedSceneIds':[...new Set([...(farm.ownedSceneIds||[]),id])]};
}
export function sceneSelectionPatch(farm,id) {
    if(!FARM_SCENES[id] || !ownedSceneIds(farm).includes(id)) throw Error('尚未擁有此場景');
    return {'farm.activeSceneId':id};
}

/** Cosmetic clock is always Asia/Taipei (UTC+8), independent of device timezone. */
export function sceneDayPhase(now=Date.now()) {
    const hour=new Date(now+8*3600000).getUTCHours();
    return hour>=6&&hour<18?'day':'night';
}
export function sceneVisualTheme(farm,now=Date.now()) {
    const theme=FARM_SCENES[activeSceneId(farm)];
    return theme.night&&sceneDayPhase(now)==='night'?{...theme,...theme.night}:theme;
}
export function sceneArtKeys(theme) {
    return [...new Set([theme.portrait,theme.landscape,...(theme.night?[theme.night.portrait,theme.night.landscape]:[])])];
}
export function nextScenePhaseDelay(now=Date.now()) {
    const shifted=new Date(now+8*3600000),hour=shifted.getUTCHours();
    const boundary=new Date(shifted);boundary.setUTCHours(hour<6?6:hour<18?18:30,0,0,0);
    return Math.max(1,boundary.getTime()-shifted.getTime());
}
