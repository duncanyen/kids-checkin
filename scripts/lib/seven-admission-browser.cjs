/** Runs only in the already authenticated operations origin. Never exports credentials. */
async function publishApprovedSeven(packet, deps) {
 const approved='46db63b7dc2108753d48921369123c3c6ddc56f38e9dccaf564903e90a2213e1';
 const canonical=v=>Array.isArray(v)?v.map(canonical):v&&typeof v==='object'?Object.fromEntries(Object.keys(v).sort().map(k=>[k,canonical(v[k])])):v;
 const hash=async v=>Array.from(new Uint8Array(await deps.crypto.subtle.digest('SHA-256',new TextEncoder().encode(typeof v==='string'?v:JSON.stringify(canonical(v)))))).map(n=>n.toString(16).padStart(2,'0')).join('');
 const same=(a,b)=>JSON.stringify(canonical(a))===JSON.stringify(canonical(b));
 if(deps.origin!=='https://homebasedb.web.app'||packet.reviewHash!==approved||await hash(packet.binding)!==approved)throw Error('EXACT_APPROVED_REVIEW_AND_ORIGIN_REQUIRED');
 if(await hash(packet.configEvidence)!==packet.binding.configEvidenceHash)throw Error('APPROVED_CONFIG_EVIDENCE_REQUIRED');
 const configBundle=Object.fromEntries(Object.entries(packet.configEvidence.config).map(([k,v])=>[k,v.config]));
 const configRevisions=Object.fromEntries(Object.entries(packet.configEvidence.config).map(([k,v])=>[k,v.revision]));
 const p=packet.binding.publication.payload,expected=packet.binding.publication.preview;
 const requestId='seven-'+approved,version='release-'+await hash(packet.operatorUid+':'+requestId);
 if(packet.requestId!==requestId||packet.version!==version||packet.operatorUid!=='ZyfeaiSdpwQn3bHZkcZHtaXfJsm2'||p.expectedRevision!==4||expected.nextRevision!==5||p.config.allowlist.length!==8||p.confirm!==true||p.confirmationHash!==expected.confirmationHash)throw Error('EXACT_PUBLICATION_REQUIRED');
 const key='nexus-seven-publication:'+approved;
 if(deps.storage.getItem(key))throw Error('ATTEMPT_ALREADY_RECORDED_POSTCHECK_ONLY');
 const fresh=()=>{if(!Number.isSafeInteger(packet.preflightAt)||packet.preflightAt>deps.now()+30000||packet.expiresAt!==packet.preflightAt+300000||deps.now()>=packet.expiresAt)throw Error('FRESH_PREFLIGHT_REQUIRED');};fresh();
 const identity=await deps.identity();if(identity.uid!==packet.operatorUid||identity.admin!==true)throw Error('EXACT_AUTHENTICATED_ADMIN_REQUIRED');
 const current=await deps.api('refinementReleaseStatus');
 if(current.serverGateEnabled!==true||current.revision!==4||current.version!==packet.binding.currentRelease.version||!same(current.config,packet.binding.currentRelease.config))throw Error('LIVE_RELEASE_CHANGED');
 const configs=async()=>{const overview=await deps.api('refinementOverview');
  if(['read','edit','publish','risk'].some(k=>overview.permissions?.[k]!==true)||!same(overview.bundle,configBundle)||!same(overview.revisions,configRevisions))throw Error('CONFIG_OR_PERMISSION_CHANGED');
 };
 await configs();
 const previewPayload={config:p.config,reason:p.reason,expectedRevision:p.expectedRevision};
 const preview=await deps.api('refinementPreviewRelease',previewPayload,'seven-preview-'+approved);
 if(preview.serverGateEnabled!==true||preview.expectedRevision!==4||preview.previousVersion!==packet.binding.currentRelease.version||preview.nextRevision!==5||preview.confirmationHash!==p.confirmationHash||!same(preview.config,p.config)||preview.reason!==p.reason)throw Error('OFFICIAL_ADMIN_PREVIEW_MISMATCH');
 await configs();fresh();
 // Reserve before the sole mutation call. Lost responses never trigger a resend.
 deps.storage.setItem(key,JSON.stringify({requestId,version,stage:'attempted',at:deps.now()}));
 let response=null,error=null;
 try{response=await deps.api('refinementPublishRelease',p,requestId);}catch(e){error={code:e.code||'unknown',message:e.message||'result unknown'};}
 let after=null;try{after=await deps.api('refinementReleaseStatus');}catch{}
 const verified=after?.serverGateEnabled===true&&after.revision===5&&after.version===version&&same(after.config,p.config);
 const summary={status:verified?'SEVEN_ADMISSION_OFFICIAL_API_PUBLISHED_PENDING_CLOUD_POSTCHECK':'SEVEN_ADMISSION_POSTCHECK_REQUIRED_NO_RESUBMIT',
  reviewHash:approved,requestId,version,revision:after?.revision??null,allowlistCount:after?.config?.allowlist?.length??null,
  publishedResponseReceived:!!response,officialStatusVerified:verified,error,
  automaticRetry:false,automaticPause:false,automaticRollback:false,credentialsExported:false};
 deps.storage.setItem(key,JSON.stringify({...summary,stage:verified?'published':'postcheck-required'}));
 deps.report(summary);return summary;
}
module.exports=publishApprovedSeven;
