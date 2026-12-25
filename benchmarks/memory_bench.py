#!/usr/bin/env python3
"""Memory benchmark for Indent: peak RSS and RSS after execution.

Each sample runs in its own fresh Python process so `ru_maxrss` is a clean
high-water mark for that one child. `ru_maxrss` is a high-water mark, so it
cannot show memory *released* — for that we read the child's own RSS from
`/proc/<pid>/status` while it is alive, which is what the "after" column is.

Usage:
    python3 benchmarks/memory_bench.py [binary] [reps]

Workloads:
    empty            — baseline process footprint
    calls            — 200k calls to a 2-arg function
    deep_calls       — a valid deep call stack (recursion to depth 400)
    big_frame        — a function with 200 locals, called repeatedly
    big_list         — build and release a 1M-element list
    big_dict         — build and release a 100k-key dict
    expr_cache       — generate 5k distinct expressions at runtime
    repeat_program   — run the same program 20 times in one process
"""
import os
import subprocess
import sys
import textwrap

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_BIN = os.path.join(ROOT, "indent-native/target/release/indent")

WORKLOADS = {
    "empty": 'say "hi"\n',
    "calls": textwrap.dedent("""
        fun two a b
            give a + b
        var acc int = 0
        repeat 200000
            acc is two 1 2
        say acc
    """),
    "deep_calls": textwrap.dedent("""
        fun down n
            if n <= 0
                give 0
            give 1 + down(n - 1)
        say down(400)
    """),
    "big_frame": textwrap.dedent("""
        fun wide
            var a0 int = 0
            var a1 int = 1
            var a2 int = 2
            var a3 int = 3
            var a4 int = 4
            var a5 int = 5
            var a6 int = 6
            var a7 int = 7
            var a8 int = 8
            var a9 int = 9
            var a10 int = 10
            var a11 int = 11
            var a12 int = 12
            var a13 int = 13
            var a14 int = 14
            var a15 int = 15
            var a16 int = 16
            var a17 int = 17
            var a18 int = 18
            var a19 int = 19
            var a20 int = 20
            var a21 int = 21
            var a22 int = 22
            var a23 int = 23
            var a24 int = 24
            var a25 int = 25
            var a26 int = 26
            var a27 int = 27
            var a28 int = 28
            var a29 int = 29
            var a30 int = 30
            var a31 int = 31
            var a32 int = 32
            var a33 int = 33
            var a34 int = 34
            var a35 int = 35
            var a36 int = 36
            var a37 int = 37
            var a38 int = 38
            var a39 int = 39
            var a40 int = 40
            var a41 int = 41
            var a42 int = 42
            var a43 int = 43
            var a44 int = 44
            var a45 int = 45
            var a46 int = 46
            var a47 int = 47
            var a48 int = 48
            var a49 int = 49
            var a50 int = 50
            var a51 int = 51
            var a52 int = 52
            var a53 int = 53
            var a54 int = 54
            var a55 int = 55
            var a56 int = 56
            var a57 int = 57
            var a58 int = 58
            var a59 int = 59
            var a60 int = 60
            var a61 int = 61
            var a62 int = 62
            var a63 int = 63
            var a64 int = 64
            var a65 int = 65
            var a66 int = 66
            var a67 int = 67
            var a68 int = 68
            var a69 int = 69
            var a70 int = 70
            var a71 int = 71
            var a72 int = 72
            var a73 int = 73
            var a74 int = 74
            var a75 int = 75
            var a76 int = 76
            var a77 int = 77
            var a78 int = 78
            var a79 int = 79
            var a80 int = 80
            var a81 int = 81
            var a82 int = 82
            var a83 int = 83
            var a84 int = 84
            var a85 int = 85
            var a86 int = 86
            var a87 int = 87
            var a88 int = 88
            var a89 int = 89
            var a90 int = 90
            var a91 int = 91
            var a92 int = 92
            var a93 int = 93
            var a94 int = 94
            var a95 int = 95
            var a96 int = 96
            var a97 int = 97
            var a98 int = 98
            var a99 int = 99
            var a100 int = 100
            var a101 int = 101
            var a102 int = 102
            var a103 int = 103
            var a104 int = 104
            var a105 int = 105
            var a106 int = 106
            var a107 int = 107
            var a108 int = 108
            var a109 int = 109
            var a110 int = 110
            var a111 int = 111
            var a112 int = 112
            var a113 int = 113
            var a114 int = 114
            var a115 int = 115
            var a116 int = 116
            var a117 int = 117
            var a118 int = 118
            var a119 int = 119
            var a120 int = 120
            var a121 int = 121
            var a122 int = 122
            var a123 int = 123
            var a124 int = 124
            var a125 int = 125
            var a126 int = 126
            var a127 int = 127
            var a128 int = 128
            var a129 int = 129
            var a130 int = 130
            var a131 int = 131
            var a132 int = 132
            var a133 int = 133
            var a134 int = 134
            var a135 int = 135
            var a136 int = 136
            var a137 int = 137
            var a138 int = 138
            var a139 int = 139
            var a140 int = 140
            var a141 int = 141
            var a142 int = 142
            var a143 int = 143
            var a144 int = 144
            var a145 int = 145
            var a146 int = 146
            var a147 int = 147
            var a148 int = 148
            var a149 int = 149
            var a150 int = 150
            var a151 int = 151
            var a152 int = 152
            var a153 int = 153
            var a154 int = 154
            var a155 int = 155
            var a156 int = 156
            var a157 int = 157
            var a158 int = 158
            var a159 int = 159
            var a160 int = 160
            var a161 int = 161
            var a162 int = 162
            var a163 int = 163
            var a164 int = 164
            var a165 int = 165
            var a166 int = 166
            var a167 int = 167
            var a168 int = 168
            var a169 int = 169
            var a170 int = 170
            var a171 int = 171
            var a172 int = 172
            var a173 int = 173
            var a174 int = 174
            var a175 int = 175
            var a176 int = 176
            var a177 int = 177
            var a178 int = 178
            var a179 int = 179
            var a180 int = 180
            var a181 int = 181
            var a182 int = 182
            var a183 int = 183
            var a184 int = 184
            var a185 int = 185
            var a186 int = 186
            var a187 int = 187
            var a188 int = 188
            var a189 int = 189
            var a190 int = 190
            var a191 int = 191
            var a192 int = 192
            var a193 int = 193
            var a194 int = 194
            var a195 int = 195
            var a196 int = 196
            var a197 int = 197
            var a198 int = 198
            var a199 int = 199
            give a0 + a199
        var total int = 0
        repeat 2000
            total is total + wide()
        say total
    """),
    "big_list": textwrap.dedent("""
        var xs dynamic = []
        var i int = 0
        repeat 1000000
            xs is append xs i
            i is i + 1
        say len(xs)
        xs is []
        say len(xs)
    """),
    "big_dict": textwrap.dedent("""
        var d dynamic = {}
        var i int = 0
        repeat 100000
            d[string(i)] is i
            i is i + 1
        say len(d)
        d is {}
        say len(d)
    """),
    "expr_cache": None,  # generated below: many distinct expressions
    "repeat_program": textwrap.dedent("""
        fun work n
            var s int = 0
            repeat n
                s is s + 1
            give s
        var total int = 0
        repeat 20
            total is total + work(10000)
        say total
    """),
}


