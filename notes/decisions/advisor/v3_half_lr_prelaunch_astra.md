# Half-rate pre-launch review at f57cc0c8

**Two blockers affect stopped and resumed copies.**

1. **Recipes and Metal learning rate**. No blocker.

2. **Restart after a crash**. [check.py:44](../v3/half_lr/check.py#L44) rejects the `recoveries` list that [train_ppo_baseline.py:1903](../../../scripts/train_ppo_baseline.py#L1903) adds on every valid resume. Both panels then remain blocked. [readout.py:45](../v3/half_lr/readout.py#L45) also ignores the separate [resume log](../../campaign_protocol.md#L51). After a crash at 195M it would score the abandoned 190M–195M rows. Validate recovery settings separately and splice logs at each checkpoint, discarding superseded rows.

3. **Verdict after a stop**. [launch.sh:89](../v3/half_lr/launch.sh#L89) still requests the stopped copy's missing `final.zip`. [panel_valid.py:65](../../../scripts/panel_valid.py#L65) rejects a checkpoint in its place. Even with manual scoring, [readout.py:22](../v3/half_lr/readout.py#L22) raises on a 100M stop and uses only 5M at a 195M stop. Specify and validate the last checkpoint for stopped copies, use their last 10M logged steps, and freeze the outcome if no checkpoint or training rows exist.

4. **Stop rules**. No blocker in the thresholds. [watch.py:72–76](../v3/half_lr/watch.py#L72-L76) keeps reporting old errors or silent logs after recovery or a stop, so monitoring exits while other copies train. Use the spliced history for thresholds and check errors and silence only on active logs.

5. **Three copies per recipe on each side**. No blocker.
