# 第三批改為使用者指定農場

選取的是後續希望開放的七個農場，並不等於七個都需要移轉，也不是白名單發布核准：

| 群組 | 帳號 |
|---|---|
| `wJOpq0uAnXvO4ezZ1IK9` | cindy、duncan、ethan、nelson |
| `SJxQm2XqOt7pl366Igcg` | Nick、mama、papa |

`review-selected-third-cohort-readonly.py` 以此明確名單取代原第三批排序。搭配同版本的第三批唯讀 helper 及目前盤點 helper（兩層 SHA-256 綁定）；不執行正式寫入、上傳、移轉、部署或准入變更。

1. 重新盤點全體農場與目前發布設定，核對前兩批完成收據、slot、目前個體資產及購買收據。
2. 用根 `users` 帳號對映解析唯一 Profile；不能把 Firebase Auth UID 當作 Profile，也不能由同帳號另一個群組的版本推定本群組已移轉。
3. 已完成 V2 的 cindy、Nick 重新核對，從移轉候選名單排除。其他 V2 若缺少完成證據需單獨審查，不重做移轉。
4. 仍為 legacy 的指定農場才進入唯讀前檢，檢查歸屬、群組成員、當前武器與裝備、戰鬥未結算及殘留 owner／journal／children。原帳號歸屬變更或存在另一 Profile 的同農場 owner 需先審查。
5. 新候選計畫保留目前資產，即使有正常新購買或不在舊 26 農場基準中，也不能覆蓋為舊數量。明確指定的新農場仍須有完整新快照保護；不自動納入其他新農場。

摘要的 `requestedFarmCount` 是申請範圍；`alreadyMigratedVerifiedCount` 與 `migrationCandidateCount` 分別顯示已完成及仍需移轉的數量。缺少農場、Profile 不唯一、資產異常或未結算戰鬥會阻擋候選計畫。私人輸出不得上傳 GitHub。

狀態 `SELECTED_THIRD_COHORT_REVIEW_PASSED_NOT_AUTHORIZED` 仍不是正式寫入入口或開放核准。先審閱實際名單，再準備與隔離驗證僅針對 legacy 子集的正式入口，之後才連續取得最新完整快照與私人異機核對，最後單獨核准移轉。

候選計畫分開保留 `requestedOpeningScopes` 與 `migrationFarms`，不得將前者直接當成需要寫入的農場。已有白名單保持原狀，新增准入另行審查。既有發布使用所有白名單共用的一組功能旗標，後續須確認要開放的功能組合，不能將「指定名單」解讀為已核准全面精煉、解除或統計。
