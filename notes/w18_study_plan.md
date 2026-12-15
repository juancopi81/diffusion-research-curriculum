# Week 18 — Does averaging the denoiser’s weights change the digits?

**Planned for November 30–December 6, 2026 · Day 6 resumed December 14.** Week 17 closed on November 27. You reproduced the two-epoch MNIST run and saw more white at epoch 2, while whole digits were still hard to recognize. Week 18 follows your question about whether those strokes join up with longer training. You’ll also test what happens when the sampler uses an exponential moving average (EMA) of the model weights. [Week 17 closeout](w17_study_plan.md#completion-checks) · [Your reading of the grids](../proofs/w17_ddpm_worked_derivation.md#day-6--reading-the-sample-grids)

## How we’ll work

Week 15 gives us the experiment design. You compared two schedules on the same digits with the same noise draws. Week 16 gives us a 30-epoch reference and your observation that a falling noise loss can accompany fragmented strokes. Week 17 gives us code you wrote and a result we can reproduce before extending it. That makes one controlled experiment in the existing mini-project a good use of this week. [Week 15 schedule comparison](w15_forward_process_discrete.md#schedules-at-the-same-timestep) · [Week 16 experiment](w16_hf_ddpm_training.md#saved-mnist-run) · [Week 17 baseline](../mini_projects/nano_diffusion/experiments/ddpm_baseline_mnist/README.md)

Budget **5 hours 15 minutes** across six flexible sessions, plus Sunday for rest or up to 45 minutes of catch-up. Count machine time separately. You make the prediction, write the core code, and interpret the grids first. Bring the smallest calculation, code change, or image that raises a question. We’ll review one question at a time and keep useful corrections beside the relevant worked step.

## Two comparisons from one training run

“Raw weights” are the parameters Adam updates. EMA keeps a second set that averages those parameters over successive optimizer steps. Either set can drive the same DDPM sampler.

| Question | What to compare |
| --- | --- |
| What changes with more training? | Follow the same positions in the **raw** grids from epoch 2 through epoch 30. |
| What changes when we use EMA? | At the **same epoch**, compare raw and EMA grids from that training run, tile for tile. |

### Monday, November 30 — Trace one weight · 40 min

Start with one weight at 0. Suppose Adam moves it to 2, then to 4. Start the average at 0 too, and at each update give equal weight to the previous average and the new raw value. Work out the two averages by hand. If you have only ten minutes today, stop with your two numbers and a sentence about which value responds faster.

Check your trace against the EMA formula. Then read just the EMA bullet at the end of DDPM Appendix B. The authors used decay 0.9999 in much longer training runs. For our experiment, use **0.99 per optimizer step**. At that decay an old contribution halves in about 69 updates, close to one 79-update MNIST epoch. Write down what you expect to see in an early raw/EMA pair and why. [PyTorch EMA formula](https://docs.pytorch.org/docs/stable/generated/torch.optim.swa_utils.get_ema_avg_fn.html) · [DDPM Appendix B, p. 15](https://arxiv.org/pdf/2006.11239#page=15)

Juan completed Day 1 on November 30. He traced the two updates, applied the paper’s decay to the first update, and predicted that a newly connected raw stroke might still have a gap in the matching EMA tile. [Handwritten trace and prediction](../proofs/w18_ema_worked_example.md) · [EMA concept note](w18_ema_weights.md)

### Tuesday, December 1 — Add EMA to the training loop · 60 min

Trace one batch through `train_step` and find where the newly updated weights first exist. Initialize an independent EMA copy from the starting denoiser. Update it once after each Adam step, outside gradient tracking. Use Monday’s scalar trace to check the first two updates. At decay zero the copy should match the latest raw weights exactly. Stop when the checks pass and you can show which parameters the next batch will train. [Training code](../mini_projects/nano_diffusion/train.py)

Juan placed the EMA update after `train_step` returns and implemented it after reviewing the optimizer calls and the lifetime of the copy. His helper passed both scalar checks, and the two-epoch baseline reproduced the archived raw losses and grids with EMA disabled. [Day 2 implementation review](../proofs/w18_ema_worked_example.md#checking-the-implementation)

### Wednesday, December 2 — Reproduce the two-epoch control · 60 min

Put the schedule, model size, seed, epoch count, and EMA decay in a small config file the training command can read. As in Week 17, use seed 16 for initialization, data selection, shuffling, and corruption. Use 5,000 images in batches of 64, the 16-channel denoiser, Adam at 0.001, and the 1,000-step linear schedule. [Week 17 settings and command](../mini_projects/nano_diffusion/experiments/ddpm_baseline_mnist/README.md)

Juan created and checked the two-epoch control config. The tutor compared all 12 fields with `TrainConfig()` and checked the original 11 against the config saved with the Week 17 run. Juan then added an optional `--config PATH` argument and converted the JSON image dimensions to a tuple. Juan and the tutor each ran the command both ways. The printed settings differed only in `ema_decay`, from `None` to `0.99`, and both showed `image_shape=(1, 28, 28)`. [Control config](../mini_projects/nano_diffusion/configs/mnist_ema_control.json)

Juan reconnected the selected config to training and saving. At review, the script stopped at the package-qualified imports for `diffusion` and `model` when launched from either the repository root or the mini-project. Using sibling imports for both in a temporary copy let both launch commands reach `--help`. Decay `1.5` still reached model construction, so a supplied numeric decay needs the $[0,1]$ check. [Training entry point](../mini_projects/nano_diffusion/train.py)

With the repository root on the process import path, the tutor ran the default and EMA controls on six CPU threads and reloaded the saved artifacts. They recorded `ema_decay=None` and `0.99`, respectively. Both reproduced all 158 archived batch losses. The default run reproduced both raw sample tensors exactly. Each run saved one grid per epoch. The local files in `scratch/nano_diffusion/` are `baseline_2026-11-30_19-22-42_2.pt` (raw) and `baseline_2026-11-30_19-22-53_2.pt` (EMA).

Generate 16 samples from each set of weights. Reset a dedicated sampling generator to seed 16 **before each grid** so both the starting noise and every reverse-step draw match across the pair. Keep the same tile order and display every grid on the grayscale range $[-1,1]$. [Sampling loop](../mini_projects/nano_diffusion/sample.py)

On the recorded six-thread CPU setup, compare the 158 raw batch losses and both raw sample tensors with the saved Week 17 run. The quick check is **0.4860, then 0.2044** for the two epoch means. If the raw outputs diverge, pause here and trace the first difference before interpreting an EMA grid. [Reference results](../mini_projects/nano_diffusion/experiments/ddpm_baseline_mnist/README.md#results)

**Control verified December 1.** Juan fixed the imports and made each call to `sample_grid` start its own generator at seed 16. The tutor ran `uv run python train.py --config configs/mnist_ema_control.json` from the mini-project on six CPU threads. All 158 losses and both raw grids matched Week 17 exactly. Both EMA grids matched the earlier EMA-only run exactly. Each of the four grids held 16 finite images. The local artifact is `scratch/nano_diffusion/mnist_ema_control_2026-12-01_11-55-00_2ep.pt`, with a paired PNG preview beside it.

**Checkpoint reload verified December 1.** Juan saved both final weight sets and timed each sampler separately. His checkpoint `scratch/nano_diffusion/mnist_ema_control_2026-12-01_12-23-43_2ep.pt` records epoch 2 and 158 Adam updates. In a fresh process on six CPU threads, the tutor loaded each weight set into its own denoiser, rebuilt the schedule from the saved config, and restarted sampling at seed 16 for each grid. All 16 final images matched exactly for each model. Raw sampling took 1.93 s and 2.16 s in epochs 1 and 2. EMA sampling took 1.78 s and 1.81 s. A second training run reproduced every batch loss, both final weight sets, and all four grids.

### Thursday, December 3 — Run to 30 epochs and save the weights · 60 min

Start from the same initialization and extend training to **30 epochs** (2,370 updates), the length you used in Week 16. Log each epoch’s training time and mean batch noise MSE. There is one training-loss curve because Adam trains one model. Save paired raw/EMA grids at epochs **1, 2, 10, 20, and 30**, timing each sampler run separately.

The [30-epoch config](../mini_projects/nano_diffusion/configs/mnist_ema_30ep.json) changes only `epochs` from the two-epoch control. From `mini_projects/nano_diffusion/`, run

```sh
OMP_NUM_THREADS=6 uv run python train.py --config configs/mnist_ema_30ep.json
```

The Week 17 artifact already holds losses and generated tensors. To make this run reusable for sampling, also save the final raw and EMA weights, resolved config, epoch, and update count under `scratch/nano_diffusion/`. Reload both sets in a fresh process and reproduce the final fixed-seed sample tensors. That checkpoint is what Weeks 19–20 can use to compare DDPM and DDIM. [Weeks 17–20 curriculum](../CURRICULUM.md#weeks-1718--ddpm-from-scratch-clean-baseline)

**Run verified December 1.** Juan’s checkpoint `scratch/nano_diffusion/mnist_ema_30ep_2026-12-01_13-18-54_30ep.pt` contains 2,370 Adam updates and 30 pairs of 16-image sample grids. The first 158 batch losses and both grid pairs from epochs 1 and 2 matched his two-epoch control exactly. In a fresh PyTorch 2.13.0 process on six CPU threads, the tutor reloaded each set of final weights, rebuilt the saved schedule, and sampled at seed 16. Each regenerated epoch-30 grid matched its saved tensor in all 12,544 pixel values.

Mean training noise MSE fell from 0.4860 at epoch 1 to 0.0543 at epoch 30. Across all 30 epochs, training took 59.9 s, raw sampling took 54.6 s, and EMA sampling took 54.4 s. The figure shows the same 16 positions and grayscale range at each selected epoch. [Paired grids and training loss](../mini_projects/nano_diffusion/experiments/ddpm_ema_mnist/paired_grids_and_loss.png)

### Friday, December 4 — Read the loss curve and paired grids · 55 min

Choose two tile positions before opening the later grids. Follow them across the raw epochs, then compare raw and EMA at the same epochs. Look for where a stroke connects, a loop closes, or a shape stays ambiguous. Scan all 16 tiles to see how representative your two examples are. Plot the loss curve alongside the grids. Week 16 reached a mean training noise MSE of **0.0543** at epoch 30 while many shapes were still fragmented. [Week 16 loss and grids](w16_hf_ddpm_training.md#saved-mnist-run)

Write one finding about training duration and one about weight averaging. Support each with an epoch and a grid position. A mixed or visually inconclusive result is a valid finding for this seed. These grids will also give you a reference when you test your wider-receptive-field idea in a later experiment. [Your architecture question](w16_hf_ddpm_training.md#what-i-would-test-next)

On December 4, Juan compared row 3, column 2. He saw the raw tile develop white patterns on a dark field and still found the digit ambiguous. At both matched epochs, he saw more dark area with EMA. After a prompt to trace the lower shape at epoch 30, he identified a white bridge in raw and a dark gap in EMA, the pattern he had predicted on Day 1. [Juan’s observation and the matched tiles](../proofs/w18_ema_worked_example.md#day-5--reading-row-3-column-2)

Juan next chose row 1, column 3 from the epoch-30 grid. He saw several bright marks in raw and only faint specks in the nearly black EMA tile. Scanning all 16 EMA tiles, he judged this example unusual because the others still had white areas of different sizes. It was the only position with zero pixels above mid-gray. [Second tile and close-up](../proofs/w18_ema_worked_example.md#day-5--reading-row-1-column-3) · [Full-grid check](../proofs/w18_ema_worked_example.md#scanning-all-16-ema-tiles)

### Saturday, December 5 — Explain the result and close the baseline · 40 min

With notes initially closed, explain what EMA averaged and use one paired tile to say what changed. We’ll turn that explanation into a short standalone concept note and link any worked attempt or useful correction. Finish the mini-project README with the exact commands to train and sample from saved weights. Put the config, device and thread count, loss curve, paired grids, timings, and your conclusion in a new run record beside the two-epoch reference. Close the week after you’ve read the note and record and verified the checkpoint reload. [Baseline experiment directory](../mini_projects/nano_diffusion/experiments/ddpm_baseline_mnist/)

**Monday, December 14 — Day 6 resumed.** Juan recalled the moving-average mechanism and described Adam’s gradient average. The tutor traced which values the separate EMA copy reads after Adam updates the denoiser. The [reload command](../mini_projects/nano_diffusion/README.md#sample-from-saved-weights) reproduced the final raw and EMA grids exactly for both the two-epoch and 30-epoch checkpoints. [First answer and correction](../proofs/w18_ema_worked_example.md#day-6--what-did-the-loop-average)

After that review, Juan identified the denoiser’s weights as the quantity being averaged. He used the gap at row 3, column 2 to explain how the averaged model might lag a recent change in the raw model. [Day 6 explanation](../proofs/w18_ema_worked_example.md#day-6--what-did-the-loop-average)

On December 14, Juan read and approved the [concept note](w18_ema_weights.md) and the [30-epoch run record](../mini_projects/nano_diffusion/experiments/ddpm_ema_mnist/README.md). He asked to go through his remaining DDPM questions before closing Week 18.

**Week 18 closed on December 15, 2026.** The [final discussion](../proofs/w18_ema_worked_example.md#why-step-size-matters-in-ddpm) connected the toy score experiment to the DDPM reverse mean and explored what can go wrong with larger steps. A full reading of the paper remains optional.
