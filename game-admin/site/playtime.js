/** Read-only analytics; uses the existing verified Admin API and shared UI style. */
export function createPlaytimeUI({root,api,node,button,table,formatTime,status}){
 let version=0,active=false,busy=false,cursors=[null],page=0,query={},data,sortKey='activeMs',sortDirection='desc';
 const names={active:'遊玩中',idle:'閒置',background:'背景',offline:'離線'};
 const day=ms=>new Date(ms+8*3600000).toISOString().slice(0,10);
 const duration=ms=>{const seconds=Math.floor((ms||0)/1000);return `${Math.floor(seconds/3600)}時 ${Math.floor(seconds/60)%60}分 ${seconds%60}秒`;};
 function field(form,label,name,type,value=''){const wrap=node('label',label),input=node('input');input.name=name;input.type=type;input.value=value;wrap.append(input);form.append(wrap);return input;}
 async function details(row,cursor=null,back=[]){const token=++version;busy=true;status('讀取遊玩明細…');try{const result=await api('playtimeSessions',{scope:row.scope,cursor});if(!active||token!==version)return;const card=node('section',undefined,'card management-card');card.append(node('h2',row.accountId+' · 遊玩明細'),node('p','各次紀錄可能跨裝置重疊；統計總時間以去重後日報為準。每頁 20 次紀錄。','muted'),table(['日期（台灣）','有效遊玩','前景停留'],row.history.map(r=>[r.day,duration(r.activeMs),duration(r.foregroundMs)])),table(['開始','最後回報','有效時間','前景時間','狀態／結束原因'],result.rows.map(r=>[formatTime(r.startedAt),formatTime(r.lastSeenAt),duration(r.activeMs),duration(r.foregroundMs),r.endReason==='heartbeat-timeout'?'回報逾時':names[r.status]||r.status])));const pages=node('div',undefined,'pagination'),prev=button('較新紀錄',()=>details(row,back.at(-1),back.slice(0,-1))),next=button('較舊紀錄',()=>details(row,result.nextCursor,[...back,cursor]));prev.disabled=!back.length;next.disabled=!result.nextCursor;pages.append(prev,next);card.append(pages);root.querySelector('[data-playtime-details]')?.remove();card.dataset.playtimeDetails='';root.append(card);status('');}catch(e){if(active&&token===version)status(e.message||'讀取失敗',true);}finally{if(token===version)busy=false;}}
 function render(){
  root.replaceChildren();const help=node('section',undefined,'card management-card');help.append(node('h2','玩家遊玩時間'),node('p','3 分鐘無操作即閒置；每 60 秒回報；背景暫停。台灣時間切日，只計已確認區間。資料從功能啟用後開始收集，不補算歷史。','muted'));root.append(help);
  const form=node('form',undefined,'filters card');const group=field(form,'群組 ID（選填）','groupId','text',query.groupId),account=field(form,'帳號 ID（選填）','accountId','text',query.accountId),start=field(form,'開始日期','startDay','date',query.startDay),end=field(form,'結束日期','endDay','date',query.endDay);start.required=end.required=true;const submit=node('button','查詢','primary');submit.disabled=busy;form.append(submit);form.onsubmit=e=>{e.preventDefault();query={groupId:group.value.trim(),accountId:account.value.trim(),startDay:start.value,endDay:end.value};page=0;cursors=[null];void load();};root.append(form);
  if(!data)return;const card=node('section',undefined,'card management-card');card.append(node('p','更新於 '+formatTime(data.asOf)+'；每頁最多 20 個農場。玩家跨群組總時數不可直接相加。','muted'));
  const sortable=[['activeMs','有效遊玩',7],['foregroundMs','前景停留',8],['profileActiveMs','玩家跨群組去重總時間',9]];
  const sort=node('select'),direction=node('select');sort.setAttribute('aria-label','本頁排序欄位');direction.setAttribute('aria-label','排序方向');for(const [id,label]of sortable){const option=node('option',label);option.value=id;sort.append(option);}for(const [id,label]of [['desc','遞減'],['asc','遞增']]){const option=node('option',label);option.value=id;direction.append(option);}sort.value=sortKey;direction.value=sortDirection;card.append(node('span','本頁排序（可點欄位標題）：'),sort,direction);
  const result=node('div',undefined,'table-wrap'),draw=()=>{
   const rows=data.rows.map((row,index)=>({row,index})).sort((a,b)=>{
    const av=a.row[sortKey],bv=b.row[sortKey],aValid=Number.isFinite(av),bValid=Number.isFinite(bv);
    if(aValid!==bValid)return aValid?-1:1;
    return (aValid?(av-bv)*(sortDirection==='asc'?1:-1):0)||a.index-b.index;
   }).map(entry=>entry.row);
   const grid=table(['帳號','群組 ID','Profile ID','狀態','最近進場','最近回報','最近有效活動','有效遊玩','前景停留','玩家跨群組去重總時間','操作'],rows.map(r=>[r.accountId,r.groupId,r.profileId,names[r.status],formatTime(r.lastStartedAt),formatTime(r.lastSeenAt),formatTime(r.lastActivityAt),duration(r.activeMs),duration(r.foregroundMs),duration(r.profileActiveMs),button('明細',()=>details(r))]));
   for(const [key,label,index]of sortable){
    const header=grid.querySelectorAll('thead th')[index];if(!header)continue;
    const selected=key===sortKey,indicator=selected?(sortDirection==='asc'?' ↑':' ↓'):' ↕';
    header.setAttribute('aria-sort',selected?(sortDirection==='asc'?'ascending':'descending'):'none');
    const toggle=button(label+indicator,()=>{sortDirection=key===sortKey&&sortDirection==='desc'?'asc':'desc';sortKey=key;sort.value=sortKey;direction.value=sortDirection;draw();});
    toggle.setAttribute('aria-label',label+'，點擊依本頁時數'+(selected&&sortDirection==='desc'?'遞增':'遞減')+'排序');
    toggle.style.cssText='font:inherit;font-weight:inherit;color:inherit;background:transparent;border:0;padding:0;white-space:nowrap;text-align:left';
    header.replaceChildren(toggle);
   }
   result.replaceChildren(grid);
  };
  sort.onchange=()=>{sortKey=sort.value;draw();};direction.onchange=()=>{sortDirection=direction.value;draw();};draw();card.append(result);
  const controls=node('div',undefined,'pagination'),prev=button('上一頁',()=>{page--;void load();}),next=button('下一頁',()=>{cursors[page+1]=data.nextCursor;page++;void load();});prev.disabled=busy||page===0;next.disabled=busy||!data.nextCursor;controls.append(prev,node('span',`第 ${page+1} 頁`),next);card.append(controls);root.append(card);
 }
 async function load(){const token=++version;busy=true;data=null;render();status('讀取遊玩時間…');try{const result=await api('playtimeReport',{...query,cursor:cursors[page],pageSize:20});if(!active||token!==version)return;data=result;status('');}catch(e){if(active&&token===version)status(e.message||'查詢失敗',true);}finally{if(active&&token===version){busy=false;render();}}}
 return{open(){active=true;page=0;cursors=[null];query={startDay:day(Date.now()-6*86400000),endDay:day(Date.now())};data=null;render();return load();},deactivate(){active=false;version++;busy=false;},isBusy:()=>busy};
}
