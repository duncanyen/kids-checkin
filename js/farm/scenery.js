import { FARM_SCENES, activeSceneId, sceneVisualTheme, nextScenePhaseDelay } from './farm-scenes-core.js';
import { onSceneExit } from './scene-cleanup.js';
import { farmView } from './viewport.js';
import { chooseHenPosition, getThreatZones } from './hen-navigation.js';
import { predatorDestination, reflowPredatorPatrol } from './predators.js';

// Single continuous panorama: the renderer fills the viewport, not a CSS backdrop.
export function addFarmBackground(scene, field = false) {
    const image = scene.add.image(0, 0, field ? 'farm_map' : 'farm_background').setOrigin(0, 0).setDepth(-10);
    let previous, requested='default', displayed='default', token=0, alive=true, phaseTimer=null, displayedTheme=FARM_SCENES.default;
    const themeFarm=()=>scene.sys.settings.key==='VisitScene'?scene.targetFarmData:scene.registry.get('myFarmData');
    if(field){const id=activeSceneId(themeFarm()),theme=sceneVisualTheme(themeFarm());if([theme.portrait,theme.landscape].every(key=>scene.textures.exists(key))){requested=id+':'+theme.portrait;displayed=id;displayedTheme=theme;}scene.displayedFarmSceneId=displayed;}
    const syncTheme=()=>{
        if(!field)return;
        const id=activeSceneId(themeFarm()),item=sceneVisualTheme(themeFarm()),key=id+':'+item.portrait;if(key===requested)return;
        requested=key;const generation=++token;
        const show=()=>{if(alive&&generation===token){displayed=id;displayedTheme=item;scene.displayedFarmSceneId=id;resize();}};
        if([item.portrait,item.landscape].every(key=>scene.textures.exists(key)))show();
        else import('./assets.js').then(({ensureAssets})=>ensureAssets(scene,[item.portrait,item.landscape])).then(show).catch(()=>{
            // Keep the usable previous background; a later explicit retry can load again.
            if(alive&&generation===token)console.warn('farm-scene-art-unavailable',id);
        });
    };
    const resize = () => {
        const view = farmView(scene);
        if (!field) {
            const scale = Math.max(view.width / image.width, view.height / image.height);
            image.setPosition(195 - image.width * scale / 2, 422 - image.height * scale / 2)
                .setDisplaySize(image.width * scale, image.height * scale);
            return;
        }
        const map = getFarmMapLayout(scene);
        image.setData('farmSceneId',displayed).setTexture(displayedTheme[map.texture==='farm_map'?'portrait':'landscape']).setPosition(map.offsetX, map.offsetY).setDisplaySize(map.width * map.artScale, map.height * map.artScale);
        if (previous && (previous.texture !== map.texture || previous.artScale !== map.artScale || previous.artId !== map.artId)) reflowFarm(scene, previous, map);
        previous = map;
    };
    const schedulePhase=()=>{clearTimeout(phaseTimer);if(alive&&field&&FARM_SCENES[activeSceneId(themeFarm())].night)phaseTimer=setTimeout(()=>{syncTheme();schedulePhase();},nextScenePhaseDelay());};
    const refreshPhase=()=>{syncTheme();schedulePhase();};
    resize();refreshPhase();
    scene.events.on('farm-theme-change',refreshPhase);
    scene.registry.events.on('changedata-myFarmData',refreshPhase);
    scene.events.on('farm-viewport-resize', resize);
    // Explicit retry after an optional art-load failure, without a new subscription.
    const retryTheme=()=>{requested=null;refreshPhase();};
    scene.events.on('farm-scene-retry',retryTheme);
    if(field){window.addEventListener('focus',refreshPhase);document.addEventListener('visibilitychange',refreshPhase);}
    onSceneExit(scene, () => {alive=false;token++;clearTimeout(phaseTimer);if(field){window.removeEventListener('focus',refreshPhase);document.removeEventListener('visibilitychange',refreshPhase);}scene.events.off('farm-theme-change',refreshPhase);scene.registry.events.off('changedata-myFarmData',refreshPhase);scene.events.off('farm-viewport-resize', resize);scene.events.off('farm-scene-retry',retryTheme);});
    return image;
}

// Reference coordinates preserve the existing farm interactions. These landmarks
// align them with the new panoramic painting, including all 42 cabbages.
const yKnots = [[0,0],[210,157],[322.5,246],[395,327],[495,355],[900,453],
    [961,492],[993,515],[1027,540],[1062,566],[1099,591],[1137,618],[1194,659],[1280,724]];
