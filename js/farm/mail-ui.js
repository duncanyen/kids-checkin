import {activityCodes,activityCodeCard} from './activity-code.js?v=20261108-codes';
import { createGameOperationsClient, GAME_ANNOUNCEMENTS_ENABLED, GAME_REDEMPTION_ENABLED } from './operations-client.js?v=20261108-codes';
import { rewardLabel } from './operations-rewards.js';
import { db } from '../firebase-config.js';
import { createFarmMailStore, formatMailTime, WELCOME_ID } from './mail-store.js';

const el = (tag, className, text) => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
};
const button = (label, action, className = 'farm-mail-button') => {
    const node = el('button', className, label);
    node.type = 'button';
    node.addEventListener('click', action);
    return node;
};
const MAIL_SECTIONS={
    visitor:{title:'訪客明細',description:'誰來探訪雞舍？來看看村落裡的新鮮事。',icon:'visitors'},
    system:{title:'系統通知',description:'',icon:'system'},
    operations:{title:'公告欄',description:'看看最新消息，別錯過村落的熱鬧事。',icon:'announcements'},
    redeem:{title:'領取村落好禮',description:'帶著活動碼來，拆開專屬你的驚喜。',icon:'gifts'}
};
const mailArt=(category,className)=>{
    const image=el('img',className);image.src=`assets/farm/mailbox/v1/${MAIL_SECTIONS[category].icon}.webp`;
    image.alt='';image.draggable=false;image.decoding='async';image.loading='lazy';return image;
};

/**
 * 掛載村落通知、營運公告與兌換面板，協調戰鬥期間彈出及玩家操作鎖。
 * @param {Object} game - Phaser.Game，銷毀時清理面板與相關訂閱／計時器。
 * @param {{groupId: string, accountId: string}} context - 收件者群組與固定帳號。
 * @returns {void} UI 與遊戲生命週期綁定；本機已讀不影響伺服器兌換收據。
 */
