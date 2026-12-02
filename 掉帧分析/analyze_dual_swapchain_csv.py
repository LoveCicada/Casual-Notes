#!/usr/bin/env python3
"""PresentMon CSV analysis split by SwapChainAddress (multi-GPU / multi-display)."""

from __future__ import annotations

import argparse
import csv
import json
import re
import statistics
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

XPERF = Path(r"C:\Program Files (x86)\Windows Kits\10\Windows Performance Toolkit\xperf.exe")


def parse_float(value: str) -> float | None:
    if value is None:
        return None
    s = value.strip()
    if not s or s.upper() == "NA":
        return None
    try:
        return float(s)
    except ValueError:
        return None


def percentile(sorted_vals: list[float], p: float) -> float:
    if not sorted_vals:
        return float("nan")
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    k = (len(sorted_vals) - 1) * (p / 100.0)
    f = int(k)
    c = min(f + 1, len(sorted_vals) - 1)
    if f == c:
        return sorted_vals[f]
    return sorted_vals[f] + (sorted_vals[c] - sorted_vals[f]) * (k - f)


def p95(vals: list[float]) -> float | None:
    if not vals:
        return None
    return percentile(sorted(vals), 95)


def summarize(vals: list[float]) -> dict[str, float]:
    if not vals:
        return {}
    s = sorted(vals)
    return {
        "count": len(vals),
        "mean": statistics.mean(vals),
        "median": statistics.median(vals),
        "p90": percentile(s, 90),
        "p95": percentile(s, 95),
        "p99": percentile(s, 99),
        "max": s[-1],
        "min": s[0],
    }


def count_over(vals: list[float], threshold: float) -> int:
    return sum(1 for v in vals if v > threshold)


def load_rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames is None:
            raise ValueError(f"CSV has no header: {path}")
        return list(reader)


def col_series(rows: list[dict[str, str]], name: str) -> list[float]:
    out: list[float] = []
    for row in rows:
        v = parse_float(row.get(name, ""))
        if v is not None:
            out.append(v)
    return out


def worst_frames(rows: list[dict[str, str]], n: int = 5) -> list[dict[str, Any]]:
    scored: list[tuple[float, dict[str, str]]] = []
    for row in rows:
        gap = parse_float(row.get("MsBetweenPresents", ""))
        if gap is not None:
            scored.append((gap, row))
    scored.sort(key=lambda x: x[0], reverse=True)
    out: list[dict[str, Any]] = []
    for gap, row in scored[:n]:
        out.append(
            {
                "MsBetweenPresents": gap,
                "TimeInMs": row.get("TimeInMs"),
                "CPUStartTimeInMs": row.get("CPUStartTimeInMs"),
                "CPUStartQPC": row.get("CPUStartQPC"),
                "MsCPUBusy": row.get("MsCPUBusy"),
                "MsGPUBusy": row.get("MsGPUBusy"),
                "MsGPUWait": row.get("MsGPUWait"),
                "MsUntilDisplayed": row.get("MsUntilDisplayed"),
                "PresentMode": row.get("PresentMode"),
                "SyncInterval": row.get("SyncInterval"),
            }
        )
    return out


def duration_s(rows: list[dict[str, str]], gaps: list[float]) -> float | None:
    # QPC ticks are not milliseconds. Only millisecond columns can use max-min.
    times = col_series(rows, "CPUStartTimeInMs") or col_series(rows, "TimeInMs")
    if len(times) >= 2:
        return (max(times) - min(times)) / 1000.0
    if gaps:
        return sum(gaps) / 1000.0
    return None