// Coordinates of the approved Japanese Fuji painting; rules and logical garden
// cell IDs stay in the existing reference space. Inverse mapping makes changing
// theme or orientation move existing objects instead of rebuilding the scene.
const fujiPortraitKnots=[[0,0],[210,244],[322.5,350],[395,425],[495,525],[900,935],
    [961,978],[993,1011],[1027,1045],[1062,1080],[1099,1114],[1137,1148],[1194,1214],[1280,1280]];
const fujiPanoramaKnots=[[0,0],[210,115],[322.5,215],[395,300],[495,355],[900,453],
    [961,492],[993,515],[1027,540],[1062,566],[1099,591],[1137,618],[1194,659],[1280,724]];
// The lake occupies the upper third; house and garden retain existing logical IDs.
const hallstattPortraitKnots=[[0,0],[210,365],[322.5,455],[395,515],[435,545],[495,590],[900,920],
    [961,977],[993,1007],[1027,1040],[1062,1077],[1099,1112],[1137,1148],[1194,1194],[1280,1280]];
const hallstattPanoramaKnots=[[0,0],[210,262],[322.5,325],[395,364],[435,378],[495,400],[900,478],
    [961,511],[993,536],[1027,561],[1062,588],[1099,616],[1137,644],[1194,684],[1280,724]];
function interpolate(value, inverse = false, knots = yKnots) {
    const from = inverse ? 1 : 0, to = inverse ? 0 : 1;
    let i = 1;
    while (i < knots.length - 1 && value > knots[i][from]) i++;
    const a = knots[i - 1], b = knots[i];
    return a[to] + (value - a[from]) / (b[from] - a[from]) * (b[to] - a[to]);
}
export function getFarmMapLayout(scene) {
    const view = farmView(scene),artId=scene.displayedFarmSceneId||'default',fuji=['fuji','tokyo'].includes(artId),hallstatt=artId==='hallstatt';
    const portraitKnots=fuji?fujiPortraitKnots:hallstatt?hallstattPortraitKnots:null;
    const portraitY=y=>portraitKnots?interpolate(y,false,portraitKnots):y;
    const portraitReference=y=>portraitKnots?interpolate(y,true,portraitKnots):y;
    const knots=fuji?fujiPanoramaKnots:hallstatt?hallstattPanoramaKnots:yKnots;
    if (view.width <= 500) {
        const artScale = Math.max(view.width / 720, view.height / 1280);
        const offsetX = 195 - 360 * artScale, offsetY = 422 - 640 * artScale;
        return { artId, coopX:hallstatt?350:370, coopWidth:fuji?310:hallstatt?208:260, texture: 'farm_map', width:720, height:1280, artScale, scale:artScale, offsetX, offsetY,
            point:(x,y)=>({x:offsetX+x*artScale,y:offsetY+portraitY(y)*artScale}),
            reference:(x,y)=>({x:(x-offsetX)/artScale,y:portraitReference((y-offsetY)/artScale)}) };
    }
    const artScale = Math.max(view.width / 2172, view.height / 724);
    const offsetX = 195 - 1086 * artScale, offsetY = 422 - 362 * artScale;
    return { artId, coopX:hallstatt?400:370, coopWidth:fuji?335:hallstatt?208:260, texture:'farm_panorama', width:2172, height:724, artScale, scale: .889 * artScale, offsetX, offsetY,
        point: (x, y) => ({ x: offsetX + (739 + x * .889) * artScale, y: offsetY + interpolate(y,false,knots) * artScale }),
        reference: (x, y) => ({ x: ((x - offsetX) / artScale - 739) / .889, y: interpolate((y - offsetY) / artScale, true,knots) }) };
}
function coopGeometry(map) {
    return { width: (map.coopWidth||260) * map.scale, height: map.point(370,435).y - map.point(370,210).y };
}
function reflowFarm(scene, oldMap, map) {
    const move = object => {
        if (!object?.active) return;
        const ref = oldMap.reference(object.x, object.y), point = map.point(ref.x, ref.y);
        object.setPosition(point.x, point.y);
    };
    if (scene.coop?.active) {
        const p = map.point(map.coopX??370,322.5), size = coopGeometry(map);
        scene.coop.setPosition(p.x,p.y).setSize(size.width,size.height);
        scene.coop.input?.hitArea.setSize(size.width,size.height);
        positionCoopLevel(scene.coop, map);
    }
    if (scene.coopEgg?.active) positionFarmEgg(scene, scene.coopEgg);
    // Phaser keeps the Scene instance on restart but destroys its Groups, including
    // Group.children. A cached theme may reflow before create replaces these fields.
    const rubbish = scene.rubbishGroup;
    const liveRubbish = rubbish?.scene === scene && rubbish.children ? rubbish.getChildren() : [];
    [scene.farmSign,...(scene.gardenPlants || []),...liveRubbish].forEach(move);
    if (scene.gardenBounds) {
        const a=map.point(145,900),b=map.point(596,1194);
        scene.gardenBounds={left:a.x,top:a.y,right:b.x,bottom:b.y};
    }
    for (const hen of scene.hensGroup || []) {
        if (!hen?.active || hen.scene !== scene) continue;
        // The deadline-driven nest walk recalculates its doorway each frame.
        if (hen.nesting) {
            move(hen);
            const task = scene.layingVisit?.task;
            if (task?.hen === hen && Date.now() < task.dueAt) {
                task.x = hen.x; task.y = hen.y; task.startedAt = Date.now();
            }
            continue;
        }
        scene.tweens.killTweensOf(hen); hen.walkTimer?.remove(); move(hen);
        scene.wanderSingleHen?.(hen);
    }
    for (const name of ['capybara','wolf','tiger','dragon','gorilla','eagle']) move(scene[name]);
    for (const name of ['wolf','tiger']) {
        const predator=scene[name],dest=predator?predatorDestination(scene,name):null;
        if (predator?.active && predator.getData('patrolling') && !predator.getData('resolved')) {
            reflowPredatorPatrol(scene,predator);
            continue;
        }
        if (dest && predator.moveTween?.isPlaying()) { predator.moveTween.updateTo('x',dest.x,true); predator.moveTween.updateTo('y',dest.y,true); }
    }
    for (const boss of [scene.capybaraEncounter,scene.eagleEncounter,scene.dragonEncounter,scene.gorillaEncounter].filter(boss => boss && !boss.destroyed && boss.sprite?.active)) {
        boss.destination=boss.spec.destination ? boss.spec.destination() : {x:Math.max(boss.spec.minX||80,scene.coop.getBounds().left-(boss.spec.approachInset||34)),y:scene.coop.getBounds().bottom+10};
        if (boss.flight?.isPlaying()) { boss.flight.updateTo('x',boss.destination.x,true); boss.flight.updateTo('y',boss.destination.y,true); }
        else if (!boss.result) boss.sprite.setPosition(boss.destination.x,boss.destination.y);
    }
}

