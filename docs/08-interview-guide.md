# 08 · 面试讲解与追问准备

## 1. 60-90 秒项目介绍

> “我做了一个迷你智算网络作品集，按三条线组织：网络设计、RoCE 无损、自动化运维。  
> 网络层用 Containerlab + Arista cEOS 搭了 2 Spine + 2 Leaf，OSPF underlay、iBGP EVPN、VXLAN L2 VNI，还单独验证了 MLAG peer-link，配了 LLD、IP 表和验收清单。  
> 无损层因为没有物理 PFC/ECN 交换机，我做的是两台 Linux 的 Soft-RoCE，用 `ib_write_bw` 跑通工具链；同时写了一个明确标注的 PFC/ECN 流体模型，用来理解 2:1 incast、PFC 过冲和 ECN 降速的关系。我知道真实数据必须来自物理网卡和交换机，所以没有把模型当实测。  
> 运维层用 Python 做了配置备份/差异、端口和光模块巡检、RoCE 计数器阈值告警，带单元测试和一键 demo；另外写了一篇 EVPN 主机互访失败的复盘，按现象、定位、根因、预防来写。  
> 这个项目的价值是：我现在能把设计、验证、自动化和边界讲成闭环；下一步加两张 25G 网卡和一台 10G DCB 交换机，就能把 PFC/ECN 从模型升级成实测。”

不要一口气说“我精通 PFC/ECN”。先说“我做过什么、没做过什么、下一步怎么补”。

## 2. 面试官最可能追问的 15 个问题

### Q1. Soft-RoCE 和硬件 RoCE 有什么区别？

- Soft-RoCE 是 Linux 的 `rdma_rxe` 软件实现，数据面经过 CPU 和普通以太网卡；
- 硬件 RoCE 由 ConnectX 等网卡卸载，内核只提交 work request；
- Soft-RoCE 能验证 verbs/perftest 工具链，但吞吐低、CPU 占用高；
- Soft-RoCE **不能**提供硬件 PFC/ECN、DCQCN、硬件队列计数器和真实 pause 帧。

### Q2. PFC 是什么？它为什么能“无损”？

- PFC 是 IEEE 802.1Qbb 的优先级流控；
- 接收端某个优先级队列超过 XOFF 阈值时，向对端发送 pause 帧；
- 对端暂停该优先级的发送，队列下降后恢复；
- 它把“丢包”换成“反压”，但会带来队头阻塞、pause 过冲、pause storm 和公平性问题。

### Q3. ECN 和 PFC 是什么关系？

- ECN 是 IP 层的拥塞标记，交换机在队列超过阈值时给报文打 CE 标记；
- 接收端看到 ECN 后发 CNP，发送端（DCQCN）降速；
- ECN 是“提前降速”，PFC 是“最后兜底”；
- 两者阈值要联合调，ECN 阈值低于 PFC XOFF 更合理；否则 PFC 会先触发。

### Q4. 你为什么没有真实 PFC/ECN 数据？

> “因为我没有支持 PFC/ECN 的物理交换机和两块真实 RoCE 网卡。Soft-RoCE 在普通 1GbE 上只能验证 RDMA 工具链，不能产生硬件 pause 帧。所以我明确把 PFC/ECN 部分标成仿真，并写了硬件验证计划；我不想拿仿真数据冒充实测。”

这个回答的重点是：**承认边界 + 给出可执行的下一步**。

### Q5. 如果给你 3000 元，你怎么花？

- 两张二手 ConnectX-4 25G（约 300-600 元）；
- 一台支持 PFC/ECN 的二手 10G DCB 交换机（如 Arista 7050SX-64，约 1500-2500 元）；
- 三根 10G SFP+ DAC、一根 25G DAC；
- 如果一体机没有 PCIe 插槽，加一台二手 SFF 主机；
- 先做 25G 直连基线，再做 10G 2:1 incast 的 PFC/ECN 实测；
- 不买 Web/GPU/云主机，钱花在“能产生证据”的地方。

### Q6. 你怎么设计真正的 2:1 incast 实验？

- host-a 用双口网卡，两个端口同时向交换机发包；
- host-b 单口接收，作为 egress 瓶颈；
- 交换机配置 PFC/ECN，set 阈值；
- 主机用两个 network namespace 或独立设备绑定，让两个端口各自发流；
- 跑 `ib_write_bw`，记录吞吐、重传、PFC pause 帧/时长、ECN 标记、CNP、丢弃；
- 对比 PFC off/on、ECN off/低/中/高阈值，至少 3 次重复；
- PFC 帧抓取优先用交换机计数器/镜像口/TAP，不依赖主机 tcpdump。

### Q7. 为什么不能用 `tc` 制造拥塞，然后说这是 PFC 实验？

- `tc` 能制造主机侧丢包/延迟/限速；
- 但 PFC 是物理 NIC/交换机根据入口队列水位产生的链路层控制帧；
- 主机 `tc` 不会让对端产生真实 pause 帧；
- 可以拿 `tc` 做故障注入/重传观察，但不能叫 PFC 实验。

### Q8. 你的 Soft-RoCE 吞吐为什么低？

- 1GbE 线速上限就在那里；
- Soft-RoCE 数据路径经过 CPU，上下文切换和内存拷贝开销大；
- 小消息更受 CPU/中断影响；
- 测试时有 Windows/VM/后台程序也会干扰；
- 因此它只能作为工具链验证，不能代表硬件 RoCE 性能。

### Q9. 你的运维工具怎么避免误报？