def analyze_chain(addr: str, rows: list[dict[str, str]]) -> dict[str, Any]:
    gaps = col_series(rows, "MsBetweenPresents")
    stats = summarize(gaps)
    cpu = col_series(rows, "MsCPUBusy")
    gpu = col_series(rows, "MsGPUBusy")
    wait = col_series(rows, "MsGPUWait")
    fps = (1000.0 / stats["mean"]) if stats.get("mean") else None
    modes = Counter((r.get("PresentMode") or "未知") for r in rows)
    return {
        "swapchain": addr,
        "row_count": len(rows),
        "frame_count": len(gaps),
        "duration_s": duration_s(rows, gaps),
        "presented_fps_mean": fps,
        "MsBetweenPresents": stats,
        "stutter": {
            "over_20": count_over(gaps, 20.0),
            "over_33_3": count_over(gaps, 33.3),
            "over_50": count_over(gaps, 50.0),
        },
        "p95": {
            "MsCPUBusy": p95(cpu),
            "MsGPUBusy": p95(gpu),
            "MsGPUWait": p95(wait),
        },
        "present_modes": dict(modes),
        "worst_frames": worst_frames(rows, 5),
    }


def fmt(v: float | None, digits: int = 2) -> str:
    if v is None:
        return "NA"
    return f"{v:.{digits}f}"


def chain_md(c: dict[str, Any]) -> list[str]:
    st = c["MsBetweenPresents"]
    lines = [
        f"### SwapChain `{c['swapchain']}`",
        "",
        f"- 行数 / 有效间隔：{c['row_count']} / {c['frame_count']}",
        f"- 时长约：{fmt(c['duration_s'])} s",
        f"- 平均 Presented FPS：{fmt(c['presented_fps_mean'])}",
    ]
    if st:
        lines.append(
            f"- MsBetweenPresents mean/P95/P99/max：{fmt(st.get('mean'), 3)} / "
            f"{fmt(st.get('p95'), 3)} / {fmt(st.get('p99'), 3)} / {fmt(st.get('max'), 3)} ms"
        )
    sk = c["stutter"]
    lines.append(
        f"- 卡顿：>20 ms {sk['over_20']}，>33.3 ms {sk['over_33_3']}，>50 ms {sk['over_50']}"
    )
    p = c["p95"]
    lines.append(
        f"- P95 MsCPUBusy / MsGPUBusy / MsGPUWait："
        f"{fmt(p['MsCPUBusy'])} / {fmt(p['MsGPUBusy'])} / {fmt(p['MsGPUWait'])} ms"
    )
    modes = ", ".join(f"{k}={v}" for k, v in c["present_modes"].items())
    lines.append(f"- PresentMode：{modes}")
    use_qpc = any(w.get("CPUStartQPC") for w in c["worst_frames"]) and not any(
        w.get("TimeInMs") for w in c["worst_frames"]
    )
    time_header = "CPUStartQPC" if use_qpc else "TimeInMs"
    lines.extend(
        ["", f"| Gap(ms) | {time_header} | CPUBusy | GPUBusy | GPUWait | PresentMode |",
         "| --- | --- | --- | --- | --- | --- |"]
    )
    for w in c["worst_frames"]:
        when = w.get("CPUStartQPC") if use_qpc else w.get("TimeInMs", "")
        lines.append(
            f"| {w['MsBetweenPresents']:.2f} | {when or ''} | "
            f"{w.get('MsCPUBusy', '')} | {w.get('MsGPUBusy', '')} | {w.get('MsGPUWait', '')} | "
            f"{w.get('PresentMode', '')} |"
        )
    lines.append("")
    return lines


def analyze_file(csv_path: Path) -> dict[str, Any]:
    rows = load_rows(csv_path)
    groups: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        groups[row.get("SwapChainAddress") or "未知"].append(row)
    # 0x0 is a startup placeholder, not a displayed swap chain.
    groups.pop("0x0", None)
    chains = [analyze_chain(addr, group) for addr, group in groups.items()]
    chains.sort(key=lambda c: c["frame_count"], reverse=True)
    return {
        "source_csv": str(csv_path),
        "total_rows": len(rows),
        "swapchain_count": len(chains),
        "note": "全部行的间隔不能当作单屏 FPS；以下按 SwapChainAddress 分开统计。",
        "chains": chains,
    }