export function addFarmCoop(scene, onClick) {
    const map = getFarmMapLayout(scene);
    const position = map.point(map.coopX??370, 322.5);
    const size = coopGeometry(map);
    const coop = scene.add.zone(position.x, position.y, size.width, size.height)
        .setInteractive({ cursor: 'pointer' }).setData('mapCoop', true);
    coop.on('pointerdown', onClick);
    coop.levelBadge = scene.add.text(0, 0, '', {
        fontFamily: 'sans-serif', fontStyle: 'bold', color: '#55351b',
    }).setOrigin(0.5).setDepth(5);
    positionCoopLevel(coop, map);
    setCoopSize(coop);
    return coop;
}

function positionCoopLevel(coop, map) {
    if(map.artId==='hallstatt'){
        const [x,y]=map.texture==='farm_panorama'?[1067,336]:[321,453];
        coop.levelBadge?.setPosition(map.offsetX+x*map.artScale,map.offsetY+y*map.artScale).setFontSize(16*map.artScale);return;
    }
    const point = map.texture === 'farm_panorama'
        ? { x: map.offsetX + (map.artId==='fuji'?1023:1033) * map.artScale, y: map.offsetY + (map.artId==='fuji'?208:224) * map.artScale }
        : map.artId==='fuji'?map.point(325,325):map.artId==='arctic'?map.point(320,327):map.point(334, 316);
    coop.levelBadge?.setPosition(point.x, point.y).setFontSize(16 * map.artScale);
}

export function farmEggPosition(scene) {
    const map = getFarmMapLayout(scene);
    if(map.artId==='hallstatt'){
        const [x,y]=map.texture==='farm_panorama'?[1065,356]:[321,490];
        return {x:map.offsetX+x*map.artScale,y:map.offsetY+y*map.artScale};
    }
    // Anchor on the straw inside each painted doorway, above the wooden ramp.
    // The panoramic painting's doorway does not follow the generic y mapping.
    return map.texture === 'farm_panorama'
        ? { x: map.offsetX + (map.artId==='fuji'?1020:1034) * map.artScale, y: map.offsetY + 254 * map.artScale }
        : map.artId==='fuji'?map.point(325,364):map.artId==='arctic'?map.point(320,358):map.point(334, 358);
}

