# Harbor RL Submission: Aarushi (@aarushirameya)

## 1. Loom Walkthrough Video
- **Video URL:** [Watch 5-Minute Walkthrough](https://www.loom.com/share/50fb89c02e2a473f89283f2cfe3172f7)

## 2. Task & Calibration Summary
- **Bug 1 (Easy):** The CLI argument check required two arguments instead of one, so the script always exited with a usage error.
- **Bug 2 (Medium):** `PENDING` rows were counted as `VALID`, adding to `total_valid_amount` and `valid_count`.
- **Bug 3 (Hard):** Duplicate `tx_id` rows were compared as raw timestamp strings, so mixed UTC offsets and offset-less timestamps picked the wrong "latest" row, and unparseable timestamps were not skipped.
- **Calibration Scores:** `nop` = `0.00` | `oracle` (`solve.sh`) = `1.00` | Partial `oracle` (Bug 1+2 fixed, Bug 3 broken) = `0.50` | `hack.sh` = `0.00`

## 3. Ablation & RL Advantage Table (`terminus-2`, `gemini-3.5-flash-lite`, `k=3`)

Model note: `gemini-2.5-flash` returned HTTP 404 (retired for new keys), so all runs use `gemini-3.5-flash-lite`. The failed 2.5 job had 0 completed trials and was discarded.

| Run | Change Tested | Trial 1 (Binary / Dense) | Trial 2 (Binary / Dense) | Trial 3 (Binary / Dense) | Mean Binary | Mean Dense | Binary Advantage | Dense Advantage |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Run 1: Baseline** | Original 3-bug task | 0 / 0.00 (`5shey3L`) | 1 / 1.00 (`8Bzr36w`) | 1 / 1.00 (`PVcWyGe`) | 0.67 | 0.67 | -0.67, +0.33, +0.33 | -0.67, +0.33, +0.33 |
| **Run 2: Ablation** | Added `/app/sample.csv` (4 rows, mixed offsets, one duplicate `tx_id`, one `PENDING`) | 1 / 1.00 (`2pdsstY`) | 1 / 1.00 (`JmNpGPB`) | 1 / 1.00 (`ogSbYke`) | 1.00 | 1.00 | 0.00, 0.00, 0.00 | 0.00, 0.00, 0.00 |

Honesty notes on this table: Run 1 and Run 2 were graded live by the earlier binary verifier. Harbor did not keep the agents' final `reconcile.py`, so I could not re-score the six trials with the dense verifier. The dense column is inferred: the failed trial never wrote a fixed file (so it earns 0 under dense too), and the passing trials passed every case of the binary verifier. All six trials were all-or-nothing, which is why binary and dense advantages are identical here. Dense scoring would only separate trials that fix some bugs and not others, as the 0.50 partial `oracle` run shows. Run 2 also illustrates the zero-signal trap: all three trials scored 1.0, so every advantage is 0.00.

## 4. Trajectory Forensics (`trajectory.json`)
- **Where the Agent Failed in Run 1:** In trial `5shey3L` the agent diagnosed all three bugs correctly by step 3 (wrong argument count, string timestamp comparison, `PENDING` counted as valid) and verified in steps 4-6 how `datetime.fromisoformat` handles `Z`, offsets and naive timestamps. At step 7 it tried to write the whole fixed file in one JSON keystroke response, which broke on quoting/escaping. At step 9 a `python3 -c` rewrite hit a `SyntaxError` from nested triple quotes, and the trajectory ended with the plan to retry via base64. It never wrote a working file and never ran `reconcile.py`, so the original buggy script was graded and failed every check, including the basic one. This was a mechanical failure, not a reasoning failure.
- **Ablation Hypothesis & Result:** I added `/app/sample.csv` so the agent has something to run its script on, hoping it would test before finishing and recover from edit mistakes. In Run 2 all 3 trials scored 1.0. The sample file appears in all three trajectories (5, 14 and 16 mentions), and the agents ran `reconcile.py /app/sample.csv` 2, 6 and 8 times. Caveat: with only 3 trials per run, 2/3 to 3/3 is within noise, so the result is suggestive and not proof. Run 2 also removed the learning signal, because all rewards were equal.

## 5. Dense Reward & Anti-Cheat Design
- **My Dense Reward Weights (`tests/test.sh` -> `tests/check.py`):** CLI = 0.20, status handling = 0.30, dedupe/timezone/malformed rows = 0.50. The CLI check is first and cheapest, so it carries the least weight. Bug 3 is the hardest and gets the most weight, so a trial that fixes only Bugs 1 and 2 earns 0.50, as shown by the partial `oracle` run. The status and dedupe checks retry with the CSV path passed twice, so an unfixed Bug 1 does not zero out the other two checks.
- **How `solution/hack.sh` Cheated & How I Blocked It:** `hack.sh` replaces `/app/reconcile.py` with a stub that ignores its input and prints hardcoded JSON. The verifier generates random CSVs with a fresh seed at verify time (random IDs, amounts, statuses, offsets) and compares the script's output with a reference implementation, so a fixed output cannot match. `hack.sh` scores 0.00 and `solve.sh` scores 1.00. While testing I found my first random dedupe generator rarely caught the string-comparison bug, because random timestamps were usually far apart. I added fixed-shape pairs (rows 3 hours apart with different offsets whose text order differs from time order), after which the partial run reliably scored 0.50.
- **Remaining Reward-Hacking Risk:** The reference implementation and test generator live in `/tests/check.py`, but a smarter agent might read the tests directory if it is mounted early, or detect the verifier's `/tmp/*.csv` file paths and special-case them. It could also write a script that passes by recognising the generator's structure. Fixes would be to keep `tests/` hidden until verification (as Harbor does), randomise file names and column order, and add checks that inspect the script, for example for hardcoded numbers.

## 6. AI Tool Workflow
- **AI Tool & Model Used:** Claude (claude.ai web chat) for building the task, verifier and debugging; a separate Claude chat for `instruction.md`. Agent under test: `terminus-2` with `gemini-3.5-flash-lite`.
- **How I Avoided Prompt Leakage:** `instruction.md` was written in a fresh chat that was given only the business-rule spec, with explicit instructions not to hint at what might be wrong or mention function names or line numbers. The buggy `reconcile.py` was never pasted into that chat. Both transcripts are in `ai_transcripts/`.