def write_outputs(report: dict[str, Any], csv_path: Path) -> tuple[Path, Path]:
    stem = csv_path.stem
    parent = csv_path.parent
    md_path = parent / f"{stem}-analysis.md"
    json_path = parent / f"{stem}-analysis.json"
    lines = [
        f"# 双显卡 Present 分析：{csv_path.name}",
        "",
        report["note"],
        "",
        f"- 总行数：{report['total_rows']}",
        f"- SwapChain 数量：{report['swapchain_count']}",
        f"- 同目录 ETL：`{csv_path.with_suffix('.etl').name}`",
        "",
        "PresentMon CSV 没有 GPU 型号列，下面用交换链地址区分输出，不把地址写成独显或核显。",
        "",
    ]
    for chain in report["chains"]:
        lines.extend(chain_md(chain))
    md_path.write_text("\n".join(lines), encoding="utf-8")
    json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return md_path, json_path


def find_csvs(folder: Path) -> list[Path]:
    return sorted(p for p in folder.rglob("GrandMappingDisplayer_*.csv") if p.is_file())


def write_etl_note(etl: Path) -> dict[str, Any] | None:
    if not etl.is_file():
        return None
    note = etl.with_name(etl.stem + "-etl-note.txt")
    if not XPERF.is_file():
        note.write_text("xperf.exe 未找到，未运行 tracestats。\n", encoding="utf-8")
        return None
    subprocess.run(
        [str(XPERF), "-i", str(etl), "-o", str(note), "-a", "tracestats"],
        check=False,
        capture_output=True,
        text=True,
    )
    if not note.is_file():
        return None
    return parse_tracestats(note.read_text(encoding="utf-8", errors="replace"))


def parse_tracestats(text: str) -> dict[str, Any]:
    def grab(pattern: str) -> str | None:
        match = re.search(pattern, text)
        return match.group(1).strip() if match else None

    duration = grab(r"\(\+\s+(\d+:\d+:\d+:[\d.]+)\)")
    duration_s = None
    if duration:
        day, hour, minute, second = duration.split(":")
        duration_s = ((int(day) * 24 + int(hour)) * 60 + int(minute)) * 60 + float(second)
    local = grab(r"Start time \(Local\)\s*:\s*(\S+)")
    local_clock = None
    if local and ":" in local:
        # 2026/11/30:14:05:08.8551056 -> 14:05:08
        clock = local.split(":", 1)[1]
        local_clock = ":".join(clock.split(":")[:3]).split(".")[0]
    lost = grab(r"Total # Lost Events\s*:\s*(\d+)")
    return {
        "processors": grab(r"Number of Processors\s*:\s*(\d+)"),
        "cpu_mhz": grab(r"CPU Speed\s*:\s*(\d+)"),
        "os_build": grab(r"OS Build Number\s*:\s*(\d+)"),
        "boot_time_utc": grab(r"Boot time\s*:\s*(\S+)"),
        "local_start": local_clock,
        "duration_s": None if duration_s is None else round(duration_s, 2),
        "lost_events": None if lost is None else int(lost),
    }


def chain_summary(chain: dict[str, Any]) -> dict[str, Any]:
    stats = chain["MsBetweenPresents"]
    stutter = chain["stutter"]
    busy = chain["p95"]
    return {
        "swapchain": chain["swapchain"],
        "fps": None if chain["presented_fps_mean"] is None else round(chain["presented_fps_mean"], 2),
        "p99_ms": None if not stats else round(stats["p99"], 2),
        "max_ms": None if not stats else round(stats["max"], 2),
        "over_20": stutter["over_20"],
        "over_33_3": stutter["over_33_3"],
        "over_50": stutter["over_50"],
        "cpu_p95": None if busy["MsCPUBusy"] is None else round(busy["MsCPUBusy"], 2),
        "gpu_busy_p95": None if busy["MsGPUBusy"] is None else round(busy["MsGPUBusy"], 2),
        "gpu_wait_p95": None if busy["MsGPUWait"] is None else round(busy["MsGPUWait"], 2),
        "present_modes": chain["present_modes"],
    }


