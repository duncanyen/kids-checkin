// UI thumbnails keep combat textures/atlases and their animation frames untouched.
export const CATALOG_ICON_KEYS = ['capybara_orange','hen','silkie','bresse','onagadori','araucana','guard_dog','guard_beagle','guard_collie','guard_corgi','guard_mastiff','club','shortbow','huntingbow','paladinbow','kingbow','mace','battleaxe','katana','ironhammer','ancient_stone','sweet_potato','honey','gorilla_fang','cobra_fang','eagle-feather','fang','tiger_pelt','egg','silkie_egg','bresse_egg','araucana_egg','worm','earthworm','coin','coop','dragon_scale','chest_inventory'];
export const CATALOG_ICONS = Object.fromEntries(CATALOG_ICON_KEYS.map(key=>['catalog_'+key,{type:'image',image:'catalog/v1/'+key+'.webp'}]));
export function catalogTexture(scene,key) {
    return scene.textures.exists('catalog_'+key) ? 'catalog_'+key : key;
}
