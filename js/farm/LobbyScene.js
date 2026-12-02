import {farmPresentationAssets} from './farm-presentation.js';
import {equippedWeapon} from './combat-rules.js';
import { farmLoading } from './loading-ui.js';
import { mountHalloween } from './halloween.js';
import { preloadSceneAssets, finishSceneAssets, ensureAssets, bossAssets,navigateFarmScene } from './assets.js';
import { onSceneExit } from './scene-cleanup.js';
import { configureFarmViewport } from './viewport.js';
import { readFarm } from '../live-reads.js';
import { villageButton, selectVillageButton, villageText } from './village-ui.js';
import { addFarmBackground } from './scenery.js';
import { db } from '../firebase-config.js';
import { doc, getDoc } from 'https://www.gstatic.com/firebasejs/12.19.0/firebase-firestore.js';
import { CURRENT_GROUP_ID, CURRENT_ACCOUNT_ID } from './constants.js';
import { isPublicVillage, villageTitle, filterVillages, listPublicVillages, loadVillageFarms, readVillageAccess } from './villages.js';

export default class LobbyScene extends Phaser.Scene {
    constructor() { super({ key: 'LobbyScene' }); }

    preload() { preloadSceneAssets(this); }

    init(data = {}) { this.selectedGroupId = data.targetGroupId || CURRENT_GROUP_ID; this.openPublic = data.openPublic || false; this.notice = data.notice || ''; }

    create() {
        if (!finishSceneAssets(this)) return;
        configureFarmViewport(this);
        this.lobbyToken = Symbol('lobby');
        this.requestId = (this.requestId || 0) + 1;
        this.entering = false;
        this.entryAttempt = null;
        this.entryLoading = false;
        this.entryLoadingHandoff = false;
        this.mode = 'own';
        this.page = 1;
        this.groups = [];
        addFarmBackground(this);
        mountHalloween(this, { lobby: true });
        this.add.image(224, 50, 'ui_wood').setDisplaySize(300, 65);
        this.titleText = this.add.text(224, 50, '村落', { ...villageText, fontSize: '20px', fontStyle: 'bold', wordWrap: { width: 230 }, align: 'center' }).setOrigin(0.5);
        this.button(42, 50, '‹ 返回', () => {void navigateFarmScene(this,'MyFarmScene');}, 58);
        this.nav = this.add.container();
        this.content = this.add.container();
        this.pager = this.add.container();
        this.loadingText = this.add.text(195, 330, '正在尋找村落…', { fontSize: '16px', color: '#fff7da', stroke: '#61401f', strokeThickness: 3, backgroundColor: '#785334bb', padding: 8, wordWrap: { width: 330 }, align: 'center' }).setOrigin(0.5);
        this.statusText = this.add.text(195, 190, this.notice, { fontSize: '13px', color: '#fff7da', stroke: '#61401f', strokeThickness: 3, backgroundColor: '#785334bb', padding: 5, wordWrap: { width: 330 }, align: 'center' }).setOrigin(0.5).setVisible(!!this.notice);
        this.createSearch();
        this.swipeStart = null;
        this.input.on('pointerdown', pointer => { this.swipeStart = { x: pointer.x, y: pointer.y }; });
        this.input.on('pointerup', pointer => {
            if (!this.swipeStart || !this.publicEnabled) return;
            const dx = pointer.x - this.swipeStart.x, dy = pointer.y - this.swipeStart.y;
            if (Math.abs(dx) > 65 && Math.abs(dy) < 60) this.showPublic();
            this.swipeStart = null;
        });
        onSceneExit(this, () => { if (!this.entryLoadingHandoff) this.finishEntryLoading(); this.entryLoading = false; this.lobbyToken = null; this.requestId++; this.searchResizeObserver.disconnect(); this.searchRoot.remove(); });
        this.loadNeighbors();
    }

