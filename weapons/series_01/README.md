# Project Unbound 第二批美術資產

解壓縮後以瀏覽器開啟 index.html。可切換原色斜視、側視和白色替換飾件的斜後視。圖片由 Blender Cycles 渲染。

| 資料夾 | 名稱 | 類別 | 近景三角面 | 中景三角面 | 遠景三角面 |
|---|---|---|---:|---:|---:|
| VX-9 | VX-9 | 半自動手槍 | 23656 | 5016 | 544 |
| Sentinel45 | Sentinel 45 | 大型手槍 | 25812 | 5124 | 788 |
| Kestrel7 | Kestrel 7 | 衝鋒槍 | 33616 | 7288 | 1088 |
| ARX-56 | ARX-56 | 突擊步槍 | 45176 | 9344 | 1428 |
| Vanguard12 | Vanguard 12 | 霰彈槍 | 24908 | 4760 | 592 |
| Spectre80 | Spectre 80 | 狙擊步槍 | 90708 | 14808 | 2572 |
| Talon | Talon | 戰術短刀 | 15224 | 3076 | 664 |
| Ranger | Ranger | 生存刀 | 10308 | 1636 | 304 |
| Ironwood | Ironwood | 棒球棒 | 21076 | 4358 | 736 |
| Breaker | Breaker | 撬棍 | 28904 | 6200 | 532 |

## 檔案使用方式

- .blend 含攝影棚、三級細節及備用飾件集合。預設顯示 LOD0。切換時請關閉其他層級，避免表面重疊。
- _LOD0.glb 為近景，_LOD1.glb 可用於第三人稱，_LOD2.glb 供遠景使用。分件由父節點 extras.part_id 辨識。三個層級保留相同的零件識別名稱。握持朝向為模型的負 X 軸，Blender 用 Z 軸向上，GLB 用 Y 軸向上。
- _Arctic.glb 只包含白色裝飾環或飾板。隱藏原有 Style 節點，在相同模型原點匯入 Arctic。Blender 原始檔亦可直接切換對應集合。此配件採近景細節。
- 金屬、木紋與橡膠使用程序生成的色彩及法線貼圖，GLB 已內嵌所使用的貼圖。金屬度、粗糙度以材質參數控制。各級共用貼圖風格，遠景主要減少面數，正式整合時可共用材質以減少記憶體用量。
- 這些是原創遊戲外觀模型。活動分件供後續動畫使用。未附手部、動畫、音效、碰撞、遊戲邏輯或自動切換 LOD 的程式。未修改遊戲引擎。

## 重建與驗證

在本資料夾使用 Blender 5.2 內建的執行環境。build.py 會覆寫同名產物，手動修改前請保留副本。可將 all 換成單一資料夾名稱。verify.py 會載入 10 份 Blender 原始檔和 40 個 GLB，檢查分件、貼圖、切線、三角面數遞減和替換位置，並寫入 verification.json。

```powershell
$blender='C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
& $blender -b --factory-startup --python-exit-code 1 -P build.py -- all
& $blender -b --factory-startup --python-exit-code 1 -P verify.py
```
