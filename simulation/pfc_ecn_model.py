from __future__ import annotations

import argparse
import csv
from dataclasses import asdict, dataclass, replace
from pathlib import Path


@dataclass(frozen=True)
class ModelConfig:
    """Small fluid model of a 2:1 incast on one 10G egress port.

    The model is deliberately simple: a single FIFO queue, a fixed packet
    size for mark/drop accounting, a PFC XOFF/XON threshold pair, and a
    DCQCN-like proportional rate reaction. It is a teaching model, not a
    protocol-accurate simulator.
    """

    link_gbps: float = 10.0
    senders: int = 2
    sender_line_gbps: float = 10.0
    min_sender_rate_gbps: float = 1.0
    buffer_bytes: int = 1_000_000
    packet_bytes: int = 4096
    pfc_threshold_frac: float = 0.65
    pfc_resume_frac: float = 0.35
    pfc_pause_ms: float = 0.5
    pfc_reaction_ms: float = 0.05
    ecn_min_frac: float = 0.20
    ecn_max_frac: float = 0.45
    ecn_decrease_per_update: float = 0.10
    ecn_increase_gbps_per_update: float = 0.04
    duration_ms: float = 500.0
    dt_ms: float = 0.1
    rate_update_ms: float = 0.1


@dataclass(frozen=True)
class Scenario:
    key: str
    label: str
    pfc_enabled: bool
    ecn_enabled: bool
    ecn_min_frac: float | None = None
    ecn_max_frac: float | None = None


@dataclass
class SimulationResult:
    scenario: str
    label: str
    pfc_enabled: bool
    ecn_enabled: bool
    ecn_min_pct: float | None
    ecn_max_pct: float | None
    throughput_gbps: float
    drop_pct: float
    pfc_pause_frames: int
    pfc_paused_ms: float
    ecn_marked_packets: float
    max_queue_pct: float
    avg_queue_pct: float
    avg_sender_rate_gbps: float
    avg_offered_gbps: float


def scenarios() -> list[Scenario]:
    return [
        Scenario("no_cc", "No PFC, no ECN", pfc_enabled=False, ecn_enabled=False),
        Scenario("pfc_only", "PFC only", pfc_enabled=True, ecn_enabled=False),
        Scenario(
            "ecn_early",
            "ECN early threshold",
            pfc_enabled=False,
            ecn_enabled=True,
            ecn_min_frac=0.10,
            ecn_max_frac=0.35,
        ),
        Scenario(
            "ecn_balanced",
            "ECN balanced threshold",
            pfc_enabled=False,
            ecn_enabled=True,
            ecn_min_frac=0.20,
            ecn_max_frac=0.45,
        ),
        Scenario(
            "ecn_late",
            "ECN late threshold",
            pfc_enabled=False,
            ecn_enabled=True,
            ecn_min_frac=0.35,
            ecn_max_frac=0.60,
        ),
        Scenario(
            "pfc_ecn_balanced",
            "PFC + ECN balanced",
            pfc_enabled=True,
            ecn_enabled=True,
            ecn_min_frac=0.20,
            ecn_max_frac=0.45,
        ),
        Scenario(
            "pfc_ecn_late",
            "PFC + ECN late",
            pfc_enabled=True,
            ecn_enabled=True,
            ecn_min_frac=0.35,
            ecn_max_frac=0.60,
        ),
    ]


def _service_bytes_per_step(config: ModelConfig) -> float:
    return config.link_gbps * 1e9 / 8.0 * (config.dt_ms / 1000.0)


