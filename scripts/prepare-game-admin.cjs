// Package the existing pure game model for the independent Functions codebase.
const fs=require('node:fs'),path=require('node:path');
const root=path.resolve(__dirname,'..'),out=path.join(root,'game-admin/functions/game');
fs.mkdirSync(out,{recursive:true});
for(const file of ['christmas-core.js','combat-damage.js','hornet-core.js','farm-scenes-core.js','poultry.js','reporting-config.js','inventory-core.js','combat-rules.js','guard-dog-core.js','poultry-housing.js','gorilla-rules.js','giant-rules.js','cobra-rules.js','mole-rules.js','combat-progress.js','garden-core.js','ranking-core.js','save-core.js'])fs.copyFileSync(path.join(root,'js/farm',file),path.join(out,file));
const done=new Set();function dependencies(name){if(done.has(name))return;done.add(name);const source=path.resolve(root,'js/farm',name);if(!source.startsWith(path.join(root,'js/farm')+path.sep))throw Error('Model dependency outside farm');const body=fs.readFileSync(source,'utf8'),dest=path.join(out,name);fs.mkdirSync(path.dirname(dest),{recursive:true});fs.copyFileSync(source,dest);for(const m of body.matchAll(/(?:from\s*|import\s*\()(['\"])(\.\.?\/[^'\"]+\.js)\1/g))dependencies(path.normalize(path.join(path.dirname(name),m[2])));}for(const file of fs.readdirSync(out).filter(f=>f.endsWith('.js')))dependencies(file);
fs.writeFileSync(path.join(out,'package.json'),JSON.stringify({type:'module'}));

for(const file of ['identity-domain.cjs','identity-access.cjs'])fs.copyFileSync(path.join(root,'functions',file),path.join(root,'game-admin/functions',file));
