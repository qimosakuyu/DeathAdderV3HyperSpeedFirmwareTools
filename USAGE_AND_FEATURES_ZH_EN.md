# DeathAdderV3HyperSpeedFirmwareTools 炼狱蝰蛇 V3 极速版固件解放工具箱
> DeathAdderV3HyperSpeedFirmwareTools — Razer DeathAdder V3 HyperSpeed Firmware Unlock Toolkit

## 1. 仓库定位与硬件范围 / Overview & Hardware Scope

- **适用型号 / Supported Models**: Razer DeathAdder V3 HyperSpeed（炼狱蝰蛇 V3 极速版，USB 0x00C4 / 无线 0x00C5） / Razer DeathAdder V3 HyperSpeed (USB 0x00C4 / Wireless 0x00C5)
- **光学传感器 / Optical Sensor**: Focus X 26K (0x7F Paged SPI)
- **官方基线固件 / Stock Base Firmware**: v1.10.01_r1
- **轮询率规格 / Polling Rate**: 1000Hz 原装接收器 / 选配 HyperPolling 8K 接收器最高 8000Hz（1000Hz stock receiver / up to 8000Hz with optional HyperPolling 8K receiver）
- **配套仓库 / Companion Repo**: https://github.com/qimosakuyu/RazerConfig
- **开源协议 / License**: 自定义非商用与实质二次开发协议（可自用/改 UI/优化底层，严禁商用与原样搬运换皮，详见 LICENSE） / Non-Commercial & Substantive Derivative License (see LICENSE)

## 2. 功能详解（真实寄存器 + 全部档位 + 大白话手感 / Detailed Features）

### 2.1 本仓库实际固件能力与 Focus X 26K 安全隔离（炼狱蝰蛇 V3 极速版 · 00C4/00C5 · Focus X 26K · v1.10.00_r1）
- **实际能力**: 通过 `0B:86` 实时 SPI 读写（op=1/2/3/4）+ RAM 16 槽模式切换自动重放，配合 RazerConfig 的 `DEV_SPI_FOCUSX26K` 安全白名单，精确开放 Focus X 26K（PAW3395 系）原生验证过的 **2 项底层传感器高级功能**：**Focus X 26K 传感器扫描帧率 2 档**（`07:42` + `06:62`）与**禁用传感器休眠**（`00:40` bit7）。
- **重要边界说明（为什么没有 Motion Sync 和直线修正）**: Focus X 26K 与 PAW3950/PAW3399 寄存器映射不同，RazerConfig 通过 `DEV_SPI_FOCUSX26K` **主动屏蔽**了未验证的 `0D:48`（Motion Sync）、`00:56`（直线修正）、`0C:4D`（落地响应）、`06:6B`（静止死区）、`0D:4F`（高 DPI 平滑）与 `05:44`（动态降频），防止误写导致传感器异常。
- **大白话解释（断电边界）**: 改好的设置缓存在鼠标内存（RAM，最多 16 槽）里，切换 DPI 和回报率都不会掉；但无线鼠标彻底关电源开关或没电重启后会恢复原厂默认，重开 RazerConfig 点一下配置档即可一键写回。
- **English**: Adds a `0B:86` live SPI bridge + 16-slot RAM replay table with strict `DEV_SPI_FOCUSX26K` isolation in RazerConfig. Exposes exactly 2 verified Focus X 26K features (2-level Sensor FPS and Disable Rest) while blocking unverified PAW3950/PAW3399 registers (including `0D:48` Motion Sync).

### 2.2 Focus X 26K 传感器扫描帧率 2 档 / Focus X 26K Sensor FPS Presets（`07:42` + `06:62`，共 2 档）
- **全部可选档位**:
  1. **Focus X 26K 高帧竞技档（`0x29 / 0x20`）**：锁定原厂 M0/M1 高帧扫描表，慢速微调与快速甩枪起手更紧致跟手，不轻易往省电低帧掉。
  2. **Focus X 26K 标准省电档（`0x53 / 0x10`）**：原厂 M2/M3 标准省电扫描表，无线续航更长。
