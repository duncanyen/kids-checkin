# 蝕月烏鴉固定月光石掉落

Prepared against player base `cdc059d7b6b07ac792bcc4ec83f9791773e0ec13`.
No production deployment or player data access occurred for this implementation.

## Behavior

- Raven's fixed combat item changes from null to `moonstones`; the existing
  authoritative settlement grants one, and its committed reward receipt feeds
  the existing victory UI. The one-shot completed-combat protocol and legacy
  verified-input protocol use the same settlement. Replays do not grant twice.
- New default raven chests retain 100% chest rate and 1,000–3,000 coin range,
  with no moonstones in their item list. Explicit current admin overrides for
  rates/coins/other items continue to apply.
- Existing `ops_game_config/chests` values are NOT overwritten or migrated.
  `raven-loot-policy.cjs` strips moonstones from the effective raven config used
  to create NEW boxes. Raw stored config and its revision remain unchanged.
- A legacy raven config containing only moonstones and no positive coin/other
  reward has its effective chest rate reduced to zero to avoid creating empty
  boxes. The guaranteed direct victory moonstone still arrives.
- Admin raven chest saves reject moonstones, and the corresponding option is
  disabled with a direct-victory explanation. Other monsters' explicit chest
  configurations and the shared material catalogue remain unchanged.
- Already-issued unopened chest snapshots retain their original rewards. Those
  players did not receive a direct stone for that prior victory; opening those
  boxes is still idempotent. No historical compensation is issued automatically.
- Existing boss inventory policy remains: fixed boss loot can temporarily exceed
  warehouse capacity; the receipt still reports actual inventory awarded. This
  change does not introduce a new overflow or pending-claim subsystem.
- No extra Firestore lookup, document write or Function call is added to combat.
  The new material field is included in the existing farm transaction update.

## Deployment preparation

The Git main backend predates several source-only releases. Do not deploy the
historical entire `game-admin/functions` tree. The integration is supplied as
`scripts/raven-direct-drop-source-patches.json` plus the new policy module;
`prepare-raven-direct-drop-source.py` applies it to a NEW copy of a saved verified
current live source, preserving all other content. It cannot deploy or call GCP.
It changes three existing modules: farm-combat.cjs, chests.cjs and management.cjs,
and adds raven-loot-policy.cjs. Production FarmTransaction and Admin endpoints
need review/update before their UI publication, including any retained region.

Player source changes only adjust the fallback raven reward label and client
release version; actual quantities continue to come from server receipts.
The Hosting manifest supplies bounded management.js patches and cascading cache
references. Apply them to current LIVE Hosting files; never replace its whole
historical Git app/index/management, which would remove newer Admin features.

## Verification

- 40 backend tests passed in `/tmp/raven-direct-validation`: seven new direct
  drop/config/legacy chest/idempotence tests, plus existing raven, completed
  combat, chests and player-card management tests.
- 3 frontend battle reward view tests passed.
- Actual Chromium Admin UI with the isolated service confirmed the raven notice,
  disabled moonstone option, unchanged other-monster option and no page errors.
- The bounded Admin patch also applies to the later card-management version and
  retains its playerCards function. Node syntax checks passed.
- Offline source overlay verified every unrelated module byte-for-byte.

These are local isolated checks, not a production or Firestore Emulator run.
