/** LOCAL staging of card/stone-aware sources. No deployment, no Cloud access. */
const fs=require('fs'),path=require('path'),initial=require('./lib/merchant-source-patch.cjs'),B=require('./lib/merchant-bonus-source-patch.cjs');
const root=path.resolve(__dirname,'..');
function stage(base,out){
 if(fs.existsSync(out))throw Error('NEW_OUTPUT_REQUIRED');
 for(const file of ['cards.cjs','refinement-stone-rewards.cjs'])if(!fs.existsSync(path.join(base,file)))throw Error('EXISTING_REWARD_SERVICE_REQUIRED:'+file);
 fs.cpSync(base,out,{recursive:true,dereference:false});
 for(const [file,patch,old]of [['farm-transactions.cjs',B.patchFarm,initial.patchFarm],['management.cjs',B.patchManagement,initial.patchManagement],['chests.cjs',B.patchChests,null]]){
  const p=path.join(out,file);let text=fs.readFileSync(p,'utf8');if(old&&!text.includes("const Merchant=require('./merchant-orders.cjs');"))text=old(text);fs.writeFileSync(p,patch(text));
 }
 for(const name of ['merchant-orders.cjs','merchant-chest-bonus.cjs'])fs.copyFileSync(path.join(root,'game-admin/functions',name),path.join(out,name));
 const game=path.join(out,'game');if(fs.existsSync(game))fs.rmSync(game,{recursive:true});fs.mkdirSync(game);
 // Model packaging is local to the isolated output; preserve the original supplied source.
 for(const name of fs.readdirSync(path.join(root,'game-admin/functions/game')))fs.copyFileSync(path.join(root,'game-admin/functions/game',name),path.join(game,name));
}
if(require.main===module)stage(...process.argv.slice(2));module.exports={stage};
