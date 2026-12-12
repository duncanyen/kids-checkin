/** 每次實際頁面載入使用新 ID；不放進 local/sessionStorage，以免重開後延續舊戰鬥。 */
export function createBattlePage({ request, storage, events, resume = () => {}, uuid = () => crypto.randomUUID(), scope = () => '', retryCompletion = null }) {
    const id = uuid(), openId = uuid();
    let ready, supported = false, closed = false;
    const completionKey=()=> 'nexus.farm.completion.v1:'+scope();
    const uncertain=error=>!error?.code||!['functions/invalid-argument','functions/failed-precondition','functions/permission-denied','functions/not-found','functions/already-exists'].includes(error.code);
    function storedCompletion(){
        const value=storage.getItem?.(completionKey());
        if(!value)return null;
        const row=JSON.parse(value);
        if(row?.version!==1||row.payload?.completionProtocol!==1||!Array.isArray(row.payload.events)||row.payload.events.length>4096||typeof row.requestId!=='string'||typeof row.payload.battlePageId!=='string'||value.length>600*1024)throw Error('戰鬥結算紀錄異常，請保留資料並聯絡管理者');
        return row;
    }
    async function complete(row){
        const key=completionKey(),stopAt=Date.now()+30*60*1000;
        for(let attempt=0;;attempt++){
            try{
                const response=await request('battleSettle',row.payload,row.requestId);
                storage.removeItem(key);return response;
            }catch(error){
                if(!uncertain(error)){
                    storage.setItem(key+':rejected',JSON.stringify({version:1,battleId:row.payload.battleId,code:error.code}));
                    storage.removeItem(key);throw error;
                }
                if(!retryCompletion||closed||Date.now()>=stopAt)throw error;
                await retryCompletion(attempt);
                if(closed)throw error;
            }
        }
    }
    // 舊的純戰鬥請求不跨頁重播；已提交的收蛋／偷蛋仍保留原收據確認機制。
    for (let index = storage.length - 1; index >= 0; index--) {
        const key = storage.key(index);
        if (!key?.startsWith('nexus.farm.pending:')) continue;
        try {
            const [, , action, payload] = JSON.parse(key.slice('nexus.farm.pending:'.length));
            if (['battleAttack','battleSettle','claimEncounter'].includes(action) || action === 'homeEncounter' && !payload.collectWhenClear || action === 'visitEncounter' && !payload.stealWhenClear) storage.removeItem(key);
        } catch {} // 不動其他模組或格式未知的資料。
    }
    const error = () => Object.assign(Error('遊戲頁面已離開，請重新載入'), { code: 'ops/battle-page-closed' });
    async function open() {
        if (!ready) ready = (async()=>{
            const pending=storedCompletion();
            if(pending)await complete(pending); // Recover the original result BEFORE a new page invalidates its session.
            return request('beginBattlePage', { battlePageId: id,completionProtocol:1, combatProtocol:2, damageProtocol:4, refinementDamageProtocol:5, inputProtocol:1, ravenProtocol:1,capybaraProtocol:3 }, openId);})().then(response => {
            supported = response.result?.protocolVersion === 1 && response.result.battlePageId === id;
            if (!supported) throw Object.assign(Error('後端戰鬥頁面協定不符，請重新載入'),{code:'ops/update-required'});
        }).catch(failure => {
            // 發布先後相容：僅舊後端明確不認識新 action 時維持舊行為；其他錯誤不得放行。
            if (failure.code === 'functions/invalid-argument' && /^選項無效(?: \[400\])?$/.test(failure.message || '')) return;
            ready = null; throw failure;
        });
        return ready;
    }
    function close() {
        if (closed) return;
        closed = true;
        // Mobile 強制關閉可能不送出此請求；新頁面的 beginBattlePage 會可靠作廢舊會話。
        if (supported && !storedCompletion()) void request('abandonBattlePage', { battlePageId: id }, uuid()).catch(() => {});
    }
    const pageshow = event => { if (event.persisted && closed) resume(); };
    events.addEventListener('pagehide', close);
    events.addEventListener('pageshow', pageshow);
    return {
        prepare:open,
        async execute(action, payload, requestId) {
            if (closed) throw error();
            await open();
            if (closed) throw error();
            const body=supported ? { ...payload, battlePageId: id } : payload;
            if(action==='battleSettle'&&payload.completionProtocol===1){
                const pending=storedCompletion();
                if(pending&&(pending.requestId!==requestId||JSON.stringify(pending.payload)!==JSON.stringify(body)))throw Object.assign(Error('原戰鬥結算仍在確認'),{code:'ops/recovery-pending'});
                const row=pending||{version:1,requestId,payload:body};
                storage.setItem(completionKey(),JSON.stringify(row));
                return complete(row);
            }
            return request(action,body,requestId);
        },
        close,
        get closed() { return closed; }
    };
}
