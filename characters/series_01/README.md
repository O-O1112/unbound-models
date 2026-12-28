# Project Unbound 第七批人物模型庫

解壓縮後開啟 `index.html`。圖庫可完全離線使用，涵蓋 6 大職業陣營、24 款原創人物模型與第一人稱戰術手臂，可切換日景與夜景預覽、依分類篩選與搜尋。預覽圖由 Blender 5.2 Cycles（AgX）渲染。

## 檔案與分件結構

每個編號資料夾內含 `{ID}.blend`、三個視覺層級（`LOD0` / `LOD1` / `LOD2`）、`Collision.glb` 與日夜預覽圖（`Day.png` / `Night.png`）。所有全身角色採標準 **A-pose** 站姿、朝 `-Y` 面向（GLB 為 `+Y` 朝上），並拆分 `Head`、`Torso`、`Arms`、`Legs`（以及選配 `Gear` 背包／氣瓶），第一人稱手臂拆分為 `LeftArm` / `RightArm`，便於後續骨骼綁定、分部位命中判定與裝備切換。

## 角色清單（24 款）

| 類別 | 數量 | 角色 |
|---|---:|---|
| 一般市民 | 6 | 都會男市民、都會女市民、西裝上班族男、西裝上班族女、銀髮長者、年輕學生 |
| 執法治安 | 4 | 巡邏警察、特勤執法員、便衣刑警、保安人員 |
| 緊急救難 | 4 | 消防員、救護員、醫師、護理師 |
| 商業服務 | 4 | 商店店員、餐廳廚師、咖啡師、宅配員 |
| 勞動工業 | 3 | 建築工人、汽車技師、倉儲碼頭工 |
| 玩家特殊 | 3 | 玩家全身、玩家第一人稱手臂、街頭幫派成員 |

## 效能與驗證摘要

- 全套三角面總數：`LOD0` 68,492 → `LOD1` 37,264 → `LOD2` 22,360（遠景降低約 **67.4%**）
- 獨立分件節點：99 組
- 簡化碰撞盒：24 個
- 全部 24 份 `.blend`、96 個 `.glb` 與 48 張預覽圖均已通過 `verify.py` 重新載入驗證，詳見 `verified.json`。

## 生成膚色／髮色／服裝變體

```powershell
$blender='C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
& $blender -b --factory-startup --python-exit-code 1 -P build.py -- 01 skin=D6A786 outfit=6E2A33 hair=3B281B seed=3
& $blender -b --factory-startup --python-exit-code 1 -P verify.py
```

目前階段為靜態 A-pose 美術資產交付，未包含骨骼權重蒙皮、表情系統、AI 行為或遊戲引擎整合。