def expr_cache_source(n=5000):
    """A program with `n` distinct expressions, to fill the expression cache."""
    lines = ["var total int = 0"]
    for i in range(n):
        lines.append(f"total is total + {i} * 2 + 1")
    lines.append("say total")
    return "\n".join(lines) + "\n"

MEASURE = textwrap.dedent("""
    import os, resource, subprocess, sys, time
    binary, path = sys.argv[1], sys.argv[2]
    t0 = time.perf_counter()
    p = subprocess.Popen([binary, path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    peak = 0
    while p.poll() is None:
        try:
            with open("/proc/%d/status" % p.pid) as f:
                for line in f:
                    if line.startswith("VmRSS:"):
                        peak = max(peak, int(line.split()[1]))
                        break
        except OSError:
            pass
        time.sleep(0.002)
    rc = p.wait()
    dt = time.perf_counter() - t0
    if rc != 0:
        sys.exit("failed: %s %s" % (binary, path))
    print(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss, peak, dt)
""")


def measure(binary, path, reps=3):
    best = None
    for _ in range(reps):
        out = subprocess.run([sys.executable, "-c", MEASURE, binary, path],
                             capture_output=True, text=True)
        if out.returncode != 0:
            sys.exit(out.stderr.strip())
        rss, peak, dt = out.stdout.split()
        row = (int(rss), int(peak), float(dt))
        best = row if best is None else (
            min(best[0], row[0]), min(best[1], row[1]), min(best[2], row[2]))
    return best


def main():
    binary = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_BIN
    reps = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    work = "/tmp/indent_mem_bench"
    os.makedirs(work, exist_ok=True)

    print(f"binary: {binary}")
    print(f"reps:   {reps} (best of)")
    print()
    print(f"{'workload':<16} {'peak RSS MB':>12} {'sampled MB':>11} {'wall s':>8}")
    print("-" * 52)
    for name, src in WORKLOADS.items():
        path = os.path.join(work, name + ".idnt")
        if src is None:
            src = expr_cache_source()
        with open(path, "w") as f:
            f.write(src)
        rss, peak, dt = measure(binary, path, reps)
        print(f"{name:<16} {rss/1024:>12.1f} {peak/1024:>11.1f} {dt:>8.3f}")


if __name__ == "__main__":
    main()