export function mountFarmMail(game, context) {
    const store = createFarmMailStore(db, context);
    const operations = createGameOperationsClient(context);
    const feeds={announcements:{rows:[],cursor:null,loading:false},notifications:{rows:[],cursor:null,loading:false}};
    let operationsTimer=null,pendingPopupId=null,nextPopupCheck=0,feedRequest=null,feedKnown=null;
    const categories=['visitor','system','operations','redeem'];
    const redemption={phase:'idle',code:'',result:null,error:''};
    let runtimeSettings={redemptionEnabled:true,pauseMessage:'此營運功能暫停開放，請稍後再試。'};
    let ensured = false, initializing, unsubscribe, notices = [], category = 'visitor', detailId = null, busy = false;
    let disposed = false, openVersion = 0;
    let starting, loaded = false;
    const reading = new Set(), selected = new Set();
    const launcher = button('', open, 'farm-mail-launcher');
    launcher.setAttribute('aria-label', '開啟通知');
    launcher.setAttribute('aria-haspopup', 'dialog');
    launcher.innerHTML = '<svg viewBox="0 0 48 36" aria-hidden="true"><rect x="2" y="2" width="44" height="32" rx="5"/><path d="M4 5L24 21L44 5M4 32L17 19M44 32L31 19"/></svg>';
    const badge = el('span', 'farm-mail-badge');
    badge.hidden = true; badge.setAttribute('aria-hidden', 'true');
    launcher.append(badge);
    launcher.hidden = true;
    const overlay = el('div', 'farm-mail-overlay farm-village-mail-overlay');
    overlay.hidden = true;
    const panel = el('section', 'farm-mail-panel farm-village-mailbox');
    panel.setAttribute('role', 'dialog');
    panel.setAttribute('aria-modal', 'true');
    panel.setAttribute('aria-labelledby', 'farm-mail-title');
    const header = el('header', 'farm-mail-header');
    const title = el('h2', '', '村落通知'); title.id = 'farm-mail-title';
    const closeButton = button('關閉', close);
    header.append(title, closeButton);
    const tabs = el('div', 'farm-mail-tabs');
    tabs.setAttribute('role', 'tablist');
    const tabButtons = categories.map((type, i) => {
        const tab = button(['訪客','系統','公告','禮包兌換'][i], () => { category = type; detailId = null; selected.clear(); message.textContent='';render(); if(type==='operations'||type==='system') loadOperations(false,false,type==='system'?'notifications':'announcements'); }, 'farm-mail-tab');
        tab.setAttribute('role', 'tab');
        tab.setAttribute('aria-controls', 'farm-mail-content');
        tab.id = `farm-mail-tab-${type}`;
        tab.dataset.mailCategory=type;tab.prepend(mailArt(type,'farm-mail-tab-icon'));
        tab.addEventListener('keydown', event => {
            if (!['ArrowLeft', 'ArrowRight'].includes(event.key)) return;
            event.preventDefault();
            const next=(i+(event.key==='ArrowLeft'?-1:1)+categories.length)%categories.length;
            tabButtons[next].click(); tabButtons[next].focus();
        });
        tabs.append(tab);
        return tab;
    });
    const message = el('p', 'farm-mail-status'); message.setAttribute('role', 'status');
    const introduction=el('section','farm-mail-introduction'),introArt=mailArt('visitor','farm-mail-intro-icon'),introText=el('div'),introTitle=el('h3'),introDescription=el('p'),introCount=el('span','farm-mail-letter-count');
    introText.append(introTitle,introDescription);introduction.append(introArt,introText,introCount);
    const content = el('div', 'farm-mail-content'); content.id = 'farm-mail-content'; content.setAttribute('role', 'tabpanel');
    panel.append(header, tabs, introduction, message, content);
    overlay.append(panel);
    document.body.append(launcher, overlay);

    async function ensure() {
        if (ensured) return;
        if (!initializing) {
            initializing = store.ensureWelcome().then(result => {
                ensured = true;
                if(!disposed&&result?.pendingBattle)game.registry.set('farmPendingBattle',result.pendingBattle);
            }).finally(() => { initializing = null; });
        }
        return initializing;
    }
    function farmReady() {
        if (disposed || !game.registry.get('myFarmData')) return;
        launcher.hidden = false;
        start().catch(() => { launcher.title = '通知準備失敗，點擊重試'; });
        if(GAME_ANNOUNCEMENTS_ENABLED&&!operationsTimer){
            refreshFeeds(true);
            operationsTimer=setInterval(()=>{if(document.visibilityState!=='hidden')refreshFeeds(true);},60000);
        }
    }
    const inputLocks=new Map();
    function lockSceneInputs(){
        for(const scene of game.scene.getScenes(true)){
            if(!scene.input||inputLocks.has(scene.input))continue;
            inputLocks.set(scene.input,scene.input.enabled);scene.input.enabled=false;
        }
    }
    function unlockSceneInputs(){for(const [input,enabled]of inputLocks)input.enabled=enabled;inputLocks.clear();}
    function maybeShowAnnouncement(){
        if(!pendingPopupId||disposed||!overlay.hidden||Date.now()<nextPopupCheck)return;
        nextPopupCheck=Date.now()+500;
        if(!game.registry.get('farmInitialReady'))return;
        const scenes=game.scene.getScenes(true);
        const occupied=scenes.some(scene=>scene.isHarvesting||scene.eggResultDialog||scene.preparingGiant||scene.preparingCobra||scene.preparingMole||scene.preparingEncounter||scene.housingDialog||scene.dialogContainer?.visible||scene.isProcessing||scene.isTreating||
            ['hornetEncounter','giantEncounter','cobraEncounter','moleEncounter','dragonEncounter','gorillaEncounter','eagleEncounter'].some(key=>scene[key]&&!scene[key].destroyed&&!scene[key].settled)||
            ['wolf','tiger'].some(key=>scene[key]?.active&&!scene[key].getData('resolved')));
        if(occupied||document.querySelector('[data-farm-loading]:not([hidden])')||[...document.querySelectorAll('[role=dialog][aria-modal=true]')].some(dialog=>dialog!==panel&&dialog.getClientRects().length))return;
        const popup=allNotices().find(a=>a.id===pendingPopupId&&!a.readAt);
        pendingPopupId=null;
        if(popup){category=popup.type;detailId=popup.id;open();}
    }
    game.events.on('step',maybeShowAnnouncement);
    const readKey=row=>row.remoteChannel==='announcements'?`nexus.ops.read:${context.accountId}:${row.remoteId}:${row.updatedAt}`:`nexus.ops.read:${context.accountId}:system:${row.remoteId}:${row.updatedAt}`;
    const hiddenKey=row=>`nexus.ops.hidden:${context.accountId}:${row.remoteChannel}:${row.remoteId}:${row.updatedAt}`;
    function remoteRows(channel){
        return feeds[channel].rows.map(row=>({...row,remoteChannel:channel,remoteId:row.id,id:`ops:${channel}:${row.id}`,type:channel==='notifications'?'system':'operations',body:row.content,createdAt:row.startAt}))
            .filter(row=>row.startAt<=Date.now()&&row.endAt>Date.now()&&!localStorage.getItem(hiddenKey(row)))
            .map(row=>({...row,readAt:localStorage.getItem(readKey(row))?1:null}));
    }
    function allNotices(){return [...notices,...remoteRows('notifications'),...remoteRows('announcements')].sort((a,b)=>b.createdAt-a.createdAt||a.id.localeCompare(b.id));}
    function updateBadge() {
        const unread = allNotices().filter(row => !row.readAt).length;
        badge.hidden = unread === 0;
        badge.textContent = unread > 99 ? '99+' : String(unread);
        launcher.setAttribute('aria-label', unread ? `開啟通知，${unread} 則未讀` : '開啟通知');
    }
    async function start() {
        if (unsubscribe) return;
        if (!starting) starting = (async () => {
            await ensure();
            if (disposed || unsubscribe) return;
            unsubscribe = store.watch(rows => {
                if (disposed) return;
                notices = rows; loaded = true;
                updateBadge();
                if (!overlay.hidden) { if(['visitor','system'].includes(category))message.textContent = ''; if(category!=='redeem'||!busy)render(); }
            }, () => {
                unsubscribe = null; loaded = false;
                message.textContent = '通知載入失敗，請關閉後重試。';
            });
        })().finally(() => { starting = null; });
        return starting;
    }
    async function markRead(rows) {
        const unread=rows.filter(row=>!row.readAt);
        for(const row of unread.filter(row=>row.remoteChannel)){localStorage.setItem(readKey(row),'1');row.readAt=1;}
        if(unread.some(row=>row.remoteChannel))updateBadge();
        const ids = unread.filter(row => !row.remoteChannel && !reading.has(row.id)).map(row => row.id);
        if (!ids.length) return;
        ids.forEach(id => reading.add(id));
        try {
            for (let offset = 0; offset < ids.length; offset += 100) {
                const batch = ids.slice(offset, offset + 100);
                const readAt = await store.markRead(batch);
                for (const notice of notices) if (batch.includes(notice.id)) notice.readAt ||= readAt;
            }
            updateBadge();
        } catch { if (!overlay.hidden) message.textContent = '已讀狀態儲存失敗，請稍後重試。'; }
        finally { ids.forEach(id => reading.delete(id)); }
    }
    function onSetData(_parent, key) { if (key === 'myFarmData') farmReady(); }
    game.registry.events.on('setdata', onSetData);
    game.registry.events.on('changedata-myFarmData', farmReady);
    farmReady();

    async function open() {
        if (!overlay.hidden || disposed) return;
        const version = ++openVersion;
        overlay.hidden = false;
        lockSceneInputs();
        game.events.on('step',lockSceneInputs);
        closeButton.focus();
        message.textContent = '正在載入通知…';
        try {
            if(category==='operations'){await loadOperations();if(!disposed&&!overlay.hidden)render();return;}
            if(category==='system')await loadOperations(false,false,'notifications');
            if(category==='redeem'){message.textContent='';render();return;}
            await start();
            if (overlay.hidden || disposed || version !== openVersion) return;
            if (loaded) {
                message.textContent = '';
                render();
            }
        } catch { if (version === openVersion && !disposed) message.textContent = '通知準備失敗，請確認連線與群組權限後重試。'; }
    }
    function close() {
        if (overlay.hidden || busy) return;
        openVersion++;
        overlay.hidden = true;
        message.textContent='';
        if(redemption.phase==='success')Object.assign(redemption,{phase:'idle',code:'',result:null,error:''});
        game.events.off('step',lockSceneInputs);
        unlockSceneInputs();
        launcher.focus();
    }
    async function removeRows(rows){
        const local=rows.filter(row=>!row.remoteChannel).map(row=>row.id);
        if(local.length)await store.removeBatch(local);
        for(const row of rows.filter(row=>row.remoteChannel))localStorage.setItem(hiddenKey(row),'1');
    }
    async function remove(notice) {
        if (busy) return;
        const warning = notice.remoteChannel ? '只會在此帳號的目前瀏覽器隱藏，其他玩家仍可閱讀。確定刪除？' : notice.reward && !notice.claimedAt ? '尚有未領取獎勵，刪除後無法領取，也不會重新寄送。確定刪除？' : '確定刪除這則通知？';
        if (!window.confirm(warning)) return;
        await action(async () => {
            await removeRows([notice]);
            notices = notices.filter(row => row.id !== notice.id);
            updateBadge();
            detailId = null;
            message.textContent = '通知已刪除';
        });
    }
    async function removeSelected() {
        if (busy || !selected.size) return;
        const rows = allNotices().filter(row => selected.has(row.id) && row.type === category);
        const gift = rows.some(row => row.reward && !row.claimedAt);
        const warning = `確定刪除已選取的 ${rows.length} 則通知？` +
            (gift ? '\n包含未領取獎勵，刪除後無法領取，也不會重新寄送。' : '') +
            (rows.some(row=>row.remoteChannel)?'\n營運公告與系統通知僅在此帳號的目前瀏覽器隱藏，不影響其他玩家。':'');
        if (!rows.length || !window.confirm(warning)) return;
        let deleted = 0;
        await action(async () => {
            try {
                for (let offset = 0; offset < rows.length; offset += 100) {
                    const ids = rows.slice(offset, offset + 100).map(row => row.id);
                    await removeRows(rows.slice(offset,offset+100));
                    deleted += ids.length;
                    ids.forEach(id => selected.delete(id));
                    notices = notices.filter(row => !ids.includes(row.id));
                    updateBadge();
                }
                message.textContent = `已刪除 ${deleted} 則通知`;
            } catch {
                throw new Error(`已刪除 ${deleted} 則通知，其餘刪除失敗，請稍後重試。`);
            }
        });
    }
    async function action(callback) {
        if (busy) return;
        busy = true; render();
        try { await callback(); }
        catch (error) { message.textContent = error.message || '操作失敗，請稍後重試。'; }
        finally { busy = false; render(); }
    }
    function render() {
        panel.dataset.mailCategory=category;
        introArt.src=`assets/farm/mailbox/v1/${MAIL_SECTIONS[category].icon}.webp`;
        introTitle.textContent=MAIL_SECTIONS[category].title;introDescription.textContent=MAIL_SECTIONS[category].description;introDescription.hidden=!MAIL_SECTIONS[category].description;
        introCount.textContent=category==='redeem'?'活動好禮':`${allNotices().filter(row=>row.type===category).length} 封信件`;
        tabButtons.forEach((tab, i) => {
            const active = category === categories[i];
            tab.setAttribute('aria-selected', String(active));
            tab.tabIndex = active ? 0 : -1;
            tab.disabled = busy;
        });
        content.setAttribute('aria-labelledby', `farm-mail-tab-${category}`);
        closeButton.disabled = busy;
        content.replaceChildren();
        if(category==='operations'&&!GAME_ANNOUNCEMENTS_ENABLED){content.append(el('p','farm-mail-empty','公告服務尚未啟用。'));return;}
        if(category==='redeem'){renderRedeem();return;}
        const current = allNotices().find(row => row.id === detailId && row.type === category && row.type!=='visitor');
        if (current) {
            markRead([current]);
            const back = button('‹ 返回列表', () => { detailId = null; render(); }); back.disabled = busy;
            content.append(back, el('h3', '', current.title), el('time', 'farm-mail-time', formatMailTime(current.createdAt)), el('p', 'farm-mail-body', current.body || ''));
            for(const code of activityCodes(current))content.append(activityCodeCard(code,value=>{
                category='redeem';detailId=null;message.textContent='';
                if(redemption.phase!=='pending')Object.assign(redemption,{phase:'idle',code:value,result:null,error:''});
                render();
            }));
            if (current.reward) {
                const rewards = el('section', 'farm-mail-rewards');
                rewards.append(el('h4', '', '獎勵'), el('p', '', `金幣 × ${current.reward.coins || 0}`), el('p', '', `菜蟲 × ${current.reward.worms || 0}`), el('p', '', `蚯蚓 × ${current.reward.earthworms || 0}`));
                rewards.append(el('small', '', '獎勵不受倉庫容量限制；超出容量時，請先餵食或整理倉庫。'));
                const claim = button(current.claimedAt ? '已領取' : '領取', () => action(async () => {
                    const received = await store.claim(current.id);
                    current.claimedAt = current.claimedAt || Date.now();
                    message.textContent = received ? '獎勵已收入金幣與倉庫！' : '這份獎勵已經領取過了。';
                }), 'farm-mail-button farm-mail-claim');
                claim.disabled = busy || !!current.claimedAt || current.id !== WELCOME_ID;
                rewards.append(claim);
                content.append(rewards);
            }
            const del = button('刪除通知', () => remove(current), 'farm-mail-button farm-mail-delete'); del.disabled = busy;
            content.append(del);
            return;
        }
        detailId = null;
        if((category==='operations'||category==='system')&&feeds[category==='system'?'notifications':'announcements'].paused)content.append(el('p','farm-mail-empty',runtimeSettings.pauseMessage));
        const rows = allNotices().filter(row => row.type === category);
        for (const id of selected) if (!rows.some(row => row.id === id)) selected.delete(id);
        if (rows.length) {
            const toolbar = el('div', 'farm-mail-batch');
            const allSelected = rows.every(row => selected.has(row.id));
            const all = button(allSelected ? '取消全選' : '全選', () => {
                rows.forEach(row => allSelected ? selected.delete(row.id) : selected.add(row.id));
                render(); content.querySelector('.farm-mail-select-all')?.focus();
            }, 'farm-mail-button farm-mail-select-all');
            const del = button(`刪除已選 (${selected.size})`, removeSelected, 'farm-mail-button farm-mail-delete farm-mail-delete-selected');
            all.disabled = busy; del.disabled = busy || !selected.size;
            toolbar.append(all, del); content.append(toolbar);
        }
        if (!overlay.hidden && category === 'visitor') markRead(rows);
        if (!rows.length) content.append(el('p', 'farm-mail-empty', category === 'visitor' ? '目前沒有訪客來偷蛋的紀錄' : category==='operations'?'目前沒有有效公告':'目前沒有系統通知'));
        for (const notice of rows) {
            const row = el('article', 'farm-mail-row'+(!notice.readAt?' is-unread':''));
            const summary = el(category !== 'visitor' ? 'button' : 'div', 'farm-mail-summary');
            if (category !== 'visitor') {
                summary.type = 'button'; summary.disabled = busy;
                summary.addEventListener('click', () => { detailId = notice.id; render(); });
            }
            summary.append(el('strong', '', notice.title), el('time', 'farm-mail-time', formatMailTime(notice.createdAt)));
            if (category === 'visitor') summary.append(el('small', '', '訪客來偷蛋'));
            if (notice.reward && !notice.claimedAt) {
                const gift = el('span', 'farm-mail-gift', '可領獎勵'); gift.setAttribute('aria-label', '有獎勵可領取');
                summary.append(gift);
            }
            const del = button('刪除', () => remove(notice), 'farm-mail-button farm-mail-delete'); del.disabled = busy;
            const check = el('input', 'farm-mail-check');
            check.type = 'checkbox'; check.checked = selected.has(notice.id); check.disabled = busy;
            check.dataset.mailId = notice.id;
            check.setAttribute('aria-label', `選取${notice.title} ${formatMailTime(notice.createdAt)}`);
            check.addEventListener('change', () => {
                check.checked ? selected.add(notice.id) : selected.delete(notice.id);
                render(); content.querySelector(`[data-mail-id="${CSS.escape(notice.id)}"]`)?.focus();
            });
            row.append(check, mailArt(category,'farm-mail-row-icon'), summary, del); content.append(row);
        }
        if(category==='operations'||category==='system'){
            const channel=category==='system'?'notifications':'announcements';
            if(feeds[channel].cursor)content.append(button('載入更多'+(category==='system'?'通知':'公告'),()=>loadOperations(false,true,channel)));
            content.append(button(category==='system'?'重新整理系統通知':'重新整理公告',()=>loadOperations(false,false,channel)));
        }
    }
    function refreshFeeds(background=false,force=false){
        if(disposed||!GAME_ANNOUNCEMENTS_ENABLED)return Promise.resolve();
        if(feedRequest)return feedRequest;
        feedRequest=(async()=>{
            try{
                const result=await operations.announcementFeeds(force?null:feedKnown);
                if(disposed)return;
                if(result.settings)runtimeSettings=result.settings;
                if(!result.notModified){
                    for(const channel of ['announcements','notifications']){
                        const received=result.feeds?.[channel];if(!received)throw Error('公告回覆格式不完整');
                        Object.assign(feeds[channel],{rows:received.rows,cursor:received.nextCursor,paused:result.paused===true});
                    }
                    feedKnown=result.revision?{revision:result.revision,validUntil:result.validUntil}:null;
                }
                updateBadge();
                if(!overlay.hidden&&['system','operations','redeem'].includes(category)){message.textContent='';render();}
                if(background){for(const channel of ['announcements','notifications']){const popup=remoteRows(channel).find(a=>a.showPopup&&!a.readAt);if(popup){pendingPopupId=popup.id;maybeShowAnnouncement();break;}}}
            }catch(error){if(!disposed&&!overlay.hidden)message.textContent=error.message||'通知讀取失敗，請重試';}
            finally{feedRequest=null;}
        })();return feedRequest;
    }
    const onFeedVisible=()=>{if(document.visibilityState==='visible')void refreshFeeds(true);};
    document.addEventListener('visibilitychange',onFeedVisible);
    async function loadOperations(background=false,more=false,channel='announcements'){
        if(!more)return refreshFeeds(background,!background);
        const feed=feeds[channel],targetCategory=channel==='notifications'?'system':'operations';
        if(feed.loading||disposed||!GAME_ANNOUNCEMENTS_ENABLED)return;
        feed.loading=true;
        if(!background)message.textContent='正在載入通知…';
        try{
            const result=await operations.announcements(more?feed.cursor:null,channel);
            if(disposed)return;
            const changed=result.settings&&JSON.stringify(runtimeSettings)!==JSON.stringify(result.settings);
            if(result.settings)runtimeSettings=result.settings;feed.paused=result.paused===true;
            if(changed&&category==='redeem'&&!overlay.hidden)render();
            feed.rows=(more?[...feed.rows,...result.rows]:result.rows).filter(a=>a.startAt<=Date.now()&&a.endAt>Date.now());feed.cursor=result.nextCursor;updateBadge();
            if(category===targetCategory&&!overlay.hidden){message.textContent='';render();}
            if(background){
                const popup=remoteRows(channel).find(a=>a.showPopup&&!a.readAt);
                if(popup){pendingPopupId=popup.id;maybeShowAnnouncement();}
            }
        }catch(error){if(!disposed&&category===targetCategory&&!overlay.hidden)message.textContent=error.message||'通知載入失敗，請重試';}
        finally{feed.loading=false;}
    }
    function renderRedeem(){
        message.textContent='';
        if(redemption.phase==='success'){
            const result=redemption.result,card=el('section','farm-mail-rewards farm-redeem-result');card.setAttribute('role','status');
            card.append(el('h3','',result.replayed?'這份禮包已完成兌換':'禮包兌換成功'),el('p','','獎勵已收入金幣與倉庫。'));
            const rewards=el('ul');for(const reward of result.rewards)rewards.append(el('li','',rewardLabel(reward)));card.append(rewards);
            if(result.replayed)card.append(el('p','','已確認先前的兌換結果，沒有重複發放。'));
            content.append(card,button('完成，返回村落',close),button('兌換其他禮包',()=>{Object.assign(redemption,{phase:'idle',code:'',result:null,error:''});render();}));return;
        }
        const pending=redemption.phase==='pending',enabled=GAME_REDEMPTION_ENABLED&&runtimeSettings.redemptionEnabled;
        const gift=el('div','farm-mail-gift-display');gift.append(mailArt('redeem','farm-mail-gift-art'),el('h3','','一份心意，送給村落的你'),el('p','','輸入活動碼，領取你的村落好禮。'));content.append(gift);
        const form=el('form','farm-redeem-form'),label=el('label','','輸入禮包兌換碼'),input=el('input');
        input.type='text';input.name='giftCode';input.autocomplete='off';input.autocapitalize='characters';input.spellcheck=false;input.maxLength=160;input.required=true;input.value=redemption.code;input.setAttribute('aria-label','禮包兌換碼');
        input.oninput=()=>{redemption.code=input.value;};
        input.placeholder='請輸入活動碼';
        const submit=button(pending?'正在兌換…':'兌換禮包',()=>{});submit.type='submit';submit.disabled=pending||!enabled;input.disabled=pending||!enabled;
        label.append(input);form.append(label,submit);content.append(form);
        const feedback=el('p','farm-mail-body',pending?'正在確認兌換結果，可先返回村落。請勿重複送出。':redemption.error||'');feedback.setAttribute('role','status');content.append(feedback);
        content.append(el('p','farm-mail-empty',enabled?'獎勵會直接收入目前農場；空間不足時不會部分發放。':runtimeSettings.redemptionEnabled===false?runtimeSettings.pauseMessage:'禮包服務尚未啟用。'),button('返回村落',close));
        form.onsubmit=async event=>{
            event.preventDefault();if(redemption.phase==='pending'||!enabled||!input.value.trim())return;
            redemption.code=input.value;redemption.phase='pending';redemption.error='';input.blur();render();
            try{
                const result=await operations.redeem(redemption.code);
                if(!Array.isArray(result?.rewards))throw Error('未能確認獎勵明細，請使用同一活動碼重試。');
                redemption.phase='success';redemption.result=result;redemption.code='';
                // 重新取得權威存檔，即使 RTDB 鏡像尚未更新亦不能顯示舊獎勵狀態。
                if(!disposed)Promise.resolve().then(()=>game.retryFarmSave?.()).catch(()=>{});
            }catch(error){
                redemption.phase='error';redemption.error=error.message||'兌換失敗，請稍後使用同一組兌換碼重試';
            }finally{
                if(!disposed&&category==='redeem'&&!overlay.hidden)render();
            }
        };
    }
    overlay.addEventListener('click', event => { if (event.target === overlay) close(); });
    overlay.addEventListener('keydown', event => {
        if (event.key === 'Escape') { event.preventDefault(); close(); }
        if (event.key !== 'Tab') return;
        const focusable = [...panel.querySelectorAll('button:not(:disabled),input:not(:disabled)')].filter(node => node.tabIndex >= 0);
        const first = focusable[0], last = focusable.at(-1);
        if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last?.focus(); }
        if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first?.focus(); }
    });
    game.events.once('destroy', () => {
        disposed = true;
        unsubscribe?.();
        clearInterval(operationsTimer);
        document.removeEventListener('visibilitychange',onFeedVisible);
        game.events.off('step',lockSceneInputs);game.events.off('step',maybeShowAnnouncement);unlockSceneInputs();
        game.registry.events.off('setdata', onSetData);
        game.registry.events.off('changedata-myFarmData', farmReady);
        launcher.remove(); overlay.remove();
    });
}
