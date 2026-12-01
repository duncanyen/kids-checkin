# 商店／倉庫素材與介面輕量化（2026-12-01）

## 結果與範圍

以修改前發布分支ccb5116為基準，依完整場景素材清單去重後計算公開檔案大小：

| 場景 | 修改前 | 修改後 | 減少 |
| --- | ---: | ---: | ---: |
| 商店 | 20.31 MiB／52檔 | 1.33 MiB／42檔 | 93.4% |
| 倉庫 | 20.31 MiB／52檔 | 3.11 MiB／44檔 | 84.7% |
| 拜訪農場 | 28.81 MiB／68檔 | 不變 | 0% |

這是素材包大小，不是每次切換的下載量；已有紋理／本機快取時會重用。商店／倉庫的初次素材負擔下降，沒有宣稱所有手機切換時間同比縮短。測量明細見weapon-refinement/evidence/light-catalogue-20261201/assets.json。

## 實作

1. 新增33張最大192×192的透明、WebP lossless編碼UI小圖（縮圖會重採樣，不宣稱與原始解析度逐像素相同）。雞／狗取既有atlas第0幀並還原原圖框比例，道具依既有crop切出；只產生獨立衍生檔，不修改原圖、動畫幀或戰鬥材質。保留已上線木棒外觀。
2. `catalog-art.js`維護獨立catalog_紋理鍵，UI優先使用縮圖、非目錄場景仍可回退原素材；雞種圖鑑、武器清單／詳細與寶箱獎勵同步使用。原戰鬥武器鍵與尺寸不變。
3. 商店只準備UI、小圖及場景縮圖；倉庫另保留原母雞預覽。選擇餵食後才ensure對應雞種動畫，素材失敗或離開場景時不送出餵食交易。日本長尾雞既有156寬／正常雞96寬預覽修正保留。
4. 商店首次只建立雞分類；其他分類第一次使用才建立，後續切換及庫存快照重用已建立卡片。倉庫依品項重用卡片、更新文字與位置，不在每次快照銷毀全部物件；移除的品項隱藏，材料由暫時文字轉成正式圖時才替換該卡。武器個體入口也重用。30次重繪測試確認物件身分與數量不變。
5. 卡片池只存活於本次Scene生命週期，退出時清理；場景沒有改成長期sleep，也不保留舊交易／權限／DOM至下一次進場。跨場景仍由原流程重新建立少量目前分類介面，避免改變未完成交易及訂閱生命週期。
6. 更新公開素材manifest與art revision；只快取公開素材，未將存檔或API回應納入快取。前端版本`20261201-light-catalogue-v1`。

## 隔離驗證

- `node --test tests/farm-art-cache.test.cjs tests/farm-poultry.test.mjs tests/farm-katana.test.mjs tests/farm-safety.test.mjs`：33/33通過，涵蓋新素材預算、原拜訪素材、快取隔離與既有交易安全。
- `SHOP_STOCK_TESTS=1 node tests/farm-private-backend-browser.cjs`：真實Phaser／現行service／MemoryDB，買賣、雞蛋分開、庫存／分頁／裝備保護、手機版面；新增首次只建立4項買進雞卡與30次快照物件不增加的斷言。
- `FEED_PREVIEW_TESTS=1 ...`：四雞種×菜蟲／蚯蚓、原扣款及30／60分鐘加速、日本長尾雞尺寸、30次倉庫卡片重用。
- `WEAPON_INSTANCE_TESTS=1 ...`：個體武器、裝備／出售、逾時重新登入恢復原收據、多手機尺寸。
- `REFINEMENT_UI_TESTS=1 WEAPON_CARD_UI_ONLY=1 ...`：320／390／402／768尺寸的個體武器清單及詳細頁全部保留圖示，44px等寬按鈕、返回／關閉正常，零資產修改。既有測試初跑在進場縮放動畫尚未結束時讀到43.82px；改為等待有限CSS動畫結束再量測，未放寬44px標準，重跑通過。
- `GUARD_RENTAL_TESTS=1 ...`：柯基1／7天價格與品種、320／390／430寬度、取消／錯誤／離場恢復輸入，實際7天租約扣款。
- `NAVIGATION_LOAD_TESTS=1 ...`：商店／倉庫6次往返、拜訪5次均零新增素材請求與零全畫面遮罩；每次拜訪仍經伺服器進場檢查。第一次冷載保留原畫面，200ms後才顯示真正缺素材的載入遮罩。
- `node tests/farm-public-art-cache-browser.cjs`：真實SW、停用HTTP快取，7個公開素材（含新大鐵槌與柯基縮圖）只初次下載，重載及離開返回均0新增下載；只更新coin時只重抓1檔，API兩次仍得到不同回應。
- 同一環境重建33張縮圖SHA256一致。已檢視商店蛋／武器頁及餵食截圖，原美術與庫存數量正常。

