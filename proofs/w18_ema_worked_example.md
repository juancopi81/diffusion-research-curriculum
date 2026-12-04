# Week 18 — Following one weight through EMA

## Day 1 — Two optimizer updates

On November 30, 2026, the exercise supplied the raw values 0, 2, and 4 and the rule to give equal weight to the previous average and the new raw value. Juan drew the branches, calculated both updates, and explained the lag in his first response.

![Juan’s handwritten trace. The first two branches meet at 1. Half of that 1 then combines with half of 4 to give 2.5.](../notes/figures/w18_day1_ema_trace_handwritten.png)

> The average weight moves slower compared with the raw weight (1 vs 2, and 2.5 vs 4) because previous weights smooth the changes

Both steps check out. At update 1, half of 0 plus half of 2 gives 1. At update 2, Juan carried the circled 1 forward. It contributes 0.5, and the new raw value 4 contributes 2, giving 2.5. [EMA concept note](../notes/w18_ema_weights.md)

Asked to redraw the first circle with the DDPM paper’s decay, Juan calculated $0.9999 \times 0 + 0.0001 \times 2 = 0.0002$. The coefficient on the new raw value is $1-0.9999=0.0001$, so the average moves 0.01% of the way from 0 toward 2 on that update. [DDPM Appendix B, p. 15](https://arxiv.org/pdf/2006.11239#page=15)

### Prediction for an early sample

The tutor described a newly connected stroke in a raw sample. Juan predicted what the matching EMA tile might show with the same noise draws.

> We might have an unconnected stroke still in the EMA version. This is because this connected stroke is just appearing in the raw weights so the EMA version needs to catch up

“Catch up” describes the lag in the averaged parameters. Whether that lag leaves a visible gap is what the paired grids will test. [From weights to strokes](../notes/w18_ema_weights.md#from-weights-to-strokes) · [Day 5 observation](#day-5--reading-row-3-column-2)

## Day 2 — Locating the weight update

Juan initially identified `optimizer.zero_grad()` as the line where Adam changes the denoiser’s weights. He proposed taking a copy before optimization and combining it with the new weights in the training loop after `train_step` returns. He correctly located a place where the caller has the updated model. [Call in the batch loop](../mini_projects/nano_diffusion/train.py#L169-L173)

The tutor traced the three calls with him. Clearing gradients prepares for backpropagation, and Adam applies the resulting gradients at `optimizer.step()`. The tutor also clarified the lifetime of the copy. Making it once lets the second update carry forward Juan’s circled 1. Taking a fresh raw copy before the second step would carry forward 2 and give $(2+4)/2=3$. [EMA in the training loop](../notes/w18_ema_weights.md#where-the-update-belongs-in-training)

After that review, Juan proposed `ema_model = copy.deepcopy(model)` before the epoch loop. Immediately after each `train_step`, he would combine the two weights as `decay * ema_weight + (1 - decay) * raw_weight`. This carries the previous average across batches and epochs. The tutor suggested writing the result back into the stored EMA parameter under `torch.no_grad()`.

### Checking the implementation

Juan implemented the one-time copy and the post-Adam update. The tutor ran Juan’s `ema_update` on the raw sequence $0,2,4$. The stored EMA values were $1,2.5$ at decay $0.5$ and $2,4$ at decay $0$. The raw parameter retained its assigned value after each call. [EMA update](../mini_projects/nano_diffusion/train.py#L89-L94)

The tutor also ran the two-epoch MNIST loop with six CPU threads. Both the disabled run and the decay-$0.99$ run reproduced all 158 archived training losses. Their final raw parameters matched exactly. The disabled run reproduced both archived sample tensors. The enabled run performed 158 EMA updates and returned one EMA grid per epoch. Day 3 will keep the raw grid alongside the EMA grid and reset the sampling generator to the same seed before each. [Week 17 reference](../mini_projects/nano_diffusion/experiments/ddpm_baseline_mnist/README.md#results)

## Day 5 — Reading row 3, column 2

On December 4, Juan selected row 3, column 2 before opening the paired grids. In the raw epoch-2 sample he saw a mostly pale field with dark edges and scattered dark points. He described the same position at epoch 30 in his own words.

> At epoch 30, this (3, 2) position became mainly dark with white patterns. Nothing like a digit in my opinion

Juan saw a similar change over training with EMA. Comparing the two weight sets at the same epoch, he saw more pronounced black areas with EMA at epoch 2 and more dominant dark areas with EMA at epoch 30. These were his observations from the full figure, before seeing the enlargement or the counts below. [Full paired grids and loss curve](../mini_projects/nano_diffusion/experiments/ddpm_ema_mnist/paired_grids_and_loss.png)

![The same tile enlarged at epochs 2 and 30, with raw weights above and EMA weights below. All four views share the same grayscale.](../mini_projects/nano_diffusion/experiments/ddpm_ema_mnist/row3_col2_epochs2_30.png)

The tutor checked the area Juan described by counting pixels below 0, the midpoint of the displayed range $[-1,1]$. At epoch 2, 31% of the raw tile and 53% of the EMA tile fell below mid-gray. At epoch 30 those shares were 76% and 92%. Each count used the 784 pixels in the original sample.

To revisit Juan’s prediction about a visible gap, the tutor suggested tracing the lower white shape in the two epoch-30 views. [Day 1 prediction](#prediction-for-an-early-sample)

With that location pointed out, Juan described the connection in his own words.

> In the raw version I can follow the lower white shape from left to right, but in the EMA version I see a dark gap in the middle, so it looks like two separate strokes.

The tutor then checked the same tile one epoch earlier. At epoch 29, both samples showed two lower white marks with a gap between them. At epoch 30, a white bridge joined the marks in the raw sample while the EMA sample still showed the gap. All four samples used the same noise draws. This sequence supports Juan’s prediction for this stroke. Training ended at epoch 30, so whether the EMA marks would later join is open. [Epochs 29 and 30 side by side](../mini_projects/nano_diffusion/experiments/ddpm_ema_mnist/row3_col2_epochs29_30.png)

## Day 5 — Reading row 1, column 3

Juan chose this second position because the EMA sample looked almost black in the full epoch-30 grid. Before seeing the enlargement, he counted four visible areas in raw, one small and three a little bigger. He described the matching EMA tile in his own words.

> EMA seems to be mostly black (with some kind of small white dots)

![Epoch-30 samples at row 1, column 3. The raw tile has bright marks and a faint lower-left spot. The EMA tile has faint specks against a dark background.](../mini_projects/nano_diffusion/experiments/ddpm_ema_mnist/row1_col3_epoch30.png)

In the enlarged raw sample, a spot near the top, a short mark below it, and a bent mark on the right each have a bright center. A fourth spot near the lower-left corner is gray. The tutor checked the original 28 × 28 samples on the shared grayscale. In raw, 44 of 784 pixels are brighter than mid-gray. In EMA, all 784 fall below mid-gray. The brightest EMA pixel reaches only 14.5% of the way from black to white, which fits Juan’s description of barely visible dots. [Full paired grids and loss curve](../mini_projects/nano_diffusion/experiments/ddpm_ema_mnist/paired_grids_and_loss.png)

### Scanning all 16 EMA tiles

Asked how typical that tile was, Juan looked across the epoch-30 EMA grid. He saw clear white areas of varying sizes in the other tiles and picked out just one “black canvas.”

> I think this nearly black tile is evident only on (1, 3).

The tutor checked all 16 saved samples on the same grayscale. Row 1, column 3 was the only tile with zero pixels brighter than mid-gray. Each of the other 15 reached white on the displayed scale. Among those tiles, the area above mid-gray ranged from 18 of 784 pixels at row 3, column 4 to 141 of 784 at row 1, column 4. [Epoch-30 grid in the full figure](../mini_projects/nano_diffusion/experiments/ddpm_ema_mnist/paired_grids_and_loss.png)
