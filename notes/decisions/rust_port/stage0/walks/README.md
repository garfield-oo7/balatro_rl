# Stage 0 walk tapes and moved dumps

`tapes/w<seed>.jsonl.gz`: the 43 converter walks (seeds 700101-700143, non-panel), one line per step `{t, action, snap}`
with `snap` = `convert.py`'s snapshot of the 42404f6 state before the action. Every Stage 0 Python-side script replays
these tapes on 42404f6 (most read the uncompressed copies in `/tmp/jru/wb/`; `gunzip -k` them there to rerun).

Regenerate (deterministic; checked on 700110: the regenerated tape equals the stored one with sort ids compared by rank,
which is all that is read; absolute ids differ only through 42404f6's process-global counter):

```bash
cd notes/decisions/rust_port/stage0
mkdir -p /tmp/jru/wb && OMP_NUM_THREADS=1 ./walk_batch.sh 700101 700143 /tmp/jru/wb
```

Aggregates kept here: `agg_700101_700143.txt` (walk_agg.py), `summaries_700101_700143.txt`, `native_first_diff_*.txt`.

Large per-play dumps were moved out of git to `/tmp/jru/{ii_out,vii_out,vi_out,x_out}` and the (i)/(iii)/(iv) dumps live
in `/tmp/jru/*.jsonl`; each regenerates from these tapes with the commands in its item's report.
