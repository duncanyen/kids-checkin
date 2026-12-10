# 玩家遊玩時間欄位標題排序

Adds sortable header buttons to the existing read-only playtime module:
有效遊玩 (`activeMs`), 前景停留 (`foregroundMs`), and 玩家跨群組去重總時間
(`profileActiveMs`). First selection uses descending order; clicking the active
header toggles ascending/descending. Headers show direction arrows and aria-sort,
and use real buttons for keyboard activation. Existing dropdowns stay synchronized.

Sorting compares the numeric millisecond values, retains input order for equal
values, places absent/non-finite values last in both directions, and does not
mutate the API result. Sort selection survives queries and cursor pagination;
sorting does not submit edited-but-unsubmitted filter fields. It introduces no
API call, Firestore read/write, listener, backend schema or Function changes.

Scope remains the existing **current page, at most 20 farms**. The UI explicitly
labels this 本頁排序; no global ranking across unseen pages is claimed.

## Source and future publication

The production playtime module originated from commit
`154ca3e97513802e2ab1e5a40e5c5217a1ace80a`; reviewed source SHA-256:
`5535b9b0d05f6cc771412afeb19eda6bdd9e02dd52be6fa4ec6db81ef4955313`.
The Git main Admin tree predates some source-only Hosting releases and omits this
module. This branch tracks the updated module, not a replacement of the entire
Admin site. No production site was fetched, modified or deployed for this change.

`scripts/admin-playtime-sort-hosting-patches.json` contains bounded changes to
`playtime.js` and cache-reference requirements. On publication, read the live
Hosting files and apply those changes while preserving all other content:
`management.js` references playtime.js, `app.js` references management.js, and
`index.html` references app.js; cascade the new cache tag through those references.
Any changed module context must stop for review. Preserve current Hosting config
and every other hosted file. Do not upload the historical Git app/management/index
files wholesale, which would remove newer card management and report features.

## Validation

`node game-admin/tests/playtime-sort.browser.cjs` with a local static server
passed in real Chromium. It tests numeric ordering across minutes/hours, all
three duration columns and both directions, stable ties, zero and missing values,
keyboard activation, dropdown synchronization, unchanged API call count on sort,
unsent filters, page cursors and retained sorting, detail navigation, empty results,
no page errors, and layouts at widths 320, 390 and 1440.

The browser uses the shared table contract with a mocked read-only Admin API;
it does not access live player data. Node syntax checks and an offline bounded
patch preservation check passed. Formal Admin browser acceptance remains pending
until publication; this change has not deployed.

## Approved Hosting release preparation

`release-admin-playtime-sort.py` is a standalone fixed-source release tool for
Cloud Shell. It prepares private source/gzip/hash evidence from the current live
Hosting version. It changes playtime.js plus three cascading cache references;
all other hosted files and current version config are carried forward. It never
calls Firestore, Functions deployment, IAM, or GitHub main publication APIs.

Eight offline release tests passed: reviewed-source bindings and missing-global
checks, bounded source preservation, unknown/duplicate context rejection,
prepare/single-release flow, uncertain-version no-resubmit behavior, unexpected
old-file upload rejection, live-version drift and artifact tampering. These are
mocked lifecycle tests and do not constitute a production deployment. The formal
script preserves the previous Hosting version and reserves an attempt marker
before the first cloud mutation. Use only read-only postcheck after uncertainty;
there is no automatic retry or rollback.
