# 精煉石舊版材料設定與鴉王相容修正

2026-12-02（台灣）。使用者回報營運中心武器精煉管理讀取失敗「怪物材料來源不完整 [400]」。隔離重現舊九種怪物的材料版本，新增鴉王後因validate以當前MONSTERS十種要求集合完全相同而拒絕。管理overview直接validate拋400；玩家自動材料safeActive則可能退回無材料，故須同步修正已採用鴉王模型的FarmTransaction與Admin兩區四支。

僅改refinement-stone-rewards.cjs：允許歷史schema1缺少raven，其他既有九種必須齊全，未知怪物及明示無效的raven仍拒絕。validate不補raven欄位，舊版contentHash與發布版本保持；captureChest既有缺少規則fallback為關閉，沒有補發。新defaults仍有關閉的raven項目。不寫資料、不改發布版本／白名單／主開關／統計，不重部署其他來源／Hosting／玩家前端。

新增舊版版本hash/active讀取/每日領取/新寶箱、缺欄位／未知key／無效raven、overview與歷史草稿驗證／回復草稿隔離測試。測試使用MemoryDB；管理API原有限流控制仍會記錄ops_limits，唯讀overview不改設定／玩家資產。發布工具採既有來源限定方案，保存每支來源／env／secrets／IAM、非目標服務／Hosting／main基準，僅換一檔後逐檔／設定後檢。正式憑證位於使用者Cloud Shell，不能聲稱本機已正式部署。
