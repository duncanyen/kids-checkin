# 阿勞肯雞商店與養殖整合

Implementation base: `0e2c9f1e48dd1362a6237df36db844ee0da9a1e4`.
This change is prepared for review; no production deployment or player migration
has been performed.

| Property | Value |
|---|---:|
| Breed ID | `araucana` |
| Purchase / sell back | 8,000 / 4,000 coins |
| Egg inventory field | `araucanaEggs` |
| Egg price | 160 coins |
| Base laying interval | 6 hours |
| Uncollected capacity | 4 eggs per bird, using the existing breed cap model |

Shop chicken/egg categories, warehouse inventory, poultry guide, housing and
feeding derive their entries from BREEDS. Added the authoritative shared breed
entry, inventory capacity key, optional old-save-compatible fields, fresh-save
fields, farm presentation demand-loading, atlas, lightweight catalogue icons,
egg image and asset-cache revision. Existing sickness, feeding, theft, full-clock
and card effect calculations apply unchanged. Server prices ignore client prices.

The latest approved 16-frame chicken sheet is retained byte-for-byte. Atlas crops
use the existing connected-body detector and stable foot baseline. Display width
74 compensates for the larger transparent margin so the visible bird height is
about 58 pixels, similar to Bresse at the standard 64 virtual-frame display width.
Shop thumbnails use separate 128px WebP icons and do not load the full atlas.

## Backend source preparation

The Git backend tree predates source-only production releases. Do not deploy that
whole tree. `scripts/prepare-araucana-source.py` applies the reviewed contextual
patches to a separate copy of each saved current Functions source directory.
It only changes `game/poultry.js`, `game/inventory-core.js`, `game/save-core.js`
and the egg-breed allowlist in `domain.cjs`; other source additions, including
admin card editing and card gifts, remain intact. It is offline and cannot deploy.

Before future production publication, inventory all retained Functions importing
these modules (FarmTransaction, Admin, Redeem, DailyChallenges and GuardDog can
settle/grant farm assets), patch their current sources and verify each before
publishing player files. This avoids an old handler interpreting the new breed
as a default hen or omitting its eggs from warehouse capacity. No drop pools,
feature allowlists, existing chicken prices or player balances are changed here.

## Validation

- 32 frontend model/save/housing/atlas tests passed.
- 47 focused backend transaction/card/clean-card tests passed in the isolated
  compatible source fixture `/tmp/araucana-validation`.
- 2 offline overlay tests passed, covering exact scope, unrelated live additions,
  untouched original source, duplicate preparation rejection and unknown source.
- Real Phaser Canvas browser check at 390x640 loaded the atlas and egg, observed
  all walk frames 8–15, and reported no page errors. Screenshot: `phaser-390.png`.
- Eight distinct foot-region image hashes were observed across the walk frames.
  This verifies distinct art; manual in-game movement acceptance remains pending.
- A broader historical farm integration suite has 9 failures concerning older
  encounter/leaderboard expectations. The same 9 failures reproduce in the
  unchanged source fixture; no new failures were introduced. It is not claimed
  as a passing suite or a production/Emulator run.

No live credentials, production player reads/writes, deployment or main push was
used for this implementation. Formal rollback must retain original per-Function
ZIPs and the preceding player/Hosting versions; after a real Araucana purchase,
removing breed support would require an explicit data-compatible rollback plan.

## Production release tool

`release-araucana.py` pins the reviewed feature commit
`31305c49b198c55b6c9ed370cd22fc74a4711d33` and player baseline
`0e2c9f1e48dd1362a6237df36db844ee0da9a1e4`.

It targets the existing FarmTransaction, Admin, Redeem and DailyChallenges
Functions in both retained regions (eight total), applying only the four reviewed
module patches to each saved live ZIP. Current GuardDog handles lease changes
without settling poultry; it and all other Functions remain protected. All eight
source/config/IAM checks must pass before one scoped main push of fifteen player
files. Admin Hosting, Rules, IAM, card/chest/encounter settings and refinement
controls are captured and preserved. No player data is read or written by the
tool. Source ZIPs, before/after metadata and the previous main commit are retained.
There is no automatic retry or rollback, including after a timeout.

Thirteen offline release tests passed, covering complete preparation, exact source
and player scope, existing live additions, custom config preservation, low disk,
main drift, failed/uncertain deployments, and read-only postcheck. Actual isolated
Git index preparation and hash validation of all fifteen fixed player files also
passed; it did not push main. These checks do not constitute live deployment.

### Compatibility correction after prepare-only source mismatch

A user prepare stopped on `gameOpsRedeem:game/inventory-core.js` before plan
completion or deployment. The original inventory patch matched the complete
current-player inventory list, which was too broad for independently versioned
Functions source. The correction adds `araucanaEggs` immediately inside the exact
`export const INVENTORY_KEYS = [` declaration and the exact save validator
`const counts = [` declaration. Every prior key, its relative order, and all code
outside the reviewed insertions remain intact. If the new field is already
present, preparation stops rather than adding a duplicate.

Fifteen release tests now pass. Added tests patch three actual historical
inventory/save revisions (pre-kingbow, kingbow and the latest player baseline),
compare the complete old/new key lists and run Node syntax checks. The source
patches still target only four modules; no unrelated source or player files were
replaced, and no production mutation was performed by these offline checks.
