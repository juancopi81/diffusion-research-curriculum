# MNIST DDPM with raw and averaged weights

What changes with longer training, and what changes when the sampler uses averaged weights? The December 1, 2026 run followed the same 16 noise draws across 30 epochs. At each epoch the sampler generated one grid from the raw denoiser and one from its exponential moving average (EMA). [Training and sampling commands](../../README.md) · [How the weights are averaged](../../../../notes/w18_ema_weights.md)

## Setup

The [30-epoch config](../../configs/mnist_ema_30ep.json) changes only the epoch count from the [two-epoch EMA control](../../configs/mnist_ema_control.json). Seed 16 fixes initialization, the 5,000-image MNIST subset, shuffling, training noise, and sampling. The denoiser has 16 channels. Each epoch has 79 batches of up to 64 images, for 2,370 Adam updates at a learning rate of 0.001. After each update, the EMA copy moves 1% of the way toward the new raw weights.

The DDPM sampler uses 1,000 steps with a linear beta schedule from 0.0001 to 0.02. Restarting the sampling generator at seed 16 for each grid keeps the starting noise and all reverse-step draws fixed. The reference setup uses PyTorch 2.13.0 on CPU with six intra-op threads.

## Loss and timing

Adam trains one model, so there is one training-loss curve. Each point is the mean of the 79 batch noise MSEs for that epoch. Sampling times cover 16 images per weight set.

| Epoch | Mean noise MSE | Training (s) | Raw sampling (s) | EMA sampling (s) |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 0.4860 | 2.43 | 1.75 | 1.74 |
| 2 | 0.2044 | 1.90 | 1.74 | 1.71 |
| 10 | 0.0889 | 1.99 | 1.75 | 1.77 |
| 20 | 0.0610 | 1.99 | 1.78 | 1.77 |
| 30 | 0.0543 | 1.95 | 1.77 | 1.79 |

Across all 30 epochs, training took 59.9 seconds. Sampling took 54.6 seconds for raw weights and 54.4 seconds for EMA weights.

![Raw samples above EMA samples at epochs 1, 2, 10, 20 and 30 on a shared grayscale, with mean training loss below.](paired_grids_and_loss.png)

## What changed in the samples

**Longer training.** At row 3, column 2, the raw sample went from a mostly pale field with dark edges at epoch 2 to white marks on a dark background at epoch 30. Juan still found the digit hard to identify. The lower noise prediction error coincided with clearer strokes in this tile. [Epochs 2 and 30](row3_col2_epochs2_30.png)

**Averaged weights.** At that same position, the two lower marks were separate in both samples at epoch 29. At epoch 30 they joined in raw and stayed apart in EMA. This matches the prediction that an averaged model can lag a recent change. The run ended before we could see whether that gap would later close.

![Row 3, column 2 at epochs 29 and 30. A bridge appears between the lower marks in the final raw sample.](row3_col2_epochs29_30.png)

Row 1, column 3 looked almost black with EMA at epoch 30. The raw sample had 44 pixels above mid-gray and the EMA sample had zero. Each of the other 15 EMA samples had at least 18 pixels above mid-gray. The examples show how particular strokes changed for this seed. Overall digit legibility remains uncertain. [Second tile](row1_col3_epoch30.png) · [Juan’s observations](../../../../proofs/w18_ema_worked_example.md#day-5--reading-row-3-column-2)

## Reproducing the comparison

The first 158 batch losses and both pairs of early grids matched the two-epoch control exactly. Loading the final raw and EMA weights into fresh denoisers and sampling with the saved schedule and seed reproduced all 12,544 values in each final grid. The local checkpoint is `scratch/nano_diffusion/mnist_ema_30ep_2026-12-01_13-18-54_30ep.pt`. To compare samplers later, hold the checkpoint, choice of weights, and starting noise fixed. [Reload command](../../README.md#sample-from-saved-weights)
