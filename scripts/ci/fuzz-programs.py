#!/usr/bin/env python3
"""fuzz-programs.py — generate hostile Indent programs and look for crashes.

The 2.5.1-exp1 release was twenty bugs found by one user running randomly
generated programs through 2.5.0. This is that, in the gate: a generator that
emits syntactically valid but semantically hostile Indent, run under a wall
clock, looking for the failures a program should never cause — a Rust panic, an
abort, a segfault, a stack overflow, an allocation failure, or a hang.

A clean Indent error is a *pass*. `1 / 0`, an out-of-range index and an unknown
identifier are the language working as designed. What fails the run is the
process dying in a way `do` / `catch` cannot see.

Usage:
  python3 scripts/ci/fuzz-programs.py                  # 200 programs, seed 1
  python3 scripts/ci/fuzz-programs.py --count 2000 --seed 7
  python3 scripts/ci/fuzz-programs.py --keep /tmp/fuzz # save every program
  python3 scripts/ci/fuzz-programs.py --divergence     # also compare VM vs tree-walker
  python3 scripts/ci/fuzz-programs.py --list           # show the families
"""

import argparse
import os
import random
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DEFAULT_BIN = REPO / "indent-native" / "target" / "release" / "indent"

# Exit codes that mean the process died rather than reported an error.
CRASH_EXITS = {
    101: "Rust panic",
    134: "SIGABRT",
    136: "SIGFPE",
    137: "SIGKILL",
    139: "SIGSEGV",
}

# Text that means the same thing even when the exit code is not one of the above.
CRASH_MARKERS = (
    "panicked at",
    "fatal runtime error",
    "stack overflow",
    "memory allocation of",
    "attempt to subtract with overflow",
    "attempt to add with overflow",
    "attempt to multiply with overflow",
    "attempt to divide with overflow",
    "index out of bounds",
    "called `Option::unwrap()`",
    "called `Result::unwrap()`",
    "RUST_BACKTRACE",
)


def first_line(text):
    for line in text.splitlines():
        line = line.strip()
        if line:
            return line[:200]
    return ""


# --------------------------------------------------------------------------
# Generator families
#
# Each returns a complete program. The point is not to be random for its own
# sake: every family is a shape that has already broken the interpreter once,
# or that sits next to one that has.
# --------------------------------------------------------------------------


def fam_deep_brackets(rng):
    n = rng.choice([100, 1000, 5000, 20000])
    kind = rng.choice(["list", "paren", "dict"])
    if kind == "list":
        return "say " + "[" * n + "1" + "]" * n + "\n"
    if kind == "paren":
        return "say " + "(" * n + "1" + ")" * n + "\n"
    return "say " + '{"a": ' * n + "1" + "}" * n + "\n"


def fam_deep_binary(rng):
    n = rng.choice([1000, 20000, 50000])
    op = rng.choice(["+", "-", "*"])
    return "say " + (" %s " % op).join(["1"] * n) + "\n"


def fam_deep_unary(rng):
    n = rng.choice([1000, 20000])
    return "say " + "-" * n + "1\n"


def fam_huge_int(rng):
    big = rng.choice(["9223372036854775807", "-9223372036854775808", "9223372036854775808"])
    op = rng.choice(["+ 1", "* 2", "/ -1", "% -1", "- 1"])
    return "var x = %s\nsay x %s\n" % (big, op)


def fam_huge_string(rng):
    n = rng.choice([1000000, 900000000000])
    kind = rng.choice(["repeat_str", "mul", "join"])
    if kind == "repeat_str":
        return 'say repeat_str("a", %d)\n' % n
    if kind == "mul":
        return 'say "a" * %d\n' % n
    return 'say join(["a", "b"], "x" * %d)\n' % n


def fam_mixed_sort(rng):
    pool = ["1", '"a"', "true", "[1]", '{"k": 1}', "1.5", "empty"]
    items = rng.sample(pool, k=rng.randint(2, len(pool)))
    return "say sort([%s])\n" % ", ".join(items)


def fam_empty_builtins(rng):
    calls = [
        "permutations()",
        "combinations([1])",
        "combinations()",
        "accumulate()",
        "cycle([1])",
        "cycle()",
        "permutations([1], 2)",
        "repeat_item()",
        "chunk([1, 2], 0)",
        "flatten(1)",
    ]
    return "say %s\n" % rng.choice(calls)


def fam_recursion(rng):
    kind = rng.choice(["direct", "repeat", "mutual"])
    if kind == "direct":
        return (
            "fun down n\n"
            "    if n <= 0 then give 0\n"
            "    give down(n - 1) + 1\n"
            "say down(100000)\n"
        )
    if kind == "repeat":
        return (
            "fun f n\n"
            "    repeat 1\n"
            "        give f(n + 1)\n"
            "say f(0)\n"
        )
    return (
        "fun a n\n"
        "    give b(n + 1)\n"
        "fun b n\n"
        "    give a(n + 1)\n"
        "say a(0)\n"
    )


