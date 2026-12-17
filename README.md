# Mini AI Network Portfolio
**迷你智算网络作品集 · 零成本 A 档**

> 用现有两台电脑，做出一个能自证的 RoCE / 智算网络方向作品集：  
> **控制面可模拟、Soft-RoCE 可复现、运维脚本可运行、PFC/ECN 边界写清楚。**

这不是“假装做过无损网络”的项目。零成本档能证明的是：你会设计网络、会跑 Linux RDMA、会写自动化、知道 PFC/ECN 该怎么验证，并且**不会把仿真数据说成实测数据**。  
真实 PFC/ECN 数据需要两台带 RoCE 网卡的主机加一台支持 PFC/ECN 的交换机；升级路径已写在文档里。

## 先看结果

| 模块 | 当前状态 | 证据 |
|---|---|---|
| 网络层 LLD / IP 规划 / 验收清单 | 已完成 | `docs/01-network-lld.md`、`docs/02-ip-plan.md`、`docs/03-acceptance-checklist.md` |
| Containerlab Spine-Leaf / MLAG 参考配置 | YAML + 引用已校验；需本机 cEOS 镜像运行 | `lab/containerlab/` |
| Soft-RoCE 双机实验 | 脚本与协议就绪；需 Linux 裸机执行 | `lab/soft-roce/`、`docs/04-soft-roce-lab.md` |
| PFC/ECN 机制模型 | **仅仿真，不是硬件测量** | `simulation/results/summary.md`、`docs/05-pfc-ecn-simulation.md` |
| 自动化运维工具 | 可一键运行；25 个单元测试通过 | `netops/`、`reports/demo/`、`docs/06-ops-toolkit.md` |
| 故障复盘 | 已完成（标注为演练案例） | `docs/07-incident-postmortem.md` |
| 面试讲解 | 2 分钟介绍 + 追问清单 | `docs/08-interview-guide.md` |

> 说明：本仓库的自动化演示、PFC/ECN 模型和界面中的数字来自**合成夹具或模型**，报告里均有醒目标识。cEOS 运行时和真实 Soft-RoCE 需要你在自己的 Linux 环境中执行，仓库不伪造这些输出。

## 一键运行

要求 Python 3.10+。零成本演示**不依赖第三方 Python 包**。

仓库自带 `.github/workflows/ci.yml`：push 后自动跑单元测试、生成 demo 报告并运行 PFC/ECN 模型。CI 只验证软件/文档，不等于真实硬件验收。

Windows PowerShell：

```powershell
.\scripts\run-all.ps1
```

