/** Cosmetic ritual only: no outcomes, randomness, prices or network calls. */
const node=(tag,cls,text)=>{const n=document.createElement(tag);n.className=cls;if(text!==undefined)n.textContent=text;return n;};
export function createRefinementAnimation({panel,weaponName,weaponImage,ranged=false,currentLevel=0,targetLevel=currentLevel+1,isCurrent=()=>true}){
 const root=node('section','farm-refine-ritual'),scene=node('div','farm-refine-ritual-scene');root.dataset.weaponKind=ranged?'bow':'melee';root.dataset.phase='pending';
 root.setAttribute('aria-label','武器精煉動畫');const kicker=node('p','farm-refine-ritual-kicker',ranged?'弓弦聚能':'匠心淬鍊'),label=node('h3','farm-refine-ritual-label','精煉中'),caption=node('p','farm-refine-ritual-caption','正在確認精煉結果…');label.setAttribute('role','status');label.setAttribute('aria-live','polite');
 const art=node('div','farm-refine-ritual-art');art.setAttribute('aria-hidden','true');scene.append(art);
 art.append(node('div','farm-refine-ritual-aura'),node('div','farm-refine-ritual-ring'),node('div','farm-refine-ritual-rays'));
 const stand=node('img','farm-refine-ritual-stand');stand.src=`assets/farm/refinement/ui-v1/${ranged?'bow-cradle':'forge-workbench'}.svg`;stand.alt='';art.append(stand);
 const weapon=node('div','farm-refine-ritual-weapon');if(weaponImage){const image=node('img','');image.src=weaponImage;image.alt='';weapon.append(image);}else weapon.append(node('span','farm-refine-ritual-fallback','✦'));art.append(weapon);
 if(ranged){art.append(node('div','farm-refine-ritual-string'),node('div','farm-refine-ritual-focus'));}else{const hammer=node('div','farm-refine-ritual-hammer');hammer.append(node('i','farm-refine-ritual-hammer-head'),node('i','farm-refine-ritual-hammer-handle'));art.append(hammer);}
 const sparks=node('div','farm-refine-ritual-sparks');for(let i=0;i<12;i++){const spark=node('i','');spark.style.setProperty('--delay',`${i*23}ms`);spark.style.setProperty('--dx',`${Math.cos(i*Math.PI/6)*76}px`);spark.style.setProperty('--dy',`${Math.sin(i*Math.PI/6)*65}px`);sparks.append(spark);}art.append(sparks);
 const level=node('div','farm-refine-ritual-level',`+${currentLevel} → +${targetLevel}`),name=node('p','farm-refine-ritual-name',weaponName);root.append(kicker,scene,label,level,name,caption);
 let disposed=false,timer=null,resolveResult=null,skip=null,startedAt=0;
 const reduced=()=>globalThis.matchMedia?.('(prefers-reduced-motion: reduce)').matches===true;
 function complete(){if(timer!==null)clearTimeout(timer);timer=null;const focusWasOnSkip=skip&&document.activeElement===skip;skip?.remove();skip=null;if(focusWasOnSkip&&panel.isConnected)panel.focus({preventScroll:true});const resolve=resolveResult;resolveResult=null;resolve?.();}
 function dispose(){if(disposed)return;disposed=true;complete();document.removeEventListener('visibilitychange',hidden);root.remove();}
 function hidden(){if(document.hidden&&resolveResult)complete();}
 document.addEventListener('visibilitychange',hidden);
 return{
  start({recover=false}={}){if(disposed||!isCurrent())return;startedAt=performance.now();root.dataset.phase=recover?'checking':'pending';label.textContent=recover?'確認精煉結果':'精煉中';if(recover)level.textContent='確認中';caption.textContent=recover?'正在找回原交易結果…':'精煉石的力量正在匯入武器';panel.append(root);},
  async finish(result){
   if(disposed||!isCurrent())return;complete();const preparation=reduced()||document.hidden?0:Math.max(0,260-(performance.now()-startedAt));if(preparation)await new Promise(resolve=>{resolveResult=resolve;timer=setTimeout(complete,preparation);});if(disposed||!isCurrent())return;const success=result.success===true,special=success&&[3,6,9].includes(result.refineLevel),duration=reduced()?120:special?1200:500;
   root.dataset.phase=success?'success':'failure';root.dataset.milestone=special?'true':'false';root.style.setProperty('--ritual-duration',`${duration}ms`);
   label.textContent=success?'精煉成功':'精煉未成功';level.textContent=`+${result.refineLevel}`;caption.textContent=success?(special?'力量綻放，新的境界！':'新的力量，已注入武器'):'力量散去，武器與等級保留';
   if(special&&!reduced()){skip=node('button','farm-chest-button farm-refine-ritual-skip','略過特效');skip.type='button';skip.onclick=complete;root.append(skip);}
   if(document.hidden)return;await new Promise(resolve=>{resolveResult=resolve;timer=setTimeout(complete,duration);});
  },dispose
 };
}
