/** Presentation only: rarity artwork never changes server-owned effects or recipes. */
const harvestArt=Object.freeze([
 {breed:'母雞',image:'assets/farm/cards/v1/harvest-hen.webp'},
 {breed:'烏骨雞',image:'assets/farm/cards/v2/harvest-silkie.webp'},
 {breed:'布雷斯雞',image:'assets/farm/cards/v2/harvest-bresse.webp'},
 {breed:'日本長尾雞',image:'assets/farm/cards/v2/harvest-onagadori.webp'},
 {breed:'梵天雞',image:'assets/farm/cards/v2/harvest-brahma.webp'}
].map(Object.freeze));
export function cardArtwork(type,tier){
 return (type.id==='harvest_hen'&&harvestArt[tier])||{breed:type.name,image:type.image};
}