- 计数器用两次采样的 delta，不看累计值；
- `rx_pause` 单独不判故障，要和 pause duration、`rx_discards`、`rx_out_of_buffer`、应用吞吐一起看；
- 缺失计数器标记为 missing，不伪装成 0；
- 计数器回绕/重启（负 delta）标记为 reset，不直接告警；
- 端口巡检结合端口台账，空置端口 notconnect 不一定需要处理；
- 输出带来源说明，demo 数据不混入生产报告。

### Q10. 配置备份如何保证安全？

- 只读账号 + 只读 show 命令；
- 密码只在环境变量，不写配置文件；
- 快照目录权限限制，公开仓库不放真实配置；
- 文本 diff 只代表变化，不代表可以自动部署；
- 变更前/后快照、人工复核、验收清单。

### Q11. 你怎么理解 EVPN 的 route type 2？

- Type 2 是 MAC/IP advertisement route；
- 携带 MAC、IP（可选）、VNI、下一跳/VTEP 等；
- Leaf 通过它学习远端主机 MAC/IP，并安装到 VXLAN 转发表；
- 没有正确导入 type 2，BGP 会话 Established 也不代表二层业务通。

### Q12. MLAG 和 EVPN 能一起用吗？

- 能，生产里常见；
- 但需要处理 peer-link、anycast VTEP、双活转发、ARP 抑制、MAC 迁移和故障保护；
- 我第一版把 MLAG peer-link 和 EVPN L2 VNI 拆成两个实验，是为了分别验证机制；
- 下一步才会做 MLAG + EVPN 的联合设计和故障测试。

### Q13. 为什么先做 OSPF underlay，不用 eBGP？

- 第一版先降低变量数量：OSPF 验证 underlay，BGP 只验证 EVPN；
- 真实数据中心常用 eBGP underlay，我可以在下一步替换；
- 关键不是“OSPF 还是 BGP”，而是能否把 underlay、overlay、业务验证分层定位；
- 面试时我会主动说明这是实验取舍。

### Q14. 你这个项目的不足是什么？

- 没有真实 PFC/ECN 数据；
- 没有 MLAG + EVPN 联合实验；
- 没有 25G/100G 硬件性能；
- cEOS 配置需要按具体 EOS 版本跑验收；
- 运维工具真实模式还需要在真实设备上适配解析器；
- PFC/ECN 模型是教学模型，不是精确仿真。

### Q15. 如果让你重新做，会怎么改？

- 先买/借交换机和网卡，把 C 档的核心实验尽早跑起来；
- 用真实数据替换模型；
- 让自动化工具连接真实设备，保存 PFC/ECN 计数器和配置 diff；
- 把复盘案例换成真实故障/实验故障，保留证据；
- 把演示数据、模型数据、真实数据目录严格隔离。

## 3. 面试官可能追问的“坑”

| 坑 | 不要这样说 | 推荐说法 |
|---|---|---|
| 把仿真当实测 | “我测出 PFC 丢包为 0” | “我模型里 PFC only 丢包为 0；真实数据要在 DCB 交换机上验证” |
| 把 Soft-RoCE 当硬件 RoCE | “我搭了 RoCE 网络” | “我跑了 Soft-RoCE 工具链，硬件 RoCE 是下一步” |
| 把 `tc` 当 PFC | “我用 tc 制造拥塞抓到了 pause 帧” | “tc 只能做主机侧故障注入；PFC pause 需要物理队列” |
| 一台交换机叫 Spine-Leaf | “我用一台交换机搭了 Spine-Leaf” | “一台交换机是 RoCE 数据面；Spine-Leaf 是模拟控制面” |
| 过度承诺 | “PFC 一定会无损” | “PFC 把丢包换成反压，有过冲和队头阻塞；要和 ECN 一起调” |
| 无证据的“熟悉” | “VLAN/OSPF/防火墙我都熟” | “我有 LLD、配置、验收清单和 Python 工具，可以直接看仓库” |

## 4. 现场演示流程

1. 打开 `README.md`，先讲“三条线 + 零成本边界”；
2. 运行 `python -m netops demo`，打开 `reports/demo/index.md`；
3. 展示配置 diff、端口巡检、RoCE 告警三个报告；
4. 打开 `simulation/results/summary.md`，主动说明 **SIMULATION ONLY**；
5. 打开 `lab/containerlab/` 的 YAML/配置，讲 Spine-Leaf/EVPN/MLAG 的设计取舍；
6. 打开 `docs/04-soft-roce-lab.md`，讲真实 Soft-RoCE 的步骤和限制；
7. 最后讲硬件升级路线和 3000 元采购清单。

不要在面试官面前打开一个“看起来像 Web 管理平台”的页面；这不是这个岗位的重点。

## 5. 复盘案例的 STAR 讲法

- **Situation**：leaf2 重建配置后，host1/leaf1 到 host2/leaf2 的二层不通，但 BGP EVPN 会话 Established；
- **Task**：定位是 underlay、BGP、VXLAN 还是配置问题；
- **Action**：按主机/接入 → OSPF → BGP EVPN → MAC/IP 路由 → 配置 diff 的顺序排查，发现 leaf2 缺少 VLAN 10 的 route-target；
- **Result**：补回 route-target 后 EVPN MAC/IP 路由恢复，主机互通；把“EVPN 路由已导入”加入验收清单，配置备份/差异纳入变更流程。

## 6. 最后一句话

> “我不把‘搭起来’当成‘讲得清’。这个仓库里每一行配置、每一个数据来源、每一个没做的部分，我都能解释。”

