# Rollout safety and exact replay against 9c6f40b4

VERDICT: BLOCKERS

1. **Dangling slab pointers.** `native/crates/balatro_native/src/py_vec.rs:290-292,326-342,852-864` drops the buffer exports and keeps only Python objects. I bound a valid `bytearray` mask, extended it, and confirmed its address changed while the binding was live. The next write at line 427 would use the old address. Keep each validated buffer export alive until the last writer finishes and the binding drops.

2. **Concurrent writes to the same binding.** `native/crates/balatro_native/src/py_vec.rs:912-927,952-975,1022-1067` checks for pending work on the vector alone. Two equal-sized vectors can start overlapping ranges on one binding. Both write the same rewards, dones and mutable row slices without synchronization. Give the binding an exclusive writer guard covering copy, synchronous step and asynchronous step through completion, including unwind. Reject overlapping destination storage.

3. **Concurrent AMX submissions race.** `scripts/v3_amx.cpp:85-99,139-143,207-217` shares one pool across actors. `ctypes.CDLL` at `scripts/v3_amx.py:141` releases the GIL. Two Python threads calling separate actors in one process can overwrite the job function, stack context, generation and task counter while workers use them. Serialize submissions through worker drain with a separate mutex, or use one pool per caller.

4. **An interrupt can race a Rust writer.** `scripts/v3_buffer.py:856-870,878-895,1018-1024` catches only `Exception` around inference. A `KeyboardInterrupt` during the other half's forward pass skips the join. The outer cleanup copies `raw_rewards_buf` at line 795 while Rust can still write it, and the vector stays pending. Protect each launch with unconditional cleanup that drains any pending job before reading shared buffers, preserving the original exception.

5. **Stale shop rows after a temporary mask override.** `scripts/v3_buffer.py:716-718,827-837,1078` reuses the binding after Python has written shop data into slots Rust marked clean. A later shorter shop leaves old references past its last action at `native/crates/balatro_native/src/py_vec.rs:421-424`. The critic includes those extra rows. I reproduced a stale reference after a Python write and verified that `mark_all_dirty()` clears it. Invalidate the binding before any legacy collection writes, including an entire rollout with an override.

6. **Truncation changes the stored reward.** `scripts/v3_buffer.py:987` converts the terminal value to Python float before discounting. With a zero reward, gamma 0.99 and a float32 terminal value of 0.7, I got 0.69299996 versus 0.693 at line 1076, one float32 step apart. Use the same tensor multiplication and addition as the legacy path.

7. **Normalization diverges outside the tested batch size.** `scripts/v3_amx.cpp:1525-1543,1581-1586` uses a different reduction order from NumPy. With five environments, fresh statistics and rewards `[0,0,0,1,0]`, the cached library produced variance 0.16001759963200773 versus SB3's 0.1600175996320077. The difference enters the resume bundle. Match NumPy's reduction order or use the SB3 update outside verified sizes. Eight environments matched in my check.

8. **Crash records misidentify the failed environment.** `scripts/v3_buffer.py:874,900,927` calls `native_pre` after stepping failed. For a refusal in the second half, the already advanced first half compares equal to itself. `scripts/crash_capture.py:119-126,148` then reports index 0 and records post-step state as pre-step evidence. Snapshot counters and wrapper state before each launch, restrict candidates to the attempted range, and pass that snapshot on failure.
