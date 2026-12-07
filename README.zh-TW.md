# RGB Hub

[English](README.md) | **繁體中文**

用一個清楚好用的視窗，控制 Windows 電腦上所有的 RGB 燈光：主機板、顯示卡、記憶體、滑鼠等等。
RGB Hub 以 [OpenRGB](https://codeberg.org/OpenRGB/OpenRGB) 控制硬體，安裝包已經內含。

![RGB Hub 明亮模式](docs/light-zh.png)

<details>
<summary>暗色模式</summary>

![RGB Hub 暗色模式](docs/dark-zh.png)
</details>

## 功能

- 32 種燈效，分成四類，附即時預覽
- 全部裝置用同一種燈效，或每個裝置各自設定
- 主色和副色可以各自固定、輪替或隨機換色
- 快速情境、隨機燈效、自動輪播、設定檔
- 明亮、暗色，或跟隨 Windows
- 繁體中文與英文
- 在系統匣執行，可開機自動啟動且不會跳 UAC

## 安裝

1. 到 [Releases 頁面](https://github.com/henrydino0405/RGB-LazyHub/releases/latest)下載 `RGB_Hub_Setup_x.y.z.exe` 並執行。
2. 安裝檔沒有程式碼簽章，Windows SmartScreen 可能會警告。信任的話請按「其他資訊 → 仍要執行」。
3. 要控制**記憶體燈光**，請另外安裝 [PawnIO](https://github.com/namazso/PawnIO.Setup/releases) 驅動程式；其他裝置不需要。

需要 64 位元的 Windows 10 或 11。安裝時，以及 OpenRGB 啟動時，會要求管理員權限，因為控制記憶體燈光需要它。

## 使用須知

- **同一個裝置只用一套燈光軟體。** RGB Hub 控制的裝置，請在 Armoury Crate、iCUE、Synapse 等軟體裡關掉燈效控制，否則會互相覆蓋。
- **ARGB 接頭不亮？** 主機板無法得知接了幾顆燈。請按裝置旁的「燈數」填入數量。
- **NZXT 裝置**預設交給 NZXT CAM 控制，可以在設定裡更改。
- **找不到裝置？** RGB Hub 可以控制 OpenRGB 支援的裝置，另外加上 ASUS ROG Azoth X 鍵盤（接線或使用專屬接收器，不含 ROG Omni 接收器）。這把鍵盤整把同一個顏色，沒有逐鍵燈效。請查看 [OpenRGB 支援清單](https://openrgb.org/devices.html)。
- **開機自動啟動**會建立一個工作排程，以管理員權限執行 RGB Hub，登入時就不會跳 UAC。因此 RGB Hub 一定會裝在 `Program Files`，OpenRGB 也使用那裡專屬的設定資料夾，不會載入使用者資料夾裡的外掛。

目前只在一台電腦上測試過：ASUS ROG STRIX B850-F、ASUS ROG Astral RTX 5090、Corsair Vengeance RGB DDR5、Razer Basilisk V3 Pro 與 Mouse Dock Pro、ASUS ROG Azoth X。歡迎回報其他硬體的使用情況。

RGB Hub 只和你電腦上的 OpenRGB 溝通，不收集資料，也不會傳送任何東西到網路。設定存放在 `%APPDATA%\RGB Hub`。

## 自行建置

請參考[英文說明](README.md#build-it-yourself)。

## 授權

[GNU GPL v3](LICENSE)。內含的軟體列在 [THIRD_PARTY.md](THIRD_PARTY.md)。
