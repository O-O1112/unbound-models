# Project Unbound 車輛模型庫 02

本批次有四款原創模型。合輯另附先前的 Vesper 48，房車有自己的說明與重建腳本。

| 資料夾 | 車種 | 可轉動的分件 |
|---|---|---|
| ApexR | 雙門跑車 | 四輪、雙門、前蓋、附尾翼的後蓋 |
| TerraX | 休旅車 | 四輪、四門、引擎蓋 |
| AtlasD | 貨車 | 四輪、駕駛艙雙門、貨廂雙門 |
| Raven900 | 重型機車 | 前後輪與轉向前叉 |

開啟 .blend 可選取各分件的父節點。預設顯示 LOD0 與攝影棚，其他集合可在大綱管理器切換。四張 PNG 是 Cycles 渲染，包含車頭、車尾、側面，以及開門或機車引擎特寫。

## 匯入

每車提供近、中、遠景三個獨立 GLB。Collision 是獨立的簡化凸體組，匯入時請用於物理運算並隱藏它。verification.json 記錄重新匯入後的網格數、三角面數、轉軸數及尺寸。xyz 是 Blender 座標下含後照鏡與外部零件的寬、長、高，單位為公尺。

Blender 車頭朝 -Y，向上為 +Z。GLB 車頭朝 +Z，向上為 +Y。父節點的 extras.axis 指定局部軸，門片和蓋板的 open_degrees 是預覽開啟角度。前叉轉動會連動前輪。跨 LOD 對應父節點時可忽略 Blender 加上的 .001 等數字尾碼。

這批是展示及整合用美術原型，使用 PBR 材質參數與幾何細節。沒有獨立烘焙貼圖、動畫片段或自動 LOD 切換。車艙與機件簡化。轉軸測試檢查節點連動，未模擬行程中的碰撞。尚未連接遊戲渲染、駕駛或體素破壞系統。

## 本機重建

在本資料夾開啟 PowerShell。重建會覆寫指定車款的同名資產，請先保留手動修改的版本。可將車款代號替換為表中的資料夾名稱。驗證指令會讀取四款車的原始檔和 16 個 GLB 並更新 verification.json。

```powershell
$blender='C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
& $blender -b --factory-startup --python-exit-code 1 -P fleet.py -- ApexR
& $blender -b --factory-startup --python-exit-code 1 -P verify.py
```
