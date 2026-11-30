/** Read-only review math. No SDK, random draw, issuance or release operation. */
const SCOPE='7fa69086c9404efcaca14bf3b1e4f26b1e9073a83f7e1435dc6138487547c73e';
const CHANNELS={refining:'ops_game_config/refining',reset:'ops_game_config/refinement-reset',stones:'ops_game_config/refinement-stones'};
function analyze({actor,documents,stamp},{D,W,Core,Reset,Stone,releaseState,expectedScope=SCOPE}){
 if(W.scope(actor)!==expectedScope)throw Error('ONLY_ORIGINAL_TEST_FARM_ALLOWED');
 const farm=documents[W.farmPath(actor)]?.farm,owner=documents[W.ownerPath(actor)],profile=documents['users/'+actor.uid],group=documents['groups/'+actor.groupId];
 if(profile?.accountId!==actor.accountId||profile?.role==='removed'||!group?.members?.includes(actor.accountId))throw Error('FARM_MEMBERSHIP_NOT_VERIFIED');
 W.assertOwner(actor,owner);W.assertProjection(farm,owner);
 if(!W.isV2(farm)||owner.status!=='active'||farm.weaponGeneration!==owner.generation||farm.weaponMigrationState==='staging')throw Error('ACTIVE_V2_FARM_REQUIRED');
 const schema={refining:{validate:Core.validateConfig,defaults:Core.defaults,version:v=>'ops_refinement_versions/'+v},reset:{validate:Reset.validate,defaults:Reset.defaults,version:v=>'ops_refinement_reset_versions/'+v},stones:{validate:Stone.validate,defaults:Stone.defaults,version:Stone.versionPath}},bundle={},channels={},expectedRevisions={},gaps=[];
 for(const [key,pointerPath]of Object.entries(CHANNELS)){
  const p=documents[pointerPath],c=schema[key];expectedRevisions[key]=p?.revision??0;
  if(!p){bundle[key]=c.defaults();channels[key]={configured:false,revision:0,version:null};continue;}
  D.integer(p.revision,1,Number.MAX_SAFE_INTEGER-1);D.id(p.activeVersion);const raw=documents[c.version(p.activeVersion)],config=c.validate(raw);
  if(p.schemaVersion!==1||config.version!==p.activeVersion||raw.contentHash!==D.fingerprint(config)||config.effectiveAt>stamp)throw Error('CONFIG_VERSION_HASH_OR_TIME_INVALID:'+key);
  bundle[key]=config;channels[key]={configured:true,revision:p.revision,version:config.version,contentHash:raw.contentHash};
 }
 const release=releaseState(documents['ops_refinement_release/current'],D);
 if(Object.values(release.flags).some(Boolean))gaps.push('EXISTING_RELEASE_OPEN_REQUIRES_SCOPE_REVIEW');
 if(!channels.stones.configured)gaps.push('STONE_SETTINGS_NOT_PUBLISHED');
 const ready=documents['ops_identity_state/global'];if(ready?.ready!==true||ready?.farmReady!==true)gaps.push('TRUSTED_BACKEND_NOT_READY');
 const battle=documents['ops_farm_active/'+D.hash(actor.uid+':'+actor.groupId)];if(battle&&!battle.result)gaps.push('ACTIVE_BATTLE_REVIEW_BEFORE_OPENING');
 const config={schemaVersion:1,flags:{instances:true,stoneSources:true,refinement:false,combat:false,reset:false},allowlist:[actor]};
 return{scopeHash:expectedScope,channels,expectedRevisions,bundle,bundleHash:D.fingerprint(bundle),release:{revision:release.revision,version:release.version,flags:release.flags,allowlistCount:release.allowlist.length},proposedRelease:config,proposalHash:D.fingerprint(config),balance:{coins:D.integer(farm.coins,0,Number.MAX_SAFE_INTEGER),stones:D.integer(farm.refinementStones??0,0,Number.MAX_SAFE_INTEGER)},stoneRules:bundle.stones,gaps,publicationAuthorized:false};
}
module.exports={SCOPE,CHANNELS,analyze};
