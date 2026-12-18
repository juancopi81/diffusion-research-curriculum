# Week 19 — DDIM sampling

## Day 1 — Why can we reuse the denoiser?

Suppose we want to go from $x_{1000}$ to $x_{980}$ in one call. If we change only the stride of the [DDPM loop](../mini_projects/nano_diffusion/sample.py#L61-L70), the first update still targets $x_{999}$. The next call pairs that tensor with the label $980$. A sampler that skips steps needs an update that actually reaches the chosen noise level.

### What the model learns at one time

Consider the shorter path $x_3\to x_1\to x_0$. To make a training example at time 3, draw $\epsilon\sim\mathcal N(0,I)$ and use [direct sampling](w15_forward_process_discrete.md#the-direct-conditional-distribution).

$$
x_3=\sqrt{\bar\alpha_3}\,x_0+\sqrt{1-\bar\alpha_3}\,\epsilon.
$$

We keep the original $\bar\alpha_3=\alpha_1\alpha_2\alpha_3$ even when we skip $x_2$. The network receives $(x_3,3)$ and the target is the same $\epsilon$ used to make $x_3$. We can compute the entire loss for this example without ever constructing $x_2$. [DDIM, Equations 4–5](https://arxiv.org/html/2010.02502v4#S2.E4)

### What can change between two times

Fix $x_0$. Make a table with columns $x_1$ and $x_3$. For each row, draw fresh noise and reuse it at both times. Each column describes a **marginal** given $x_0$. The pairs in the rows describe the **joint distribution** given $x_0$.

Take a pixel where the clean value is zero. In a row with positive noise, both noisy values are positive. In a row with negative noise, both are negative. Swap the two entries in the $x_1$ column. Each column still contains exactly the same values, yet both pairs now have opposite signs.

That is why matching $q(x_1\mid x_0)$ and $q(x_3\mid x_0)$ leaves room for different choices of $q(x_1,x_3\mid x_0)$. [DDIM, Section 3](https://arxiv.org/html/2010.02502v4#S3)

DDIM preserves the forward noise distribution at each retained time. The denoiser can make the same prediction at $(x_3,3)$ while the sampler uses it to go directly to $x_1$. Matching the marginals alone does not tell us how to make that jump. [DDIM, Section 4.2](https://arxiv.org/html/2010.02502v4#S4.SS2) · [Worked example and handwritten sketch](../proofs/w19_ddim_worked_example.md)

## Day 2 — A deterministic jump

Where does $980$ enter the calculation for a jump from $1000$ to $980$? The denoiser sees the **current** time $t=1000$. The sampler uses the **destination** $s=980$ to choose how much signal and noise to put in the next state.

For any $0\le s<t$, call the denoiser once to get $\hat\epsilon=\epsilon_\theta(x_t,t)$. Solve the forward equation for the clean image using that prediction. Then combine the estimate with the same prediction at the destination noise level.

$$
\begin{aligned}
\hat x_0 &= \frac{x_t-\sqrt{1-\bar\alpha_t}\,\hat\epsilon}{\sqrt{\bar\alpha_t}},\\
x_s &= \sqrt{\bar\alpha_s}\,\hat x_0 + \sqrt{1-\bar\alpha_s}\,\hat\epsilon.
\end{aligned}
$$

Substituting the first line into the second gives the deterministic DDIM update.

$$
x_s =
\sqrt{\frac{\bar\alpha_s}{\bar\alpha_t}}
\left(x_t-\sqrt{1-\bar\alpha_t}\,\hat\epsilon\right)
+\sqrt{1-\bar\alpha_s}\,\hat\epsilon.
$$

The prediction appears twice because it tells us both what to subtract at $t$ and what to add back at $s$. At $s=0$, $\bar\alpha_0=1$, so the result is exactly $\hat x_0$. In the [worked example](../proofs/w19_ddim_worked_example.md#the-general-jump), the known noise draw recovers the clean pixel and its paired value at time 1.

### Why take more than one step?

At high noise levels, several digits can fit the same noisy input. Under squared error, the [ideal clean estimate](w17_ddpm_posterior_and_objective.md#getting-the-reverse-mean-from-a-noise-prediction) averages over those possibilities. A jump straight to zero would return that average. A jump to 980 lets the denoiser revise the estimate using $(x_{980},980)$. The prediction is shared **within** a jump and recomputed **between** jumps.

### Reading the paper

The paper writes $\alpha_t$ for our cumulative $\bar\alpha_t$. [Equation 9](https://arxiv.org/html/2010.02502v4#S3.E9) gives the clean estimate. [Equation 12](https://arxiv.org/html/2010.02502v4#S4.E12) gives the adjacent update. For a skipped step, [Appendix D.3](https://arxiv.org/html/2010.02502v4#A4.SS3) uses $t=\tau_i$ and $s=\tau_{i-1}$. Setting $\eta=0$ makes the fresh noise scale zero and gives the two lines above.

## Day 3 — Why the noise coefficient changes

Why does adding a fresh draw change the coefficient on the noise we already have? Fix one clean pixel $x_0$. Across repeated trials, draw independent standard Gaussians $\epsilon$ and $z$. Use $\epsilon$ to construct $x_t$ and reuse it at time $s$, alongside the fresh draw $z$.

$$
X_s=\sqrt{\bar\alpha_s}\,x_0+c\epsilon+\sigma_t z.
$$

The clean term is fixed. The two noise variances add, and their sum must equal the [forward variance at time $s$](w15_forward_process_discrete.md#the-direct-conditional-distribution). For $c\ge 0$ this gives

$$
c^2+\sigma_t^2=1-\bar\alpha_s
\quad\Longrightarrow\quad
c=\sqrt{1-\bar\alpha_s-\sigma_t^2}.
$$

Every unit of variance supplied by the fresh draw reduces the variance needed from the shared draw by the same amount. This requires $0\le\sigma_t^2\le 1-\bar\alpha_s$. The sum remains Gaussian with the desired mean and variance, so the full conditional distribution given $x_0$ is preserved.

During generation the model supplies $\hat\epsilon=\epsilon_\theta(x_t,t)$ and the corresponding clean estimate $\hat x_0$. For a fixed jump from $t$ to $s$, the sampler uses

$$
x_s=\sqrt{\bar\alpha_s}\,\hat x_0
+\sqrt{1-\bar\alpha_s-\sigma_t^2}\,\hat\epsilon
+\sigma_t z.
$$

Here the variance calculation used the actual forward noise. The model prediction is a function of the input. Once $x_t$ is fixed, only $z$ is random in this update. [DDIM, Equation 12](https://arxiv.org/html/2010.02502v4#S4.E12) · [Skipped steps in Appendix D.3](https://arxiv.org/html/2010.02502v4#A4.SS3) · [Handwritten variance calculation](../proofs/w19_ddim_worked_example.md#day-3--what-happens-if-we-just-add-fresh-noise)

### The draw and the noise scale

For a fixed $x_t$, setting $z=0$ returns the mean of the stochastic step because $\mathbb E[z]=0$. If $\sigma_t>0$, the coefficient on $\hat\epsilon$ is still smaller than in the deterministic DDIM step.

$$
\sqrt{1-\bar\alpha_s-\sigma_t^2}<\sqrt{1-\bar\alpha_s}.
$$

Setting $\sigma_t=0$ removes the fresh noise and restores the coefficient on the right. [Worked comparison](../proofs/w19_ddim_worked_example.md#setting-the-draw-to-zero)

### Choosing the noise scale

Matching the variance tells us how to adjust the coefficient on the shared noise once we choose a fresh noise scale. [DDIM Equation 16](https://arxiv.org/html/2010.02502v4#S5.E16) makes that choice depend on both endpoints of the jump and a parameter $\eta$.

$$
\sigma_{t\to s}(\eta)=
\eta\sqrt{\frac{1-\bar\alpha_s}{1-\bar\alpha_t}}
\sqrt{1-\frac{\bar\alpha_t}{\bar\alpha_s}}.
$$

At $\eta=0$ the update is deterministic. To see why $\eta=1$ recovers the DDPM noise scale for **adjacent** times, set $s=t-1$. The ratio $\bar\alpha_t/\bar\alpha_{t-1}$ equals $\alpha_t=1-\beta_t$. Squaring the scale gives

$$
\sigma_{t\to t-1}(1)^2
=\frac{1-\bar\alpha_{t-1}}{1-\bar\alpha_t}\,\beta_t
=\tilde\beta_t.
$$

This is the [posterior variance from Week 17](w17_ddpm_posterior_and_objective.md#day-2--deriving-the-clean-conditioned-posterior). The [DDPM sampler](../mini_projects/nano_diffusion/sample.py#L36-L40) multiplies the fresh draw by its square root. [Handwritten calculation for the jump from 2 to 1](../proofs/w19_ddim_worked_example.md#recovering-the-noise-scale-for-the-jump-from-2-to-1)

### One pixel, three outcomes

Take $x_2=0.9$, $\bar\alpha_2=0.64$, $\bar\alpha_1=0.8$ and $\hat\epsilon=0.3$. All three updates use the same clean estimate $\hat x_0=0.9$. The first two terms give the conditional mean of each update.

| Update from time 2 to time 1 | First two terms | Fresh noise $\sigma z$ | Result |
| --- | ---: | ---: | ---: |
| Deterministic DDIM, $\eta=0$ | 0.93915 | 0 | 0.93915 |
| DDPM mean, $\eta=1$ and $z=0$ | 0.89443 | 0 | 0.89443 |
| DDPM sample, $\eta=1$ and $z=-0.6$ | 0.89443 | −0.20000 | 0.69443 |

Changing $\eta$ changes the coefficient on the predicted noise, so the first two rows differ even though both have zero fresh noise contribution. Changing only $z$ moves the sample around the same mean. [Handwritten comparison](../proofs/w19_ddim_worked_example.md#checking-the-two-samples)

### How far does one prediction error move the sample?

Hold $x_t$ fixed and use the [deterministic update](#day-2--a-deterministic-jump) without clipping. Call the output with noise $\epsilon$ the reference $x_s$. Change the prediction to $\epsilon+\delta$ and call the new output $\hat x_s$. The terms containing $x_t$ cancel, leaving

$$
\hat x_s-x_s =
\left(
\sqrt{1-\bar\alpha_s}
-\sqrt{\frac{\bar\alpha_s}{\bar\alpha_t}}\sqrt{1-\bar\alpha_t}
\right)\delta.
$$

The same error enters twice, with opposite signs. At $s=t$ the two contributions cancel exactly. As the destination moves toward time zero, $\bar\alpha_s$ increases. The first term in parentheses shrinks and the quantity subtracted grows. The multiplier therefore becomes more negative, so the same prediction error moves the output farther.

For $\bar\alpha_3=0.504$, $\bar\alpha_2=0.72$, $\bar\alpha_1=0.9$ and $\delta=0.05$, the endpoint $s=0$ also checks the original clean estimate.

| Jump | Multiplier | Signed change |
| --- | ---: | ---: |
| $3\to2$ | −0.312617 | −0.01563083 |
| $3\to1$ | −0.624896 | −0.03124481 |
| $3\to0$ | −0.992032 | −0.04960159 |

The near doubling in the first two rows depends on the schedule. A full trajectory evaluates the denoiser again at each new state, so this single-jump calculation alone cannot predict final image quality. [Spreadsheet and handwritten derivation](../proofs/w19_ddim_worked_example.md#comparing-the-two-jump-errors)
