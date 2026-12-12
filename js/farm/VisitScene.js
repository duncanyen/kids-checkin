import {mountChristmasDecorations} from './christmas-world.js';
import {CapybaraEncounter} from './capybara.js';
import {warmOptionalSceneUI} from './optional-scene-warmup.js';
import {farmPresentationAssets} from './farm-presentation.js';
import {readFarm} from '../live-reads.js';
import {predatorArchery} from './predator-archery.js';
import {BattleHealthHUD,battleContext,battleHit} from './combat-feedback.js';
import {maximumHealth} from './combat-damage.js';
import { mountVisitHud } from './visit-hud.js';
import { warmBattleReward, showBattleReward } from './battle-reward-feedback.js';
import { farmLoading } from './loading-ui.js';
import { GiantEncounter } from './giant.js';
import { CobraEncounter } from './cobra.js';
import { farmActionsBlocked } from './entry-encounter.js';
import { readGameContext } from '../game-context.js';
import { confirmStealRequest, isUncertainSteal } from './steal-request.js';
import {FARM_BACKEND_ENABLED,farmCommand,farmCommandOrLegacy,visitPayload,settleBackendBattle,hasPendingBackendBattle,farmNow,routeBackendChallenge,pendingStealCommand} from './backend-client.js';
import { reportingCounterPatch } from './reporting-config.js';
import { maybeStartGiant, giantBlocksFarm } from './giant-trigger.js';
import { outdoorHens } from './poultry-housing.js';
import { maybeStartMole, MoleEncounter } from './mole.js';
import { holidayClock } from './holiday-clock.js';
import { theftRankingPatch } from './ranking-core.js';
import { maybeStartCobra } from './cobra-trigger.js';
import { killProgressPatch } from './combat-progress.js';
import { mountHalloween } from './halloween.js';
import { preloadSceneAssets, finishSceneAssets, ensureAssets, bossAssets } from './assets.js';
import { onSceneExit } from './scene-cleanup.js';
import { HornetEncounter } from './hornet.js';
import { EagleEncounter } from './eagle.js';
import { configureFarmViewport, farmView } from './viewport.js';
import { visitorNotice } from './mail-store.js';
import { stealBlockedUntil, guardDogInterception } from './guard-dog-core.js';
import { prepareGuardDogNotice } from './guard-dog-notices.js';
import { watchFarm } from '../live-reads.js';
import { BREEDS, poultryState, settlePoultry, poultryPatch, productionChanged, takePoultryEgg } from './poultry.js';
import { addPoultrySprite, poultryAnim } from './poultry-art.js';
import { ENEMY_HEALTH, equippedWeapon, weaponDamage } from './combat-rules.js';
import { GorillaEncounter } from './gorilla.js';
import { GardenFeedback } from './garden-feedback.js';
import { mountGuardDog } from './guard-dog-art.js';
import { GARDEN_ROLL_SIZE, gardenFindForRoll } from './garden-core.js';
import { attachFarmAtmosphere } from './atmosphere.js';
import { readVillageAccess, isPublicVillage, villageTargetKey } from './villages.js';
import { DragonEncounter, rollVisitEncounter } from './dragon.js';
import { createPredator, hitPredator, finishPredator, predatorDestination, predatorSpawnPoint, startPredatorPatrol, PREDATOR_APPROACH_MS, TIGER_DEADLINE_MS, WOLF_DEADLINE_MS } from './predators.js';
import { addFarmBackground, addFarmCoop, addFarmSign, addFarmEgg, addVegetableGarden, setCoopSize, randomHenPosition, getHenWalkArea, getHenWanderArea } from './scenery.js';
import { getThreatZones, henRouteIsSafe, planHenPath } from './hen-navigation.js';
import { db } from '../firebase-config.js';
import { doc, onSnapshot, runTransaction, getDoc, addDoc, collection, updateDoc, serverTimestamp } from "https://www.gstatic.com/firebasejs/12.19.0/firebase-firestore.js";
import { CURRENT_GROUP_ID, CURRENT_ACCOUNT_ID, myFarmRef, STEAL_COOLDOWN_MS, playerName, getUsedSpace } from './constants.js';

let stealResultUI;
function loadStealResultUI() {
    if (!stealResultUI) stealResultUI = import('./steal-result-ui.js').catch(error => { stealResultUI = null; throw error; });
    return stealResultUI;
}

// 與既有 farmCommand 的 sessionStorage key 相同，只檢查是否有待確認清潔，不送出請求。
const hasPendingClean = payload => !!sessionStorage.getItem('nexus.farm.pending:'+JSON.stringify([CURRENT_ACCOUNT_ID,CURRENT_GROUP_ID,'helpClean',payload]));
const usedVisitEntries = new WeakSet(),usedVisitEntryIds=new Set();
let coopCleanUI;
function loadCoopCleanUI() {
    return coopCleanUI ||= import('./coop-clean-ui.js').catch(error => { coopCleanUI = null; throw error; });
}

export default class VisitScene extends Phaser.Scene {
    constructor() { super({ key: 'VisitScene' }); }

    preload() {
        if(this.preparedEntry?.farm){this.presentationFarm=this.preparedEntry.farm;preloadSceneAssets(this,farmPresentationAssets(this.presentationFarm));return;}
        preloadSceneAssets(this,async()=>{
            try{
                const [group,snapshot]=await Promise.all([this.assertVisitAccess(),readFarm(doc(db,'groups',this.targetGroupId,'users',this.targetAccountId))]);
                if(!snapshot.exists()||!snapshot.data()?.farm)throw Error('這位成員尚未建立雞舍。');
                this.presentationGroup=group;this.presentationFarm=snapshot.data().farm;
            }catch(error){
                // Keep the original denied/removed-target route back to the lobby.
                this.presentationAccessError=error;return [];
            }
            return farmPresentationAssets(this.presentationFarm);
        });
    }

    init(data) {
        this.targetGroupId = data.targetGroupId || CURRENT_GROUP_ID;
        this.targetGroupName = data.targetGroupName || '';
        this.targetAccountId = data.targetAccountId; 
        this.targetName = data.targetName;
        this.presentationFarm=null;this.presentationGroup=null;this.presentationAccessError=null;this.displayedFarmSceneId=null;
        const prepared = data.preparedEntry;
        this.preparedEntry = prepared && !usedVisitEntries.has(prepared) && (!prepared.handoffId||!usedVisitEntryIds.has(prepared.handoffId)) && prepared.targetGroupId === this.targetGroupId && prepared?.targetAccountId === this.targetAccountId && prepared?.sourceGroupId === CURRENT_GROUP_ID && prepared?.sourceAccountId === CURRENT_ACCOUNT_ID ? prepared : null;
        if (this.preparedEntry){usedVisitEntries.add(this.preparedEntry);if(prepared.handoffId){usedVisitEntryIds.add(prepared.handoffId);if(usedVisitEntryIds.size>128)usedVisitEntryIds.delete(usedVisitEntryIds.values().next().value);}}
    }