如果本机执行策略阻止了 `.ps1`，用进程级绕过即可，不需要改全局策略：

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force
.\scripts\run-all.ps1
```

Linux / macOS：

```bash
./scripts/run-all.sh
```

或者分别运行：

```bash
python -m unittest discover -s tests -v
python -m netops demo
python -m simulation.pfc_ecn_model
```

生成的文件：

- `reports/demo/index.md` — 自动化报告的入口
- `reports/demo/backup-diff.md` — 配置备份与差异
- `reports/demo/port-inspection.md` — 端口 / 光模块巡检
- `reports/demo/roce-alert.md` — RoCE 计数器告警
- `simulation/results/summary.md` — PFC/ECN 模型结果
- `simulation/results/scenarios.csv` — 模型原始数据

## 项目结构

```text
mini-ai-network-portfolio/
├── README.md
├── docs/                    # LLD、IP 规划、验收、实验协议、复盘、面试
├── lab/
│   ├── containerlab/        # 2 Spine + 2 Leaf + 2 Host 的 EVPN/VXLAN 参考拓扑
│   │   └── mlag/            # MLAG 概念验证拓扑
│   └── soft-roce/           # 两台 Linux 的 Soft-RoCE 脚本
├── simulation/              # PFC/ECN 教学模型及结果
├── netops/                  # Python 运维工具（备份/巡检/计数器告警）
├── tests/                   # unittest
├── fixtures/                # 合成演示夹具
├── config/                  # 真实设备模式配置样例
├── results/                 # 真实测量数据模板
├── reports/                 # 报告输出（demo / 真实）
└── scripts/                 # 一键运行脚本
```

## 三条 JD 职责的对应关系

| JD 职责 | 这个仓库交付什么 | 面试时怎么讲 |
|---|---|---|
| 网络方案交付 | 2 Spine + 2 Leaf、OSPF underlay、iBGP EVPN、VXLAN L2 VNI、MLAG 概念、LLD、IP 表、验收清单 | “先讲设计取舍，再讲验证顺序：underlay → BGP EVPN → VXLAN 数据面 → 主机互通” |
| 无损网络调试 | Soft-RoCE 双机实验、PFC/ECN 机制模型、真实硬件升级方案、数据表模板 | “零成本档只做到 Soft-RoCE 和机制模型；真 PFC/ECN 需要交换机，我不拿仿真当实测” |
| 运维与案例沉淀 | 配置备份/差异、端口/光模块巡检、RoCE 计数器告警、故障复盘 | “工具是只读的；计数器看两次采样的 delta；复盘按现象-定位-根因-预防写” |

## 自动化工具能做什么

```bash
python -m netops demo
python -m netops backup --demo
python -m netops inspect --demo
python -m netops roce-alert --demo --fail-on-alert
```

真实设备模式需要 `requirements-real.txt`，并在 `config/netops.example.json` 的副本中填写设备地址，密码通过环境变量提供。工具只执行 `show` 类命令，不推送配置。

## 这个零成本档明确不做什么

- **不伪造真实 PFC/ECN 数据。** 模型结果只用于理解机制、提出待验证假设。
- **不把 `tc netem` 说成 PFC 实验。** `tc` 能制造主机侧丢包/延迟，但不会让对端网卡产生真实 pause 帧。
- **不把一台交换机写成 Spine-Leaf。** 控制面拓扑是模拟的，RoCE 数据面是独立的后续硬件实验。
- **不做 Web 管理平台。** 这个岗位要的是网络方案、调试和验收能力，不是前端作品。
- **不省略边界。** 你讲不清的每一行配置，都不应该放进仓库。

## 升级到真实无损实验的路线

零成本档不是终点，而是把“设计、工具、方法、边界”先补齐。下一步按预算加硬件：

| 升级 | 需要增加 | 能补上的证据 |
|---|---|---|
| 25G 直连基线 | 2 张 ConnectX-4 25G + DAC + 第二台带 PCIe 插槽主机 | 真实 25G RDMA 带宽/时延 |
| 10G PFC/ECN 闭环 | 再加 1 台支持 PFC/ECN 的 10G DCB 交换机 + 3 根 10G DAC | 2:1 incast 下的 PFC pause、ECN 标记、重传、吞吐 |
| 25G PFC/ECN 闭环 | 把交换机换成 25G DCB 型号 | 25G 线速下的无损行为 |

本仓库的 `results/pfc-ecn-hardware-results.template.csv` 已经把硬件实验需要的字段准备好；`lab/soft-roce/` 的命令换成 `mlx5_0` 即可复用。

## 阅读顺序

1. `docs/00-overview.md` — 作品集定位与边界
2. `docs/01-network-lld.md` — 网络设计
3. `docs/03-acceptance-checklist.md` — 怎么验收
4. `docs/04-soft-roce-lab.md` — 真实可做的 Soft-RoCE
5. `docs/05-pfc-ecn-simulation.md` — 仿真模型与不能说的话
6. `docs/06-ops-toolkit.md` — 自动化脚本
7. `docs/07-incident-postmortem.md` — 复盘案例
8. `docs/08-interview-guide.md` — 面试表达

## 使用边界

这个仓库适合：

- 作为从“零基础/缺硬件”向 RoCE 智算网络岗位过渡的第一版作品集；
- 面试前练手、讲清楚原理、展示工程化习惯；
- 后续买网卡/交换机后，继续扩展的基线。

不适合：

- 作为真实生产无损网络的验收报告；
- 在没有运行 cEOS 的情况下声称控制面“已通过”；
- 把仿真表、demo 夹具数据当成真实测试结果。