    // 共用啟動時的母雞動畫；只結束本場景發起的載入，避免關閉其他流程的遮罩。
    finishEntryLoading() {
        clearTimeout(this.entryLoadingTimer);this.entryLoadingTimer=null;
        if (!this.entryLoading) return;
        this.entryLoading = false;
        farmLoading.complete(true);
    }

    button(x, y, text, callback, width = 150, container = null) {
        return villageButton(this, x, y, text, callback, width, container);
    }

    syncNavigation() {
        selectVillageButton(this.ownVillageButton, this.mode === 'own');
        selectVillageButton(this.publicVillageButton, this.mode !== 'own');
    }

    createSearch() {
        const parent = document.getElementById('game-container');
        parent.style.position = 'relative';
        const root = document.createElement('div');
        root.className = 'village-search';
        root.style.display = 'none';
        const input = document.createElement('input');
        input.type = 'search'; input.placeholder = '搜尋公開村落名稱…'; input.autocomplete = 'off';
        input.setAttribute('aria-label', '搜尋公開村落'); input.setAttribute('role', 'combobox'); input.setAttribute('aria-expanded', 'false'); input.setAttribute('aria-controls', 'village-suggestions');

        const suggestions = document.createElement('ul');
        suggestions.id = 'village-suggestions'; suggestions.setAttribute('role', 'listbox');
        suggestions.className = 'village-suggestions';
        root.append(input, suggestions); parent.append(root);
        this.searchRoot = root; this.searchInput = input; this.suggestions = suggestions;
        const alignSearch = () => {
            const canvas = this.game.canvas.getBoundingClientRect(), bounds = parent.getBoundingClientRect();
            const camera = this.cameras.main, ratio = canvas.width / camera.width;
            root.style.left = `${canvas.left - bounds.left + (camera.width / 2 + (19.5 - 195) * camera.zoom) * ratio}px`;
            root.style.top = `${canvas.top - bounds.top + (camera.height / 2 + (122 - 422) * camera.zoom) * ratio}px`;
            root.style.width = `${351 * camera.zoom * ratio}px`;
        };
        this.searchResizeObserver = new ResizeObserver(alignSearch);
        this.searchResizeObserver.observe(this.game.canvas);
        alignSearch();
        input.addEventListener('input', () => { this.requestId++; this.entering = false; this.mode = 'public'; this.page = 1; this.renderPublic(); this.autocomplete(); });
        input.addEventListener('keydown', event => {
            const buttons = [...suggestions.querySelectorAll('button')];
            if (event.key === 'Escape') this.hideSuggestions();
            if (event.key === 'ArrowDown' && buttons.length) { event.preventDefault(); buttons[0].focus(); }
            if (event.key === 'Enter') { event.preventDefault(); this.showPublic(); this.hideSuggestions(); }
        });
        suggestions.addEventListener('keydown', event => {
            const buttons = [...suggestions.querySelectorAll('button')], index = buttons.indexOf(document.activeElement);
            if (event.key === 'Escape') { this.hideSuggestions(); input.focus(); }
            if (event.key === 'ArrowDown' || event.key === 'ArrowUp') { event.preventDefault(); buttons[(index + (event.key === 'ArrowDown' ? 1 : -1) + buttons.length) % buttons.length]?.focus(); }
        });
        root.addEventListener('focusout', () => queueMicrotask(() => { if (!root.contains(document.activeElement)) this.hideSuggestions(); }));
    }

    hideSuggestions() { this.suggestions.replaceChildren(); this.suggestions.style.display = 'none'; this.searchInput.setAttribute('aria-expanded', 'false'); }

