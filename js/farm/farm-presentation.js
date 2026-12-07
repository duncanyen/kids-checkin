import {FARM_SCENES,activeSceneId,sceneArtKeys} from './farm-scenes-core.js';
import {CORE_ASSETS} from './asset-manifest.js';
/** Presentation only. Monster art is loaded after the authoritative encounter result. */
export function farmPresentationAssets(farm){
 const theme=FARM_SCENES[activeSceneId(farm)];
 // Only resident breeds are needed; later snapshots gate new art before rendering.
 const hens=Array.isArray(farm?.hensState)?farm.hensState:[];
 const breeds=['silkie','bresse','onagadori'].filter(id=>hens.some(hen=>hen?.breed===id));
 const eggs=breeds.filter(id=>id!=='onagadori').map(id=>id+'_egg');
 return [...new Set([...CORE_ASSETS,...breeds,...eggs,...sceneArtKeys(theme)])];
}