def fam_deep_container(rng):
    n = rng.choice([1000, 100000, 300000])
    return "var l = [1]\nrepeat %d\n    l = [l]\nsay len(l)\n" % n


def fam_string_ops(rng):
    kind = rng.choice(["zfill", "interpolate", "split", "replace"])
    if kind == "zfill":
        return 'say str_zfill("12345", 3)\n'
    if kind == "interpolate":
        return 'say interpolate("%s")\n' % ("{" * rng.choice([1000, 1000000]))
    if kind == "split":
        return 'say split("a,b,c", ",")\n'
    return 'say replace("aaa", "a", "bb")\n'


def fam_math_ops(rng):
    calls = [
        "math_factorial(9223372036854775807)",
        "math_factorial(21)",
        "div_int(-9223372036854775808, -1)",
        "mod_int(-9223372036854775808, -1)",
        "random_int(-9223372036854775808, 9223372036854775807)",
    ]
    return "say %s\n" % rng.choice(calls)


def fam_time_ops(rng):
    t = rng.choice([-86400, -1, 0, 9223372036854775807])
    return 'say time_format(%d, "%%Y-%%m-%%d")\n' % t


def fam_set_ops(rng):
    n = rng.choice([1000, 20000])
    return (
        "var a = group([i for i in range(%d)])\n"
        "var b = group([i for i in range(%d)])\n"
        "say a == b\n" % (n, n)
    )


def fam_class_ops(rng):
    return (
        "class Point\n"
        "    var x int\n"
        "    var y int\n"
        "    fun to_string\n"
        '        give "Point"\n'
        "    fun add other\n"
        "        give x + other.x\n"
        "var p = Point(1, 2)\n"
        "say p.to_string()\n"
    )


def fam_generator_ops(rng):
    return (
        "fun gen\n"
        "    yield 1\n"
        "    yield 2\n"
        "var g = gen()\n"
        "say to_list(g)\n"
    )


def fam_control_flow(rng):
    return (
        "var x = 5\n"
        "match x\n"
        "    case 1\n"
        '        say "one"\n'
        "    case 5\n"
        '        say "five"\n'
        "    otherwise\n"
        '        say "other"\n'
    )


def fam_conversion(rng):
    val = rng.choice(['"abc"', '"999999999999999999999999"', "[1, 2]", '{"a": 1}', "empty"])
    ty = rng.choice(["int", "float", "string", "boolean", "list", "group", "dict"])
    return "var x = %s\nset x %s\nsay x\n" % (val, ty)


def fam_index_ops(rng):
    idx = rng.choice(["0", "-1", "10", "1000000", "-1000000"])
    return "var l = [1, 2, 3]\nsay l[%s]\n" % idx


def fam_dict_ops(rng):
    key = rng.choice(['"a"', '"missing"', "1", "true"])
    return 'var d = {"a": 1}\nsay d[%s]\n' % key


def fam_lambda_ops(rng):
    return "var f = fn(x): x * 2\nsay f(5)\n"


ATOMS = [
    "0",
    "1",
    "-1",
    "9223372036854775807",
    "1.5",
    "true",
    "false",
    '"a"',
    '""',
    "[1, 2]",
    "[]",
    '{"k": 1}',
    "{}",
    "empty",
]
BINOPS = ["+", "-", "*", "/", "%", "==", "!=", "<", ">", "and", "or"]


def gen_expr(rng, depth):
    if depth <= 0 or rng.random() < 0.3:
        return rng.choice(ATOMS)
    op = rng.choice(BINOPS)
    return "(%s %s %s)" % (gen_expr(rng, depth - 1), op, gen_expr(rng, depth - 1))


def fam_random_expr(rng):
    return "say %s\n" % gen_expr(rng, rng.randint(1, 4))


FAMILIES = [
    fam_deep_brackets,
    fam_deep_binary,
    fam_deep_unary,
    fam_huge_int,
    fam_huge_string,
    fam_mixed_sort,
    fam_empty_builtins,
    fam_recursion,
    fam_deep_container,
    fam_string_ops,
    fam_math_ops,
    fam_time_ops,
    fam_set_ops,
    fam_class_ops,
    fam_generator_ops,
    fam_control_flow,
    fam_conversion,
    fam_index_ops,
    fam_dict_ops,
    fam_lambda_ops,
    fam_random_expr,
]


def fam_compose(rng):
    """Two to four families stitched together, so their state can interact."""
    picks = rng.sample(FAMILIES, k=rng.randint(2, 4))
    return "".join(f(rng) for f in picks)


