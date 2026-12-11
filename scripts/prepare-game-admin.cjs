// Package the existing pure game model for the independent Functions codebase.
const fs=require('node:fs'),path=require('node:path');
const root=path.resolve(__dirname,'..'),out=path.join(root,'game-admin/functions/game');
fs.mkdirSync(out,{recursive:true});
// Follow pure-model relative imports so adding a card/material model cannot omit its dependency.
const packaged=new Set();
function copyModel(file){
 if(packaged.has(file))return;
 if(file.includes('/')||!file.endsWith('.js'))throw Error('Unexpected game model dependency: '+file);
 packaged.add(file);const source=fs.readFileSync(path.join(root,'js/farm',file),'utf8');
 for(const match of source.matchAll(/(?:from\s*|import\s*\()\s*['"]\.\/([^'"?]+)['"]/g))copyModel(match[1]);
 fs.writeFileSync(path.join(out,file),source);
}
for(const file of ['card-catalog.js','merchant-core.js','combat-damage.js','hornet-core.js','farm-scenes-core.js','poultry.js','reporting-config.js','inventory-core.js','combat-rules.js','guard-dog-core.js','poultry-housing.js','gorilla-rules.js','giant-rules.js','cobra-rules.js','mole-rules.js','combat-progress.js','garden-core.js','ranking-core.js','save-core.js'])copyModel(file);
fs.writeFileSync(path.join(out,'package.json'),JSON.stringify({type:'module'}));

for(const file of ['identity-domain.cjs','identity-access.cjs'])fs.copyFileSync(path.join(root,'functions',file),path.join(root,'game-admin/functions',file));
