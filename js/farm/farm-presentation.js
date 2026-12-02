import {FARM_SCENES,activeSceneId} from './farm-scenes-core.js';
import {CORE_ASSETS} from './asset-manifest.js';
/** Presentation only. Monster art is loaded after the authoritative encounter result. */
export function farmPresentationAssets(farm,{liveBreeds=false}={}){
 const theme=FARM_SCENES[activeSceneId(farm)];
 // Visits allow live poultry changes; own farms already gate new breeds on demand.
 const hens=Array.isArray(farm?.hensState)?farm.hensState:[];
 const breeds=['silkie','bresse','onagadori'].filter(id=>liveBreeds||hens.some(hen=>hen?.breed===id));
 const eggs=breeds.filter(id=>id!=='onagadori').map(id=>id+'_egg');
 return [...new Set([...CORE_ASSETS,...breeds,...eggs,theme.portrait,theme.landscape])];
}
