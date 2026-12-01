import { readGameContext } from '../game-context.js';
import { onSceneExit } from './scene-cleanup.js';
const retainedKeys = new Set(['ShopScene','WarehouseScene']);
function currentScope() {
    try { const {user,groupId,accountId}=readGameContext();return JSON.stringify([groupId,accountId,user.docId||user.uid||accountId]); }
    catch { return null; }
}
export function canLeaveCatalogue(scene) {
    return !retainedKeys.has(scene.sys.settings.key) || !(scene.isProcessing || scene.isFeeding || scene.eggResultDialog || scene.housingDialog || scene.guardDogDialog || scene.input.enabled===false || scene.game.input.enabled===false);
}
/** Retain only presentation objects; subscriptions and visit state are renewed on wake. */
export function retainCatalogue(scene,{suspend,refresh}) {
    scene.catalogueScope=currentScope();scene.catalogueRetained=true;
    const sleep=()=>{
        scene.catalogueVisitToken=Symbol('catalogue-sleep');
        for(const key of ['eggResultDialog','housingDialog','guardDogDialog'])scene[key]?.close();
        for(const key of ['dialogContainer','actionPanel','feedPicker','weaponGuide','poultryGuide'])scene[key]?.setVisible(false);
        scene.msgText?.setText('');
        scene.tweens.killAll();
        suspend();
    };
    const wake=()=>{
        if(!scene.catalogueScope || scene.catalogueScope!==currentScope()){
            scene.input.enabled=false;window.location.reload();return;
        }
        scene.catalogueVisitToken=Symbol('catalogue-visit');scene.input.enabled=true;
        refresh();
    };
    scene.catalogueVisitToken=Symbol('catalogue-visit');
    scene.events.on('sleep',sleep);scene.events.on('wake',wake);
    onSceneExit(scene,()=>{scene.catalogueRetained=false;scene.catalogueScope=null;scene.events.off('sleep',sleep);scene.events.off('wake',wake);});
}
/** Called after required textures are ready; never skips a farm/battle entry check. */
export function enterFarmScene(scene,target) {
    if(scene.catalogueTransitionPending||!canLeaveCatalogue(scene))return false;
    if(scene.catalogueRetained && scene.catalogueScope!==currentScope()){window.location.reload();return false;}
    const destination=scene.game.scene.getScene(target);
    if(destination?.catalogueRetained && destination.catalogueScope!==currentScope()){
        window.location.reload();return false;
    }
    const retainSource=scene.catalogueRetained===true;
    const wakeDestination=destination?.catalogueRetained && destination.sys.isSleeping();
    if(!retainSource&&!wakeDestination){scene.scene.start(target);return true;}
    // run wakes a sleeping catalogue or starts a stopped destination. The farm
    // itself is stopped/restarted, retaining its existing server entry validation.
    scene.catalogueTransitionPending=true;
    const release=()=>{scene.catalogueTransitionPending=false;for(const event of ['sleep','shutdown','destroy'])scene.events.off(event,release);};
    for(const event of ['sleep','shutdown','destroy'])scene.events.once(event,release);
    scene.scene.run(target);
    if(retainSource)scene.scene.sleep();else scene.scene.stop();
    return true;
}
