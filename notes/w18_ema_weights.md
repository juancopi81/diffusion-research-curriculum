# Week 18 — Averaging the denoiser’s weights

After an optimizer step, a DDPM sampler can use the denoiser’s current weights or a second set that carries information from earlier steps. An **exponential moving average** (EMA) builds that second set by following each parameter through training.

Let $w_k$ be one raw weight after optimizer update $k$, and let $m_k$ be its averaged value. Start with $m_0=w_0$. The decay $d$ is the fraction of the previous average carried into the next update. [PyTorch EMA formula](https://docs.pytorch.org/docs/stable/generated/torch.optim.swa_utils.get_ema_avg_fn.html)

$$
m_k = d\,m_{k-1} + (1-d)\,w_k.
$$

With $d=0.5$, the average moves halfway from its previous value toward the new raw weight. When the raw weight rises from 0 to 2 to 4, the average follows from 0 to 1 to 2.5. At the second update, the starting point for that halfway move is the previous average of 1. [Handwritten example](../proofs/w18_ema_worked_example.md)

## Where the update belongs in training

The same averaging rule can serve different purposes. Compare Adam’s first moment with the separate copy of the denoiser.

| Operation | New value entering the average | How the result is used |
| --- | --- | --- |
| Adam’s first moment, inside `optimizer.step()` | The current gradient | Helps determine the next change to the raw weight |
| The denoiser’s EMA, after `optimizer.step()` | The updated raw weight | Supplies a second set of parameters for sampling |

In the training step, `optimizer.zero_grad()` clears stored gradients and `loss.backward()` computes this batch’s gradients. Adam maintains averages of both gradients and squared gradients. It uses those statistics to update the raw weights. When `train_step` returns, the model already holds $w_k$. [Adam’s update](w13_optimization.md#unify-the-indexing-and-keep-the-states-separate) · [Training step](../mini_projects/nano_diffusion/train.py#L129-L134)

Initialize an independent EMA copy once, before the first epoch. After each training step, combine the previous EMA value $m_{k-1}$ in that copy with the updated raw value $w_k$. The previous average already summarizes the earlier weights. In the scalar example, the second update needs only the stored average of 1 and the new raw value of 4. Adam continues training the raw model on the next batch. [EMA update](../mini_projects/nano_diffusion/train.py#L89-L94) · [Worked loop trace](../proofs/w18_ema_worked_example.md#day-2--locating-the-weight-update)

## From weights to strokes

With the MNIST decay of $0.99$, each averaged parameter moves 1% of the distance toward its current raw value at each optimizer step. Suppose two parts of a digit have just joined in a raw sample. If recent updates helped connect them, the corresponding EMA sample might still show a gap.

How much of the previous average survives a whole epoch? Each of the 79 updates multiplies its contribution by $0.99$. At the end of epoch 30, the EMA from the end of epoch 29 still carries a coefficient of $0.99^{79} \approx 0.452$. The remaining 54.8% of the averaging weight is spread across the 79 raw parameter values from epoch 30.

The sampler generates the stroke over many reverse steps using the denoiser’s weights. To see how the choice of weights affects this stroke, compare the same tile at the same epoch with identical starting noise and reverse-step noise draws. [Juan’s prediction](../proofs/w18_ema_worked_example.md#prediction-for-an-early-sample)

At row 3, column 2 of the MNIST grid, both samples showed two separate lower marks at epoch 29. At epoch 30, the marks joined in the raw sample and stayed apart in the EMA sample. The run ended there. Whether the gap would close with more training remains open. [Matched images and results](../mini_projects/nano_diffusion/experiments/ddpm_ema_mnist/README.md#what-changed-in-the-samples)
