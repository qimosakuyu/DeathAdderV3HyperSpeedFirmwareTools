# DeathAdderV3HyperSpeedFirmwareTools

**DeathAdderV3HyperSpeedFirmwareTools 炼狱蝰蛇 V3 极速版固件解放工具箱**  
**DeathAdderV3HyperSpeedFirmwareTools — Razer DeathAdder V3 HyperSpeed Firmware Unlock Toolkit**

<!-- BILINGUAL_GUIDE_LINK -->
> **完整中英使用说明与功能详解（含开/关对比 + 专业术语 + 大白话）**: 请阅读 [USAGE_AND_FEATURES_ZH_EN.md](./USAGE_AND_FEATURES_ZH_EN.md)  
> **Full Bilingual Usage & Feature Guide (ON/OFF + Technical + Plain Language)**: See [USAGE_AND_FEATURES_ZH_EN.md](./USAGE_AND_FEATURES_ZH_EN.md) | 中文技术说明见 [README.zh-CN.md](./README.zh-CN.md)

## 硬件与固件信息 / Hardware & Firmware Info

- **Model / 型号**: Razer DeathAdder V3 HyperSpeed（炼狱蝰蛇 V3 极速版，USB 0x00C4 / 无线 0x00C5） (Razer DeathAdder V3 HyperSpeed (USB 0x00C4 / Wireless 0x00C5))
- **Sensor / 传感器**: Focus X 26K (0x7F Paged SPI)
- **Stock Base / 官方基线**: v1.10.01_r1
- **Companion Driver / 配套驱动**: https://github.com/qimosakuyu/RazerConfig
- **License / 协议**: 开源工具脚本，严禁商用倒卖

## 核心解锁功能速览 / Key Features at a Glance

- **0B:86 实时 SPI 寄存器通道 / 0B:86 Livehook SPI Bridge**: 官方固件把传感器很多隐藏开关锁死了，不让软件改。刷入魔改固件相当于给鼠标开了一扇安全的后门，让我们自己的轻量纯 C 驱动能直接调底层开关；不想玩了直接双击回滚包，一分钟恢复成 100% 官方原厂。
- **硬件移动同步 / Motion Sync (USB/RF Sync)**: 开了以后传感器踩着电脑节奏交作业，跟枪丝滑不抖；关了就是不等节拍直接抢跑，极客测试延迟略低一点点，但在 2K/4K/8K 回报率下这个延迟差几乎感觉不到，追求稳健跟枪建议开。
- **禁用传感器休眠 / Disable Sensor Rest Mode**: 打狙架点不动时，原厂鼠标过一会儿会让传感器打个盹，突然出人拉枪那一下会慢半拍。开了禁用休眠就是让传感器一直瞪大眼睛不睡觉，架枪秒拉最跟手；代价是无线掉电会明显变快。
- **直线修正 / Angle Snapping**: 开了以后系统会帮你把歪一点的横线/竖线强行掰直，适合绘图或只拉纯水平线；但打 FPS 精细跟枪和斜着拉枪时会感觉被吸附发黏，竞技玩家默认关掉。
- **波纹控制 / Ripple Control**: 只有你用超高 DPI 光标自己发颤时才需要开；平时用 400/800/1600/3200 DPI 的玩家务必关掉，关了才是最纯粹无延迟的原始手感。

详细开/关效果、专业术语说明、大白话解读及中英刷写/回滚步骤，请直接查看 [USAGE_AND_FEATURES_ZH_EN.md](./USAGE_AND_FEATURES_ZH_EN.md)。

> **RazerConfig v1.0.7 能力同步（DeathAdder V3 HyperSpeed (00C4/00C5) · DEV_SPI_FOCUSX26K）**：已解锁 防休眠 (00:40 bit 7) + Focus X 26K 原生双寄存器帧率档 (07:42 + 06:62: {0x29, 0x20} 高帧率 vs {0x53, 0x10} 标准省电)；移动同步使用原厂 0B:10/0B:90 命令。已挂钩 M0..M3 模式表尾部重放并内置 SPI_BUSY_FLAG 并发锁；休眠唤醒后是否保持需真机复测。（全部结论基于离线反汇编与仿真，未做真机实测。）
