"""Compare Mac result files with the Linux copies, ignoring timing tokens.

Usage: python3 compare.py LINUX_DIR MAC_DIR NAME [NAME...]
A NAME ending in .gz on the Linux side is compared against the Mac file without .gz (gunzipped).
Per file: identical (raw) / identical after timing mask / differs (first differing line, masked) / missing.
Timing tokens masked: a number followed by s or ms, optionally with a /unit (e.g. 0.26s, 14.4s, 0.13 s/sample,
2.44 ms/preview).
"""
import gzip, os, re, sys

T = re.compile(r"\b\d+(?:\.\d+)?(?:s\b| ?m?s/\w+)")


def read(p):
    op = gzip.open if p.endswith(".gz") else open
    with op(p, "rt") as f:
        return f.read().splitlines()


def main():
    lin, mac, names = sys.argv[1], sys.argv[2], sys.argv[3:]
    for n in names:
        lp = os.path.join(lin, n)
        mp = os.path.join(mac, n[:-3] if n.endswith(".gz") else n)
        if not os.path.exists(lp) or not os.path.exists(mp):
            print(f"{n}\tMISSING linux={os.path.exists(lp)} mac={os.path.exists(mp)}")
            continue
        a, b = read(lp), read(mp)
        if a == b:
            print(f"{n}\tidentical\t{len(a)} lines")
            continue
        ma, mb = [T.sub("<T>", x) for x in a], [T.sub("<T>", x) for x in b]
        raw = sum(x != y for x, y in zip(a, b)) + abs(len(a) - len(b))
        if ma == mb:
            print(f"{n}\tidentical (timing masked)\t{len(a)} lines, {raw} differ only in timing")
            continue
        for i, (x, y) in enumerate(zip(ma, mb)):
            if x != y:
                print(f"{n}\tDIFFERS\tline {i+1}\n  linux: {x[:300]}\n  mac:   {y[:300]}")
                break
        else:
            print(f"{n}\tDIFFERS\tlength linux {len(a)} mac {len(b)}")


main()
