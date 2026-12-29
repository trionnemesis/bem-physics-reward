# BEM Physics Reward

[繁體中文](README.md) · **English**

**Can a cracked plate lose 20% of its mass and still retain 95% of its crack initiation load? Can a small language model learn to choose a hole size from a fracture mechanics solver’s feedback?**

This repository contains three independent C++17 experiments in two-dimensional linear elastic fracture mechanics. All three use the boundary element method (BEM). Only `reward/` trains a small language model (SLM) component. The other two experiments use numerical features to decide when to refine a mesh.

[**▶ Watch the two-minute film · 20% lighter, 95% of the load?**](https://www.youtube.com/watch?v=JfCDrUHuaWU) · English narration with Traditional Chinese captions

<a href="https://www.youtube.com/watch?v=JfCDrUHuaWU"><img src="docs/bem-video-cover.png" width="560" alt="Watch the research film on YouTube. A cracked plate with a circular hole and two possible crack growth directions."></a>

| Research question | Run from the repository root | What to inspect |
|---|---|---|
| [Crack growth](#crack-growth) · Which increments need a finer mesh? | `make demo` | Turn angle, step length, refinement and tip position over 16 steps |
| [SLM training](#slm-training) · Can solver rewards improve hole selection? | `make slm` | Frozen Qwen, reward training, supervised learning and nearest neighbours |
| [Adaptive hole selection](#adaptive-hole-selection) · Which designs need a second solve? | `make holes` | Decision agreement, constraint violations and fine-mesh counts |

[Quick start](#quick-start) · [Papers and viewers](#papers-and-offline-viewers) · [Independent review and open questions](#independent-review-and-open-questions)

## One plate, two answers

Consider a uniform 200 × 400 mm plate under vertical tension. The origin is at the plate centre. A horizontal crack has its centre at (44, −66) mm and a half-length of 16 mm. A circular hole is centred at (0, 100) mm.

The design must retain at least **95% of the load at which the existing crack starts to grow**, relative to the same cracked plate without a hole. Which of five designs removes the most mass while meeting that constraint?

| Action · mass removed | Load retained, straight growth | Load retained, initial kink allowed | Straight-growth reward |
|---|---:|---:|---:|
| A · 0% | 100.00% | 100.00% | 0 |
| B · 5% | 99.85% | 99.53% | 0.25 |
| C · 10% | 99.33% | **97.48%** | 0.50 |
| D · 15% | 97.96% | 92.70% | 0.75 |
| E · 20% | **95.15%** | 85.04% | 1.00 |

Straight growth favours **E**. Allowing an initial kink under the maximum tangential stress (MTS) criterion favours **C**. The reward-trained model also chose C, earning 0.50 under its straight-growth training objective. Changing the fracture criterion changes the target the model should learn.

[Inspect the fine-mesh calculations for held-out case `44_66_16`](reward/report/example.txt). At 20% mass removal the hole radius is about 71.365 mm. Only 57.27 mm of material remains across the section through the hole centre. The initiation criterion alone cannot establish the load capacity of that section.

## Quick start

Inspect three archived examples with Python 3.10+ and its standard library.

```bash
git clone https://github.com/trionnemesis/bem-physics-reward.git
cd bem-physics-reward
python3 examples/read_cases.py
```

For the C++ experiments, use Linux or WSL2 with Bash, GNU Make, a C++17 compiler and OpenBLAS. On Debian or Ubuntu, install the dependencies and run any target below.

```bash
sudo apt-get update
sudo apt-get install -y git build-essential libopenblas-dev python3

make demo       # Advance the adaptive and reference cracks independently
make paths      # Re-score the archived paths for six policies
make slm        # Refit the five-action head using cached Qwen features
make holes      # Retrain the selector and replay N96 and N192 evaluations
make test       # Check data hashes, run audits and exercise all quick modes
```

These targets run offline on a CPU once the repository and dependencies are present. They require no API key. `make test` uses archived batch solutions. For a fresh batch of BEM solves, see [Reproduction options](#reproduction-options).

## Crack growth

The model assumes plane stress in a homogeneous isotropic elastic plate with Poisson’s ratio 0.30. The crack faces and hole boundary are traction-free. Only the right tip advances. The left tip stays fixed and all previous segments remain in the geometry.

1. At each increment, two coarse BEM solves estimate the signed mode I (opening) and mode II (in-plane sliding) stress intensity factors.
2. Ridge regression corrects the extrapolated tip coefficients. Regression trees estimate the error in the predicted tip displacement increment. High estimated risk or a guard condition triggers refinement on the agent’s own geometry.
3. The MTS criterion sets the local turn angle. A Paris-type law sets the extension length. Each trajectory updates its own geometry, without access to future loads or the reference tip position.

![The upper panel compares tip paths. The lower panel shows the gap at each step. The agent refines at steps 4 and 6.](docs/assets/zigzag.png)

For `Z-732903-0004A`, reversing shear produces the zigzag. At step 4 the tip turns **+35.53°** relative to the previous segment, giving a global heading of **+24.51°**. Refining only at steps 4 and 6 saves **87.50%** of the finest solves on this path. The maximum tip separation is **2.770 µm**.

[Geometry](growth/src/poly.hpp) · [Refinement policy](growth/src/policy.hpp) · [Propagation loop](growth/src/roll.hpp) · [Agent steps](growth/report/blind/agent/steps.csv) · [Reference steps](growth/report/truth/reference/steps.csv)

### How to interpret the 90% target

**H** denotes the finest mesh used in the main experiment. Each path has 16 increments of 20,000 load cycles. At each step, measure the Euclidean distance between the two tips at equal cycle counts. Take the maximum over the 16 distances for each path, then the 95th percentile (P95) across paths.

| Test set | Paths | H solves, agent / reference | H reduction | P95 of maximum tip separation |
|---|---:|---:|---:|---:|
| [Main test](growth/report/eval/agent/summary.csv) | 384 | 309 / 6,144 | **94.97%** | 0.004986 mm |
| [New specimens, unchanged model](growth/report/repeat/eval/agent/summary.csv) | 384 | 393 / 6,144 | **93.60%** | 0.005440 mm |
| [Two-specimen counterexample](growth/report/small/eval/agent/summary.csv) | 6 | 24 / 96 | **75.00%** | 0.004699 mm |

The main test covers 128 unseen synthetic geometries under three load histories each. **70 individual paths missed the 90% savings target.** Across all mesh levels, the solve count rose from 12,288 to 12,906 because the agent performs two coarse solves on every step. A single four-thread timing run fell from 661.62 s to 76.30 s (88.47%). Generating training and calibration examples and fitting the model took another 613.65 s once.

**What did learning contribute?** P95 fell from 30.595 µm with two-mesh extrapolation to 5.170 µm with learned correction alone, then to 4.986 µm with selective refinement. Most of the improvement came from the correction. [Paired bootstrap intervals](growth/report/analysis/bootstrap.csv) leave open whether risk-based scheduling beats random scheduling at the same H budget.

## Adaptive hole selection

In a separate [straight-growth test](adaptive/report/eval/straight/summary.csv), the selector matched exhaustive N96 decisions on all 14,400 cases in sets A–C while cutting N96 solves from 72,000 to 386. N32, N96 and N192 denote successively finer discretisations in the hole experiments.

For case `B-8-95`, the 15% design retained 95.05579% at N32 and 94.9999953% at N96. Compare unrounded values against the threshold. In a targeted sample of 320 borderline cases, [32 decisions changed at N192](adaptive/report/dense/summary.csv). Agreement with N96 therefore leaves discretisation uncertainty near the threshold.

## SLM training

The task is a single decision. Given a plate geometry in an English prompt, select one of five hole sizes. The solver evaluates every action offline, so the trainer can sum over all five actions to maximise expected reward plus an entropy bonus.

- **Model.** Freeze Qwen2.5-0.5B-Instruct and learn a linear correction to the logits of five candidate tokens. Only `5 × (896 + 1) = 4,485` parameters change.
- **Reward.** If the design retains at least 95% of the straight-growth initiation load, divide the percentage points of mass removed by 20. Otherwise assign −1. For example, an admissible 10% reduction earns 0.50.
- **Evaluation.** Train on 840 geometries and validate on 120 using N32. Reserve two sets of 240 geometries each for final N96 scoring. Keep every action, prompt variant and mesh resolution for a geometry in the same split.

| Method on the same 480 held-out cases | Mean reward ↑ | Constraint violations ↓ | Optimal choices ↑ |
|---|---:|---:|---:|
| Frozen Qwen | 0.1953 | 21 | 89 |
| Physics-reward training | 0.4745 | 20 | 226 |
| Supervised training, same head | 0.4859 | 33 | 309 |
| Five nearest neighbours in geometry space | 0.6005 | 0 | 328 |
| Exhaustive N96 reference | 0.6802 | 0 | 480 |

Reward training improved on frozen Qwen. The geometry-only baseline achieved higher mean reward and zero violations on these cases. With a reworded English prompt, the original trained policy chose **no hole in all 480 cases**. Reporting violations alone would hide that loss of utility.

[Scores](reward/report/summary.csv) · [Prompt and language transfer](reward/report/transfer.csv) · [Training code](reward/src/train.cpp) · [Policy and gradients](reward/src/policy.hpp)

### Use the data in another trainer

The [standard-library exporter](reward/tools/export_jsonl.py) provides N32 training and validation records without PyTorch or model weights. Run from the repository root and choose an empty output directory.

```bash
python3 reward/tools/export_jsonl.py --one
python3 reward/tools/export_jsonl.py --check
mkdir -p runs/slm
python3 reward/tools/export_jsonl.py --split train > runs/slm/train.jsonl
python3 reward/tools/export_jsonl.py --split val > runs/slm/val.jsonl
wc -l runs/slm/*.jsonl
```

Expect 840 training rows and 120 validation rows. Apply the model’s chat template to `messages`, append `assistant_prefix` and preserve the leading spaces in `completions`. Keep `retention_n32` and `rewards` out of the prompt. These fields supply the training signal.

## Reproduction options

Use `make integrity` to verify the three archived manifests and `make audit` to run the supplied checks. To go beyond the quick modes, choose the command for the experiment you want to rebuild. Full runs can take considerably longer.

```bash
bash growth/run.sh full      # Regenerate the crack-growth experiment
bash adaptive/run.sh full    # Recompute adaptive hole selection
bash reward/run.sh physics   # Regenerate BEM labels using cached Qwen features
bash reward/run.sh full      # Download model weights and rebuild English features
```

Each study stores inputs in `data/`, C++ sources in `src/` and archived outputs in `report/`. New runs write to `runs/` or `results/` within the study. The repository excludes the original Fortran 90 sources, personal attachments and Qwen weights. See the [model notice](reward/data/NOTICE.txt) and [Qwen licence](reward/data/QWEN-LICENSE.txt).

## Papers and offline viewers

The linked papers, viewers and detailed guides are primarily in Traditional Chinese. Download the HTML files with **Download raw file** or open them locally after cloning. Each viewer embeds the archived data. Run the C++ code to solve new cases.

| Study | Paper | Editable | Costs | Interactive viewer |
|---|---|---|---|---|
| Crack growth | [51-page PDF](growth/thesis/BEM_Path.pdf) | [Word](growth/thesis/BEM_Path.docx) | [Excel](growth/thesis/BEM_Path_Cost.xlsx) | [Paths and errors](growth/thesis/BEM_Path.html) |
| Adaptive refinement | [5-page PDF](adaptive/paper/BEM_Agent.pdf) | [Word](adaptive/paper/BEM_Agent.docx) | [Excel](adaptive/paper/BEM_Agent_Cost.xlsx) | [Mesh decisions](adaptive/view/BEM_Agent.html) |
| Physics rewards | [6-page PDF](reward/paper/BEM_Study.pdf) | [Word](reward/paper/BEM_Study.docx) | [Excel](reward/paper/BEM_Cost.xlsx) | [Hole selection and prompts](reward/view/BEM_Lab.html) |

Detailed guides in Traditional Chinese · [Fracture mechanics](docs/fracture-mechanics.md) · [SLM training](docs/slm-training.md) · [Reproduction and review](docs/review.md)

Study directories · [Crack propagation](growth/README.md) · [Hole selection](adaptive/README.md) · [Language model](reward/README.md)

## Independent review and open questions

The five [research issues](https://github.com/trionnemesis/bem-physics-reward/issues) use the same [pinned research snapshot](https://github.com/trionnemesis/bem-physics-reward/tree/111ed036292bbc6e52a2650a395c01d288b9f649b3f21e9b39e896761e8b1b8a). For an independent review, start with issue 1. Specify the metrics and implement a scorer from the raw CSVs before reading the supplied summaries. Record negative findings, budget overruns and inconclusive comparisons.

| Issue | Research question | Deliverable |
|---|---|---|
| [#1 Independent review](https://github.com/trionnemesis/bem-physics-reward/issues/1) | When does the 90% savings claim hold? | Independent scorer, evidence table and review |
| [#2 Fracture mechanics](https://github.com/trionnemesis/bem-physics-reward/issues/2) | Shorten the cycle increment or refine the mesh first? | C++ controller and cost–error curves at equal cycle counts |
| [#3 Scheduling](https://github.com/trionnemesis/bem-physics-reward/issues/3) | Does risk-based refinement beat fixed and random schedules at equal H budgets? | Paired runs across seeds, including failures and overruns |
| [#4 SLM transfer](https://github.com/trionnemesis/bem-physics-reward/issues/4) | Does reward hold up across wording, languages and geometries? | Grouped splits, leakage checks and per-case predictions |
| [#5 Engineering validation](https://github.com/trionnemesis/bem-physics-reward/issues/5) | When is 20% mass removal compatible with 95% initiation-load retention? | Feasibility map, competing failure modes and physical test plan |

For a mechanics extension, start with issue 2. In 24 paired paths, halving the cycle increment produced a P95 separation of [0.164632 mm](growth/report/study/eval_half/summary.csv), compared with [0.006565 mm](growth/report/study/eval_dense/summary.csv) for further mesh refinement.

**Scope.** These experiments compare numerical models on synthetic specimens. Agreement with a fine-mesh reference does not establish ultimate plate strength, fatigue life or safety in service. OpenAI Codex assisted with study design, implementation, checks and writing.