    autocomplete() {
        this.hideSuggestions();
        if (!this.searchInput.value.trim()) return;
        const matches = filterVillages(this.groups, this.searchInput.value).slice(0, 6);
        for (const group of matches) {
            const item = document.createElement('li'), button = document.createElement('button');
            button.type = 'button'; button.textContent = villageTitle(group); button.setAttribute('role', 'option');

            button.addEventListener('pointerdown', event => event.preventDefault());
            button.addEventListener('click', () => { this.hideSuggestions(); this.searchInput.blur(); this.showVillage(group.id); });
            item.append(button); this.suggestions.append(item);
        }
        if (!matches.length) { const item = document.createElement('li'); item.textContent = '找不到符合的公開村落'; item.style.padding = '12px'; this.suggestions.append(item); }
        this.suggestions.style.display = 'block'; this.searchInput.setAttribute('aria-expanded', 'true');
    }

    async loadNeighbors() {
        const token = this.lobbyToken;
        try {
            this.ownGroup = await readVillageAccess(CURRENT_GROUP_ID, CURRENT_GROUP_ID, CURRENT_ACCOUNT_ID);
            if (!this.scene.isActive() || this.lobbyToken !== token) return;
            this.publicEnabled = isPublicVillage(this.ownGroup);
            this.nav.removeAll(true);
            this.ownVillageButton = this.button(105, 98, '自己的村落', () => this.showVillage(CURRENT_GROUP_ID), 160, this.nav);
            if (this.publicEnabled) {
                this.publicVillageButton = this.button(285, 98, '公開村落一覽 →', () => this.showPublic(), 170, this.nav);
                this.searchRoot.style.display = 'block';
                try { this.groups = await listPublicVillages(CURRENT_GROUP_ID); } catch { this.statusText.setText('公開列表載入失敗，請點右方按鈕重試').setVisible(true); }
            } else {
                const closed = this.button(285, 98, '封閉型村落', () => {}, 170, this.nav);
                closed.disableInteractive().setTint(0xc3b9a3);
            }
            if (!this.scene.isActive() || this.lobbyToken !== token) return;
            if (this.mode === 'public' && this.publicEnabled) this.renderPublic();
            else if (this.openPublic && this.publicEnabled) await this.showPublic();
            else await this.showVillage(this.publicEnabled ? this.selectedGroupId : CURRENT_GROUP_ID);
        } catch (error) { if (this.lobbyToken === token && this.loadingText.active) this.loadingText.setText(error.message); }
    }

    async showPublic() {
        if (!this.publicEnabled) return;
        this.finishEntryLoading();
        const request = ++this.requestId;
        this.entering = false;
        this.mode = 'public'; this.page = 1; this.hideSuggestions();
        this.content.removeAll(true); this.pager.removeAll(true); this.titleText.setText('公開村落一覽');
        this.loadingText.setText('正在載入公開村落…').setVisible(true);
        try {
            const own = await readVillageAccess(CURRENT_GROUP_ID, CURRENT_GROUP_ID, CURRENT_ACCOUNT_ID);
            if (!isPublicVillage(own)) throw new Error('自己的村落已改為封閉型。');
            const groups = await listPublicVillages(CURRENT_GROUP_ID);
            if (!this.scene.isActive() || request !== this.requestId) return;
            this.groups = groups;
            this.renderPublic();
        } catch (error) { if (request === this.requestId && this.loadingText.active) this.loadingText.setText(error.message); }
    }