export function positionFarmEgg(scene, egg) {
    const map = getFarmMapLayout(scene), point = farmEggPosition(scene);
    const size = Math.min(26, (map.texture === 'farm_panorama' ? 28 : 34) * map.artScale);
    egg.setPosition(point.x, point.y).setDisplaySize(size, size);
    if (egg.input) {
        // Keep the small door-aligned artwork easy to tap on a phone.
        const target = 44 / farmView(scene).zoom / egg.scaleX;
        egg.input.hitArea.setTo((egg.width - target) / 2, (egg.height - target) / 2, target, target);
    }
    return egg;
}

export function addFarmEgg(scene, onClick) {
    const egg = scene.add.image(0, 0, 'egg').setOrigin(0.5).setDepth(6).setVisible(false);
    egg.setInteractive({ cursor: 'pointer', hitArea: new Phaser.Geom.Rectangle(), hitAreaCallback: Phaser.Geom.Rectangle.Contains });
    egg.on('pointerdown', onClick);
    return positionFarmEgg(scene, egg);
}

export function addFarmSign(scene, onClick) {
    const position = getFarmMapLayout(scene).point(160, 940);
    const sign = scene.farmSign = scene.add.image(position.x, position.y, 'signboard')
        .setDisplaySize(32, 38).setDepth(5).setInteractive({ cursor: 'pointer' });
    sign.on('pointerdown', () => onClick(sign));
    return sign;
}

export function setCoopSize(coop, level = 1) {
    if (coop.getData('mapCoop')) {
        // Capacity upgrades remain unchanged. The baked map building keeps its
        // artwork aligned with its hit zone; its current level is shown here.
        coop.levelBadge.setText('Lv.' + level);
        return;
    }
    const scale = level >= 3 ? 1.5 : level === 2 ? 1.2 : 1;
    coop.setDisplaySize(160 * scale, 150 * scale);
}

// All points lie in a convex clearing below the largest visible edge of the
// coop. Straight tween segments between them cannot cut through the building.
export function getHenWalkArea(scene) {
    const map = getFarmMapLayout(scene);
    return {
        left: Math.ceil(Math.max(40, map.point(185, 0).x)),
        right: Math.floor(Math.min(350, map.point(545, 0).x)),
        top: Math.ceil(Math.max(scene.coop.y + scene.coop.displayHeight / 2 + 30, map.point(0, 495).y + 12)),
        bottom: Math.floor(map.point(0, 900).y - 32),
    };
}

export function getHenWanderArea(scene) {
    const area = getHenWalkArea(scene);
    // Rain encourages shelter, but predators always retain the full escape area.
    if (scene.farmAtmosphere?.state.weights.rain > .5 && !getThreatZones(scene).some(zone=>!zone.friendlyGuard)) {
        return { ...area, bottom: Math.round(area.top + (area.bottom - area.top) * .55) };
    }
    return area;
}

export function randomHenPosition(scene) {
    return chooseHenPosition(scene, getHenWanderArea(scene));
}

export function addVegetableGarden(scene, onPlantClick) {
    const map = getFarmMapLayout(scene);
    const rows = [961, 993, 1027, 1062, 1099, 1137];
    scene.gardenPlants = [];
    const corner = map.point(145, 900);
    scene.gardenBounds = { left: corner.x, top: corner.y,
        right: map.point(596, 0).x, bottom: map.point(0, 1194).y };
    // Seven columns and six rows follow the cabbages already painted on the
    // supplied map. Zones preserve the existing independent search actions.
    for (let row = 0; row < rows.length; row++) {
        const firstX = 217 - row * 3.2, spacing = 49 + row * 0.8;
        for (let column = 0; column < 7; column++) {
            const position = map.point(firstX + column * spacing, rows[row]);
            const plant = scene.add.zone(position.x, position.y, 28, 22)
                .setInteractive({ cursor: 'pointer' });
            plant.on('pointerdown', () => {
                if (plant.isAnimating) return;
                const pulse = scene.add.circle(plant.x, plant.y, 12, 0xffebad, 0.3)
                    .setStrokeStyle(2, 0xffedb4, 0.9).setDepth(4);
                scene.tweens.add({ targets: pulse, y: pulse.y - 8, alpha: 0,
                    duration: 250, onComplete: () => pulse.destroy() });
                onPlantClick(plant);
            });
            scene.gardenPlants.push(plant);
        }
    }

    return scene.gardenPlants;
}
