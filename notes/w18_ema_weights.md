# Week 18 — Averaging the denoiser’s weights

After an optimizer step, a DDPM sampler can use the denoiser’s current weights or a second set that carries information from earlier steps. An **exponential moving average** (EMA) builds that second set by following each parameter through training.

Let $w_k$ be one raw weight after optimizer update $k$, and let $m_k$ be its averaged value. Start with $m_0=w_0$. The decay $d$ is the fraction of the previous average carried into the next update. [PyTorch EMA formula](https://docs.pytorch.org/docs/stable/generated/torch.optim.swa_utils.get_ema_avg_fn.html)

$$
m_k = d\,m_{k-1} + (1-d)\,w_k.
$$

With $d=0.5$, the average moves halfway from its previous value toward the new raw weight. When the raw weight rises from 0 to 2 to 4, the average follows from 0 to 1 to 2.5. At the second update, the starting point for that halfway move is the previous average of 1. [Handwritten example](../proofs/w18_ema_worked_example.md)

## Where the update belongs in training

In the training step, `optimizer.zero_grad()` clears stored gradients, `loss.backward()` computes the gradients for this batch, and `optimizer.step()` applies Adam’s update to the raw weights. When `train_step` returns, the caller’s `model` already holds $w_k$. [Training step](../mini_projects/nano_diffusion/train.py#L129-L134)

Initialize an independent EMA copy once, before the first epoch. After each training step, combine the previous EMA value $m_{k-1}$ in that copy with the updated raw value $w_k$. In the scalar example, the second update combines the stored average of 1 with the new raw value of 4. [Worked loop trace](../proofs/w18_ema_worked_example.md#day-2--locating-the-weight-update)

## From weights to strokes

With the planned MNIST decay of $0.99$, each averaged parameter moves 1% of the distance toward its current raw value at each optimizer step. Suppose two parts of a digit have just joined in a raw sample. If recent updates helped connect them, the corresponding EMA sample might still show a gap.

The sampler generates the stroke over many reverse steps using the denoiser’s weights. To see how the choice of weights affects this stroke, compare the same tile at the same epoch with identical starting noise and reverse-step noise draws. [Juan’s prediction](../proofs/w18_ema_worked_example.md#prediction-for-an-early-sample)
