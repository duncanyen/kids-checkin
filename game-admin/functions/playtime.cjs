/** Operational analytics only. No farm, economy, reward or ranking writes. */
const D=require('./domain.cjs');
const IDLE_MS=180000,HEARTBEAT_MS=60000,STALE_MS=150000,WINDOW_MS=90000,DAY_MS=86400000,OFFSET=8*3600000;
const dayKey=ms=>new Date(ms+OFFSET).toISOString().slice(0,10);
const total=rows=>rows.reduce((n,[a,b])=>n+b-a,0);
function merge(rows){const out=[];for(const [a,b]of rows.filter(([a,b])=>b>a).sort((a,b)=>a[0]-b[0])){const last=out.at(-1);if(last&&a<=last[1])last[1]=Math.max(last[1],b);else out.push([a,b]);}return out;}
function intersect(a,b){const out=[];for(const [x,y]of a)for(const [u,v]of b){const l=Math.max(x,u),r=Math.min(y,v);if(r>l)out.push([l,r]);}return merge(out);}
function splitDays(rows){const out={};for(const [a,b]of rows)for(let at=a;at<b;){const end=Math.min(b,(Math.floor((at+OFFSET)/DAY_MS)+1)*DAY_MS-OFFSET),key=dayKey(at);(out[key]||=[]).push([at,end]);at=end;}return out;}
function spans(value,start,end){if(!Array.isArray(value)||value.length>64)D.fail('invalid-argument','時間區間格式不符');return merge(value.map(row=>{if(!Array.isArray(row)||row.length!==2)D.fail('invalid-argument','時間區間格式不符');const a=D.integer(row[0],start,end),b=D.integer(row[1],a,end);return[a,b];}));}
function status(devices,stamp,groupId){const rows=Object.values(devices||{}).filter(r=>(!groupId||r.groupId===groupId)&&stamp-r.lastSeenAt<=STALE_MS);return rows.some(r=>r.state==='active')?'active':rows.some(r=>r.state==='idle')?'idle':rows.length?'background':'offline';}
function dateRange(p,stamp){
 const end=p.endDay||dayKey(stamp),start=p.startDay||dayKey(stamp-6*DAY_MS);
 for(const value of [start,end]){const ms=Date.parse(value+'T00:00:00+08:00');if(!/^\d{4}-\d{2}-\d{2}$/.test(value)||!Number.isFinite(ms)||dayKey(ms)!==value)D.fail('invalid-argument','日期格式不符');}
 const a=Date.parse(start+'T00:00:00+08:00'),b=Date.parse(end+'T00:00:00+08:00');if(b<a||b-a>=31*DAY_MS)D.fail('invalid-argument','查詢區間限 1–31 天');return Array.from({length:Math.round((b-a)/DAY_MS)+1},(_,i)=>dayKey(a+i*DAY_MS));
}
function createPlaytime({db,now=Date.now,player,identify=player}){
 async function handle(request){
  const p=request.data||{},sessionId=D.requestId(p.sessionId),seq=D.integer(p.seq,0,1000000),elapsedMs=D.integer(p.elapsedMs,0,7*DAY_MS);
  if(!['active','idle','background'].includes(p.state))D.fail('invalid-argument','狀態不符');
  const preliminary=await identify(request),stamp=now(),profile=D.hash(preliminary.uid),scope=D.hash(JSON.stringify([preliminary.uid,preliminary.groupId,preliminary.accountId]));
  const ownerRef=db.doc('ops_playtime_players/'+profile),farmRef=db.doc('ops_playtime_farms/'+scope),sessionRef=farmRef.collection('sessions').doc(sessionId);
  return db.runTransaction(async t=>{
   const actor=await player(request,t);if(actor.uid!==preliminary.uid||actor.groupId!==preliminary.groupId||actor.accountId!==preliminary.accountId)D.fail('permission-denied','玩家身分已變更');
   const [ownerSnap,farmSnap,sessionSnap]=await Promise.all([t.get(ownerRef),t.get(farmRef),t.get(sessionRef)]),owner=ownerSnap.data()||{},old=sessionSnap.data();
   if(old&&seq<=old.seq)return{seq:old.seq,elapsedMs:old.elapsedMs,serverAt:stamp,replayed:true};
   if((!old&&(seq!==0||elapsedMs!==0))||(old&&seq!==old.seq+1))D.fail('failed-precondition','遊玩時間回報順序不符');
   const from=old?.elapsedMs||0;if(elapsedMs<from)D.fail('invalid-argument','遊玩時間不可倒退');
   const foreground=spans(p.foreground,from,elapsedMs),active=spans(p.active,from,elapsedMs);
   const lastInputMs=D.integer(p.lastInputMs??0,0,elapsedMs);if(active.some(([,b])=>b>lastInputMs+IDLE_MS)||p.state==='active'&&elapsedMs-lastInputMs>=IDLE_MS)D.fail('invalid-argument','閒置區間不可列為有效時間');
   if(total(intersect(active,foreground))!==total(active))D.fail('invalid-argument','有效時間必須包含在前景區間內');
   const startedAt=old?.startedAt??stamp;if(startedAt+elapsedMs>stamp+5000)D.fail('invalid-argument','回報時間超出伺服器範圍');
   const clamp=rows=>merge(rows.map(([a,b])=>[Math.max(stamp-WINDOW_MS,startedAt+a,old?.lastAcceptedAt||startedAt),Math.min(stamp,startedAt+b)]));
   const fg=clamp(foreground),act=intersect(clamp(active),fg),fDays=splitDays(fg),aDays=splitDays(act),keys=[...new Set([...Object.keys(fDays),...Object.keys(aDays)])];
   const daily=[];for(const key of keys)for(const parent of [ownerRef,farmRef]){const ref=parent.collection('days').doc(key);daily.push({ref,key,old:(await t.get(ref)).data()||{}});}
   const rate=owner.rate&&stamp-owner.rate.start<60000?owner.rate:{start:stamp,count:0};if(rate.count>=90)D.fail('resource-exhausted','回報過於頻繁');
   const devices=Object.fromEntries(Object.entries(owner.devices||{}).filter(([,r])=>stamp-r.lastSeenAt<=STALE_MS));
   if(!devices[sessionId]&&Object.keys(devices).length>=16)D.fail('resource-exhausted','同時遊玩裝置過多');
   const lastActivityAt=Math.min(stamp,startedAt+lastInputMs);
   devices[sessionId]={groupId:actor.groupId,state:p.state,lastSeenAt:stamp,lastActivityAt};
   for(const row of daily){const foreground=merge([...(row.old.foreground||[]),...(fDays[row.key]||[])]),active=merge([...(row.old.active||[]),...(aDays[row.key]||[])]);if(foreground.length+active.length>8000)D.fail('resource-exhausted','單日分析區間已達上限');t.set(row.ref,{foreground,active,foregroundMs:total(foreground),activeMs:total(active),day:row.key,updatedAt:stamp});}
   t.set(ownerRef,{profileId:actor.uid,accountId:actor.accountId,name:actor.name||actor.accountId,devices,lastSeenAt:stamp,rate:{start:rate.start,count:rate.count+1}});
   t.set(farmRef,{profileId:actor.uid,profileKey:profile,groupId:actor.groupId,accountId:actor.accountId,name:actor.name||actor.accountId,createdAt:farmSnap.data()?.createdAt||stamp,lastStartedAt:old?farmSnap.data()?.lastStartedAt||startedAt:startedAt,lastSeenAt:stamp,lastActivityAt:lastActivityAt||farmSnap.data()?.lastActivityAt||null});
   t.set(sessionRef,{sessionId,seq,elapsedMs,startedAt,lastSeenAt:stamp,lastAcceptedAt:Math.min(stamp,startedAt+elapsedMs),lastActivityAt,state:p.state,foregroundMs:(old?.foregroundMs||0)+total(fg),activeMs:(old?.activeMs||0)+total(act)});
   return{seq,elapsedMs,serverAt:stamp,replayed:false};
  });
 }
 async function report(p={}){
  const stamp=now(),days=dateRange(p,stamp),size=p.pageSize===undefined?20:D.integer(p.pageSize,1,20);let q=db.collection('ops_playtime_farms');
  if(p.groupId)q=q.where('groupId','==',D.id(p.groupId));if(p.accountId)q=q.where('accountId','==',D.id(p.accountId));
  if(p.cursor){const cursor=await db.doc('ops_playtime_farms/'+D.id(p.cursor)).get();if(!cursor.exists)D.fail('invalid-argument','查詢游標失效');q=q.startAfter(cursor);}
  const found=await q.limit(size+1).get(),rows=[],profiles=new Map();
  for(const doc of found.docs.slice(0,size)){
   const farm=doc.data(),ownerRef=db.doc('ops_playtime_players/'+farm.profileKey);
   if(!profiles.has(farm.profileKey))profiles.set(farm.profileKey,Promise.all([ownerRef.get(),...days.map(day=>ownerRef.collection('days').doc(day).get())]));
   const [owner,...globalDays]=await profiles.get(farm.profileKey),farmDays=await Promise.all(days.map(day=>doc.ref.collection('days').doc(day).get()));
   const history=farmDays.map((r,i)=>({day:days[i],activeMs:r.data()?.activeMs||0,foregroundMs:r.data()?.foregroundMs||0})),deviceRows=Object.values(owner.data()?.devices||{}).filter(r=>r.groupId===farm.groupId);
   rows.push({scope:doc.id,...farm,status:status(owner.data()?.devices,stamp,farm.groupId),lastSeenAt:Math.max(farm.lastSeenAt||0,...deviceRows.map(r=>r.lastSeenAt))||null,lastActivityAt:Math.max(farm.lastActivityAt||0,...deviceRows.map(r=>r.lastActivityAt||0))||null,activeMs:history.reduce((n,r)=>n+r.activeMs,0),foregroundMs:history.reduce((n,r)=>n+r.foregroundMs,0),profileActiveMs:globalDays.reduce((n,r)=>n+(r.data()?.activeMs||0),0),history});
  }
  return{asOf:stamp,days,rows,nextCursor:found.size>size?found.docs[size-1].id:null,definition:'foreground-visible; active-input-idle-180s; profile interval union; confirmed windows only',historicalBackfill:false};
 }
 async function sessions(p={}){const scope=D.id(p.scope),stamp=now();let q=db.collection('ops_playtime_farms/'+scope+'/sessions').orderBy('startedAt','desc');if(p.cursor){const ref=await db.doc('ops_playtime_farms/'+scope+'/sessions/'+D.requestId(p.cursor)).get();if(!ref.exists)D.fail('invalid-argument','查詢游標失效');q=q.startAfter(ref);}const found=await q.limit(21).get();return{asOf:stamp,rows:found.docs.slice(0,20).map(r=>{const d=r.data();return{...d,status:stamp-d.lastSeenAt>STALE_MS?'offline':d.state,endReason:stamp-d.lastSeenAt>STALE_MS?'heartbeat-timeout':d.state==='background'?'background':null};}),nextCursor:found.size>20?found.docs[19].id:null};}
 return{handle,report,sessions};
}
module.exports={createPlaytime,merge,intersect,total,dayKey,splitDays,status,IDLE_MS,HEARTBEAT_MS,STALE_MS,WINDOW_MS};