def simulate(
    scenario: Scenario,
    config: ModelConfig | None = None,
) -> SimulationResult:
    cfg = config or ModelConfig()
    if scenario.ecn_enabled:
        if scenario.ecn_min_frac is None or scenario.ecn_max_frac is None:
            raise ValueError(f"{scenario.key}: ECN thresholds are required")
        if not 0.0 <= scenario.ecn_min_frac < scenario.ecn_max_frac <= 1.0:
            raise ValueError(f"{scenario.key}: invalid ECN thresholds")

    steps = max(1, int(round(cfg.duration_ms / cfg.dt_ms)))
    service_per_step = _service_bytes_per_step(cfg)
    max_rate = cfg.sender_line_gbps
    rate = max_rate
    queue = 0.0
    pfc_threshold_bytes = cfg.pfc_threshold_frac * cfg.buffer_bytes
    pfc_resume_bytes = cfg.pfc_resume_frac * cfg.buffer_bytes

    pfc_paused = False
    reaction_left_ms = 0.0
    pause_left_ms = 0.0
    pfc_pause_frames = 0
    pfc_paused_ms = 0.0

    ecn_min_bytes = (
        scenario.ecn_min_frac * cfg.buffer_bytes if scenario.ecn_enabled else 0.0
    )
    ecn_max_bytes = (
        scenario.ecn_max_frac * cfg.buffer_bytes if scenario.ecn_enabled else 0.0
    )
    rate_window_max_level = 0.0
    next_rate_update_ms = cfg.rate_update_ms

    total_arrivals = 0.0
    total_served = 0.0
    total_drops = 0.0
    total_ecn_marks = 0.0
    queue_area = 0.0
    offered_area = 0.0
    rate_area = 0.0
    max_queue = 0.0

    for step in range(steps):
        now_ms = step * cfg.dt_ms

        # Advance PFC state. Senders keep transmitting during the reaction
        # period; that is the source of a small buffer overshoot.
        if scenario.pfc_enabled:
            if reaction_left_ms > 0.0:
                reaction_left_ms = max(0.0, reaction_left_ms - cfg.dt_ms)
                if reaction_left_ms == 0.0:
                    pfc_paused = True
            elif pfc_paused:
                pause_left_ms -= cfg.dt_ms
                if pause_left_ms <= 0.0:
                    if queue > pfc_resume_bytes:
                        # The receiver still wants silence: send another pause.
                        pfc_pause_frames += 1
                        pause_left_ms = cfg.pfc_pause_ms
                    else:
                        pfc_paused = False

        if pfc_paused:
            pfc_paused_ms += cfg.dt_ms

        sending = not pfc_paused
        offered_gbps = rate * cfg.senders if sending else 0.0
        arrival_bytes = offered_gbps * 1e9 / 8.0 * (cfg.dt_ms / 1000.0)

        # Simplified ECN marking. The mark probability rises linearly from
        # the min threshold to the max threshold; above max, every packet is
        # marked. Marked packets are counted, not dropped.
        ecn_level = 0.0
        if scenario.ecn_enabled and arrival_bytes > 0.0:
            if queue >= ecn_max_bytes:
                ecn_level = 1.0
            elif queue > ecn_min_bytes:
                ecn_level = (queue - ecn_min_bytes) / (ecn_max_bytes - ecn_min_bytes)
            if ecn_level > 0.0:
                total_ecn_marks += arrival_bytes / cfg.packet_bytes * ecn_level
                rate_window_max_level = max(rate_window_max_level, ecn_level)

        if pfc_paused:
            offered_area += 0.0
        else:
            offered_area += offered_gbps
        rate_area += rate

        total = queue + arrival_bytes
        served = min(total, service_per_step)
        queue = total - served
        total_served += served
        total_arrivals += arrival_bytes

        if queue > cfg.buffer_bytes:
            drop = queue - cfg.buffer_bytes
            total_drops += drop
            queue = cfg.buffer_bytes

        max_queue = max(max_queue, queue)
        queue_area += queue

        # Trigger a pause when the XOFF threshold is crossed. The reaction
        # delay is counted down at the start of subsequent steps.
        if (
            scenario.pfc_enabled
            and not pfc_paused
            and reaction_left_ms <= 0.0
            and queue >= pfc_threshold_bytes
        ):
            pfc_pause_frames += 1
            reaction_left_ms = cfg.pfc_reaction_ms
            pause_left_ms = cfg.pfc_pause_ms

        # One rate update per rate_update_ms. If any packet was marked in the
        # window, reduce the per-sender rate proportionally to the highest
        # ECN level; otherwise increase it slowly, unless PFC is holding the
        # sender down.
        if now_ms + cfg.dt_ms >= next_rate_update_ms:
            if rate_window_max_level > 0.0:
                rate = max(
                    cfg.min_sender_rate_gbps,
                    rate * (1.0 - cfg.ecn_decrease_per_update * rate_window_max_level),
                )
            elif not pfc_paused:
                rate = min(max_rate, rate + cfg.ecn_increase_gbps_per_update)
            rate_window_max_level = 0.0
            next_rate_update_ms += cfg.rate_update_ms

    duration_s = cfg.duration_ms / 1000.0
    throughput_gbps = total_served * 8.0 / (duration_s * 1e9)
    drop_pct = (total_drops / total_arrivals * 100.0) if total_arrivals else 0.0
    avg_queue_pct = (queue_area / steps) / cfg.buffer_bytes * 100.0
    max_queue_pct = max_queue / cfg.buffer_bytes * 100.0
    avg_offered_gbps = (offered_area / steps)
    avg_sender_rate_gbps = rate_area / steps

    return SimulationResult(
        scenario=scenario.key,
        label=scenario.label,
        pfc_enabled=scenario.pfc_enabled,
        ecn_enabled=scenario.ecn_enabled,
        ecn_min_pct=scenario.ecn_min_frac * 100 if scenario.ecn_min_frac else None,
        ecn_max_pct=scenario.ecn_max_frac * 100 if scenario.ecn_max_frac else None,
        throughput_gbps=throughput_gbps,
        drop_pct=drop_pct,
        pfc_pause_frames=pfc_pause_frames,
        pfc_paused_ms=pfc_paused_ms,
        ecn_marked_packets=total_ecn_marks,
        max_queue_pct=max_queue_pct,
        avg_queue_pct=avg_queue_pct,
        avg_sender_rate_gbps=avg_sender_rate_gbps,
        avg_offered_gbps=avg_offered_gbps,
    )


