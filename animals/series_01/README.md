# Project Unbound 第八批動物模型庫

解壓縮後開啟 `index.html`。圖庫可完全離線使用，涵蓋 5 大棲地生態、25 款原創動物模型，可切換日景與夜景預覽、依棲地分類篩選與搜尋。預覽圖由 Blender 5.2 Cycles（AgX）渲染。

## 動物清單（25 款）

| 棲地分類 | 數量 | 動物 |
|---|---:|---|
| 都市寵物 | 5 | 德國牧羊犬、黃金獵犬、柴犬、虎斑貓、黑貓 |
| 飛鳥禽類 | 5 | 城市鴿子、海岸海鷗、烏鴉、白頭海鷹、綠頭鴨 |
| 海洋水域 | 5 | 鮪魚、小丑魚、灰礁鯊、海龜、沙灘螃蟹 |
| 森林野生 | 5 | 梅花公鹿、赤狐、野兔、野豬、棕熊 |
| 牧場動物 | 5 | 乳牛、粉紅豬、駿馬、公雞、松鼠 |

## 效能與驗證摘要

- 全套三角面總數：`LOD0` 25,404 → `LOD1` 15,054 → `LOD2` 10,854（遠景降低約 **57.3%**）
- 獨立分件節點：100 組（如 `Body` / `Head` / `Legs` / `Tail`、`Wings`、`Fins`、`Claws`）
- 簡化碰撞盒：25 個
- 全部 25 份 `.blend`、100 個 `.glb` 與 50 張預覽圖均已通過 `verify.py` 重新載入驗證，詳見 `verified.json`。

## 生成毛色與體型變體

```powershell
$blender='C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
& $blender -b --factory-startup --python-exit-code 1 -P build.py -- 03 coat=4A3B32 scale=0.75 seed=5
& $blender -b --factory-startup --python-exit-code 1 -P verify.py
```

目前階段為靜態分件美術資產交付，未包含骨骼權重蒙皮、行為 AI 或遊戲引擎整合。
