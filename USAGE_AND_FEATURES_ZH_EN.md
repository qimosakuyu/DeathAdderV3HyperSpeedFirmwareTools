# DeathAdderV3HyperSpeedFirmwareTools 炼狱蝰蛇 V3 极速版固件解放工具箱

> **2026-12-30 · 离线校验 / Offline only** · [本批文件与验证范围](OFFLINE.md) · [SHA-256](SHA256SUMS_OFFLINE.txt) · [JSON](offline-bundle.json)
> 未做真机刷写、掉电或恢复验收。仓库不分发厂商二进制。 / No device or recovery test; no vendor binaries.

> DeathAdderV3HyperSpeedFirmwareTools — Razer DeathAdder V3 HyperSpeed Firmware Unlock Toolkit

## 1. 仓库定位与硬件范围 / Overview & Hardware Scope

- **适用型号 / Supported Models**: Razer DeathAdder V3 HyperSpeed（炼狱蝰蛇 V3 极速版，USB 0x00C4 / 无线 0x00C5） / Razer DeathAdder V3 HyperSpeed (USB 0x00C4 / Wireless 0x00C5)
- **光学传感器 / Optical Sensor**: Focus X 26K (0x7F Paged SPI)
- **官方基线固件 / Stock Base Firmware**: v1.10.01_r1
- **轮询率规格 / Polling Rate**: 1000Hz 原装接收器 / 选配 HyperPolling 8K 接收器最高 8000Hz（1000Hz stock receiver / up to 8000Hz with optional HyperPolling 8K receiver）
- **配套仓库 / Companion Repo**: https://github.com/qimosakuyu/RazerConfig
- **开源协议 / License**: 自定义非商用与实质二次开发协议（可自用/改 UI/优化底层，严禁商用与原样搬运换皮，详见 LICENSE） / Non-Commercial & Substantive Derivative License (see LICENSE)

## 2. 功能详解（真实寄存器 + 全部档位 + 大白话手感 / Detailed Features）

> **证据边界 / Evidence boundary**：以下功能描述仅反映源码与离线寄存器映射的设计意图；不证明实体设备已接受、功能已生效或性能已改善。所有真机刷写、读回、断电、无线与恢复行为均为 `NOT VERIFIED`。


### 2.1 本仓库实际固件能力与 Focus X 26K 安全隔离（炼狱蝰蛇 V3 极速版 · 00C4/00C5 · Focus X 26K · v1.10.01_r1）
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

## 3. 离线构建与验证边界 / Offline Build & Validation Boundary

> **仅限离线研究 / Offline research only**：本仓库没有独立真机刷写、功能读回、断电保持、无线稳定性或官方恢复验收。生成的 Unlock/Rollback 文件均为离线研究候选，不是经验证的设备更新器。
> **不要运行候选 EXE，不要连接设备刷写、降级或恢复，不要执行 USB/HID 写操作。**
> Do not run generated candidates or use them to flash, downgrade, recover, or write to USB/HID devices.

- 允许范围：源码阅读、离线构建、静态分析、模拟测试、文件完整性与 SHA-256 校验。
- NOT VERIFIED：设备是否接受候选包、固件上报版本变化、无线/电池行为及官方回滚效果。
