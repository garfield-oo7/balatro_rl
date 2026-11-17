# The retired Python engine (removed 17 Nov 2026, owner's go)

All current work runs on the Rust engine. The Python-engine setups were removed: Mac `.balatro/` (jackdaw ca0c061)
and `~/jru/venvs/py-42404f6`; Linux `~/.cache/jdvenvs/py-42404f6`, `py-ca0c061` and `~/personal_projects/balatro_rl/.balatro` (42404f6). The Linux
page server (`balatro-site.service`, site/ on 127.0.0.1:8090, tailnet http :8080) ran on that `.balatro`; it now runs
on `/usr/bin/python3` (unit backup `balatro-site.service.bak-2026-11-17`), checked HTTP 200 locally and on the tailnet.
Results from that era stay in git (`data/jackdaw_42404f6/`, `data/jackdaw_ca0c061/`, the notebook).

Saved so a setup can be rebuilt to re-check an old result:
- Exact package lists: `mac_dot_balatro_ca0c061.txt`, `mac_jru_venvs_py-42404f6.txt`, `linux_freezes.txt`.
- The engine's installed source for both commits: `archive/python_engine/jackdaw_py_{42404f6,ca0c061}.tar.gz`
  (sha256 in `jackdaw_py_source.sha256`), also on Linux `~/balatro_backup/from_mac/python_engine/`.

Rebuild (the git pin works while the upstream repository exists; otherwise unpack the tarball into site-packages):

```bash
uv venv .balatro --python 3.13
uv pip install --python .balatro/bin/python -r notes/decisions/disk/python_engine/mac_jru_venvs_py-42404f6.txt
```

17 test files that import the Python engine now skip with a reason pointing here. `tests/test_rs_*` comparisons
that need the 42404f6 setup skip when it is absent (`tests/conftest.py`); rebuild it to run them.