    create() {
        if(this.presentationAccessError){this.scene.start('LobbyScene',{notice:this.presentationAccessError.message});return;}
        if (!finishSceneAssets(this)) return;
        configureFarmViewport(this);
        this.visitToken = Symbol('visit');
        this.emptyClickCount = 0;
        this.hasRolledEncounter = false;
        this.visitEncounterPending = null;
        this.visitEncounterReady = false;
        this.entryChecked = false;
        this.targetAssetsPending=false;this.targetArtFailure=false;this.targetSnapshotRevision=0;
        this.capybaraEncounter=null;this.capybara=null;
        this.giantEncounter = null; this.preparingGiant = false;
        this.preparingCobra = false;
        this.moleEncounter = null; this.preparingMole = false; this.gardenSearching = false;
        this.cobraEncounter = null;
        this.cobra = null;
        this.eagleEncounter = null; this.hornetEncounter = null;
        this.eagle = null; this.hornet = null;
        this.dragonEncounter = null;
        this.dragon = null;
        this.gorillaEncounter = null;
        this.gorilla = null;
        this.targetFarmData = this.presentationFarm || this.preparedEntry?.farm || null;
        this.myFarmData = null; 
        this.isStealing = false;
        this.coopCleanDialog = null; this.coopCleanOpening = null; this.cleaningRequest = null;
        this.lastStealBlockedUntil = 0;
        this.henVisualKey = null;this.renderedTargetCleanliness=null;
        this.stealFeedback = this.add.text(195, 362, '', { fontSize: '16px', color: '#fff4cc', backgroundColor: '#000a', padding: { x: 10, y: 7 }, align: 'center' }).setOrigin(.5).setDepth(40).setVisible(false);
        // 結果 UI 為非必要模組，背景預熱，不阻塞拜訪與怪物載入。
        warmOptionalSceneUI(this, () => {
            void loadStealResultUI().then(ui => ui.prepareStealResultAssets()).catch(() => {});
            void loadCoopCleanUI().then(ui => ui.prepareCoopCleanAssets()).catch(() => {});
        });
        this.nextHenAvoidanceAt = 0;

        addFarmBackground(this, true);
        mountChristmasDecorations(this);
        this.gardenFeedback = new GardenFeedback(this);
        attachFarmAtmosphere(this, { groupId: this.targetGroupId });

        this.coop = addFarmCoop(this, () => this.askCleanTargetFarm());

        this.coopEgg = addFarmEgg(this, () => this.attemptSteal(this.coopEgg));

        this.hensGroup = []; 
        this.rubbishGroup = this.add.group();

        addVegetableGarden(this, plant => this.searchCabbage(plant));
        addFarmSign(this, sign => {
            if (farmActionsBlocked(this, hasPendingBackendBattle())) return;
            this.showNoticeText('幫忙抓菜園裡的蟲子\n有機率獲得一些寶貝哦!', '#FFF', 14, sign.x + 95, sign.y - 20);
        });

        // The verified presentation snapshot can paint before the first render.
        if(this.targetFarmData){this.coopEgg.setVisible((this.targetFarmData.eggsReady||0)>0);this.syncTargetHens();this.renderTargetCleanliness();}
        mountVisitHud(this, { pendingBattle: hasPendingBackendBattle });

        mountHalloween(this);
        this.initFirebase();
        mountGuardDog(this,()=>this.targetFarmData);
        this.resizeStealTargets = () => this.hensGroup.forEach(hen => this.sizeStealTarget(hen));
        this.events.on('farm-viewport-resize', this.resizeStealTargets);

        onSceneExit(this, () => {
            this.visitToken = null;
            this.events.off('farm-viewport-resize', this.resizeStealTargets);
            this.capybaraEncounter?.destroy();this.capybaraEncounter=null;this.capybara=null;
            this.hornetEncounter?.destroy(); this.eagleEncounter?.destroy(); this.dragonEncounter?.destroy();
            this.gorillaEncounter?.destroy(); this.cobraEncounter?.destroy(); this.moleEncounter?.destroy(); this.giantEncounter?.destroy();
            this.groupUnsubscribes?.forEach(unsubscribe => unsubscribe());
            if (this.unsubscribeTarget) this.unsubscribeTarget(); 
            this.registry.events.off('changedata-myFarmData', this.onMyFarmDataChanged, this);
            this.hensGroup.forEach(h => {
                h.walkTimer?.remove();
                if (h.statusIcon) h.statusIcon.destroy();
                if (h.walkTween) h.walkTween.stop();
            });
        });
    }

    update(time) {
        for (const hen of this.hensGroup || []) {
            if (hen.statusIcon?.active) {
                hen.statusIcon.setPosition(hen.x, hen.y - 26 + Math.sin(time / 200) * 2);
            }
        }
        if (time < this.nextHenAvoidanceAt) return;
        this.nextHenAvoidanceAt = time + 200;
        this.avoidPredators();
    }

    avoidPredators() {
        const zones = getThreatZones(this);
        if (!zones.length) return;
        for (const hen of this.hensGroup || []) {
            if (!hen.active || henRouteIsSafe(this, hen, zones)) continue;
            this.tweens.killTweensOf(hen);
            hen.walkTimer?.remove();
            this.wanderSingleHen(hen, true);
        }
    }

    async initFirebase() {
        const token = this.visitToken, prepared = this.preparedEntry;
        this.myFarmData = this.registry.get('myFarmData');
        this.registry.events.on('changedata-myFarmData', this.onMyFarmDataChanged, this);

        try {
            // Even cached authorization must yield until Phaser finishes create().
            const group = await (prepared?.group || this.presentationGroup || this.assertVisitAccess());
            if ((!prepared && !this.scene.isActive()) || this.visitToken !== token) return;
            this.targetGroupName = group.name || this.targetGroupName;
            if (this.targetGroupId !== CURRENT_GROUP_ID) {
                this.groupUnsubscribes = [CURRENT_GROUP_ID, this.targetGroupId].map(groupId =>
                    onSnapshot(doc(db, 'groups', groupId), snapshot => {
                        if (this.visitToken !== token) return;
                        const group = snapshot.exists() ? snapshot.data() : null;
                        const memberId = groupId === CURRENT_GROUP_ID ? CURRENT_ACCOUNT_ID : this.targetAccountId;
                        if (!isPublicVillage(group) || !(group.members || []).includes(memberId)) {
                            if (this.scene.isActive() && this.visitToken === token) this.scene.start('LobbyScene', { notice: '村落已封閉或成員已離開，已返回自己的村落。' });
                        }
                    }));
            }
        } catch (error) {
            if (this.scene.isActive() && this.visitToken === token) this.scene.start('LobbyScene', { notice: error.message });
            return;
        }
        if (prepared || this.presentationFarm) {
            this.targetFarmData = structuredClone(prepared?.farm || this.presentationFarm);
            this.coopEgg.setVisible((this.targetFarmData.eggsReady || 0) > 0);
            this.syncTargetHens(); this.renderTargetCleanliness();
            queueMicrotask(() => { if(this.visitToken===token)void this.startVisitEncounter(); });
        }
        const targetRef = doc(db, "groups", this.targetGroupId, "users", this.targetAccountId);
        this.unsubscribeTarget = watchFarm(targetRef, (docSnap) => {
            if (!this.scene.isActive() || this.visitToken !== token) return;
            if (docSnap.exists() && docSnap.data().farm) {
                this.applyTargetSnapshot(docSnap.data().farm,targetRef);
            }
        });
    }

    applyTargetSnapshot(farm,targetRef) {
        const revision=++this.targetSnapshotRevision,token=this.visitToken;
        this.latestTargetSnapshot={farm,targetRef};
        const active=()=>this.scene.isActive()&&this.visitToken===token&&this.targetSnapshotRevision===revision;
        const commit=()=>{
            if(!active())return;
            const recovered=this.targetArtFailure;this.targetArtFailure=false;
            this.targetAssetsPending=false;
            this.targetFarmData=farm;
            this.events.emit('farm-theme-change');
            this.checkAndUpdateTargetEggLaying(targetRef,farm);
            this.coopEgg.setVisible((farm.eggsReady||0)>0);
            this.syncTargetHens();this.renderTargetCleanliness();
            if(recovered&&this.entryChecked)farmLoading.complete(true);
            void this.startVisitEncounter();
        };
        const keys=farmPresentationAssets(farm);
        if(keys.every(key=>this.textures.exists(key))){commit();return;}
        this.targetAssetsPending=true;
        void ensureAssets(this,keys).then(commit,()=>{
            if(!active())return;
            this.targetArtFailure=true;
            farmLoading.error('村落素材暫時無法載入，請重試；資料未變更。',()=>{
                if(this.scene.isActive()&&this.visitToken===token){farmLoading.begin('重新載入村落素材');const latest=this.latestTargetSnapshot;this.applyTargetSnapshot(latest.farm,latest.targetRef);}
            });
        });
    }

