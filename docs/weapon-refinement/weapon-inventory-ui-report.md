# 武器倉庫圖示與操作列調整

2026-11-30（台灣）。本機修改完成，未推送main／部署；無正式玩家資料寫入或功能開關變更。不重送已完成的單農場移轉。

- 新增透明手繪木棒 `assets/farm/club.png`，依狼牙棒素材風格設計，取代BootScene產生的像素圖。沿用club紋理鍵，不更動傷害／武器規則。加入核心與商品素材清單並重建公共素材快取manifest／revision。
- `weapon-instance-ui.js` 將操作按鈕移至三欄等寬容器；`farm-chest.css` 限定武器彈窗樣式，卡片按鈕44px高，標題／關閉另用兩欄避免窄螢幕重疊。頁尾操作亦限制尺寸，不影響其他寶箱彈窗。
- 武器列表移除系統綁定、截短編號及名稱hover的完整ID。必要交易仍使用原instanceId，戰鬥鎖定與不可出售／丟棄限制維持；詳細資訊仍解釋不可出售的使用規則。

## 驗證

實際本機遊戲倉庫入口，真實Phaser＋Chromium、隔離SDK／MemoryDB，非正式資料、非實體iPhone：

```bash
REFINEMENT_UI_TESTS=1 WEAPON_CARD_UI_ONLY=1 node tests/farm-private-backend-browser.cjs
node --test tests/farm-art-cache.test.cjs
```

介面流程通過：320×568、390×844、402×874、768×1024，卡片按鈕等寬／44px高、文字不溢出、標題與關閉不重疊、圖示載入、無綁定／編號文案；詳細資訊→返回→關閉成功，沒有裝備／買賣／精煉資產交易。公共素材快取8項測試通過；git diff --check通過。

[390px截圖](evidence/weapon-inventory-ui/mobile-390.png)／[320px截圖](evidence/weapon-inventory-ui/mobile-320.png)。截圖為合成測試帳號Alice與隔離武器，非正式指定農場。

完整REFINEMENT_UI_TESTS另外執行兩次，均在「逾時後重新載入，等待確認原交易結果按鈕」15秒超時，未通過；不能將上述介面驗收當成完整精煉回歸通過。本次沒有修改交易恢復邏輯，失敗原因尚未確認。

## 2026-11-30 恢復測試結案更新

已確認原失敗為舊測試預期：共用PWA安全機制於重載自動查回completed原交易並清除精煉專用pointer，測試仍等待已不需要的專用按鈕。更新測試至目前共用恢復流程，新增精煉／解除回應遺失、請求到達前斷線與明確同ID重試案例，完整UI流程通過。原失敗證據保留，詳見refinement-recovery-and-single-farm-review.md。木棒與按鈕獨立commit `87fe9cf9f3ed7c8d90a4e2da3e280d1cf8b82ca3` 已推送發布分支，未發布main／GitHub Pages。