    renderPublic() {
        if (!this.scene.isActive()) return;
        this.finishEntryLoading();
        this.mode = 'public'; this.syncNavigation(); this.titleText.setText('公開村落一覽'); this.content.removeAll(true); this.loadingText.setVisible(false);
        const filtered = filterVillages(this.groups, this.searchInput.value);
        const pages = Math.max(1, Math.ceil(filtered.length / 10)); this.page = Math.min(this.page, pages);
        filtered.slice((this.page - 1) * 10, this.page * 10).forEach((group, index) => {
            const x = 103 + index % 2 * 184, y = 245 + Math.floor(index / 2) * 89;
            const card = this.add.image(x, y, 'ui_parchment').setDisplaySize(174, 82).setInteractive({ cursor: 'pointer' }).setData('villageGroupId', group.id);
            const icon = this.add.image(x - 53, y - 1, 'coop').setDisplaySize(43, 41);
            const text = this.add.text(x + 19, y - 9, villageTitle(group), { fontSize: '14px', color: '#593b22', fontStyle: 'bold', align: 'center', wordWrap: { width: 103 } }).setOrigin(0.5);
            const hint = this.add.text(x + 21, y + 22, '前往村落 ›', { fontSize: '11px', color: '#526331' }).setOrigin(0.5);
            card.on('pointerover', () => card.setTint(0xffefcc));
            card.on('pointerout', () => card.clearTint());
            card.on('pointerdown', () => this.showVillage(group.id));
            this.content.add([card, icon, text, hint]);
        });
        if (!filtered.length) this.content.add(this.add.text(195, 300, '找不到符合的公開村落', { fontSize: '17px', color: '#fff7da', stroke: '#61401f', strokeThickness: 3, backgroundColor: '#785334bb', padding: 8 }).setOrigin(0.5));
        this.renderPagination(pages, page => { this.page = page; this.hideSuggestions(); this.renderPublic(); });
    }

    async showVillage(groupId) {
        this.finishEntryLoading();
        const request = ++this.requestId;
        this.entering = false;
        this.hideSuggestions(); this.mode = groupId === CURRENT_GROUP_ID ? 'own' : 'village'; this.syncNavigation(); this.page = 1;
        this.content.removeAll(true); this.pager.removeAll(true); this.loadingText.setText('正在尋找已建立的雞舍…').setVisible(true);
        try {
            const result = await loadVillageFarms(CURRENT_GROUP_ID, groupId, CURRENT_ACCOUNT_ID);
            if (!this.scene.isActive() || request !== this.requestId) return;
            this.displayGroup = result.group; this.farms = result.farms; this.titleText.setText(villageTitle(result.group));
            this.loadingText.setVisible(false); this.renderFarms();
        } catch (error) { if (this.scene.isActive() && request === this.requestId) this.loadingText.setText(error.message); }
    }

