import { CATALOG_ICONS } from './catalog-art.js';
// Public file descriptions; safe to inspect without Phaser or Firebase.
export const ASSET_MANIFEST = {
    christmas_decorations:{type:'atlas',image:'christmas/v1/decorations.webp',json:'christmas/v1/atlas.json'},
    egg_merchants:{type:'atlas',image:'merchants/v1/merchants.webp',json:'merchants/v1/merchants.json'},
    capybara:{type:'atlas',image:'capybara/v1/sheet.webp',json:'capybara/v1/sheet.json'},
    capybara_orange:{type:'image',image:'capybara/v1/orange.webp'},
    raven:{type:'atlas',image:'raven/v2/raven-sheet.png',json:'raven/v2/raven-sheet.json'},
    moonstone:{type:'image',image:'raven/v1/moonstone.png'},
    combat_melee_button:{type:'image',image:'raven/v1/melee-button.png'},
    combat_bow_button:{type:'image',image:'raven/v1/bow-button.png'},
    club:{type:'image',image:'club.png'},
    refinement_stone:{type:'image',image:'refinement/v1/refinement_stone.png'},
    hornet:{type:'atlas',image:'hornet-sheet.png',json:'hornet-sheet.json'},
    honey:{type:'image',image:'honey.png'},
    chest_inventory:{type:'image',image:'chest/v1/chest_inventory_icon.png'},
    scene_hallstatt_thumb:{type:'image',image:'scenes/hallstatt-v2-thumb.webp'},
    scene_hallstatt_portrait:{type:'image',image:'scenes/hallstatt-v2-portrait.webp'},
    scene_hallstatt_landscape:{type:'image',image:'scenes/hallstatt-v2-landscape.webp'},
    scene_arctic_thumb:{type:'image',image:'scenes/arctic-aurora-v1-thumb.webp'},
    scene_arctic_day_portrait:{type:'image',image:'scenes/arctic-day-v1-portrait.webp'},
    scene_arctic_day_landscape:{type:'image',image:'scenes/arctic-day-v1-landscape.webp'},
    scene_arctic_portrait:{type:'image',image:'scenes/arctic-aurora-v1-portrait.webp'},
    scene_arctic_landscape:{type:'image',image:'scenes/arctic-aurora-v1-landscape.webp'},
    scene_default_thumb:{type:'image',image:'scenes/default-thumb.webp'},
    scene_tokyo_thumb:{type:'image',image:'scenes/tokyo-v1-thumb.webp'},
    scene_tokyo_day_portrait:{type:'image',image:'scenes/tokyo-day-v1-portrait.webp'},
    scene_tokyo_day_landscape:{type:'image',image:'scenes/tokyo-day-v1-landscape.webp'},
    scene_tokyo_night_portrait:{type:'image',image:'scenes/tokyo-night-v1-portrait.webp'},
    scene_tokyo_night_landscape:{type:'image',image:'scenes/tokyo-night-v1-landscape.webp'},
    scene_fuji_thumb:{type:'image',image:'scenes/fuji-japanese-v2-thumb.webp'},
    scene_fuji_portrait:{type:'image',image:'scenes/fuji-japanese-v2-portrait.webp'},
    scene_fuji_landscape:{type:'image',image:'scenes/fuji-japanese-v2-landscape.webp'},
    giant: {type:'atlas',image:'giant-sheet.png',json:'giant-sheet.json'},
    ancient_stone: {type:'image',image:'giant-sheet.png',crop:[1552,665,222,222]},
    mole: {type:'atlas',image:'mole-sheet.png',json:'mole-sheet.json'},
    sweet_potato: {type:'image',image:'mole-sheet.png',crop:[0,940,314,314]},
    ironhammer: {type:'image',image:'mole-sheet.png',crop:[314,940,313,314]},
    halloween_2026: {type:'atlas',image:'halloween-2026.png',json:'halloween-2026.json'},
    guard_dog: {type:'atlas',image:'guard-dog-sheet.png',json:'guard-dog-sheet.json'},
    guard_beagle: {type:'atlas',image:'guard-beagle-sheet.png',json:'guard-beagle-sheet.json'},
    guard_collie: {type:'atlas',image:'guard-collie-sheet.png',json:'guard-collie-sheet.json'},
    guard_mastiff: {type:'atlas',image:'guard-mastiff-sheet.png',json:'guard-mastiff-sheet.json'},
    guard_corgi: {type:'atlas',image:'guard-corgi-sheet.png',json:'guard-corgi-sheet.json'},
    ...Object.fromEntries(['hen','silkie','bresse','onagadori','araucana','eagle','gorilla','tiger','wolf','cobra'].map(key => [key,{type:'atlas',image:`${key}-sheet.png`,json:`${key}-sheet.json`}])),
    cobra_fang: {type:'image',image:'cobra-fang.png'},
    dragon: {type:'sheet',image:'dragon-sheet.webp'},
    ...Object.fromEntries(Object.entries({egg:'egg.png',silkie_egg:'silkie-egg.png',bresse_egg:'bresse-egg.png',araucana_egg:'araucana-egg.png',coin:'coin.png',worm:'worm.png',earthworm:'earthworm.png',fang:'wolf-fang.png',tiger_pelt:'tiger-pelt.png'}).map(([key,image]) => [key,{type:'image',image}])),
    ...Object.fromEntries(Object.entries({farm_background:'background.webp',farm_map:'farm-map.jpg',farm_panorama:'farm-panorama.webp',ui_wood:'ui-wood.webp',ui_wood_selected:'ui-wood-selected.webp',ui_parchment:'ui-parchment.webp',ui_page:'ui-page.webp',shortbow:'shortbow.png',huntingbow:'huntingbow.png',paladinbow:'paladinbow.png',kingbow:'kingbow.png','eagle-feather':'eagle-feather.png',arrow:'arrow.png',mace:'mace.png',battleaxe:'battleaxe.png',katana:'katana.png',coop:'coop.webp',dragon_scale:'dragon-scale.webp',gorilla_fang:'gorilla-fang.png',signboard:'signboard.webp'}).map(([key,image]) => [key,{type:'image',image}])),
    ...CATALOG_ICONS
};
// Both map orientations remain ready for immediate mobile/tablet resizing.
export const CORE_ASSETS = ['combat_melee_button','combat_bow_button','club','hen','farm_map','farm_panorama','ui_parchment','signboard','egg','coin','worm','earthworm'];
// Seasonal art is demand-loaded only while its explicitly dated event is active.
export const ALL_ASSETS = Object.keys(ASSET_MANIFEST).filter(key => !key.startsWith('catalog_') && key !== 'halloween_2026' && key !== 'refinement_stone' && !/^scene_.+_(portrait|landscape)$/.test(key));
// Catalogue views use static icons, never full chicken/dog/combat atlases.
export const CATALOG_ASSETS = ['moonstone','farm_background','ui_wood','ui_wood_selected','ui_parchment','ui_page',...Object.keys(CATALOG_ICONS),...Object.keys(ASSET_MANIFEST).filter(key=>/^scene_.+_thumb$/.test(key))];
export const SCENE_ASSETS=Object.freeze({
    LobbyScene:['farm_background','coop','ui_wood','ui_wood_selected','ui_parchment','ui_page'],
    ShopScene:CATALOG_ASSETS,WarehouseScene:[...CATALOG_ASSETS,'hen'],VisitScene:ALL_ASSETS
});