def run_all(config: ModelConfig | None = None) -> list[SimulationResult]:
    return [simulate(scenario, config) for scenario in scenarios()]


def write_results(results: list[SimulationResult], out_dir: str | Path) -> None:
    output = Path(out_dir)
    output.mkdir(parents=True, exist_ok=True)
    rows = [asdict(result) for result in results]
    with (output / "scenarios.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    lines = [
        "# PFC/ECN teaching simulation — summary",
        "",
        "> **SIMULATION ONLY.** These numbers come from a fluid queue model. "
        "They are not hardware measurements and must not be used as evidence "
        "that PFC/ECN was tested on a real network.",
        "",
        "Model: two 10G senders, one 10G egress port, 1 MB buffer, FIFO queue, "
        "0.1 ms time step, 500 ms run. The queue is configured with a 65% "
        "PFC XOFF threshold and a 35% resume threshold. The ECN/DCQCN "
        "reaction is a proportional teaching approximation, not a protocol "
        "implementation.",
        "",
        "| Scenario | PFC | ECN min/max | Throughput (Gbps) | Drop % of offered | "
        "PFC pause frames | PFC paused ms | ECN marks | Max queue % | "
        "Avg sender Gbps |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in results:
        ecn = "-" if not r.ecn_enabled else f"{r.ecn_min_pct:.0f}/{r.ecn_max_pct:.0f}%"
        lines.append(
            f"| {r.label} | {'on' if r.pfc_enabled else 'off'} | {ecn} | "
            f"{r.throughput_gbps:.2f} | {r.drop_pct:.1f} | {r.pfc_pause_frames} | "
            f"{r.pfc_paused_ms:.1f} | {r.ecn_marked_packets:.0f} | "
            f"{r.max_queue_pct:.1f} | {r.avg_sender_rate_gbps:.2f} |"
        )
    lines += [
        "",
        "## How to read this",
        "",
        "- **No PFC/ECN:** the egress queue overflows; the receiver sees drops "
        "while the link still reports line-rate service. Loss is the control "
        "mechanism, which is exactly what a lossless transport cannot rely on.",
        "- **PFC only:** pause signaling trades drops for backpressure. Watch "
        "the pause-frame count, paused time and queue overshoot; PFC has no "
        "notion of a fair rate, so it can block unrelated traffic (head-of-line).",
        "- **ECN only:** congestion is signaled before the queue fills. The "
        "sender rate drops and throughput can fall below line rate; the value "
        "is avoiding loss and reducing pause pressure, not maximizing one flow.",
        "- **PFC + ECN:** ECN should do most of the rate control and PFC should "
        "be a safety net. The model shows why thresholds must be commissioned "
        "together: an ECN threshold above the PFC threshold leaves PFC to do "
        "the work.",
        "",
        "The exact numbers are sensitive to buffer size, threshold, reaction "
        "time and DCQCN parameters. Treat this as a hypothesis generator for "
        "the hardware experiment, not as a capacity plan.",
        "",
    ]
    (output / "summary.md").write_text("\n".join(lines), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the PFC/ECN teaching model.")
    parser.add_argument(
        "--out-dir",
        default=str(Path(__file__).resolve().parent / "results"),
        help="Directory for scenarios.csv and summary.md",
    )
    parser.add_argument("--duration-ms", type=float, default=None)
    args = parser.parse_args(argv)
    config = ModelConfig()
    if args.duration_ms is not None:
        if args.duration_ms <= 0:
            parser.error("--duration-ms must be positive")
        config = replace(config, duration_ms=args.duration_ms)
    results = run_all(config)
    write_results(results, args.out_dir)
    print(f"Wrote {len(results)} simulated scenarios to {args.out_dir}")
    print("SIMULATION ONLY — not hardware measurements.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