    async startVisitEncounter({ verify = false, stealWhenClear = false, onSteal, recovery } = {}) {
        if (!this.sys.isActive()) return false;
        if (this.visitEncounterPending) return this.visitEncounterPending;
        if (!this.myFarmData || !this.targetFarmData || this.targetAssetsPending) return false;
        if (this.hasRolledEncounter && !verify) return this.visitEncounterReady;
        const token = this.visitToken, first = !this.hasRolledEncounter;
        const prepared = first && !verify ? this.preparedEntry : null;
        const active = () => this.sys.isActive() && this.visitToken === token;
        this.hasRolledEncounter = true;
        this.visitEncounterReady = false;
        const work = (async () => {
            try {
                if (!FARM_BACKEND_ENABLED && first && !verify && !prepared) {
                    const checks = this.myFarmData.giantChallenge ? [maybeStartGiant] : this.myFarmData.moleChallenge ? [maybeStartMole] : [maybeStartCobra, maybeStartGiant, maybeStartMole];
                    for (const check of checks) {
                        if (await check(this)) {
                            if (!active()) return false;
                            if (!farmActionsBlocked({ ...this, entryChecked: true })) throw Error('進場挑戰尚未確認');
                            this.entryChecked = true;
                            this.stealFeedback.setVisible(false);
                            farmLoading.complete(true);
                            return false;
                        }
                    }
                }
                if (!active()) return false;
                const payload = recovery?.payload || { ...visitPayload(this), reusePermit: !first };
                if (!recovery) {
                    if (verify) payload.verifyOnly = true;
                    if (stealWhenClear) payload.stealWhenClear = true;
                }
                const send = body => verify && stealWhenClear ? this.sendStealRequest('visitEncounter', body) : farmCommand('visitEncounter', body);
                let authorized = prepared ? prepared.authorized : FARM_BACKEND_ENABLED ? await send(payload) : null;
                if(prepared)this.preparedEntry=null;
                if (!active()) return false;
                // 前一次其他雞舍的戰鬥可能在這次請求才結算；先保留原損失，再確認本次目標。
                if (FARM_BACKEND_ENABLED && authorized?.result && !authorized.challenge) {
                    authorized = await send({ ...payload, reusePermit: true });
                    if (!active()) return false;
                }
                if (FARM_BACKEND_ENABLED) {
                    if (!routeBackendChallenge(this, authorized)) return false;
                    this.backendChallenge = authorized?.challenge || null;
                }
                if (verify && authorized?.challenge) {
                    this.showFloatingText('進場狀態已變更，請重新進入村落確認。', '#FFD54F', 15);
                    return false;
                }
                const encounter = FARM_BACKEND_ENABLED ? authorized?.kind : verify ? null : rollVisitEncounter(this.targetFarmData.coopLevel);
                if (encounter) { await ensureAssets(this, [...bossAssets(encounter),equippedWeapon(this.myFarmData).icon]); if (!active()) return false; }
                if (encounter === 'capybara') this.capybaraEncounter=new CapybaraEncounter(this);
                else if (encounter === 'giant') this.giantEncounter = new GiantEncounter(this, authorized.challenge);
                else if (encounter === 'cobra') this.cobraEncounter = new CobraEncounter(this, authorized.challenge);
                else if (encounter === 'mole') this.moleEncounter = new MoleEncounter(this, authorized.challenge);
                else if (encounter === 'hornet') this.hornetEncounter = new HornetEncounter(this);
                else if (encounter === 'eagle') this.eagleEncounter = new EagleEncounter(this);
                else if (encounter === 'gorilla') this.spawnGorillaEvent();
                else if (encounter === 'dragon') this.spawnDragonEvent();
                else if (encounter === 'tiger') this.spawnTigerEvent();
                else if (encounter === 'wolf') this.spawnWolfEvent();
                if (active()) { this.entryChecked = true; this.visitEncounterReady = !encounter; this.stealFeedback.setVisible(false); if(!verify)farmLoading.complete(true); }
                if (this.visitEncounterReady && authorized?.steal && onSteal) onSteal(authorized.steal);
                return this.visitEncounterReady;
            } catch (error) {
                if (active()) {
                    if (verify) throw error;
                    this.hasRolledEncounter = false;
                    farmLoading.error('進場怪物確認失敗，請重試；尚未開放村落操作。', () => this.startVisitEncounter());
                    this.showFloatingText(error.message || '村落確認失敗，請再試一次', '#F44336', 16);
                }
                return false;
            }
        })();
        this.visitEncounterPending = work;
        try { return await work; }
        finally { if (active() && this.visitEncounterPending === work) this.visitEncounterPending = null; }
    }

    assertVisitAccess(transaction) {
        return readVillageAccess(CURRENT_GROUP_ID, this.targetGroupId, CURRENT_ACCOUNT_ID,
            transaction ? ref => transaction.get(ref) : getDoc, this.targetAccountId);
    }

    runVisitTransaction(callback) {
        const token = this.visitToken;
        const groupId = this.targetGroupId, accountId = this.targetAccountId;
        return runTransaction(db, async transaction => {
            if (this.visitToken !== token) throw new Error('拜訪已結束。');
            await readVillageAccess(CURRENT_GROUP_ID, groupId, CURRENT_ACCOUNT_ID, ref => transaction.get(ref), accountId);
            if (this.visitToken !== token) throw new Error('拜訪已結束。');
            const result = await callback(transaction);
            if (this.visitToken !== token) throw new Error('拜訪已結束。');
            return result;
        });
    }

    spawnGorillaEvent() {
        if(giantBlocksFarm(this))return;
        if ([this.capybaraEncounter,this.hornetEncounter, this.cobraEncounter, this.eagleEncounter, this.dragonEncounter, this.gorillaEncounter].some(boss => boss && !boss.destroyed)) return;
        this.gorillaEncounter = new GorillaEncounter(this);
    }

    spawnDragonEvent() {
        if(giantBlocksFarm(this))return;
        if ([this.capybaraEncounter,this.hornetEncounter, this.cobraEncounter, this.eagleEncounter, this.dragonEncounter, this.gorillaEncounter].some(boss => boss && !boss.destroyed)) return;
        this.dragonEncounter = new DragonEncounter(this);
    }

    async checkAndUpdateTargetEggLaying(targetRef, farm) {
        if (!farm || this.isUpdatingTargetEggs || !productionChanged(farm, Date.now())) return;
        this.isUpdatingTargetEggs = true;
        try {
            await farmCommandOrLegacy('settleTarget',visitPayload(this),()=>this.runVisitTransaction(async transaction => {
                const snap = await transaction.get(targetRef);
                if (snap.data()?.farm) transaction.update(targetRef, poultryPatch(settlePoultry(snap.data().farm)));
            }));
        } catch (e) { console.error('更新目標玩家生蛋進度失敗:', e); }
        finally { this.isUpdatingTargetEggs = false; }
    }

    onMyFarmDataChanged(parent, value) { this.myFarmData = value; this.startVisitEncounter(); }

