/** Form data only: no network, browser execution, login or publication. */
const crypto=require('node:crypto');
const scope=a=>crypto.createHash('sha256').update(JSON.stringify([a.uid,a.groupId,a.accountId])).digest('hex');
function fields(p){
 const before=p.binding.currentRelease.config,approved=p.binding.publication.payload;
 const actors=p.binding.selectedAssets.map(r=>{const a=approved.config.allowlist.filter(a=>scope(a)===r.scopeHash);if(a.length!==1)throw Error('EXACT_SELECTED_SCOPE_REQUIRED');return a[0];});
 if(before.allowlist.length!==1||actors.length!==7||new Set([...before.allowlist,...actors].map(scope)).size!==8)throw Error('ONE_PRESERVED_AND_SEVEN_NEW_SCOPES_REQUIRED');
 const rows=[...before.allowlist,...actors].map((a,i)=>({row:i+1,preserved:i===0,...a}));
 const payload={...approved,config:{...approved.config,allowlist:rows.map(({uid,groupId,accountId})=>({uid,groupId,accountId}))}};
 return{rows,payload,expectedRevision:approved.expectedRevision,nextRevision:approved.expectedRevision+1,confirmationHash:approved.confirmationHash};
}
function text(p,f){
 const lines=['七農場唯讀重檢通過；以下是在營運中心填寫的資料，不是程式碼。',
  '路徑：武器精煉管理 → 白名單與發布控制',
  '重新整理營運中心，確認目前 revision 4、只有原本一列白名單；保留該列，按「新增測試農場」新增七列。',
  '勾選：已移轉武器准入前提、可信任戰鬥能力就緒、開放新的精煉交易、開放新的精煉石來源',
  '不要勾選：開放新的解除精煉；不要更改後端主開關或統計。',''];
 for(const r of f.rows)lines.push(`白名單${r.row}（${r.preserved?'原有，保留不刪':'新增'}）`,
  'Profile ID：'+r.uid,'群組 ID：'+r.groupId,'帳號 ID：'+r.accountId,'');
 lines.push('白名單發布原因（完整複製，勿改寫）：',f.payload.reason,'',
  '填妥後按「預覽白名單發布」，確認總共八列、原測試農場仍在。',
  '預覽確認雜湊應為：'+f.confirmationHash,
  '預期 revision：4 → 5',
  '核對一致後，按一次「確認白名單發布」，並完成網站原有確認視窗。',
  '如版本、設定或預覽雜湊不同，不按發布；如發布結果不明，只跑 Cloud Shell 唯讀後檢。',
  '表單流程沒有本機程式的五分鐘倒數；這是查核時點的資料，不會鎖住農場。',
  '填妥表單後、按預覽前，再執行一次同一份唯讀 form 指令；內容有變就停止。',
  '本次原核准審查：'+p.reviewHash);
 return lines.join('\n')+'\n';
}
module.exports={fields,text};
