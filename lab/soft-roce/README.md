# Soft-RoCE two-host lab

This is the only real-roce code in the zero-cost tier. "Real" here means a
Linux `rdma_rxe` device and the perftest tools; it is **not** a physical RoCE
NIC and it does not emulate PFC or ECN.

## Topology

Two Linux hosts with a direct Ethernet cable (1GbE is enough for the
zero-cost tier). Use the same physical interface for Soft-RoCE and IP.

```text
host-a  192.168.50.1/24  eth0  <---- direct cable ---->  eth0  host-b  192.168.50.2/24
```

If a direct cable does not bring the link up, use a small unmanaged switch
or connect both hosts to the same VLAN on your existing router. A direct
cable avoids any switch configuration and keeps the test isolated.

## Install on both hosts

Ubuntu 22.04/24.04 (bare metal):

```bash
sudo apt update
sudo apt install -y rdma-core ibverbs-utils perftest ethtool iproute2
```

Configure static IPv4 addresses on the direct-link interfaces. Example for
host-a:

```bash
sudo ip addr add 192.168.50.1/24 dev eth0
sudo ip link set dev eth0 up
ip -br addr show dev eth0
```

On host-b use `192.168.50.2/24`. A direct link usually needs no default
route. Do not use the management/Wi-Fi interface for the experiment.

Optional: try jumbo frames (`sudo ip link set dev eth0 mtu 4200`) on both
ends and on the switch, only if every device supports it. Record the MTU in
the results; don't compare runs with different MTUs.

## Load Soft-RoCE

```bash
chmod +x setup-soft-roce.sh run-server.sh run-client.sh collect-evidence.sh
sudo ./setup-soft-roce.sh eth0 rxe0
```

Verify:

```bash
rdma link show
ibv_devices
```

Expected: `rxe0` is linked to `netdev eth0`; `ibv_devices` lists `rxe0`.

## Run a baseline

Server (host-b):

```bash
./run-server.sh rxe0 65536 30
```

Client (host-a, a moment later):

```bash
./run-client.sh 192.168.50.2 rxe0 65536 30
```

The client prints a perftest table. Save the whole terminal output; the
summary lines and the message size matter more than a single "best" number.

## Suggested matrix

For each message size, run three times and record the median:

| Message size | Duration | QPs | Repetitions |
|---:|---:|---:|---:|
| 64 B | 10 s | 1 | 3 |
| 1 KiB | 10 s | 1 | 3 |
| 4 KiB | 10 s | 1 | 3 |
| 64 KiB | 10 s | 1 | 3 |
| 1 MiB | 10 s | 1 | 3 |

Fill in `results/soft-roce-results.template.csv`. Keep the generated
`host.txt`, `rdma-link.txt`, and `ethtool-S-*.txt` files with the run.

## Important limits

- With a 1GbE link the line rate caps the experiment at about 1 Gbit/s.
  Soft-RoCE adds CPU overhead and often does not saturate the link for small
  messages.
- This setup cannot generate or measure PFC pause frames, ECN marks, CNP,
  DCQCN, or hardware `rx_discards`. Do not put these runs in the "real
  PFC/ECN" section of the report.
- `rdma_rxe` is CPU-bound. Pinning the process and using a wired link helps;
  sharing the host with Windows/VMs makes the numbers noisy.
- To move to hardware RoCE, replace `rxe0` with `mlx5_0` and supply a
  PFC/ECN-capable switch. The commands and result schema stay the same; the
  evidence becomes real.

See `docs/04-soft-roce-lab.md` for the experiment protocol and the
`docs/05-pfc-ecn-simulation.md` for the clearly labeled teaching model.

