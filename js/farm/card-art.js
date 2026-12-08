/** Presentation only: rarity artwork never changes server-owned effects or recipes. */
const harvestArt=Object.freeze([
 {breed:'紅羽土雞',image:'assets/farm/cards/v3/harvest-hen-oil.webp'},
 {breed:'烏骨雞',image:'assets/farm/cards/v3/harvest-silkie-oil.webp'},
 {breed:'布雷斯雞',image:'assets/farm/cards/v3/harvest-bresse-oil.webp'},
 {breed:'日本長尾雞',image:'assets/farm/cards/v3/harvest-onagadori-oil.webp'},
 {breed:'梵天雞',image:'assets/farm/cards/v3/harvest-brahma-oil.webp'}
].map(Object.freeze));
export function cardArtwork(type,tier){
 return (type.id==='harvest_hen'&&harvestArt[tier])||{breed:type.name,image:type.image};
}

/** Player-facing lore only; rates, ownership and synthesis stay server-owned. */
const harvestLore=Object.freeze([
 {breed:'紅羽土雞',description:'台灣土雞飼養量最高的主力之一。現代紅羽土雞多為淺黃或紅棕色羽毛，常見於市場零售與家常料理。'},
 {breed:'烏骨雞',description:'源自中國引進後經多代選育，傳統上烏骨雞以烏皮、烏骨、烏肉為辨識核心，而非只看羽毛顏色。'},
 {breed:'布雷斯雞',description:'鮮紅雞冠、雪白羽毛與藍灰色腳爪，正好對應法國國旗的紅、白、藍三色。'},
 {breed:'日本長尾雞',description:'體型比一般家雞略小，羽毛有白、褐、花斑及黑等色，因尾羽極長且需要保護，飼養環境與棲架設計通常會特別講究，避免尾羽磨損或斷裂。'},
 {breed:'梵天雞',description:'在台灣也常稱作「婆羅門雞」，是以體型碩大、羽毛豐盈、性情溫順聞名的大型雞品種。'}
].map(Object.freeze));
export function cardBackInfo(type,tier){
 return (type.id==='harvest_hen'&&harvestLore[tier])||{breed:cardArtwork(type,tier).breed,description:type.description||''};
}