量測限制：Chromium、假SDK／MemoryDB，不是正式資料或iPhone實機。導航測試首次與多瀏覽器並行時80ms遮罩斷言遇到排程延遲；獨立重跑通過，後續往返亦通過。部分時間量測與其他瀏覽器驗證並行，不能拿毫秒數推論正式環境加速比例；本輪確證的是素材量與物件重建減少。

另有既有批次寶箱測試缺口：`CHEST_BATCH_TESTS=1`於模擬逾時後，直接點擊下層「確認／重試這批寶箱」被「交易結果確認中」安全遮罩攔截。以HTTP回應還原HEAD修改前九個相關前端檔案後，重現相同位置與同樣遮罩，確認不是本輪引入。一般開箱段落先前已執行到此；整組不能列通過。未移除安全遮罩、強制點擊或修改交易流程以掩蓋問題。本輪只有chest-ui圖示來源切換。

## 重建與發布

```sh
# 需 Pillow；只產生小圖，不覆蓋來源。
python3 scripts/build-catalog-icons.py
node scripts/build-farm-art-cache.cjs
```

素材來源記錄在scripts/catalog-icon-sources.json，測試比對其鍵與catalog-art.js，避免漏圖。新增檔案為assets/farm/catalog/v1/*.webp。

尚未推main／GitHub Pages，未部署Functions／Rules／Hosting，沒有正式玩家資料或功能開關修改。只提交既有發布分支供審查；正式前端發布須包含所有新增小圖、cache-manifest、art-cache-revision、新catalog-art模組與本輪改動的前端模組，不可只發布ShopScene或版本標記。相容回復只回退這批前端與版本標記，新增靜態小圖可保留，不回復任何玩家資產。

## 已核准的正式前端發布

使用者後續明確核准「發布正式網站」。以當時main `8acb41977ce4835a63ca13e4ce4b69e5f09ebf87`為父，建立44檔獨立提交`515a92fdc18b9ad4bdaad57e872e81e4af62a2af`，推main成功並git ls-remote讀回同SHA。44檔為33張縮圖、公開cache manifest及10個玩家JS檔，沒有整支合併發布分支。發布前每個既存目標main blob均與已測試來源7176d3a的父提交相同；新檔原本均不存在；發布後44個blob與已測試來源完全一致。其他main檔案維持原樣。

首次公開GET cache-manifest在CONNECT階段被目前環境網路代理403拒絕，未取得網站HTTP回應，因此其餘同站檔案標NOT_REQUESTED_NETWORK_BLOCK，沒有重複請求或宣稱44檔公開核對完成。推送已完成，Pages公開檔案及玩家實機更新後驗收仍待確認。私人作業報告保存於本機/tmp/nexus-light-catalogue-publication-current所指目錄，不含正式登入或玩家資料。

沒有部署Functions／Rules／Hosting，沒有改正式玩家資料、交易規則、價格或准入；沒有自動重送發布或回復。更新後版本標記應為20261201-light-catalogue-v1。驗收商店／倉庫圖片及庫存、雞蛋分類、武器清單、四種雞餵食與護衛犬租用；首次可能下載新縮圖，後續切換應重用。