- **大白话体感**: 这是炼狱蝰蛇 V3 极速版解锁后最核心的手感提升项——打 FPS 时切到 **高帧竞技档（0x29）**，彻底摆脱无线省电档的轻微发飘感；日常办公再切回 **标准省电档（0x53）** 省电。
- **English**: Switches verified Focus X 26K stock mode-table registers (`07:42` + `06:62`) between **High-FPS (`0x29 / 0x20`)** and **Standard Power-Saving (`0x53 / 0x10`)**.

### 2.3 禁用传感器休眠 / Disable Sensor Rest Mode（`00:40` bit7，开 / 关）
- **开了有什么用（ON）**: 置位寄存器 `00:40` bit7，阻止传感器进入 Rest1/Rest2/Rest3 低功耗降频休眠态，架枪几秒不动再突然拉枪零唤醒延迟。
- **关了有什么用（OFF）**: 原厂默认省电策略，静止片刻后自动降频休眠，大幅延长无线续航，轻微移动即可唤醒。
- **大白话体感**: 打狙架点、卡死角时开启最稳，代价是无线掉电明显变快；日常使用建议关闭。
- **English**: Sets `00:40` bit7 to prevent entering low-power Rest states, eliminating first-frame wake latency at the expense of wireless battery life.

## 3. 使用说明与安全回滚 / Usage & Safe Rollback Guide

### 中文刷写与回滚步骤
1. 本仓库遵循零专有文件分发原则，**不在 Releases 分发预打包 EXE**。请先自备对应型号的雷蛇官方原版升级器，在本机运行 `build_dav3hs_exe_offline.py` 合成解锁包与官方回滚包，并核对 `release-checksums.json` / `SHA256SUMS_PACKAGES.txt` 中的 SHA-256。
2. 刷写前请关闭雷云（Razer Synapse）和所有鼠标控制软件，确保鼠标与接收器电量充足且直连主板 USB 口（不要经过不稳定拓展坞）。
3. 按刷写器提示分别完成接收器与鼠标本体的更新；刷写过程中切勿拔线或断电。
4. 刷完后配合配套轻量驱动（https://github.com/qimosakuyu/RazerConfig）即可调节所有解锁的底层寄存器功能。
5. **一键回滚官方原厂**：任何时候想恢复原厂固件，直接运行配套的 `Rollback` / `StockRollback` 官方回滚包即可 100% 还原官方代码段。

### English Flashing & Rollback Guide
1. Following our zero-vendor-binary policy, **no pre-built EXE is distributed in Releases**. Obtain the official Razer stock updater independently, run `build_dav3hs_exe_offline.py` locally to build the unlock and rollback updaters, and verify SHA-256 checksums against `release-checksums.json` / `SHA256SUMS_PACKAGES.txt`.
2. Close Razer Synapse and any mouse utilities before flashing. Plug the mouse/dongle directly into a motherboard USB port with sufficient battery charge.
3. Follow the on-screen updater prompts for dongle and mouse. Never unplug during flashing.
4. Pair with the companion lightweight driver (https://github.com/qimosakuyu/RazerConfig) to configure unlocked sensor features.
5. **Stock Rollback**: Run the companion `Rollback` / `StockRollback` updater at any time to restore 100% unmodified official firmware.

> **验证说明 / Verification Notice**: 所有构建、反汇编/模拟测试及校验均在离线环境完成；未标注实机验证的版本默认 `physical_confirmation: false`，刷机前请务必保留对应官方回滚包。 / All builds, emulation tests, and checksum audits are performed offline; unless explicitly stated otherwise, `physical_confirmation: false`—always keep the stock rollback package on hand.

> **RazerConfig v1.0.7 能力同步（DeathAdder V3 HyperSpeed (00C4/00C5) · DEV_SPI_FOCUSX26K）**：已解锁 防休眠 (00:40 bit 7) + Focus X 26K 原生双寄存器帧率档 (07:42 + 06:62: {0x29, 0x20} 高帧率 vs {0x53, 0x10} 标准省电)；移动同步使用原厂 0B:10/0B:90 命令。已挂钩 M0..M3 模式表尾部重放并内置 SPI_BUSY_FLAG 并发锁；休眠唤醒后是否保持需真机复测。（全部结论基于离线反汇编与仿真，未做真机实测。）