    async askCleanTargetFarm() {
        if (farmActionsBlocked(this, hasPendingBackendBattle()) || this.eggResultDialog || this.coopCleanDialog || this.coopCleanOpening || this.cleaningRequest) return;
        const context = Object.freeze({ groupId: this.targetGroupId, accountId: this.targetAccountId, name: typeof this.targetName === 'string' ? this.targetName.trim() : '', token: this.visitToken });
        const payload = { targetGroupId: context.groupId, targetAccountId: context.accountId };
        const valid = () => this.sys.isActive() && this.visitToken === context.token && this.targetGroupId === context.groupId && this.targetAccountId === context.accountId;
        const uncertain = FARM_BACKEND_ENABLED && hasPendingClean(payload);
        if (!uncertain && (!this.targetFarmData || (this.targetFarmData.cleanliness || 0) === 0)) {
            this.showFloatingText('鄰居家已經很乾淨囉！', '#FFFFFF', 16, 195, 150); return;
        }
        this.coopCleanOpening = context;
        try {
            const ui = await loadCoopCleanUI();
            if (!valid() || farmActionsBlocked(this, hasPendingBackendBattle())) return;
            return ui.openCoopCleanConfirm(this, { context, valid, uncertain, confirm: captured => this.cleanTargetFarm(captured) });
        } catch {
            if (valid()) this.showFloatingText('打掃視窗暫時無法載入，請再點雞舍重試。', '#F44336', 14, 195, 150);
        } finally { if (this.coopCleanOpening === context) this.coopCleanOpening = null; }
    }

    cleanTargetFarm(context = { groupId: this.targetGroupId, accountId: this.targetAccountId, name: this.targetName, token: this.visitToken }) {
        if (farmActionsBlocked(this, hasPendingBackendBattle())) return Promise.resolve({ status: 'error', message: '請先完成進場確認與怪物結算。' });
        const active = () => this.sys.isActive() && this.visitToken === context.token && this.targetGroupId === context.groupId && this.targetAccountId === context.accountId;
        if (!active()) return Promise.resolve({ status: 'error', message: '拜訪目標已變更，請重新開啟視窗。' });
        if (this.cleaningRequest) return this.cleaningRequest;
        const targetRef = doc(db, 'groups', context.groupId, 'users', context.accountId);
        const work = (async () => {
            try {
                await farmCommandOrLegacy('helpClean', { targetGroupId: context.groupId, targetAccountId: context.accountId }, () => this.runVisitTransaction(async transaction => {
                    const targetDoc = await transaction.get(targetRef);
                    if (!targetDoc.exists() || !targetDoc.data()?.farm) throw Error('找不到目標雞舍。');
                    const targetClean = targetDoc.data().farm.cleanliness || 0;
                    if (!(targetClean > 0)) throw Error('對方雞舍已經乾淨');
                    const ownDoc = await transaction.get(myFarmRef);
                    if (!ownDoc.exists() || !ownDoc.data()?.farm) throw Error('找不到目前農場。');
                    transaction.update(targetRef, { 'farm.cleanliness': Math.max(0, targetClean - 30) });
                    transaction.update(myFarmRef, { 'farm.moral': Math.min(100, (ownDoc.data().farm.moral ?? 100) + 3) });
                }));
                if (active()) {
                    this.sendSystemNotification(`${playerName}幫${context.name || '村落主人'}打掃了雞舍`);
                }
                return { status: 'success' };
            } catch (error) {
                const message = error?.message || '打掃失敗，請稍後重試。';
                if (/已經乾淨/.test(message)) {
                    if (active()) this.showFloatingText('對方雞舍已經乾淨囉！', '#FFFFFF', 16, 195, 150);
                    return { status: 'already-clean' };
                }
                const uncertain = isUncertainSteal(error);
                if (active() && !this.coopCleanDialog) this.showFloatingText(uncertain ? '打掃結果尚未確認，請再點雞舍確認原交易。' : message, '#F44336', 14, 195, 150);
                return { status: 'error', uncertain, message };
            }
        })();
        this.cleaningRequest = work;
        void work.finally(() => { if (this.cleaningRequest === work) this.cleaningRequest = null; });
        return work;
    }

    renderTargetCleanliness() {
        const cleanVal = this.targetFarmData ? (this.targetFarmData.cleanliness || 0) : 0;
        if(this.renderedTargetCleanliness===cleanVal)return;
        this.renderedTargetCleanliness=cleanVal;this.rubbishGroup.clear(true, true);
        if (cleanVal > 50) {
            const count = Math.min(12, Math.floor((cleanVal - 50) / 4) + 2);
            for (let i = 0; i < count; i++) {
                const area = getHenWalkArea(this);
                let rx = Phaser.Math.Between(area.left, area.right);
                let ry = Phaser.Math.Between(area.top, area.bottom);
                this.rubbishGroup.add(this.add.image(rx, ry, 'rubbish').setDepth(2));
            }
        }
    }

    syncTargetHens() {
        if (!this.targetFarmData) return;
        const hensState = outdoorHens(this.targetFarmData);
        const henCount = hensState.length;
        const now = Date.now();
        setCoopSize(this.coop, this.targetFarmData.coopLevel);
        // 蛋數、金幣或冷卻更新不改變雞隻外觀，保留原精靈與點擊事件，避免整群跳動。
        const visualKey = JSON.stringify(hensState.map(h => [h.id, h.breed, !!h.isSick, h.sickTimestamp || 0, !!(h.isSick && h.sickTimestamp && now - h.sickTimestamp > 24 * 3600000)]));
        if (visualKey === this.henVisualKey) return;
        this.henVisualKey = visualKey;

        this.hensGroup.forEach(h => {
            h.walkTimer?.remove();
            this.tweens.killTweensOf(h);
            if (h.statusIcon) {
                this.tweens.killTweensOf(h.statusIcon);
                h.statusIcon.destroy();
            }
            h.destroy();
        });
        this.hensGroup = [];

        for (let i = 0; i < henCount; i++) {
            const { x: cx, y: cy } = randomHenPosition(this);
            // 加入 setScale(2)
            let newHen = addPoultrySprite(this, hensState[i], cx, cy);
            this.sizeStealTarget(newHen);

            const hState = hensState[i] || {};
            newHen.hState = hState;
            if (hState.isSick) {
                newHen.play(poultryAnim(newHen, 'idle'), true);
                const sickDuration = hState.sickTimestamp ? (now - hState.sickTimestamp) : 0;
                let iconKey = (sickDuration > 24 * 3600 * 1000) ? 'skull' : 'sick_pelt';
                let icon = this.add.image(cx, cy - 25, iconKey).setDepth(11);
                newHen.statusIcon = icon;
            } else {
                newHen.play(poultryAnim(newHen, 'idle'), true);
            }

            newHen.on('pointerdown', () => {
                if (farmActionsBlocked(this, hasPendingBackendBattle())) return;
                // 同步放大偷蛋點擊時的比例
                if (!this.isStealing) this.tweens.add({ targets: newHen, y: newHen.y - 15, scaleX: newHen.baseScale * 1.1, scaleY: newHen.baseScale * 0.9, duration: 100, yoyo: true });
                this.attemptSteal(newHen);
            });

            this.hensGroup.push(newHen);
            this.wanderSingleHen(newHen);
        }
    }

    sizeStealTarget(hen) {
        if (!hen?.input) return;
        const zoom = farmView(this).zoom;
        const width = Math.max(hen.width, 44 / zoom / Math.abs(hen.scaleX));
        const height = Math.max(hen.height, 44 / zoom / Math.abs(hen.scaleY));
        hen.input.hitArea = new Phaser.Geom.Rectangle((hen.width - width) / 2, (hen.height - height) / 2, width, height);
        hen.input.hitAreaCallback = Phaser.Geom.Rectangle.Contains;
        hen.input.customHitArea = true;
    }

