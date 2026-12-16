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

## Day 2 — Building a pair with the same noise draw

Juan used the [direct sampling formula](../notes/w19_ddim_sampling.md#what-the-model-learns-at-one-time) to calculate $x_1$ and $x_3$ in a spreadsheet. Both rows use the same clean pixel $x_0=0.5$ and the same noise draw $\epsilon=-0.4$.

| $t$ | $\bar\alpha_t$ | Signal $\sqrt{\bar\alpha_t}\,x_0$ | Noise $\sqrt{1-\bar\alpha_t}\,\epsilon$ | $x_t$ |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 0.9 | 0.4743416490 | −0.1264911064 | 0.3478505426 |
| 3 | 0.504 | 0.3549647870 | −0.2817090698 | 0.0732557172 |

The value $x_1 \approx 0.34785054$ gives us a check for the direct jump from $x_3$ to $x_1$.

### Jumping from time 3 to time 1

Given $x_3$, the schedule, and a predictor that returns the exact draw $\hat\epsilon=-0.4$, Juan proposed both steps on his first attempt at the jump.

> I think we can solve for x_0 using x_3 and the predicted noise, and then use that x_0 and the same noise to calculate x_1 directly, right?

![Juan rearranges the forward equation to estimate the clean pixel, then reuses the same noise to reach time 1 without constructing the state at time 2.](../notes/figures/w19_day2_jump_3_to_1_handwritten.png)

The tutor checked the last line using the values on the page. It gives $0.9486(0.4999)+0.3162(-0.4)=0.34772514$, which explains Juan’s $0.3477$. Keeping full precision from the forward calculation gives $\hat x_0=0.5$ and $\hat x_1\approx 0.3478505426$, matching the spreadsheet.

The same prediction $\hat\epsilon$ belongs in both lines. On the page the last line uses $\epsilon$, which has the same value here because the predictor returns the exact draw. During sampling, the denoiser runs once at time 3. Its output supplies both the [clean estimate in Equation 9](https://arxiv.org/html/2010.02502v4#S3.E9) and the noise term in [Equation 12](https://arxiv.org/html/2010.02502v4#S4.E12) with $\sigma=0$ and [time 1 as the next retained time](https://arxiv.org/html/2010.02502v4#S4.SS2).

### Jumping from time 3 to time 0

Given $\bar\alpha_0=1$, Juan recognized that his second equation returns the clean estimate from his first.

> So the first term becomes our estimate of x_0 and the second term goes to zero, so we just get the x_0 we estimated from x_3, which in this case is 0.5, right?

$$
\sqrt{1}\,\hat x_0+\sqrt{1-1}\,\hat\epsilon=\hat x_0.
$$

The tutor confirmed that the jump returns $\hat x_0$ for any prediction. Here $\hat x_0=0.5$ because the predictor supplied the exact noise draw used to construct $x_3$.

### Why make 50 calls if we can jump straight to zero?

Asked why a sampler might take smaller jumps, Juan explained what the next call can do with the first estimate.

> I think at x_1000 we have a very noisy sample, so the  jump we do is not very good, and we only use it to estimate a clean image that's helpful to jump to a closer noise level, and if we do this, we are removing noise in incremental steps and each time our estimate of the clean image could be better

The tutor connected this to [Juan’s Week 17 derivation](w17_ddpm_worked_derivation.md#day-3--averaging-over-possible-clean-images). Under squared error the ideal denoiser predicts the average noise compatible with the input. At time 1000, many digits are plausible, so the corresponding clean estimate can look like a blurry average.

Consider the deterministic update with no clipping. If we reuse the time-1000 noise prediction at time 980, solving for the clean pixel simply undoes the calculation that built $x_{980}$. We get the same clean estimate back. Repeating this for all 50 jumps gives the same endpoint as one jump. Evaluating the denoiser again at $(x_{980},980)$ lets the estimate change. Juan’s “could be better” leaves room for individual steps to make it worse.

### The general jump

Asked to generalize $3\to1$ and substitute the clean estimate, Juan wrote the two equations for $t\to s$ and used the same $\hat\epsilon$ in both. His last line keeps $\hat x_0$ expanded inside the brackets.

![Juan’s handwritten derivation of the deterministic jump. The final line substitutes the time-t clean estimate into the update at time s.](../notes/figures/w19_day2_deterministic_jump_handwritten.png)

In his typed answer Juan combined the two square roots. The factor outside the brackets is $\sqrt{\bar\alpha_s}$ and the denominator inside is $\sqrt{\bar\alpha_t}$, giving $\sqrt{\bar\alpha_s/\bar\alpha_t}$. This matches the [deterministic DDIM update](../notes/w19_ddim_sampling.md#day-2--a-deterministic-jump).

The tutor checked both forms on all six possible jumps in the three-step schedule. With the known draw, each matched direct sampling at its destination. In particular, $3\to1$ gave $0.3478505426$ and $3\to0$ gave $0.5$.
