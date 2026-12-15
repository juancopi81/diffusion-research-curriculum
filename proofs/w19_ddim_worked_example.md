# Week 19 — Skipping steps in the sampler

## Day 1 — Where does the first step land?

[Concept note · Why can we reuse the denoiser?](../notes/w19_ddim_sampling.md)

The [exercise](../notes/w19_study_plan.md) changed only the loop stride, from `-1` to `-20`. On his first attempt, before any hints, Juan identified the mismatch.

> so in the first call we have x_1000 and call single_step reverse, which will yield x_999, now in the second call, we are looping with a step size of 20, so we will call this tensor x_980 but single_step_reverse woks one step at a time, from t to t - 1 not t -20, so there's a mismatch there

The tutor checked the two calls against the code. At $t=1000$, [`single_step_reverse`](../mini_projects/nano_diffusion/sample.py#L17-L40) still uses the [Week 17 reverse update](../notes/w17_ddpm_posterior_and_objective.md#getting-the-reverse-mean-from-a-noise-prediction) for $t-1=999$. The modified [loop](../mini_projects/nano_diffusion/sample.py#L61-L70) would then pass that tensor straight into the denoiser with the label $980$. For that label to fit, the first update would have to take the sample all the way to noise level $980$.

### What stays the same when we skip $x_2$?

Asked about $x_1$ in [DDIM §4.2, Figure 2](https://arxiv.org/html/2010.02502v4#S4.SS2), Juan drew the forward order and used [Week 15’s direct sampling formula](../notes/w15_forward_process_discrete.md#the-direct-conditional-distribution). He correctly kept the full conditional distribution of $x_1$ given $x_0$.

![Juan’s forward sketch skips x₂ between x₁ and x₃. Below it he writes the general conditional Gaussian and specializes it to time 1.](../notes/figures/w19_day1_forward_marginals_handwritten.png)

The tutor pointed out that the same check applies **across the gap**. Even though we skip $x_2$, the distribution of $x_3$ given $x_0$ still uses the original $\bar\alpha_3=\alpha_1\alpha_2\alpha_3$. In the sampling direction, $x_3\to x_1\to x_0$, the first update has to reach noise level 1 directly.

### Why can we reuse the noise predictor?

With [DDIM Equations 4–5](https://arxiv.org/html/2010.02502v4#S2.E4) as the suggested reference, the tutor asked what skipping $x_2$ would change about a training example at $t=3$. Juan identified both the input and the target on his first try.

> I think nothing changes, we can sample x_3 directly from x_0, so the input is still x_3 and t=3 and the target is the noise we used to generate x_3. We never needed x_2 for that

The tutor checked this against Nano-Diffusion. For an image assigned $t=3$, [`prepare_batch`](../mini_projects/nano_diffusion/diffusion.py#L22-L35) uses one noise draw $\epsilon$ to construct $x_3$ directly from $x_0$. [`train_step`](../mini_projects/nano_diffusion/train.py#L121-L130) compares the prediction from `model(x_t, t)` with that same draw. The training example is identical whether the sampler will later go from $3$ to $2$ or from $3$ to $1$. The [sampler](../mini_projects/nano_diffusion/sample.py#L17-L26) uses the prediction to compute the next state.

### What changes when we shuffle one column?

The tutor proposed 100 pairs of $(x_1,x_3)$ for one fixed $x_0$, with a shared noise draw within each pair. Given that shuffling the first column preserves both columns’ values, Juan named the distinction on his first response.

> I think we lost the relationship between x_1 and x_3, we no longer know which x_1 was generated using the same noise as a given x_3. So the marginals stay the same but the joint distribution changes, right?

Yes. Swapping distinct entries changes the empirical joint distribution while preserving both empirical marginals. More precisely, the rows no longer reliably identify the original pairs. In this example, knowing $x_0$ and the schedule would let us recover the noise from each entry and match the pairs again. [How the pairing affects a single pixel](../notes/w19_ddim_sampling.md#what-can-change-between-two-times)