    wanderSingleHen(henSprite, fleeing = false) {
        if (!henSprite?.active || (henSprite.hState?.isSick && !fleeing)) return;
        const route = planHenPath(this, henSprite, getHenWanderArea(this));
        henSprite.walkPath = route.points;
        henSprite.isEvading = route.evading;
        const step = () => {
            if (!henSprite.active) return;
            const target = henSprite.walkPath[0];
            if (!target) {
                henSprite.walkTween = null;
                henSprite.isEvading = false;
                henSprite.play(poultryAnim(henSprite, 'idle'), true);
                henSprite.walkTimer = this.time.delayedCall(
                    getThreatZones(this).length ? 500 : Phaser.Math.Between(1000, 3000),
                    () => this.wanderSingleHen(henSprite));
                return;
            }
            henSprite.setFlipX(target.x < henSprite.x).play(poultryAnim(henSprite, 'walk'), true);
            const distance = Phaser.Math.Distance.Between(henSprite.x, henSprite.y, target.x, target.y);
            henSprite.walkTween = this.tweens.add({
                targets: henSprite, x: target.x, y: target.y,
                duration: Math.max(100, distance * (route.evading ? 7 : 20)), ease: 'Linear',
                onComplete: () => {
                    if (!henSprite.active) return;
                    henSprite.walkPath.shift();
                    step();
                }
            });
        };
        step();
    }

    async sendSystemNotification(messageContent) {
        try {
            const configDoc = await getDoc(doc(db, "groups", CURRENT_GROUP_ID, "settings", "gameConfig"));
            if (configDoc.exists() && configDoc.data().targetRoomId) {
                const targetRoomId = configDoc.data().targetRoomId;
                const room = await getDoc(doc(db, 'rooms', targetRoomId));
                if (!room.exists() || room.data().groupId !== CURRENT_GROUP_ID) return;
                const now = new Date();
                const timeStr = `${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`;
                const finalText = `${messageContent}\n${timeStr}`;
                await addDoc(collection(db, "messages"), { groupId: CURRENT_GROUP_ID, roomId: targetRoomId, sender: "村落廣播", text: finalText, time: timeStr, timestamp: serverTimestamp(), isSystem: true });
                await updateDoc(doc(db, "rooms", targetRoomId), { lastMessage: `村落廣播: ${messageContent}`, lastMessageTime: serverTimestamp() });
            }
        } catch (e) { console.error("發送廣播失敗:", e); }
    }

    showDizzyEffect(x, y) {
        const star1 = this.add.image(x - 15, y - 10, 'star').setDepth(40);
        const star2 = this.add.image(x + 15, y - 20, 'star').setDepth(40);
        const star3 = this.add.image(x, y - 30, 'star').setDepth(40);
        
        [star1, star2, star3].forEach(star => {
            this.tweens.add({
                targets: star, y: star.y - 30, angle: 360, alpha: 0,
                duration: 600 + Phaser.Math.Between(0, 300),
                onComplete: () => star.destroy()
            });
        });
    }

    spawnTigerEvent() {
        warmBattleReward();
        if(giantBlocksFarm(this))return;
        this.isTigerDefeated = false;
        const battle=battleContext(this,'tiger',crypto.randomUUID()),health=maximumHealth(battle,'tiger');
        this.tigerHitCount=health-battle.health;
        const weapon = equippedWeapon(this.myFarmData);
        const damage = weaponDamage(weapon, 'tiger');
        const spawn = predatorSpawnPoint(this, 'tiger');
        this.tiger = createPredator(this, 'tiger', spawn.x, spawn.y);
        this.club = this.add.image(0, 0, weapon.icon).setOrigin(0.5).setDisplaySize(weapon.icon === 'katana' ? 86 : 64, 86).setDepth(30).setVisible(false);
        const warnText=this.add.text(195,184,'',{fontSize:'13px',color:'#fff0cf'}).setOrigin(.5).setDepth(35);
        this.tiger.warning=warnText;
        this.tigerHUD=new BattleHealthHUD(this,{battle,kind:'tiger',durationMs:TIGER_DEADLINE_MS,sprite:this.tiger,status:warnText,onSync:value=>{this.tigerHitCount=health-value;}});
        this.tigerArchery=predatorArchery(this,'tiger',battle,this.tigerHUD);

        this.tigerTween = this.tweens.add({
            targets: this.tiger, ...predatorDestination(this, 'tiger'), duration: PREDATOR_APPROACH_MS, ease: 'Linear',
            onComplete: () => startPredatorPatrol(this, this.tiger),
        });

        this.tiger.moveTween = this.tigerTween;
        // Patrolling and attacking are visual only; keep the original 50s deadline.
        this.tiger.deadlineTimer = this.time.delayedCall(FARM_BACKEND_ENABLED?Math.max(1,this.backendChallenge.deadline-farmNow()):TIGER_DEADLINE_MS, () => {
            if (!this.isTigerDefeated) this.tigerEscapes();
        });
        this.tiger.on('pointerdown', (pointer) => {
            if (this.tigerArchery?.selected || this.isTigerDefeated || !this.tiger.active || this.tiger.getData('resolved')) return;
            if(FARM_BACKEND_ENABLED&&farmNow()>=battle.deadline){this.tigerEscapes();return;}
            const dealt=battleHit(this,battle,'melee',weapon,pointer);if(!dealt)return;
            this.tigerHitCount += dealt;this.tigerHUD.damage(dealt,this.tiger);this.tigerHUD.setHealth(Math.max(0,health-this.tigerHitCount));
            hitPredator(this.tiger);
            this.club.setPosition(pointer.x + 15, pointer.y - 15).setVisible(true).setAngle(-45);
            this.tweens.add({ targets: this.club, angle: 45, duration: 50, yoyo: true, onComplete: () => this.club.setVisible(false) });
            
            if (damage > 1) { this.showDizzyEffect(pointer.x, pointer.y - 30); }
            if (this.tigerHitCount >= health) { this.defeatTiger(); }

        });
        this.avoidPredators();
    }

    defeatTiger() {
        this.tigerHUD?.stop();
        this.isTigerDefeated = true; if (this.tigerTween) this.tigerTween.stop();
        if (!finishPredator(this.tiger, 'dead')) return;
        this.club.setVisible(false);
        this.tweens.add({ targets: this.tiger, alpha: 0, y: this.tiger.y - 50, duration: 1500, delay: 1000, onComplete: () => this.tiger.destroy() });

        const encounterId = this.tiger.getData('encounterId'), token=this.visitToken;
        (FARM_BACKEND_ENABLED?settleBackendBattle(this.backendChallenge.id):this.runVisitTransaction(async (t) => {
            const snap = await t.get(myFarmRef);
            if (!snap.exists() || !snap.data()?.farm) return false;
            const farm = snap.data().farm;
            const updates = killProgressPatch(farm, 'tiger', encounterId);
            if (!Object.keys(updates).length) return false;
            const hasSpace = getUsedSpace(farm) < (farm.warehouseLimit || 10);
            if (hasSpace) updates['farm.tigerPelts'] = (farm.tigerPelts || 0) + 1;
            t.update(myFarmRef, updates);
            return hasSpace;
        }).then(success=>({id:encounterId,outcome:'win',hasSpace:success}))).then(async result => {
            if(!this.sys.isActive()||this.visitToken!==token)return;
            const presented=await showBattleReward(this,result,'tiger',{groupId:CURRENT_GROUP_ID,accountId:CURRENT_ACCOUNT_ID});
            this.tigerHUD?.hide();
            if(!this.sys.isActive()||this.visitToken!==token)return;
            if(!presented)this.showFloatingText(result.outcome==='win'?(result.hasSpace?'獲得 虎皮 +1':'打贏了！但倉庫滿了...'):'未獲得戰利品', '#FFF',20,195,422);
            if(result.outcome==='win'&&result.hasSpace)this.sendSystemNotification(`${playerName}在${this.targetName}家中擊退老虎`);
        }).catch(e => console.error(e));
    }

