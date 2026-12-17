# 00 · 项目概览与边界

## 1. 为什么做这个版本

目标岗位需要三件事：

1. 能把 Spine-Leaf、VLAN/VXLAN、MLAG/M-LAG、BGP 等方案写成可交付的设计，并能验收；
2. 能调 RoCE 无损网络，理解 PFC、ECN、DCQCN 的机制和取舍；
3. 能把配置、巡检、计数器告警做成可重复的运维工具，并沉淀故障案例。

零成本档解决的是“先形成完整闭环”的问题：

- 网络层用 Containerlab + Arista cEOS 做控制面设计和配置；
- 无损层用两台现有 Linux 主机跑 Soft-RoCE，真实执行 RDMA 工具链；
- 运维层用 Python 写三个脚本，配上测试和报告；
- PFC/ECN 用明确标注的仿真模型补足机制理解，**不伪造硬件实测**。

这样做的价值是：在没有预算时也能先证明“设计能力、Linux/RDMA 动手能力、自动化能力、诚实边界”；等硬件到位后，替换的是数据和拓扑，不是整个项目。

## 2. 零成本假设

| 项目 | 假设 |
|---|---|
| 主机 | 现有两台 x86 电脑；i5-7400/16GB 作为主实验机，i5-4460/8GB 可作为对照组 |
| 网络 | 两台主机之间可直连一条网线，或接到同一个二层网络；1GbE 即可 |
| 系统 | 无损实验使用 Ubuntu 22.04/24.04 **裸机**，不用 WSL/VMware |
| 网络层模拟 | 有 Docker + Containerlab；cEOS 镜像需自行从 Arista 获取 |
| 预算 | 0 元；不购买交换机、网卡、云主机 |
| 无硬件交换 | 无法产生真实 PFC/ECN；相关结论只能标注为仿真/待验证 |

## 3. 证据等级

这个仓库给所有内容加了三类标签：

| 标签 | 含义 | 示例 |
|---|---|---|
| **已运行** | 在当前仓库环境实际执行过，有输出/测试 | Python 单元测试、demo 报告、PFC/ECN 模型 |
| **参考配置** | 配置已写好并通过静态检查，但需要在目标环境运行 | Containerlab/cEOS 拓扑、Soft-RoCE 脚本 |
| **待验证 / 仿真** | 尚未在真实硬件上验证；不能当实测结果 | PFC/ECN 模型、真实硬件数据表 |

**绝对规则：** 仿真结果、fixture 结果、真实测量结果不混放、不混写。每个报告顶部都有来源说明。

## 4. 本版交付物

| 文件 | 作用 |
|---|---|
| `docs/01-network-lld.md` | 网络层 LLD：拓扑、underlay/overlay、BGP EVPN、VXLAN、M-LAG 概念 |
| `docs/02-ip-plan.md` | IP/ASN/VLAN/VNI 规划表 |
| `docs/03-acceptance-checklist.md` | 控制面验收清单和命令 |
| `docs/04-soft-roce-lab.md` | Soft-RoCE 实验协议与边界 |
| `docs/05-pfc-ecn-simulation.md` | PFC/ECN 仿真模型、结果解释、硬件验证计划 |
| `docs/06-ops-toolkit.md` | 三个自动化工具的使用方式和设计取舍 |
| `docs/07-incident-postmortem.md` | 现象 → 定位路径 → 根因 → 预防 |
| `docs/08-interview-guide.md` | 面试介绍、追问准备、避免夸大 |
| `lab/containerlab/` | Spine-Leaf 与 MLAG 参考拓扑和配置 |
| `lab/soft-roce/` | 两台 Linux 的 Soft-RoCE 脚本 |
| `simulation/` | 可复现 PFC/ECN 教学模型 |
| `netops/` | Python 运维工具 |
| `reports/demo/` | 自动化演示报告（合成夹具） |
| `results/` | 真实测量数据模板 |

## 5. 推荐验收顺序

1. 运行 `.\scripts\run-all.ps1`（或 `./scripts/run-all.sh`），确认测试、demo、模型都能跑；
2. 打开 `reports/demo/index.md`，看三个工具的报告；
3. 打开 `docs/05-pfc-ecn-simulation.md`，明确哪些数字是仿真；
4. 在 Linux 主机上按 `lab/soft-roce/README.md` 跑一次 Soft-RoCE，把真实数据填进 `results/`；
5. 如果有 Docker/cEOS，按 `lab/containerlab/README.md` 部署并执行 `docs/03-acceptance-checklist.md`；
6. 最后按 `docs/08-interview-guide.md` 准备讲解。

## 6. 零成本档能证明什么

- 能写出结构完整的网络 LLD，而不是堆命令；
- 理解 underlay/overlay、EVPN 路由反射、VXLAN VNI、MLAG peer-link 的作用；
- 能在 Linux 上加载 `rdma_rxe`，使用 `ib_write_bw`，并解释 Soft-RoCE 的局限；
- 能用 Python 做配置备份/差异、端口巡检、RoCE 计数器告警，并写测试；
- 知道真实无损实验需要什么：物理 RoCE 网卡、PFC/ECN 交换机、2:1 incast、计数器/镜像口；
- 能诚实说明“我没有实测 PFC/ECN”，同时给出可执行的升级计划。

## 7. 零成本档不能证明什么

- 不能证明你调过真实 PFC/ECN 阈值；
- 不能证明你见过真实 25G/100G RoCE 线速和 PFC 过冲；
- 不能证明你的 cEOS 配置在目标 EOS 版本上 100% 通过（除非你按清单跑过并保存输出）；
- 不能证明你处理过生产故障（复盘案例已标注为演练）。

这些边界不是弱点，而是面试时的“可信度”：面试官最怕的是把仿真说成实测，而不是缺硬件。

## 8. 为什么不做 Web 管理平台

这个岗位要的是网络方案、调试、验收和案例沉淀。Web 管理平台会把时间拉到前端/全栈，面试官容易认为方向偏了。运维层用脚本 + 报告 + 测试足够，后续如有需要再加 Prometheus/Grafana，不做大而全的平台。

## 9. 升级原则

后续采购硬件时，优先顺序是：

1. 支持 PFC/ECN 的交换机（没有它，核心无损报告不成立）；
2. 两张 25G RoCE 网卡（直连基线）；
3. 第二台带 PCIe 插槽的主机（如果一体机装不了卡）；
4. 云主机只做 CI/模拟器/告警接收端，不替代无损数据面。

每一笔采购都要能回答：它补上了哪项证据？如果答案只是“看起来更高级”，先不买。
