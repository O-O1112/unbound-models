# Project Unbound 第四批街道設施

解壓縮後開啟 index.html。圖庫可離線使用，含 8 類、40 款設施。日夜圖使用 Blender Cycles，展示地面及攝影棚光源未匯出到 GLB。

## 檔案

每個編號資料夾都有 Blender 5.2 原始檔、日夜預覽、三個視覺細節層級及碰撞模型。LOD0 用於近景，LOD1 和 LOD2 依序減少倒角、曲面段數、標示或細小零件。三個檔案各自載入，需由遊戲選擇顯示層級。各層級的父節點可用 extras.module 識別。玻璃、座面、箱蓋等依物件用途分組，基本零件已合併。不同設施的分件、包圍盒、三角面數及碰撞盒數列於 verified.json。

Blender 朝上為 +Z，模型主要面向 -Y，匯出 GLB 後朝上為 +Y。以公尺為單位。Collision GLB 的 COL_ 網格是簡化長方體，應隱藏顯示。部分小型障礙與突出件僅以外框近似。人孔蓋及排水溝蓋要嵌入路面時，請依其厚度調整放置高度。

燈面採自發光材質，預覽額外使用攝影棚燈光。紅綠燈和倒數數字為固定狀態，未串接交通邏輯。分件便於後續動畫與互動，未加入剛體、破壞、噴水或物品互動。標誌為虛構城市美術設計。

## 配色與老化變體

在解壓縮資料夾開啟 PowerShell。第一行執行範例指定 16 號郵筒，會在 alt_364A83_0.14 子目錄產生藍色、較少磨損的變體。tint 使用六位十六進位色碼，套用到 teal、denim 與 berry 三種外殼材質。wear 可設成 0 到 1，控制鏽蝕和刮痕強度，預設 0.56。玻璃及發光面不受影響。

```powershell
$blender='C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
& $blender -b --factory-startup --python-exit-code 1 -P build.py -- 16 tint=364A83 wear=0.14
& $blender -b --factory-startup --python-exit-code 1 -P verify.py
```

驗證指令檢查標準版 40 份原始檔與 160 個 GLB，驗證分件連動、貼圖封裝、三級面數遞減、碰撞盒與日夜圖片，更新 verified.json。將生成參數換成 all 可重建整批標準檔案，但會覆寫同名資產，請先保留手動修改過的版本。