    tigerEscapes() {
        const token=this.visitToken;
        this.tigerHUD?.stop();
        if (!finishPredator(this.tiger, 'run')) return;
        this.club.setVisible(false);
        this.tweens.add({ targets: this.tiger, alpha: 0, x: this.tiger.x + 100, duration: 1000, onComplete: () => this.tiger.destroy() });
        (FARM_BACKEND_ENABLED?settleBackendBattle(this.backendChallenge.id):this.runVisitTransaction(async (t) => {
            const snap = await t.get(myFarmRef);
            if (!snap.exists() || !snap.data()?.farm) return;
            const farm = snap.data().farm;
            t.update(myFarmRef, { "farm.coins": Math.max(0, (farm.coins || 0) - 5) });
        })).then(async result=>{
            if(!this.sys.isActive()||this.visitToken!==token)return;
            this.tigerHUD?.hide();
            if(result?.outcome==='win'){
                await showBattleReward(this,result,'tiger',{groupId:CURRENT_GROUP_ID,accountId:CURRENT_ACCOUNT_ID});return;
            }
            this.showFloatingText(`老虎離開了！損失 ${result?.coinsLost??5} 金幣`, '#F44336',16);
        }).catch(e=>{if(!this.sys.isActive()||this.visitToken!==token)return;this.tigerHUD?.countdown.unconfirmed();console.error(e);});
    }

    spawnWolfEvent() {
        warmBattleReward();
        if(giantBlocksFarm(this))return;
        this.isWolfDefeated = false;
        const battle=battleContext(this,'wolf',crypto.randomUUID()),health=maximumHealth(battle,'wolf');
        this.wolfHitCount=health-battle.health;
        const weapon = equippedWeapon(this.myFarmData);
        const damage = weaponDamage(weapon, 'wolf');
        const spawn = predatorSpawnPoint(this, 'wolf');
        this.wolf = createPredator(this, 'wolf', spawn.x, spawn.y);
        this.club = this.add.image(0, 0, weapon.icon).setOrigin(0.5).setDisplaySize(weapon.icon === 'katana' ? 86 : 64, 86).setDepth(30).setVisible(false);
        const warnText=this.add.text(195,184,'',{fontSize:'13px',color:'#fff0cf'}).setOrigin(.5).setDepth(35);
        this.wolf.warning=warnText;
        this.wolfHUD=new BattleHealthHUD(this,{battle,kind:'wolf',durationMs:WOLF_DEADLINE_MS,sprite:this.wolf,status:warnText,onSync:value=>{this.wolfHitCount=health-value;}});
        this.wolfArchery=predatorArchery(this,'wolf',battle,this.wolfHUD);

        this.wolfTween = this.tweens.add({
            targets: this.wolf, ...predatorDestination(this, 'wolf'), duration: PREDATOR_APPROACH_MS, ease: 'Linear',
            onComplete: () => startPredatorPatrol(this, this.wolf),
        });

        this.wolf.moveTween = this.wolfTween;
        // Patrol attacks are visual; the original egg-loss deadline stays 60s.
        this.wolf.deadlineTimer = this.time.delayedCall(FARM_BACKEND_ENABLED?Math.max(1,this.backendChallenge.deadline-farmNow()):WOLF_DEADLINE_MS, () => {
            if (!this.isWolfDefeated) this.wolfEscapes();
        });
        this.wolf.on('pointerdown', (pointer) => {
            if (this.wolfArchery?.selected || this.isWolfDefeated || !this.wolf.active || this.wolf.getData('resolved')) return;
            if(FARM_BACKEND_ENABLED&&farmNow()>=battle.deadline){this.wolfEscapes();return;}
            const dealt=battleHit(this,battle,'melee',weapon,pointer);if(!dealt)return;
            this.wolfHitCount += dealt;this.wolfHUD.damage(dealt,this.wolf);this.wolfHUD.setHealth(Math.max(0,health-this.wolfHitCount));
            hitPredator(this.wolf);
            
            this.club.setPosition(pointer.x + 15, pointer.y - 15).setVisible(true).setAngle(-45);
            this.tweens.add({ targets: this.club, angle: 45, duration: 50, yoyo: true, onComplete: () => this.club.setVisible(false) });
            
            if (damage > 1) { this.showDizzyEffect(pointer.x, pointer.y - 30); }
            if (this.wolfHitCount >= health) { this.defeatWolf(); }

        });
        this.avoidPredators();
    }

    defeatWolf() {
        this.wolfHUD?.stop();
        this.isWolfDefeated = true; if (this.wolfTween) this.wolfTween.stop();
        if (!finishPredator(this.wolf, 'dead')) return;
        this.club.setVisible(false);
        this.tweens.add({ targets: this.wolf, alpha: 0, y: this.wolf.y - 50, duration: 1500, delay: 1000, onComplete: () => this.wolf.destroy() });

        const encounterId = this.wolf.getData('encounterId'), token=this.visitToken;
        (FARM_BACKEND_ENABLED?settleBackendBattle(this.backendChallenge.id):this.runVisitTransaction(async (t) => {
            const snap = await t.get(myFarmRef);
            if (!snap.exists() || !snap.data()?.farm) return false;
            const farm = snap.data().farm;
            const updates = killProgressPatch(farm, 'wolf', encounterId);
            if (!Object.keys(updates).length) return false;
            const hasSpace = getUsedSpace(farm) < (farm.warehouseLimit || 10);
            if (hasSpace) updates['farm.wolfFangs'] = (farm.wolfFangs || 0) + 1;
            t.update(myFarmRef, updates);
            return hasSpace;
        }).then(success=>({id:encounterId,outcome:'win',hasSpace:success}))).then(async result => {
            if(!this.sys.isActive()||this.visitToken!==token)return;
            const presented=await showBattleReward(this,result,'wolf',{groupId:CURRENT_GROUP_ID,accountId:CURRENT_ACCOUNT_ID});
            this.wolfHUD?.hide();
            if(!this.sys.isActive()||this.visitToken!==token)return;
            if(!presented)this.showFloatingText(result.outcome==='win'?(result.hasSpace?'獲得 狼牙 +1':'打贏了！但倉庫滿了...'):'未獲得戰利品', '#FFF',20,195,422);
            if(result.outcome==='win'&&result.hasSpace)this.sendSystemNotification(`${playerName}在${this.targetName}家中擊退大野狼`);
        }).catch(e => console.error(e));
    }

    wolfEscapes() {
        const token=this.visitToken;
        this.wolfHUD?.stop();
        if (!finishPredator(this.wolf, 'run')) return;
        this.club.setVisible(false);
        this.tweens.add({ targets: this.wolf, alpha: 0, x: this.wolf.x + 100, duration: 1000, onComplete: () => this.wolf.destroy() });
        (FARM_BACKEND_ENABLED?settleBackendBattle(this.backendChallenge.id):this.runVisitTransaction(async (t) => {
            const targetRef = doc(db, "groups", this.targetGroupId, "users", this.targetAccountId);
            const targetDoc = await t.get(targetRef);
            if (!targetDoc.exists() || !targetDoc.data()?.farm) return;
            const targetFarm = targetDoc.data().farm;
            if (targetFarm && (targetFarm.eggsReady || 0) > 0) { t.update(targetRef, takePoultryEgg(targetFarm, Math.random()).patch); }
        })).then(async result=>{
            if(!this.sys.isActive()||this.visitToken!==token)return;
            this.wolfHUD?.hide();
            if(result?.outcome==='win'){
                await showBattleReward(this,result,'wolf',{groupId:CURRENT_GROUP_ID,accountId:CURRENT_ACCOUNT_ID});return;
            }
            this.showFloatingText('大野狼偷走了一顆蛋逃跑了！', '#F44336',18);
        }).catch(e=>{if(!this.sys.isActive()||this.visitToken!==token)return;this.wolfHUD?.countdown.unconfirmed();console.error(e);});
    }