def write_folder_summary(folder: Path, items: list[dict[str, Any]]) -> tuple[Path, Path]:
    md_path = folder / "双显卡汇总分析.md"
    json_path = folder / "双显卡汇总分析.json"
    lines = [
        f"# Present 汇总：{folder.name}",
        "",
        "按 SwapChainAddress 分开统计。CSV 没有 GPU 型号列，下面只用交换链地址区分。",
        "本汇总来自 PresentMon。ETL 的函数栈需要用 WPA 或 GPUView 查看，这里只记录 tracestats 文件头。",
        "",
        "| 组 | SwapChain | FPS | P99 | max | >20 | >33.3 | >50 | CPU P95 | GPU busy P95 | GPU wait P95 | PresentMode |",
        "|----|-----------|-----|-----|-----|-----|-------|-----|---------|--------------|--------------|-------------|",
    ]
    captures: list[dict[str, Any]] = []
    for item in items:
        csv_path: Path = item["csv"]
        group = csv_path.parent.name if csv_path.parent != folder else csv_path.stem
        etl = item.get("etl") or {}
        chains = [chain_summary(c) for c in item["report"]["chains"]]
        captures.append(
            {
                "id": group,
                "csv": csv_path.name,
                "etl_local_start": etl.get("local_start"),
                "etl_duration_s": etl.get("duration_s"),
                "lost_events": etl.get("lost_events"),
                "processors": etl.get("processors"),
                "cpu_mhz": etl.get("cpu_mhz"),
                "os_build": etl.get("os_build"),
                "boot_time_utc": etl.get("boot_time_utc"),
                "chains": chains,
            }
        )
        for chain in chains:
            modes = ", ".join(f"{name}={count}" for name, count in chain["present_modes"].items())
            lines.append(
                f"| {group} | {chain['swapchain']} | {fmt(chain['fps'])} | {fmt(chain['p99_ms'])} | "
                f"{fmt(chain['max_ms'])} | {chain['over_20']} | {chain['over_33_3']} | {chain['over_50']} | "
                f"{fmt(chain['cpu_p95'])} | {fmt(chain['gpu_busy_p95'])} | {fmt(chain['gpu_wait_p95'])} | {modes} |"
            )
    lines.extend(["", "单位：间隔和 P95 为毫秒。", ""])
    md_path.write_text("\n".join(lines), encoding="utf-8")
    json_path.write_text(json.dumps({"captures": captures}, indent=2, ensure_ascii=False), encoding="utf-8")
    return md_path, json_path


def report_one(csv_path: Path) -> dict[str, Any]:
    report = analyze_file(csv_path)
    md_path, json_path = write_outputs(report, csv_path)
    print(f"Wrote: {md_path}")
    print(f"Wrote: {json_path}")
    etl_info = write_etl_note(csv_path.with_suffix(".etl"))
    if etl_info is not None:
        print(f"Wrote: {csv_path.with_name(csv_path.stem + '-etl-note.txt')}")
    for chain in report["chains"]:
        fps = chain["presented_fps_mean"]
        fps_text = "NA" if fps is None else f"{fps:.2f}"
        print(
            f"  {chain['swapchain']} frames={chain['frame_count']} "
            f"fps={fps_text} >33.3={chain['stutter']['over_33_3']}"
        )
    return {"csv": csv_path, "report": report, "etl": etl_info}


def main() -> int:
    parser = argparse.ArgumentParser(description="Analyze PresentMon CSV per swap chain")
    parser.add_argument("path", type=Path, help="一个 CSV，或含 GrandMappingDisplayer_*.csv 的目录")
    args = parser.parse_args()
    target = args.path.resolve()
    if target.is_dir():
        csvs = find_csvs(target)
        if not csvs:
            print(f"目录中没有 GrandMappingDisplayer_*.csv: {target}", file=sys.stderr)
            return 1
        items = [report_one(csv_path) for csv_path in csvs]
        if len(items) > 1:
            md_path, json_path = write_folder_summary(target, items)
            print(f"Wrote: {md_path}")
            print(f"Wrote: {json_path}")
        return 0
    if not target.is_file():
        print(f"File not found: {target}", file=sys.stderr)
        return 1
    report_one(target)
    return 0


if __name__ == "__main__":
    sys.exit(main())
