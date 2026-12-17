# Network-layer lab (control plane simulation)

This directory contains two small Containerlab topologies:

1. `spine-leaf.clab.yml` — 2 spines + 2 leaves + 2 Linux hosts, OSPF underlay,
   iBGP EVPN overlay, L2 VXLAN VNIs 10010/10020.
2. `mlag/mlag.clab.yml` — two Arista cEOS switches connected by an MLAG
   peer-link, for the `show mlag` concept check.

Both are **control-plane / configuration references**, not a performance
benchmark. They do not emulate PFC or ECN queues.

## Prerequisites

- Docker (or Podman) with a working container runtime.
- Containerlab installed.
- An Arista cEOS-lab image imported locally. The examples use
  `ceos:4.32.2F`; change the image tag in the YAML if your licensed image is a
  different version.

The cEOS image is not redistributed here. Obtain it from Arista and import it
using the vendor's instructions, for example:

```bash
docker import cEOS-lab-4.32.2F.tar ceos:4.32.2F
```

## Deploy the EVPN/VXLAN topology

```bash
cd lab/containerlab
sudo containerlab deploy -t spine-leaf.clab.yml
containerlab inspect -t spine-leaf.clab.yml
```

cEOS nodes take a while to boot. Wait until the management sessions are up.
Useful checks:

```bash
docker exec -it clab-mini-ai-net-leaf1 Cli
docker exec -it clab-mini-ai-net-leaf1 Cli -c "show bgp evpn summary"
docker exec -it clab-mini-ai-net-leaf1 Cli -c "show vxlan vni"
docker exec -it clab-mini-ai-net-leaf1 Cli -c "show bgp evpn route-type mac-ip"
docker exec -it clab-mini-ai-net-spine1 Cli -c "show ip ospf neighbor"
```

End-to-end host check:

```bash
docker exec -it clab-mini-ai-net-host1 ping -c 3 10.10.10.12
```

If ping fails, follow the order in `docs/03-acceptance-checklist.md`:
underlay first, EVPN sessions second, VXLAN/MAC learning third. Do not start
by editing the host IP addresses.

## Deploy the MLAG concept topology

```bash
cd lab/containerlab
sudo containerlab deploy -t mlag/mlag.clab.yml
docker exec -it clab-mini-ai-mlag-leaf-a Cli -c "show mlag"
docker exec -it clab-mini-ai-mlag-leaf-a Cli -c "show port-channel summary"
```

The MLAG peer-link is a two-member LACP port-channel carrying VLAN 4094. The
lab intentionally has no dual-homed host; it validates that the peer-link and
MLAG state form. See `docs/01-network-lld.md` for the host-facing
port-channel/`mlag` ID example that would be added to a real rack.

## Destroy

```bash
sudo containerlab destroy -t spine-leaf.clab.yml
sudo containerlab destroy -t mlag/mlag.clab.yml
```

## Status and honesty note

The YAML in this directory was syntax-checked while building the portfolio.
The cEOS images themselves are licensed, large, and not available in every
environment, so the topologies should be treated as **reference lab builds**
until you run the commands above on your own Containerlab host. Do not claim
that a topology passed acceptance until you have saved the command outputs.

The authoring environment for this zero-cost tier did not have a running
Docker daemon or a licensed cEOS image. That limitation is recorded in
`docs/00-overview.md` rather than hidden.