    async searchCabbage(cabSprite) {
        if (farmActionsBlocked(this, hasPendingBackendBattle()) || this.gardenSearching) return;
        const token = this.farmSceneToken || this.visitToken;
        const active = () => this.sys.isActive() && token === (this.farmSceneToken || this.visitToken);
        this.gardenSearching = true;
        try {
            if (!active()) return;
            await this.searchGardenPlant(cabSprite);
        } finally { if (active()) this.gardenSearching = false; }
    }

    async searchGardenPlant(cabSprite) {
        if (farmActionsBlocked(this, hasPendingBackendBattle())) return;
        if (!this.myFarmData || cabSprite.isAnimating) return;
        cabSprite.isAnimating = true;
        this.tweens.add({ targets: cabSprite, y: cabSprite.y - 10, duration: 100, yoyo: true, onComplete: () => cabSprite.isAnimating = false });

        if(FARM_BACKEND_ENABLED){
            try{const result=await farmCommand('searchGarden',visitPayload(this));if(result.caught&&this.gardenFeedback?.alive)this.gardenFeedback.show(result.foundType,cabSprite.x,cabSprite.y);}
            catch(error){this.showFloatingText(error.message||'未能收入倉庫，請重試','#F44336',14,cabSprite.x,cabSprite.y);}
            return;
        }
        const usedSpace = getUsedSpace(this.myFarmData);
        const limit = this.myFarmData.warehouseLimit || 10;
        const foundType = gardenFindForRoll(Phaser.Math.Between(1, GARDEN_ROLL_SIZE));
        if (!foundType) return;
        const feedback = this.gardenFeedback;

        if (usedSpace >= limit) { this.showFloatingText('我的倉庫滿了！', '#F44336', 16, cabSprite.x, cabSprite.y); return; }
        try {
            const caught = await this.runVisitTransaction(async (t) => {
                const snap = await t.get(myFarmRef);
                if (!snap.exists() || !snap.data()?.farm) throw new Error('農莊資料不存在。');
                const farm = snap.data().farm;
                if (farm.moleChallenge || getUsedSpace(farm) >= (farm.warehouseLimit || 10)) return false;
                t.update(myFarmRef, { [`farm.${foundType}`]: (farm[foundType] || 0) + 1, 'farm.gardenCatchCount': (farm.gardenCatchCount || 0) + 1 });
                return true;
            });
            if (!feedback?.alive) return;
            if (caught) feedback.show(foundType, cabSprite.x, cabSprite.y);
            else this.showFloatingText('我的倉庫滿了！', '#F44336', 16, cabSprite.x, cabSprite.y);
        } catch (e) {
            console.error(e);
            if (feedback?.alive) this.showFloatingText('未能收入倉庫，請稍後再試', '#F44336', 14, cabSprite.x, cabSprite.y);
        }
    }

    async sendStealRequest(action, payload) {
        const timing = this.stealTiming;
        timing.requestAt ??= performance.now();
        const send = () => {
            const context = readGameContext();
            if (!this.sys.isActive() || this.visitToken !== timing.token || context.accountId !== CURRENT_ACCOUNT_ID || context.groupId !== CURRENT_GROUP_ID) {
                throw Object.assign(new Error('已離開原村落，原交易保留待確認'), { code: 'ops/context-changed' });
            }
            return farmCommand(action, payload);
        };
        const result = await confirmStealRequest(send, error => {
            if (!this.sys.isActive() || this.visitToken !== timing.token) throw error;
            this.stealUncertain = true;
            this.stealFeedback.setText('結果確認中').setVisible(true);
        });
        timing.responseAt = performance.now();
        return result;
    }

