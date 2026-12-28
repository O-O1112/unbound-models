# Project Unbound 第五批自然環境模型庫

解壓縮後開啟 `index.html`。圖庫可完全離線使用，涵蓋 6 大生態區、36 款原創自然環境 3D 模型，可切換日景與夜景預覽、依生態分類篩選與搜尋。預覽圖由 Blender 5.2 Cycles（AgX）渲染，展示地面與攝影棚燈光未匯出至 GLB。

## 檔案與結構

每個編號資料夾內含：
- `{ID}.blend`：Blender 5.2 原始檔（含打包之 fBm 色差貼圖與切線空間法線貼圖）
- `{ID}_LOD0.glb` / `{ID}_LOD1.glb` / `{ID}_LOD2.glb`：三級細節模型（需由遊戲引擎依距離切換）
- `{ID}_Collision.glb`：簡化長方體碰撞網格（以 `COL_` 命名，載入時應隱藏顯示）
- `Day.png` / `Night.png`：Cycles 日景與夜景預覽圖

Blender 朝上為 `+Z`，匯出 GLB 後朝上為 `+Y`，單位為公尺，模型底面已自動對齊 `0` 高度。每個視覺層級皆以 `extras.module` 標記獨立父節點（如 `Trunk` / `Canopy`、`Rock` / `Moss`、`Stalks` / `Plumes`），方便後續接入風吹搖曳、砍伐倒下、局部破壞與可燃材質互動。

## 分類清單（36 款）

| 生態區 | 數量 | 模型 |
|---|---:|---|
| 森林喬木 | 6 | 橡樹、幼齡橡樹、針葉松樹、白樺樹、秋季楓樹、枯木 |
| 城市植栽 | 6 | 行道樹、櫻花樹、花槽小樹、修剪綠籬、灌木叢、花圃草花 |
| 海岸濕地 | 6 | 椰子棕櫚樹、海灘漂流木、蘆葦叢、海草叢、潮間帶礁岩、沙丘沙堆 |
| 草原地被 | 6 | 高草叢、野草團、蕨類植物、三葉草地被、野花叢、落葉堆 |
| 山區岩石 | 6 | 花崗岩巨石、扁平岩板、峭壁岩塊、碎石堆、青苔岩石、高山矮松 |
| 倒木細節 | 6 | 年輪樹樁、倒地原木、枯枝堆、野生菇群、香蒲水燭、藤蔓叢 |

## 效能與驗證摘要

- 全套三角面總數：`LOD0` 107,732 → `LOD1` 24,218 → `LOD2` 8,299（遠景降低約 **92.3%**）
- 獨立分件節點：74 組
- 簡化碰撞盒：45 個
- 全部 36 份 `.blend`、144 個 `.glb` 與 72 張預覽圖均已通過 `verify.py` 重新載入驗證（內嵌貼圖、尺寸有效、父子連動、LOD 遞減、碰撞盒結構），詳見 `verified.json`。

## 生成季節／年齡／種子變體

在資料夾開啟 PowerShell，可透過 `seed`、`season`（`spring` / `summer` / `autumn` / `winter`）與 `age`（`0.45`–`1.6`）產生變體，輸出將寫入獨立的 `alt_s{seed}_{season}_a{age}` 子目錄，不會覆寫標準模型。

```powershell
$blender='C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
& $blender -b --factory-startup --python-exit-code 1 -P build.py -- 01 seed=7 season=autumn age=1.10
& $blender -b --factory-startup --python-exit-code 1 -P verify.py
```

目前階段為純美術資產交付，未修改遊戲引擎，也尚未串接風場著色器、植被實例化、火災蔓延與砍伐物理互動。