ALL_FAMILIES = FAMILIES + [fam_compose]


def gen_program(rng):
    return rng.choice(ALL_FAMILIES)(rng)


# --------------------------------------------------------------------------
# Runner
# --------------------------------------------------------------------------


def run_one(binary, path, timeout):
    """Return (verdict, detail). verdict is ok | error | crash | hang."""
    try:
        p = subprocess.run(
            [str(binary), str(path)],
            capture_output=True,
            text=True,
            timeout=timeout,
            errors="replace",
        )
    except subprocess.TimeoutExpired:
        return "hang", "no exit within %gs" % timeout
    except OSError as e:
        return "crash", "could not run: %s" % e

    out = (p.stdout or "") + "\n" + (p.stderr or "")

    if p.returncode < 0:
        return "crash", "killed by signal %d: %s" % (-p.returncode, first_line(out))
    if p.returncode in CRASH_EXITS:
        return "crash", "exit %d (%s): %s" % (
            p.returncode,
            CRASH_EXITS[p.returncode],
            first_line(out),
        )
    for marker in CRASH_MARKERS:
        if marker in out:
            return "crash", "marker %r: %s" % (marker, first_line(out))
    if p.returncode == 0:
        return "ok", ""
    return "error", first_line(out)


def run_divergence(binary, path, timeout):
    """Run with the VM on and off and compare stdout + exit code."""
    outs = []
    for vm in ("1", "0"):
        env = dict(os.environ, INDENT_VM=vm)
        try:
            p = subprocess.run(
                [str(binary), str(path)],
                capture_output=True,
                text=True,
                timeout=timeout,
                env=env,
                errors="replace",
            )
        except subprocess.TimeoutExpired:
            return "hang", "VM=%s timed out" % vm
        outs.append((p.returncode, p.stdout or ""))
    if outs[0] != outs[1]:
        return "divergence", "VM=1 rc=%d vs VM=0 rc=%d" % (outs[0][0], outs[1][0])
    return "ok", ""


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--count", type=int, default=200, help="programs to generate (default 200)")
    ap.add_argument("--seed", type=int, default=1, help="RNG seed (default 1)")
    ap.add_argument("--timeout", type=float, default=5.0, help="seconds per program (default 5)")
    ap.add_argument("--binary", default=str(DEFAULT_BIN), help="interpreter to fuzz")
    ap.add_argument("--keep", metavar="DIR", help="save every generated program here")
    ap.add_argument("--divergence", action="store_true", help="also compare VM vs tree-walker")
    ap.add_argument("--list", action="store_true", help="list the families and exit")
    args = ap.parse_args()

    if args.list:
        for f in ALL_FAMILIES:
            print(f.__name__)
        return 0

    binary = Path(args.binary)
    if not binary.is_file():
        print("FAIL: %s not built (cd indent-native && cargo build --release)" % binary)
        return 1

    rng = random.Random(args.seed)
    tmp = Path(tempfile.mkdtemp(prefix="indent-fuzz-"))
    keep = Path(args.keep) if args.keep else None
    if keep:
        keep.mkdir(parents=True, exist_ok=True)

    counts = {"ok": 0, "error": 0, "crash": 0, "hang": 0, "divergence": 0}
    failures = []

    try:
        for i in range(args.count):
            src = gen_program(rng)
            path = tmp / ("fuzz-%04d.idnt" % i)
            path.write_text(src, encoding="utf-8")
            if keep:
                (keep / path.name).write_text(src, encoding="utf-8")

            verdict, detail = run_one(binary, path, args.timeout)
            if args.divergence and verdict in ("ok", "error"):
                dverdict, ddetail = run_divergence(binary, path, args.timeout)
                if dverdict != "ok":
                    verdict, detail = dverdict, ddetail

            counts[verdict] = counts.get(verdict, 0) + 1
            if verdict in ("crash", "hang", "divergence"):
                failures.append((i, verdict, detail, src))
                print("  %s #%d: %s" % (verdict.upper(), i, detail))
                print("    program: %s" % path.name)
                if keep:
                    print("    saved:   %s" % (keep / path.name))

            if (i + 1) % 50 == 0:
                print("  ... %d/%d" % (i + 1, args.count))
    finally:
        if not keep:
            shutil.rmtree(tmp, ignore_errors=True)

    print()
    print(
        "fuzz: %d programs, %d crashes, %d hangs, %d divergences, %d clean errors, %d ok"
        % (
            args.count,
            counts["crash"],
            counts["hang"],
            counts["divergence"],
            counts["error"],
            counts["ok"],
        )
    )
    if failures:
        print("seed %d — reproduce with: python3 scripts/ci/fuzz-programs.py --seed %d --count %d"
              % (args.seed, args.seed, args.count))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
