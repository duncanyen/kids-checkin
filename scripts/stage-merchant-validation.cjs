/** LOCAL staging only. Supply a verified current backend; never deploy this directory blindly. */
const fs=require('node:fs'),path=require('node:path'),P=require('./lib/merchant-source-patch.cjs');
const root=path.resolve(__dirname,'..');
function stage(base,out){
 if(fs.existsSync(out))throw Error('Output must be a new directory');
 fs.cpSync(base,out,{recursive:true,dereference:false});
 for(const [file,patch]of [['farm-transactions.cjs',P.patchFarm],['management.cjs',P.patchManagement]]){const f=path.join(out,file);fs.writeFileSync(f,patch(fs.readFileSync(f,'utf8')));}
 fs.copyFileSync(path.join(root,'game-admin/functions/merchant-orders.cjs'),path.join(out,'merchant-orders.cjs'));
 const game=path.join(out,'game');if(fs.lstatSync(game).isSymbolicLink())throw Error('Use a materialized game directory');
 fs.copyFileSync(path.join(root,'js/farm/merchant-core.js'),path.join(game,'merchant-core.js'));
 return out;
}
if(require.main===module)stage(...process.argv.slice(2));module.exports={stage};
