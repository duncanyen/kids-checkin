# 武士刀上架與新價格

2026-12-01（台灣）。使用者要求武士刀開放商店購買，買進30000金幣、出售15000金幣。

修改唯一商品來源js/farm/combat-rules.js的katana：purchasable=true、buyPrice=30000、sellPrice=15000。WEAPONS_CONFIG沿用此商品資料，玩家ShopScene、可信任FarmTransaction及營運中心gameBalance均使用同一模型。原始攻擊力400、攻擊怪物限制、手勢／速度、圖片、精煉規則及能力快照不變。既有武士刀不重新建立或移轉、不補退過去成本；賣出不自動解除精煉、不額外返還精煉成本，仍沿用原確認及後端限制。

玩家client-release預備更新20261201-katana-sale-v1。本輪只修正／隔離驗證與發布分支提交，未推main、部署Functions、修改正式玩家或准入／統計。正式套用需先更新兩區FarmTransaction的game/combat-rules.js；營運中心gameBalance也讀同一包內模型，因此兩區gameOpsAdmin需同步相同檔，避免管理介面顯示舊售價。只換此檔、保留其他來源（包含已上線進場攻擊與排行）、環境／權限／開關，不重新使用舊全關codebase覆蓋目前原農場准入。後端驗證通過後，再發布玩家combat-rules.js與client-release.js兩檔。

27項隔離測試通過：買／賣及重送去重、價格／purchasable前端竄改不影響伺服器計價、29999金幣不足／滿倉不扣款、兩把V2實例ID不同、賣一把留另一把且其他武器既有+1狀態不變、原武器／精煉／進場命中回歸與營運中心商品內容。舊戰鬥的傷害規則不變。

KATANA_TESTS=1 node tests/farm-private-backend-browser.cjs通過實際Phaser商店流程：買兩把每把30000、倉庫裝備／重登保存／卸下、出售一把15000、原始武士刀一擊野狼與原獎勵不變。所有資產為MemoryDB假帳號，沒有正式交易；正式callable Emulator案例同步改為購買／出售新價格及去重，但本輪未執行官方Emulator。

證據：docs/weapon-refinement/evidence/katana-sale-20261201/。截圖在/tmp/gugu-katana-available.png、/tmp/gugu-katana-sale.png。本次不是正式上架完成證明，需後續按相依順序部署及公開檔案／玩家驗收。

## 正式商店更新授權與單次腳本

使用者已明確要求「正式商店更新；同步更新後端商品模型，再發布玩家前端」，涵蓋兩區FarmTransaction/Admin四實例與玩家兩檔，不需在後端完成後再問同一前端授權。本機沒有正式Google登入，由使用者既有Cloud Shell登入執行已備妥的scripts/release-katana-sale.py。

prepare：保存四實例現行完整metadata/env/secret綁定、來源固定generation ZIP與invoker policy digest；各來源只替換game/combat-rules.js，原檔SHA必須33a4b0…，新檔固定a66427d版本2d7e214…；所有其他ZIP檔案（尤其進場命中與排行）hash不變。要求現行master=true、private identity=true、statistics=false/absent，FarmTransaction另要求farm backend=true。不寫Firestore、Rules、Auth或IAM。

玩家部分要求原main=3730d29，以原main tree為父只帶入combat-rules.js與client-release.js；用私人GIT_INDEX_FILE建立commit，不checkout、不動使用者工作目錄／branch／原index。以本機private ref保留提交，plan保存精確SHA／來源hash。Git作者沿用既有設定（未設定時使用Nexus Release自動化標示），不修改Git全域設定。

execute：24小時plan有效、核對全量非目標Functions與管理Hosting及main基準，保存HOME一次席位與planHash。四個PATCH皆只有buildConfig.source，保留所有env／Secrets／參數／invoker；逐一後檢且全部通過才單次push兩檔main，不force。沒有額外前端核准步驟。更新期間請勿並行部署或發布main；此順序不是跨四實例／Git的原子交易，偵測併發變更即停止，不覆蓋未知修改。

推送後只GET兩個公開檔案，比對固定hash；最多12輪10秒等待，不再部署／push。全部成功為KATANA_RELEASE_VERIFIED、functionsVerified=4、mainPublished=true、publicArtifactsVerified=true。若Pages尚在更新，回KATANA_POSTCHECK_PENDING_NO_REDEPLOY；只用原out執行--postcheck，不重新prepare/execute或自動回復。Git推送或來源更新結果未知也只後檢，保留已完成後端；不把舊前端直接回退到不相容資產版本。

7項隔離工具測試通過：精確一檔ZIP補丁／未知基底拒絕；真實本機Git產生兩檔commit且保留main；模擬四來源PATCH在玩家push之前、保留自訂env及secret；缺核准無寫入；後端後檢失敗阻止玩家推送；未知main不覆蓋；Pages待更新只報告不重部署。Google API及發布push使用fixture，尚未冒稱正式更新已執行。原27項遊戲測試與商店瀏覽器驗證沿用已固定a66427d證據，不重複扣測試資源。
