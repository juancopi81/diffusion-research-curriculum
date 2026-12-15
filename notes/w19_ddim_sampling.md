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
