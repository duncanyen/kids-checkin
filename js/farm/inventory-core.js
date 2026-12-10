// Refinement materials use a separate stack; they never occupy ordinary item slots.
export { REFINEMENT_STONE, refinementStoneBalance } from './refinement-material.js';
export const INVENTORY_KEYS = ['capybaraOranges','moonstones','ancientStones', 'araucanaEggs', 'onagadoriEggs', 'silkieEggs', 'bresseEggs', 'inventoryEggs', 'worms', 'earthworms', 'wolfFangs', 'tigerPelts', 'dragonScales', 'gorillaFangs', 'medicines', 'mace', 'battleaxe', 'katana', 'shortbow', 'huntingbow', 'paladinbow','kingbow', 'eagleFeathers', 'honey', 'sweetPotatoes', 'ironhammer', 'cobraFangs'];

// 動態計算倉庫目前使用容量
export const getUsedSpace = (farm) => {
    if (!farm) return 0;
    return INVENTORY_KEYS.reduce((sum, key) => sum + (farm[key] || 0), 0);
};