    renderFarms() {
        this.finishEntryLoading();
        this.entering = false; this.entryAttempt = null; this.loadingText.setVisible(false);
        this.content.removeAll(true);
        const pages = Math.max(1, Math.ceil(this.farms.length / 9)); this.page = Math.min(this.page, pages);
        this.farms.slice((this.page - 1) * 9, this.page * 9).forEach((member, index) => {
            const x = 80 + index % 3 * 115, y = 245 + Math.floor(index / 3) * 150;
            const house = this.add.image(x, y, 'coop').setDisplaySize(96, 90).setInteractive({ cursor: 'pointer' });
            const bg = this.add.image(x, y + 56, 'ui_wood').setDisplaySize(108, 37);
            const name = this.add.text(x, y + 56, member.name || member.accountId, { ...villageText, fontSize: '13px', wordWrap: { width: 96 }, align: 'center' }).setOrigin(0.5);
            house.on('pointerdown', async () => {
                if (this.entering) return;
                this.entering = true;
                const request = this.requestId, group = this.displayGroup, token = this.lobbyToken, page = this.page;
                const attempt = this.entryAttempt = Symbol('entry');
                let transitioning = false;
                const active = () => this.scene.isActive() && this.lobbyToken === token && this.entryAttempt === attempt && request === this.requestId && page === this.page;
                house.setTint(0xffdf91);
                this.loadingText.setVisible(false);
                this.entryLoading = true; this.entryLoadingHandoff = false;
                this.entryLoadingTimer=setTimeout(()=>{if(active())farmLoading.begin('正在確認村落與怪物狀態…');},200);
                try {
                    const groupId = group.id;
                    // 原本進場後的素材與驗證工作移到列表載入階段；不重複下載已完成的紋理。
                    const [verifiedGroup, snapshot, backend, preparation] = await Promise.all([
                        readVillageAccess(CURRENT_GROUP_ID, groupId, CURRENT_ACCOUNT_ID, getDoc, member.accountId),
                        readFarm(doc(db, 'groups', groupId, 'users', member.accountId)),
                        import('./backend-client.js'),
                        import('./visit-entry.js'),
                    ]);
                    if (!active()) return;
                    if (!snapshot.exists() || !snapshot.data().farm) throw new Error('這位成員尚未建立雞舍。');
                    farmLoading.progress(70, '正在準備村落…');
                    // Finish target scenery before starting its server battle clock.
                    await ensureAssets(this,farmPresentationAssets(snapshot.data().farm,{liveBreeds:true}));
                    if(!active())return;
                    const result = backend.FARM_BACKEND_ENABLED ? await preparation.prepareVisitEntry({ targetGroupId: groupId, targetAccountId: member.accountId, ownFarm: this.registry.get('myFarmData') }, { command: backend.farmCommand, active }) : null;
                    if (!active()) return;
                    const kind=result?.authorized?.kind;if(kind){await ensureAssets(this,[...bossAssets(kind),equippedWeapon(this.registry.get('myFarmData')).icon]);if(!active())return;}
                    const preparedEntry = result ? { ...result, handoffId:crypto.randomUUID(), sourceGroupId: CURRENT_GROUP_ID, sourceAccountId: CURRENT_ACCOUNT_ID, group: verifiedGroup, farm: snapshot.data().farm } : null;
                    farmLoading.progress(95, '即將進入村落…');
                    clearTimeout(this.entryLoadingTimer);this.entryLoadingTimer=null;
                    this.entryLoadingHandoff = true;
                    transitioning = true;
                    this.scene.start('VisitScene', { targetGroupId: groupId, targetGroupName: verifiedGroup.name, targetAccountId: member.accountId, targetName: member.name, preparedEntry });
                } catch (error) {
                    transitioning = false;
                    if (active()) this.showFloatingText(195, 185, error.message || '村落載入失敗，請再點雞舍重試。', '#FFCDD2');
                } finally {
                    if (this.lobbyToken === token && this.entryAttempt === attempt && !transitioning) {
                        this.finishEntryLoading();
                        const ownsLoading = active();
                        this.entering = false; this.entryAttempt = null;
                        if (ownsLoading && this.loadingText.active) this.loadingText.setVisible(false);
                    }
                    if (house.active && !transitioning) house.clearTint();
                }
            });
            this.content.add([house, bg, name]);
        });
        if (!this.farms.length) this.content.add(this.add.text(195, 320, '村落內還沒有其他已建立的雞舍', { fontSize: '16px', color: '#fff7da', stroke: '#61401f', strokeThickness: 3, backgroundColor: '#785334bb', padding: 8 }).setOrigin(0.5));
        this.renderPagination(pages, page => { this.page = page; this.renderFarms(); });
    }

    renderPagination(pages, change) {
        this.pager.removeAll(true);
        const numbers = [...new Set([1, this.page - 1, this.page, this.page + 1, pages].filter(page => page >= 1 && page <= pages))].sort((a, b) => a - b);
        const paper = this.add.image(195, 705, 'ui_parchment').setDisplaySize(136, 38);
        const count = this.add.text(195, 705, `第 ${this.page} / ${pages} 頁`, { fontSize: '14px', color: '#593b22', fontStyle: 'bold' }).setOrigin(0.5);
        this.pager.add([paper, count]);
        numbers.forEach((page, index) => { const button = this.button(195 + (index - (numbers.length - 1) / 2) * 50, 750, String(page), () => change(page), 40, this.pager); button.setData('page', page); selectVillageButton(button, page === this.page); });
    }

    showFloatingText(x, y, msg, color) {
        const text = this.add.text(x, y, msg, { fontSize: '14px', color, stroke: '#61401f', strokeThickness: 2, backgroundColor: '#785334dd', padding: 5, wordWrap: { width: 330 }, align: 'center' }).setOrigin(0.5).setDepth(40);
        this.tweens.add({ targets: text, alpha: 0, duration: 2500, onComplete: () => text.destroy() });
    }
}
