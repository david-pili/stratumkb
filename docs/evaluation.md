# Evaluate a knowledge-tool change

Compare two fresh agent sessions on the same task. Freeze both starting checkouts before either run. Keep the task prompt, settings, and available tools the same across arms. Develop the candidate using separate examples so it starts with the same evidence as the baseline.

From the StratumKB checkout, create the synthetic demo and prepare the baseline. Use a new controller directory for each comparison.

```sh
python3 tools/context_demo.py ./demo
python3 tools/context_snapshot.py freeze ./demo/snapshot \
  --knowledge ./demo/knowledge --source ./demo/source
python3 tools/context_snapshot.py prepare ./demo/snapshot ./demo/baseline
python3 tools/context_snapshot.py verify ./demo/baseline
```

Use `--knowledge-ref` and `--source-ref` to pin specific commits. For local inputs needed by a task, freeze each ignored original explicitly with `--include-knowledge` or `--include-source`. Generated text indexes are built separately in each arm.

For a knowledge-only project, omit `--source` when freezing. The snapshot and prepared trial contain only `workspace/knowledge/`; preparation builds and checks the index without an external source environment variable. `--include-source` requires a source checkout.

Prepare the candidate from the same snapshot with `--patch PATH` and one `--allow-change PATH` per reviewed feature file. Candidate paths are relative to the knowledge checkout. For example, a patch that changes only retrieval code uses `--allow-change tools/context_index.py`. Verify the candidate and compare both manifests before launch.

Copy only the selected arm's `workspace/` into an isolated environment with a fresh agent profile. Set `STRATUMKB_SOURCE_ROOT` to the trial source checkout and keep the controller, logs, private grading materials, and other arm outside the agent's visible filesystem. Allow each arm to write its own findings in its trial workspace. Keep exports outside the other arm and candidate development until after both runs.

## Compare the logs

- Record the model, runner, settings, timestamps, tool log, patch or answer, and test results. Start with whether the arms achieved comparable outcomes.
- Compare reported input, cached input, and output tokens. Identify cumulative versus per-request fields. Report peak context only where recorded and label estimates. Keep missing telemetry distinct from zero.
- Compare time to first useful evidence and total elapsed time. Count retrieval, direct reads, editing, and validation separately. Record visible output bytes, truncation, repeated reads, and any compactions.
- Identify where the candidate changed an agent decision. Treat a single pair as evidence about that task and those settings. Review trial-generated knowledge for publication only after the comparison.
