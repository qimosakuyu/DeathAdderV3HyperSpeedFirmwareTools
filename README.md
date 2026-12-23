# DeathAdderV3HyperSpeedFirmwareTools

> **下载前必看 / Before Downloading**：本仓库遵守零厂商专有分发原则，**Releases 中只放 SHA-256 校验文件，不提供现成 EXE**。请先从[雷蛇官方支持页](https://mysupport.razer.com)下载对应型号的原版升级器，再按下方命令在自己电脑上离线合成解锁包与回滚包。

**DeathAdderV3HyperSpeedFirmwareTools 炼狱蝰蛇 V3 极速版固件解放工具箱**  
**DeathAdderV3HyperSpeedFirmwareTools — Razer DeathAdder V3 HyperSpeed Firmware Unlock Toolkit**

> **完整中英使用说明与功能详解（含开/关对比 + 专业术语 + 大白话）**: 请阅读 [USAGE_AND_FEATURES_ZH_EN.md](./USAGE_AND_FEATURES_ZH_EN.md)  
> **Full Bilingual Usage & Feature Guide (ON/OFF + Technical + Plain Language)**: See [USAGE_AND_FEATURES_ZH_EN.md](./USAGE_AND_FEATURES_ZH_EN.md)

## 硬件与固件信息 / Hardware & Firmware Info

- **Model / 型号**: Razer DeathAdder V3 HyperSpeed（炼狱蝰蛇 V3 极速版，USB 0x00C4 / 无线 0x00C5）
- **Sensor / 传感器**: Focus X 26K (0x7F Paged SPI)
- **Stock Base / 官方基线**: v1.10.01_r1
- **Companion Driver / 配套驱动**: https://github.com/qimosakuyu/RazerConfig
- **License / 协议**: 自定义非商用与实质二次开发协议（可自用、可改 UI/优化底层，严禁商用与原样搬运换皮，详见 [LICENSE](./LICENSE)）

## 核心解锁功能速览 / Key Features at a Glance

- **0B:86 实时 SPI 通道 + Focus X 26K 安全隔离 / 0B:86 Livehook + DEV_SPI_FOCUSX26K**: 挂载安全 SPI 钩子与 RAM 16 槽自动重放，RazerConfig 自动识别 Focus X 26K 芯片，仅开放验证过的 2 项原生功能，屏蔽不兼容的 PAW3950/PAW3399 寄存器（不含 0D:48 Motion Sync 与 00:56 直线修正）。
- **Focus X 26K 传感器扫描帧率 2 档 / Sensor FPS Presets（`07:42 + 06:62`）**: 支持在 **高帧竞技档（0x29 / 0x20）** 与 **标准省电档（0x53 / 0x10）** 间实时切换，打游戏告别无线省电降帧发飘感。
- **禁用传感器休眠 / Disable Sensor Rest Mode（`00:40` bit7）**: 阻止传感器进入低功耗休眠，架枪静止几秒后瞬间拉枪零唤醒延迟（无线耗电会加快，建议打排位开、日常关）。
- **真实内部版本号同步升级（`v1.10.01` → `v1.99.00`）**：同步修改内部 `00:81` / `00:87` 版本号（`0x0002454E`），刷完重启后升级器直接识别完成不再停在“继续更新”，也不会与原厂混淆；回滚用 `Rollback` 包（`9.99.99` 门槛）恢复原厂。
- **可选 `--txpower8` 满血 `+8 dBm` 2.4G 射频发射功率解锁**：原厂固件将 nRF52840 `RADIO->TXPOWER`（`0x4000150C`）锁死在 `+4 dBm`（`0x0001B7B8` / `0x00023B0C`）；构建时加 `--txpower8` 可解锁至 `+8 dBm`（发射功率 2.5 倍，高干扰环境抗丢包更稳；不加参数默认保持 `+4 dBm` 省电）。

详细寄存器实值、大白话手感说明、断电边界及中英刷写/回滚步骤，请直接查看 [USAGE_AND_FEATURES_ZH_EN.md](./USAGE_AND_FEATURES_ZH_EN.md)。

## 离线复现与校验（3 步本地合成） / 3-Step Offline Build

- **前置环境**：Windows + Python 3.10+。
- **步骤 1（自备官方原版）**：前往[雷蛇官方支持页](https://mysupport.razer.com)搜索并下载 `DeathAdder V3 HyperSpeed` 官方原版升级器 `v1.10.00_r1`。
- **步骤 2（本地合成解锁包与回滚包）**：
```powershell
python build_dav3hs_exe_offline.py --official ".\DeathAdderV3HyperSpeed_00C500C4_FirmwareUpdater_v1.10.00_r1.exe" --out-dir ".\out"
# （可选）运行离线 Unicorn 仿真测试（需先 pip install unicorn）：
python test_dav3hs_dispatch.py
```
- **步骤 3（核对 SHA-256）**：
```powershell
Get-FileHash ".\out\*.exe" -Algorithm SHA256
```

## 刷完怎么用 & 新手避坑 / Quick FAQ After Flashing

1. **怎么确认刷成功了？** 打开配套驱动（[RazerConfig](https://github.com/qimosakuyu/RazerConfig)；毒蝰 V4 Pro 用 [ViperV4ProConfig](https://github.com/qimosakuyu/ViperV4ProConfig)）点击**刷新**，原本灰色的「高级传感器」底层选项亮起并可正常读回，即表示固件钩子已生效。
2. **刷完还能开雷云（Razer Synapse）吗？** 刷机过程与用开源驱动调参时**必须完全退出雷云**，避免雷云后台抢占 HID 接口或把刚写好的寄存器覆盖回原厂值。
3. **风险底线**：离线仿真与字节校验通过**不等于真机实测通过**，请务必同时生成并保留官方回滚包，切勿拿唯一主力鼠标盲刷未经真机验证的实验固件。