    async attemptSteal(target = this.coopEgg) {
        if (this.coopCleanDialog || this.coopCleanOpening || this.cleaningRequest || farmActionsBlocked(this, hasPendingBackendBattle()) || this.isStealing || this.eggResultDialog || this.visitEncounterPending) return;
        const recovery = FARM_BACKEND_ENABLED ? pendingStealCommand(visitPayload(this)) : null;
        if (!recovery && (this.preparingGiant || this.preparingMole || this.preparingCobra || !this.myFarmData || !this.targetFarmData || (!FARM_BACKEND_ENABLED && !this.hasRolledEncounter))) {
            this.showFloatingText('雞舍確認中，請稍候…', '#FFD54F', 15);
            return;
        }
        const predator = [this.wolf, this.tiger].find(sprite => sprite?.active && !sprite.getData('resolved'));
        if (!recovery && predator) {
            this.showFloatingText('請先擊退怪物並完成結算！', '#FFD54F', 16);
            return;
        }
        const activeBoss = [this.capybaraEncounter,this.hornetEncounter, this.giantEncounter, this.moleEncounter, this.cobraEncounter, this.eagleEncounter, this.gorillaEncounter, this.dragonEncounter].find(boss => boss && !boss.destroyed && !boss.settled);
        if (!recovery && activeBoss) {
            this.showFloatingText(`請先擊退${activeBoss.spec.name}並完成結算！`, '#FFD54F', 16);
            return;
        }
        const safeX = 195, safeY = 422 - 60;
        const key = villageTargetKey(this.targetGroupId, this.targetAccountId);
        const blockedUntil = farm => stealBlockedUntil(farm, key, this.targetGroupId === CURRENT_GROUP_ID ? this.targetAccountId : null);
        if (!recovery && farmNow() < Math.max(blockedUntil(this.myFarmData), this.lastStealBlockedUntil)) {
            this.showFloatingText('剛偷過這座雞舍，請稍後再來！', '#F44336', 15, safeX, safeY);
            return;
        }
        if (!recovery && (!this.targetFarmData || (this.targetFarmData.eggsReady || 0) <= 0)) {
            this.emptyClickCount++;
            if (this.emptyClickCount >= 5) {
                this.showFloatingText('沒蛋啦還一直點~咕咕', '#F44336', 16, safeX, safeY);
                this.hensGroup.forEach(hen => {
                    hen.setTint(0xff0000);
                    this.time.delayedCall(500, () => { if (hen.active) hen.clearTint(); });
                    this.tweens.add({ targets: hen, y: hen.y - 25, duration: 100, yoyo: true, repeat: 1 });
                });
                this.emptyClickCount = 0;
            } else this.showFloatingText('人家現在沒蛋啦！', '#ffffff', 18, safeX, safeY);
            return;
        }
        if (!recovery && getUsedSpace(this.myFarmData) >= (this.myFarmData.warehouseLimit || 10)) {
            this.showFloatingText('你的倉庫滿了，偷不了！', '#F44336', 15, safeX, safeY);
            return;
        }
        this.emptyClickCount = 0;
        this.isStealing = true;
        const timing = this.stealTiming = { clickAt: performance.now(), token: this.visitToken };
        this.stealUncertain = !!recovery;
        this.stealTarget = target;
        const previousTint = target?.isTinted ? [target.tintTopLeft, target.tintTopRight, target.tintBottomLeft, target.tintBottomRight] : null;
        target?.setTint(0xbda675);
        requestAnimationFrame(() => { if (this.stealTiming === timing) timing.feedbackAt = performance.now(); });
        this.stealFeedback.setVisible(false);
        const slowHint = setTimeout(() => {
            if (this.isStealing && this.visitToken === timing.token) this.stealFeedback.setText(this.stealUncertain ? '結果確認中' : '正在偷蛋…').setVisible(true);
        }, 500);
        const targetRef = doc(db, 'groups', this.targetGroupId, 'users', this.targetAccountId);
        const roll = Math.random(); // A Firestore retry keeps the same attempt outcome.
        const eggRoll = Math.random();
        const visitMailRef = doc(db, 'groups', this.targetGroupId, 'users', this.targetAccountId, 'farm_notifications', `visit-${crypto.randomUUID()}`);
        const visitTime = Date.now();
        const attemptId = crypto.randomUUID();
        const token = this.visitToken;
        try {
            // hasRolledEncounter 只代表已開始檢查；慢網路時須等待同一個後端確認工作。
            // 再確認也可恢復被其他分頁／裝置切換的拜訪目標，後端仍驗證怪物及權限。
            let combinedSteal;
            if (recovery?.action === 'stealEgg') combinedSteal = await this.sendStealRequest(recovery.action, recovery.payload);
            else if (FARM_BACKEND_ENABLED && !await this.startVisitEncounter({ verify: true, stealWhenClear: true, recovery, onSteal: result => { combinedSteal = result; } })) return;
            if (!this.sys.isActive() || this.visitToken !== token) return;

            const rankingClock = holidayClock(this.game);
            if(!FARM_BACKEND_ENABLED)await rankingClock.refresh();
            // 新後端同一交易完成確認與偷蛋；舊後端／仍在初次確認時保留原直接偷蛋流程。
            const result = combinedSteal || await (FARM_BACKEND_ENABLED ? this.sendStealRequest('stealEgg', visitPayload(this)) : this.runVisitTransaction(async transaction => {
                const targetDoc = await transaction.get(targetRef);
                const ownDoc = await transaction.get(myFarmRef);
                const target = targetDoc.data()?.farm, own = ownDoc.data()?.farm;
                const sourceGroup = await transaction.get(doc(db, 'groups', CURRENT_GROUP_ID));
                if (!target || !own) throw new Error('農場資料不存在。');
                const now = Date.now();
                if (now < blockedUntil(own)) throw new Error('這座雞舍仍在禁偷時間內，請稍後再來！');
                if ((target.eggsReady || 0) <= 0) throw new Error('手腳太慢，蛋不見了！');
                if (getUsedSpace(own) >= (own.warehouseLimit || 10)) throw new Error('你的倉庫滿了，偷不了！');
                const moral = own.moral ?? 100;
                const interception = guardDogInterception(target, roll, now);
                const notify = interception ? await prepareGuardDogNotice(transaction, {
                    groupId: this.targetGroupId, accountId: this.targetAccountId, ownerName: this.targetName,
                    thiefName: playerName, breedName: interception.breed.name, blockMs: interception.breed.blockMs, id: attemptId, now,
                }) : null;
                const updates = { [`farm.villageStealCooldowns.${key}`]: now,
                    [`farm.villageStealBlockedUntil.${key}`]: now + (interception?.breed.blockMs || STEAL_COOLDOWN_MS),
                    'farm.moral': Math.max(0, moral - 5) };
                let eggName, selectedEgg;
                if (!interception) {
                    const egg = takePoultryEgg(target, eggRoll);
                    selectedEgg = egg;
                    const itemKey = BREEDS[egg.breed].eggKey;
                    updates[`farm.${itemKey}`] = (own[itemKey] || 0) + 1;
                    Object.assign(updates, reportingCounterPatch(own, 'reportStolenEggs', 1));
                    Object.assign(updates, theftRankingPatch(own, { now: rankingClock.now(), publicVillage: isPublicVillage(sourceGroup.data()) }));
                    eggName = BREEDS[egg.breed].eggName;
                    transaction.update(targetRef, egg.patch);
                    transaction.set(visitMailRef, visitorNotice(visitTime));
                }
                notify?.();
                transaction.update(myFarmRef, updates);
                return { success: !interception, eggName, blockMs: interception?.breed.blockMs || 0, transactionId: attemptId,
                    totalEggs: interception ? 0 : selectedEgg.quantity, eggBreed: interception ? null : selectedEgg.breed,
                    eggSources: interception ? [] : [{ henId: null, breed: selectedEgg.breed, quantity: selectedEgg.quantity }] };
            }));
            timing.responseAt ??= performance.now();
            clearTimeout(slowHint);
            this.stealFeedback.setVisible(false);
            if (!this.sys.isActive() || this.visitToken !== token) return;
            if (Number.isFinite(result.blockedUntil)) this.lastStealBlockedUntil = result.blockedUntil;
            let presented = false;
            if (result.success && result.totalEggs !== 0) {
                try {
                    const ui = await loadStealResultUI();
                    if (!this.sys.isActive() || this.visitToken !== token) return;
                    presented = !!await ui.openStealResult(this, result, { accountId: CURRENT_ACCOUNT_ID, groupId: CURRENT_GROUP_ID });
                } catch {
                    console.warn('farm-steal-result-display-failure');
                }
                if (!this.sys.isActive() || this.visitToken !== token) return;
            }
            if (!presented) this.showFloatingText(result.success ? (result.totalEggs === 0 ? '這次沒有偷到雞蛋' : `偷到${result.eggName || '雞蛋'}`) : `被護衛犬攔截！這座雞舍禁偷 ${result.blockMs / 3600000} 小時`, result.success ? '#FFD54F' : '#F44336', 18, safeX, safeY);
            if (!result.success) { this.cameras.main.shake(300, 0.01); this.guardDogController?.bark(); }
            timing.visibleAt = performance.now();
            requestAnimationFrame(() => {
                if (this.stealTiming !== timing) return;
                this.lastStealTiming = { feedbackMs: Math.round((timing.feedbackAt || timing.visibleAt) - timing.clickAt), requestMs: Math.round((timing.requestAt || timing.clickAt) - timing.clickAt), responseMs: Math.round(timing.responseAt - timing.clickAt), resultMs: Math.round(performance.now() - timing.clickAt), renderMs: Math.round(performance.now() - timing.responseAt) };
                console.info('farm-theft-flow', this.lastStealTiming);
            });
            if (result.success) this.sendSystemNotification(`${playerName}在${this.targetGroupName || '群組'}村落偷了${this.targetName}的雞蛋`);
        } catch (error) {
            if (this.sys.isActive() && this.visitToken === token) {
                this.stealUncertain = isUncertainSteal(error);
                this.showFloatingText(this.stealUncertain ? '結果確認中，請再點母雞確認原交易' : `${error.message || error}`, '#F44336', 16, safeX, safeY);
                this.cameras.main.shake(300, 0.01);
            }
        } finally {
            clearTimeout(slowHint);
            if (this.visitToken === token) {
                this.isStealing = false; this.stealFeedback.setVisible(false);
                if (target?.active) {
                    if (previousTint) target.setTint(...previousTint);
                    else target.clearTint();
                }
                this.stealTarget = null;
                if (pendingStealCommand(visitPayload(this))) this.stealFeedback.setText('結果確認中，請再點母雞').setVisible(true);
            }
        }
    }

    showFloatingText(msg, color, fontSize = 22, x = 195, y = 362) {
        const floatTxt = this.add.text(x, y, msg, { fontSize: `${fontSize}px`, fontFamily: 'monospace', color: color, fontStyle: 'bold', stroke: '#000000', strokeThickness: 3, align: 'center' }).setOrigin(0.5).setDepth(20);
        this.tweens.add({ targets: floatTxt, y: floatTxt.y - 40, alpha: 0, duration: 1500, onComplete: () => floatTxt.destroy() });
    }
    showNoticeText(msg, color, fontSize, x, y) {
        if (this.noticeTxt) this.noticeTxt.destroy();
        this.noticeTxt = this.add.text(x, y, msg, { fontSize: `${fontSize}px`, color: color, fontStyle: 'bold', stroke: '#000', strokeThickness: 2, backgroundColor: 'rgba(0,0,0,0.7)', padding: { x: 8, y: 8 } }).setOrigin(0.5).setDepth(20);
        this.tweens.add({ targets: this.noticeTxt, alpha: 0, duration: 3500, delay: 2000, onComplete: () => { if(this.noticeTxt) this.noticeTxt.destroy(); } });
    }
}
