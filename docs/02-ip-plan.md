# 02 · IP / ASN / VLAN / VNI 规划

> 标签：**参考配置**。表中地址与 `lab/containerlab/configs/` 中的配置保持一致。

## 1. 设备与 Loopback

| 设备 | 角色 | Loopback0（Router ID/BGP） | Loopback1（VTEP） | BGP AS |
|---|---|---|---|---|
| spine1 | Spine / EVPN RR | 2.2.2.2/32 | — | 65000 |
| spine2 | Spine / EVPN RR | 3.3.3.3/32 | — | 65000 |
| leaf1 | Leaf / VTEP | 1.1.1.1/32 | 10.255.0.1/32 | 65000 |
| leaf2 | Leaf / VTEP | 4.4.4.4/32 | 10.255.0.2/32 | 65000 |

## 2. Underlay 点对点链路

| 链路 | 端点 A | 端点 A 接口 / 地址 | 端点 B | 端点 B 接口 / 地址 | 网段 |
|---|---|---|---|---|---|
| leaf1–spine1 | leaf1 | Ethernet1 / 10.0.1.0/31 | spine1 | Ethernet1 / 10.0.1.1/31 | 10.0.1.0/31 |
| leaf1–spine2 | leaf1 | Ethernet2 / 10.0.2.0/31 | spine2 | Ethernet1 / 10.0.2.1/31 | 10.0.2.0/31 |
| leaf2–spine1 | leaf2 | Ethernet1 / 10.0.3.0/31 | spine1 | Ethernet2 / 10.0.3.1/31 | 10.0.3.0/31 |
| leaf2–spine2 | leaf2 | Ethernet2 / 10.0.4.0/31 | spine2 | Ethernet2 / 10.0.4.1/31 | 10.0.4.0/31 |

说明：

- `/31` 只用于点对点互联，减少地址浪费；
- OSPF area 0 通过 `network 10.0.0.0/16 area 0.0.0.0` 覆盖所有 underlay 链路；
- 每台 Spine 的 Loopback0 也注入 OSPF，供 BGP EVPN 会话使用。

## 3. 业务 VLAN / VNI

| VLAN | 名称 | 业务网段 | VNI | EVPN RD | EVPN RT | 接入 |
|---:|---|---|---:|---|---|---|
| 10 | COMPUTE | 10.10.10.0/24 | 10010 | 65000:10 | 65000:10 | leaf1 Eth3 ↔ host1；leaf2 Eth3 ↔ host2 |
| 20 | STORAGE | 10.10.20.0/24 | 10020 | 65000:20 | 65000:20 | 预留，本版没有接入主机 |

说明：

- VLAN 10 上 host1/host2 同网段，L2 VNI 只负责二层扩展；本版不配置 SVI 网关；
- VLAN 20 用于展示多 VNI 映射和后续存储网络扩展；
- RD/RT 使用 AS 65000 作为管理域，VLAN 10 为 65000:10，VLAN 20 为 65000:20；
- 如果后续加 L3 VNI，应另分配 L3 VNI（例如 50000 段）和 VRF 的 RD/RT，不能与 L2 VNI 混用。

## 4. 主机

| 主机 | 接口 | IP | 掩码 | VLAN | 默认网关 |
|---|---|---|---|---|---|
| host1 | eth1（容器）/ 物理网卡（真实环境） | 10.10.10.11 | /24 | 10 | 无（纯 L2 验证） |
| host2 | eth1（容器）/ 物理网卡（真实环境） | 10.10.10.12 | /24 | 10 | 无（纯 L2 验证） |

说明：

- host1 与 host2 在同一子网，通过 VXLAN L2 VNI 互为邻接；
- 没有默认网关，避免把“主机无法跨网段”误判成 VXLAN 故障；
- 进入 L3 VNI 阶段后，再给 VLAN 增加 SVI/anycast gateway，并重新分配网关地址。

## 5. 管理网络

| 用途 | 网段 | 说明 |
|---|---|---|
| Containerlab 管理网 | 172.20.20.0/24 | `spine-leaf.clab.yml` 的 mgmt 网络；实际 IP 以 `containerlab inspect` 为准 |
| MLAG 实验管理网 | 172.20.21.0/24 | `mlag.clab.yml` 的 mgmt 网络 |
| MLAG peer VLAN | 10.255.255.0/30 | leaf-a .1，leaf-b .2（独立 MLAG 实验） |

生产环境建议管理网络与业务网络完全隔离，并通过 OOB 访问；本实验仅为容器管理方便使用私有网段。

## 6. 地址保留与命名

| 保留项 | 说明 |
|---|---|
| 10.0.0.0/16 | underlay 链路与 Loopback0 |
| 10.255.0.0/24 | VTEP Loopback1 |
| 10.255.255.0/30 | MLAG peer SVI（当前实验） |
| 10.10.10.0/24 | COMPUTE VLAN 10 |
| 10.10.20.0/24 | STORAGE VLAN 20 |
| 172.20.20.0/24 | 容器管理网 |
| 65000 | 实验室 AS |

命名约定：

- 设备名：`spine1`、`spine2`、`leaf1`、`leaf2`；
- Loopback0 用 router-id 的 /32；
- Loopback1 用 VTEP 地址；
- 主机接口描述写对端设备/用途，例如 `host1`、`spine1`。

## 7. 核对清单

- [ ] 配置中的 Loopback0 / Loopback1 与本表一致；
- [ ] 每条 /31 链路两端地址不重叠；
- [ ] 两个 Leaf 的 VTEP 地址在同一个 /24；
- [ ] VLAN 10/20 的 VNI 与 RD/RT 对应关系正确；
- [ ] 主机 IP 在同一子网且没有误配默认网关；
- [ ] 如果改变了任一 VLAN/VNI，同步更新本表、LLD 和验收记录。
