"""Load benchmark for QuantityParser.

Usage: python benchmarks/bench.py [--dataset PATH] [--quick]

The dataset is a CSV with a header and product names in the first column.
Without it section 1 is skipped and the others use built-in sample names.

Sections:
  1. latency/throughput of parse_one on real product names;
  2. scaling on long and adversarial inputs (must stay linear);
  3. concurrency: shared parser in threads (correctness) and processes (scaling);
  4. memory: peak allocation on a large input and growth across rounds.
"""

from __future__ import annotations

import argparse
import csv
import gc
import os
import statistics
import time
import tracemalloc
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor

from qtyparse import QuantityKind, QuantityParser

PARSER = QuantityParser()
SAMPLE_NAMES = (
    "Молоко 3,2% 930 мл",
    "Мука пшеничная первого сорта 2 кг",
    "Сүт Milk 1 литрлік",
    "Жұмыртқа 10 дана",
    "Rice basmati 500 g",
    "Набор конфет 250 г + 100 г в подарок",
)


def load_rows(path: str) -> list[str]:
    with open(path, encoding="utf-8", newline="") as file:
        reader = csv.reader(file)
        next(reader)
        return [row[0].strip() for row in reader if row and row[0].strip()]


def percentile(sorted_values: list[float], share: float) -> float:
    index = min(len(sorted_values) - 1, round(share * (len(sorted_values) - 1)))
    return sorted_values[index]


def signature(text: str) -> tuple[object, ...]:
    result = []
    for kind in QuantityKind:
        parsed = PARSER.parse_one(text, expected_kind=kind)
        result.append((parsed.status, parsed.quantity and parsed.quantity.value))
    return tuple(result)


def parse_chunk(rows: list[str]) -> int:
    for text in rows:
        for kind in QuantityKind:
            PARSER.parse_one(text, expected_kind=kind)
    return len(rows)


def bench_dataset(rows: list[str], passes: int) -> None:
    print(
        f"\n## 1. parse_one on dataset: "
        f"{len(rows)} rows x {len(QuantityKind)} kinds x {passes} passes"
    )
    for text in rows[:500]:
        signature(text)  # warm-up

    latencies_us: list[float] = []
    started = time.perf_counter()
    for _ in range(passes):
        for text in rows:
            for kind in QuantityKind:
                call_started = time.perf_counter_ns()
                PARSER.parse_one(text, expected_kind=kind)
                latencies_us.append((time.perf_counter_ns() - call_started) / 1000)
    elapsed = time.perf_counter() - started

    latencies_us.sort()
    print(
        f"calls: {len(latencies_us)}, wall: {elapsed:.2f} s, "
        f"throughput: {len(latencies_us) / elapsed:,.0f} calls/s (1 core)"
    )
    print(
        "latency, us: "
        + ", ".join(
            f"p{share * 100:g}={percentile(latencies_us, share):.1f}"
            for share in (0.5, 0.9, 0.99, 0.999)
        )
        + f", max={latencies_us[-1]:.1f}, mean={statistics.fmean(latencies_us):.1f}"
    )

    slowest = sorted(rows, key=len)[-3:]
    print("longest rows:", [len(text) for text in slowest], "chars")


def time_call(text: str, repeats: int = 3) -> float:
    best = float("inf")
    for _ in range(repeats):
        started = time.perf_counter()
        PARSER.extract_all(text)
        best = min(best, time.perf_counter() - started)
    return best


