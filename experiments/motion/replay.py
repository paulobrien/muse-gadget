"""Compare standby sampling policies using the SDK's C detector and physical traces.

Run with Python 3 and a host C compiler from a checkout with the SDK populated.
The interrupt experiment assumes the sensor really did report undisturbed rest.
The FIFO experiments model delivery timing only, without simulating a sensor.
"""
import csv
import os
from pathlib import Path
import subprocess
import tempfile

ESP = Path(__file__).resolve().parents[2] / "sdk" / "esp32"
CORE = ESP / "components" / "muse"
DRIVER = r"""
#include <stdio.h>
#include "muse_motion_core.h"
int main(void) {
    muse_motion_core_t s = {0};
    unsigned job, last = 0, ms, resume;
    int x, y, z;
    while (scanf("%u%u%d%d%d%u", &job, &ms, &x, &y, &z, &resume) == 6) {
        if (job != last) muse_motion_reset(&s);
        last = job;
        if (resume) {
            /* Only for the known stable interval in the cycle trace. */
            if (!s.have_reference || s.lowering || s.moving || s.rising || s.bad) return 2;
            s.last_ms = ms;
        }
        if (muse_motion_update(&s, (muse_motion_sample_t){x, y, z}, ms))
            printf("%u %u\n", job, ms);
    }
    return ferror(stdin) != 0;
}
"""


def capture(name):
    path = ESP / "tests" / f"motion_{name}_capture.csv"
    with path.open() as f:
        return [tuple(map(int, row)) for row in csv.reader(line for line in f if not line.startswith("#"))]


def burst(samples, period, phase):
    """Read at rest every period ms, then every 50 ms after 50 mg of motion."""
    read, index, latest, previous, fast_until = phase, 0, -1, None, 0
    while index < len(samples):
        while index < len(samples) and samples[index][0] <= read:
            index += 1
        if index and index != latest:
            axes = samples[index - 1][1:]
            if previous and sum((a - b)**2 for a, b in zip(axes, previous)) >= 50**2:
                fast_until = read + 1000
            previous, latest = axes, index
            yield read, axes, read, 0
        read += 50 if read < fast_until else period


def deliveries(samples, period, phase, policy):
    if policy == "burst":
        yield from burst(samples, period, phase)
        return
    # Classify against sample time. Report wake against actual delivery time.
    buckets = {}
    for t, *axes in samples:
        read = t + (phase - t) % period
        buckets.setdefault(read, []).append((t, axes))
    previous = None
    for read, batch in buckets.items():
        if policy == "latest":
            batch = batch[-1:]
        for i, (t, axes) in enumerate(batch):
            if policy in ("one-clock", "latest"):
                t = read
            elif policy == "21Hz":
                t = read - round((len(batch) - 1 - i) * 1000 / 21)
            elif policy == "1.3.17":
                # read_batch() in muse_motion.c bounds the inferred sample
                # span by time since the preceding successful batch.
                count = len(batch)
                span = ((count - 1) * 1000 + 10) // 21
                if previous is not None:
                    span = min(span, read - previous - 1)
                t = read if count == 1 else read - ((count - 1 - i) * span + (count - 1) // 2) // (count - 1)
            yield t, axes, read, 0
        previous = read


POLICIES = ("latest", "burst", "one-clock", "ordered", "21Hz", "1.3.17")


def run(exe):
    traces = {k: capture(k) for k in ("pickup", "cycle", "putdown", "landing", "lowering")}
    # A short lift and a set-down with the same two braking samples.
    # Losing the initial downward impulse can make a landing look like a lift.
    for name, before in (("lift", 1000), ("brake", 850)):
        traces[name] = [(t, 0, 0, before if t == 950 else 1200 if t in (1000, 1050) else 1000)
                        for t in range(0, 2000, 50)]
    cases, reads, records = {}, {}, []

    def add(key, rows):
        job = len(cases) + 1
        cases[key] = job
        for t, (x, y, z), read, resume in rows:
            reads[job, t] = read
            records.append(f"{job} {t} {x} {y} {z} {resume}\n")

    for name, samples in traces.items():
        add(name, deliveries(samples, 1, 0, "ordered"))
        for policy in POLICIES:
            for period in (100, 150, 200):
                for phase in range(period):
                    add((name, policy, period, phase), deliveries(samples, period, phase, policy))
    # Simulate waking the CPU just before, during or after the upward impulse.
    # These are observed sample times, not a model of the sensor threshold.
    resume_at = (15860, 16489, 16546, 16604, 16659, 16715, 16770)
    for start in resume_at:
        assert any(t == start for t, *_ in traces["cycle"])
        for preserve in (0, 1):
            add(("gap", start, preserve), ((t, axes, t, int(t == start and preserve))
                                           for t, *axes in traces["cycle"] if t < 12000 or t >= start))
    result = subprocess.run([str(exe)], input="".join(records), text=True,
                            capture_output=True, check=True)
    events = {job: [] for job in cases.values()}
    for row in result.stdout.splitlines():
        job, t = map(int, row.split())
        events[job].append(reads[job, t])

    baseline = {k: events[cases[k]] for k in traces}
    print("Baseline wake times (ms)", baseline)
    print("Resume at (ms), default vs retained reference")
    for start in resume_at:
        print(start, *(events[cases["gap", start, keep]] for keep in (0, 1)))
    assert len(baseline["pickup"]) == 1 and baseline["pickup"][0] <= 850
    assert len(baseline["cycle"]) == 1 and 16500 <= baseline["cycle"][0] <= 16800
    assert all(not baseline[k] for k in ("putdown", "landing", "lowering"))
    assert baseline["lift"] == [1050] and not baseline["brake"]
    print("Policy     ms   pickup misses   cycle misses   extra wakes   max delay (ms)   lift misses   brake wakes")
    for policy in POLICIES:
        for period in (100, 150, 200):
            misses, extra, delays = {"pickup": 0, "cycle": 0}, 0, []
            for name in traces:
                if name in ("lift", "brake"):
                    continue
                for phase in range(period):
                    wakes = events[cases[name, policy, period, phase]]
                    if name in misses:
                        eligible = [w for w in wakes if name != "cycle" or w >= 16500]
                        if eligible:
                            delays.append(eligible[0] - baseline[name][0])
                        else:
                            misses[name] += 1
                        extra += len(wakes) - int(bool(eligible))
                    else:
                        extra += len(wakes)
            lift = sum(not events[cases["lift", policy, period, i]] for i in range(period))
            brake = sum(bool(events[cases["brake", policy, period, i]]) for i in range(period))
            print(f"{policy:9} {period} {misses['pickup']:8}/{period} {misses['cycle']:9}/{period}"
                  f" {extra:13} {max(delays, default='-'):16} {lift:12} {brake:13}")
            if policy in ("ordered", "1.3.17"):
                assert not extra and not lift and not brake and not any(misses.values()) and max(delays) < period


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as d:
        src = Path(d) / "motion.c"
        src.write_text(DRIVER)
        exe = Path(d) / ("motion.exe" if os.name == "nt" else "motion")
        subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-O2", "-I", str(CORE),
                        str(src), str(CORE / "muse_motion_core.c"), "-lm", "-o", str(exe)], check=True)
        run(exe)
