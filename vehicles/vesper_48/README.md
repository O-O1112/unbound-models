# Vesper 48

Project Unbound 的原創四門房車。使用 Blender 5.2 建模，公尺制，車軸中心距 2.85 公尺。近景模型長 4.922 公尺，含後照鏡寬 2.31 公尺，高 1.474 公尺。原點在前後軸中心的地面。

## 使用

開啟 Vesper48.blend 可編輯各分件。預設顯示 LOD0 和攝影棚，其他層級與碰撞集合預設隱藏。預覽圖為 Blender Cycles 攝影棚渲染。

| 檔案 | 三角面 | 用途 |
|---|---:|---|
| Vesper48_LOD0.glb | 143,096 | 近景，含胎紋、鑽孔碟盤和儀表細節 |
| Vesper48_LOD1.glb | 39,660 | 中景，簡化細節與倒角 |
| Vesper48_LOD2.glb | 9,856 | 遠景，簡化內裝及曲面 |
| Vesper48_Collision.glb | 264 | 兩個車身盒及四個輪胎凸體，單獨載入 |

每級包含車身、內裝、四門、四輪、引擎蓋和行李廂蓋共 12 組。旋轉父節點即可操作，名稱比對時可忽略 Blender 自動加上的數字尾碼。Blender 車頭朝 -Y、上方為 +Z。GLB 車頭朝 +Z、上方為 +Y。GLB 的 extras 內記錄 axis 和適用的 open_degrees。四門繞局部 Y 軸旋轉，左側 +62 度、右側 -62 度。輪組繞 X 軸旋轉。引擎蓋與行李廂蓋繞 X 軸分別轉 -52 度與 +60 度。

材質採金屬度、粗糙度、透明度與自發光參數，無外部貼圖。細節以幾何製作，沒有獨立烘焙的法線貼圖。內裝和機件為簡化造型。分件未附動畫或破壞模擬，碰撞形狀僅供近似。遊戲尚未載入這批資產。

## 重建與檢查

在解壓縮後的資料夾開啟 PowerShell。第一個指令會重新產生同名資產，請先備份手動編輯的檔案。第二個指令只重新匯入 GLB，檢查尺寸、面數遞減、節點數量和旋轉連動。

```powershell
$blender='C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
& $blender -b --factory-startup --python-exit-code 1 -P build_vehicle.py -- release
& $blender -b --factory-startup --python-exit-code 1 -P verify_vehicle.py
```
