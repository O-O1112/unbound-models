# Project Unbound — 3D Model Library (200 Original Assets)

原創遊戲 3D 模型資產庫，包含 **8 大類別、共 200 款原創資產**。每款模型皆以 **Blender 5.2** 建立，提供可編輯原始檔、三級 LOD `glTF 2.0`（`.glb`）、獨立簡化碰撞盒模型（`_Collision.glb`）與 Cycles 預覽圖。

- **離線總覽頁面**：下載或 clone 後直接開啟根目錄 [`index.html`](index.html)
- **批次壓縮包下載**：所有 `.zip` 檔案因體積超過 GitHub 單檔限制（最大 164.3 MB），統一存放於 [GitHub Releases (`v1.0.0`)](https://github.com/O-O1112/unbound-models/releases/tag/v1.0.0)，並附 [`SHA256SUMS.txt`](SHA256SUMS.txt) 校驗檔。

---

## 批次清單

| 批次 | 目錄 | 類別 | 數量 | 說明 | Release 壓縮包 |
| :--- | :--- | :--- | :---: | :--- | :--- |
| Batch 01 | `vehicles/` | 車輛模型 | 5 | 轎車（`Vesper48`）、跑車、休旅車、貨車、重機 | `Vesper48.zip` (11.0 MB), `Unbound-Vehicles-01-05.zip` (43.4 MB) |
| Batch 02 | `weapons/series_01/` | 武器模型 | 10 | 手槍（`VX-9`）、衝鋒槍、步槍、霰彈槍、狙擊槍、近戰（`Talon`） | `Unbound-Props-10.zip` (164.3 MB) |
| Batch 03 | `buildings/series_01/` | 建築模型 | 20 | 住宅、商業、市中心摩天大樓、公共與工業建築 | `Unbound-Buildings-20.zip` (148.6 MB) |
| Batch 04 | `street/series_01/` | 街道設施 | 40 | 號誌、標誌、路燈、候車亭、消防栓、護欄與街景家具 | `Unbound-Street-40.zip` (118.1 MB) |
| Batch 05 | `nature/series_01/` | 自然環境 | 36 | 森林喬木、城市植栽、海岸濕地、草原、岩石與倒木 | `Unbound-Nature-36.zip` (110.3 MB) |
| Batch 06 | `furniture/series_01/` | 室內家具 | 40 | 客廳、臥室、廚房、餐廳、衛浴、辦公與商業陳設 | `Unbound-Furniture-40.zip` (95.1 MB) |
| Batch 07 | `characters/series_01/` | 人物角色 | 24 | 市民、執法、救難、商業、工人、玩家與 `23_PlayerFPSArms` | `Unbound-Characters-24.zip` (48.9 MB) |
| Batch 08 | `animals/series_01/` | 動物生態 | 25 | 犬貓寵物、飛鳥、海洋魚類、森林野生與牧場動物 | `Unbound-Animals-25.zip` (37.2 MB) |

---

## 單一模型檔案結構

以多數批次為例，每個資產資料夾 `{ID}/` 內包含：

- `{ID}.blend` — Blender 5.2 原始場景檔
- `{ID}_LOD0.glb` — 高細節模型（`+Y` up，單位：公尺）
- `{ID}_LOD1.glb` — 中距離 LOD 模型
- `{ID}_LOD2.glb` — 遠距離 LOD 模型
- `{ID}_Collision.glb` — `COL_` 命名碰撞盒模型
- `Day.png` / `Night.png`（部分 Batch 01–02 為 `Front.png`、`Rear.png`、`Hero.png` 等）— Cycles AgX 預覽圖

每個批次資料夾內另附：

- `catalog.json` — 資產清單與變體參數
- `build.py` — Blender 建置與匯出腳本
- `verify.py` / `verified.json` — 幾何、命名、LOD 與材質自動驗證腳本與結果
- `index.html` — 該批次離線圖庫
- `README.md` — 批次說明與統計

---

## 座標與整合規範

- **軸向**：glTF 2.0 匯出皆為 `+Y` 向上（`export_yup=True`），單位 `1.0 = 1 公尺`。
- **可活動樞紐**：載具車輪（如 `Left_Front_Wheel`、`L_Front_Wheel`）、車門/引擎蓋/後車廂、武器滑套（`Slide`）與彈匣底蓋（`Heel`）皆保留獨立命名節點，方便引擎直接驅動旋轉或位移。
- **材質**：glTF Metallic-Roughness PBR，支援 `OPAQUE`、`MASK`（植栽）與 `BLEND`（玻璃）。