def bench_scaling(rows: list[str], quick: bool) -> None:
    print("\n## 2. long and adversarial inputs (time for 1x and 4x size, ratio ~4 = linear)")
    realistic = " ".join(rows)
    base = 50_000 if quick else 200_000
    generators: dict[str, Callable[[int], str]] = {
        "real names": lambda size: (realistic * (size // len(realistic) + 1))[:size],
        "digits only '1 '": lambda size: "1 " * (size // 2),
        "ranges '1-'": lambda size: "1-" * (size // 2),
        "labels '#1 кг '": lambda size: "#1 кг " * (size // 6),
        "reversed 'г 1 '": lambda size: "г 1 " * (size // 4),
        "nbsp groups": lambda size: "1\u00a0000 " * (size // 6),
        "units only 'кг '": lambda size: "кг " * (size // 3),
        "no tokens": lambda size: "%" * size,
        "long digit run": lambda size: "9" * size,
    }
    print(f"{'input':<20}{'size':>10}{'1x, ms':>10}{'4x, ms':>10}{'ratio':>8}{'MB/s':>8}")
    for name, generate in generators.items():
        small, large = generate(base), generate(base * 4)
        small_time, large_time = time_call(small), time_call(large)
        ratio = large_time / small_time if small_time else float("nan")
        speed = len(large) / large_time / 1e6 if large_time else float("inf")
        flag = "  <-- non-linear" if ratio > 6 else ""
        print(
            f"{name:<20}{len(small):>10}{small_time * 1e3:>10.1f}{large_time * 1e3:>10.1f}"
            f"{ratio:>8.2f}{speed:>8.2f}{flag}"
        )


def bench_concurrency(rows: list[str], quick: bool) -> None:
    print("\n## 3. concurrency")
    sample = rows[:3000] if quick else rows

    expected = [signature(text) for text in sample]
    with ThreadPoolExecutor(max_workers=8) as pool:
        actual = list(pool.map(signature, sample, chunksize=64))
    mismatches = sum(1 for left, right in zip(expected, actual, strict=True) if left != right)
    print(
        f"threads x8, shared parser: {len(sample)} rows, "
        f"mismatches with sequential run: {mismatches}"
    )

    for workers in (1, 2, 4, 8):
        if workers > 1 and workers > (os.cpu_count() or 1):
            break
        chunks = [sample[index :: workers * 4] for index in range(workers * 4)]
        with ThreadPoolExecutor(max_workers=workers) as pool:
            started = time.perf_counter()
            list(pool.map(parse_chunk, chunks))
            thread_time = time.perf_counter() - started
        with ProcessPoolExecutor(max_workers=workers) as pool:
            list(pool.map(parse_chunk, chunks[:workers]))  # start workers
            started = time.perf_counter()
            list(pool.map(parse_chunk, chunks))
            process_time = time.perf_counter() - started
        calls = len(sample) * len(QuantityKind)
        print(
            f"workers={workers}: threads {calls / thread_time:>10,.0f} calls/s, "
            f"processes {calls / process_time:>10,.0f} calls/s"
        )


def bench_memory(rows: list[str]) -> None:
    print("\n## 4. memory")
    text = (" ".join(rows) * 2)[:1_000_000]
    tracemalloc.start()
    PARSER.extract_all(text)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    print(
        f"extract_all on {len(text) / 1e6:.1f} MB text: peak {peak / 1e6:.1f} MB "
        f"({peak / len(text):.0f} bytes per input char)"
    )

    tracemalloc.start()
    sizes = []
    for _ in range(5):
        parse_chunk(rows[:2000])
        gc.collect()
        sizes.append(tracemalloc.get_traced_memory()[0])
    tracemalloc.stop()
    print("retained after each of 5 rounds, KB:", [round(size / 1024) for size in sizes])


def main() -> None:
    arguments = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    arguments.add_argument("--dataset", help="CSV with product names")
    arguments.add_argument("--quick", action="store_true", help="smaller inputs, ~10 s")
    options = arguments.parse_args()

    if options.dataset:
        rows = load_rows(options.dataset)
        bench_dataset(rows, passes=1 if options.quick else 3)
    else:
        rows = list(SAMPLE_NAMES) * 500
        print("No --dataset: section 1 is skipped")
    bench_scaling(rows, options.quick)
    bench_concurrency(rows, options.quick)
    bench_memory(rows)


if __name__ == "__main__":
    main()
