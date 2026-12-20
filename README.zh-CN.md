# 炼狱蝰蛇 V3 极速版 (00C5/00C4) 离线固件解放工具（v1.10.01_r1）

本仓库为 炼狱蝰蛇 V3 极速版 (00C5/00C4) 的离线 0B:86 持久化 SPI 钩子固件源码、Unicorn ARM Cortex-M4 仿真测试与离线打包脚本。

## 核心架构
- 传感器：Focus X 26K (0x7F 分页 SPI)
- 0B:86 钩子：0x00017830 (480/642 B)
- 模式切换回放：0x00017E08 (122/226 B)
- 持久化 SRAM：0x2003F000 (D3HS)（16 槽位，支持 op=1 写入/op=2 读取/op=3 清空/op=4 查询）
- 兼容性提示：注意：Focus X 26K 寄存器映射与 PAW3950 不完全一致，RazerConfig 需单独核对寄存器表后再开 DEV_SPI_ALLOW。

## 成品与校验
- 解放包：DeathAdderV3HyperSpeed_00C500C4_Unlock_v1.99.00.exe（门禁版本 1.99.00，SHA-256：9e7b4123a94b596800e31c593d93f3007391a6708e0035a4494ff27d881ec8df）
- 回滚包：DeathAdderV3HyperSpeed_00C500C4_Rollback_v1.10.01.exe（门禁版本 9.99.99，Dev1/Dev2 100% 原厂，SHA-256：c417eb0fd89dc331acfa3a94b989c3f3f1211a37b8f318499254a6ef2fd3842c）

## 状态声明
- 离线 Unicorn 11/11 仿真通过、SFX 回读通过（physical_confirmation: false，尚未实机刷写验证）。

> **RazerConfig v1.0.7 能力同步（DeathAdder V3 HyperSpeed (00C4/00C5) · DEV_SPI_FOCUSX26K）**：已解锁 防休眠 (00:40 bit 7) + Focus X 26K 原生双寄存器帧率档 (07:42 + 06:62: {0x29, 0x20} 高帧率 vs {0x53, 0x10} 标准省电)；移动同步使用原厂 0B:10/0B:90 命令。已挂钩 M0..M3 模式表尾部重放并内置 SPI_BUSY_FLAG 并发锁；休眠唤醒后是否保持需真机复测。（全部结论基于离线反汇编与仿真，未做真机实测。）
