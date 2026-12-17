"""Replace every subprocess environment dump ('env': {...}) in the clean-up pytest logs with a placeholder."""
import glob, re
pat = re.compile(r"'env': \{.*?(\}|$)", re.M)
for f in glob.glob("notes/decisions/disk/main_cleanup/*.txt"):
    t = open(f, encoding="utf-8", errors="surrogateescape").read()
    n = pat.sub("'env': {<environment removed>}", t)
    if n != t:
        open(f, "w", encoding="utf-8", errors="surrogateescape").write(n)
