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

## Day 3 — What happens if we just add fresh noise?

The tutor asked Juan to take the [deterministic jump](../notes/w19_ddim_sampling.md#day-2--a-deterministic-jump) with the actual forward noise $\epsilon$ and add $\sigma_t z$ without changing the other coefficients. On his first attempt, Juan treated the clean pixel as fixed, squared the noise coefficients and added their variance contributions. He applied the [Week 15 distinction between a noise coefficient and its variance](../notes/w15_forward_process_discrete.md#curves-and-images-at-an-intermediate-time) to two noise draws.

![Juan’s handwritten calculation. Conditioning on the clean pixel removes the signal variance. The two independent draws contribute one minus alpha bar at s and sigma squared.](../notes/figures/w19_day3_conditional_variance_handwritten.png)

$$
\operatorname{Var}(X_s\mid X_0=x_0)
= 0 + (1-\bar\alpha_s) + \sigma_t^2.
$$

The tutor confirmed Juan’s result. We draw $z$ independently of the pair $(X_0,\epsilon)$, so $\operatorname{Cov}(\epsilon,z\mid X_0=x_0)=0$. The original noise term already supplies the full target variance $1-\bar\alpha_s$. The fresh draw leaves the mean unchanged and adds exactly $\sigma_t^2$ to the variance.

### Solving for the coefficient

The tutor replaced the coefficient of $\epsilon$ with an unknown $c\ge 0$. Juan set the sum of the two noise variances equal to the target and solved for $c$ on his first try.

![Juan sets c squared plus sigma squared equal to the target variance, then takes the nonnegative square root.](../notes/figures/w19_day3_noise_coefficient_handwritten.png)

The tutor checked Juan’s result against [DDIM Equation 12](https://arxiv.org/html/2010.02502v4#S4.E12). With $s$ as the next retained time, his $c=\sqrt{1-\bar\alpha_s-\sigma_t^2}$ is exactly the coefficient on the noise prediction. [Why the coefficient changes](../notes/w19_ddim_sampling.md#day-3--why-the-noise-coefficient-changes)

### Setting the draw to zero

Asked to compare $z=0$ with $\sigma_t=0$, Juan used the coefficient he had just derived.

> I don't think so, because even if we set z = 0, we are still subtracting sigma_t^2 in the second term, so the coefficient multiplying the predicted noise would be smaller than the one we had yesterday, right?

The tutor confirmed the comparison and linked it to [Week 16’s reverse step](../notes/w16_hf_ddpm_training.md#tracing-one-reverse-step). Setting $z=0$ returns the conditional mean of the chosen stochastic update. [Setting the noise scale to zero](../notes/w19_ddim_sampling.md#the-draw-and-the-noise-scale) also changes the coefficient on the prediction.

### Recovering the noise scale for the jump from 2 to 1

Given [DDIM Equation 16](https://arxiv.org/html/2010.02502v4#S5.E16) in the curriculum’s notation, Juan used $\bar\alpha_2=0.64$ and $\bar\alpha_1=0.8$. On his first attempt he obtained $\sigma_{2\to1}(0)=0$ and simplified $\sigma_{2\to1}(1)$ to $\sqrt{1/9}=1/3$.

![Juan evaluates the noise scale at eta zero and one. For eta one, he combines the square roots to get the square root of 0.04 divided by 0.36, giving one third.](../notes/figures/w19_day3_noise_scale_handwritten.png)

The tutor checked the result against [Week 16’s scalar example](../notes/w16_hf_ddpm_training.md#tracing-one-reverse-step). The standard deviation supplied there was $1/3$. Squaring Juan’s result gives the [DDPM posterior variance](../notes/w19_ddim_sampling.md#choosing-the-noise-scale) $\tilde\beta_2=1/9$.

### Checking the two samples

Using the three-term update and his two noise scales, Juan calculated $\hat x_0=0.9$ once and reused it. He reported both samples to five decimal places.

> I got x_1 = 0.93915 for eta = 0 and x_1 = 0.69443 for eta = 1

![Juan’s handwritten comparison of the two updates from time 2 to time 1. Both use the same clean estimate, with a fresh noise contribution of minus 0.2 in the second update.](../notes/figures/w19_day3_ddim_ddpm_step_handwritten.png)

The tutor verified both results with full precision. For $\eta=1$, the first two terms give the Week 16 DDPM mean $0.89442719$. The draw contributes $(1/3)(-0.6)=-0.2$, so the same adjacent step reproduces the [Week 16 sample](../notes/w16_hf_ddpm_training.md#tracing-one-reverse-step). [Comparison with the deterministic step](../notes/w19_ddim_sampling.md#one-pixel-three-outcomes)

### Prediction before comparing 1,000 and 50 calls

On December 17, before seeing either grid, Juan applied his [reasoning about repeated clean estimates](#why-make-50-calls-if-we-can-jump-straight-to-zero) to the planned comparison.

> I think with 50 steps we might get less recognizable digits because we have fewer chances to improve our estimate of x_0. I would reconsider if the digits look just as good or even better with 50 steps.

The [Day 5 comparison](../notes/w19_study_plan.md#day-5--mon-dec-21--75-min--separate-the-two-changes) holds the EMA weights, the 16 starting noise images and $\eta=0$ fixed. Run B uses 1,000 calls and Run C uses 50. The tutor suggested checking legibility across all 16 pairs. A clear 3 becoming a clear 8 changes the digit’s identity while leaving it recognizable. A clear 3 becoming an ambiguous mark would support Juan’s prediction for that pair.

### A small error in the noise prediction

Keeping $x_3=0.0732557172$ fixed, Juan used the [Day 2 clean estimate](../notes/w19_ddim_sampling.md#day-2--a-deterministic-jump) with the supplied prediction $\hat\epsilon=-0.35$ in place of the original draw $\epsilon=-0.4$. On his first calculation he found $\hat x_0\approx0.4503984127$ and identified an underestimate of $0.04960158728$.

The tutor verified the sign and magnitude. The prediction increased by $0.05$, and the clean estimate decreased because the prediction enters the numerator with a minus sign. The signed error is $\hat x_0-x_0\approx-0.04960158728$.

### Comparing the two jump errors

With the two original values supplied, Juan used the same $\hat x_0$ and $\hat\epsilon$ for both destinations. He compared each new estimate with its own original value.

> I got an absolute error of 0,01563 for the jump from 3 to 2 and 0,03124 for the jump from 3 to 1, so the larger jump has almost twice the error, right?

![Juan’s spreadsheet compares two jumps from time 3. Both estimates fall below their original values, with a larger difference at time 1.](../notes/figures/w19_day3_jump_errors_spreadsheet.png)

The tutor reproduced both rows. The ratio of absolute errors is approximately $1.99892$ for this schedule. Both errors are smaller than the $0.05$ change in the noise prediction. This comparison measures the effect of one prediction error at fixed $x_3$. The [prediction about digit legibility](#prediction-before-comparing-1000-and-50-calls) still needs the two full sampling runs.

### Deriving the error multiplier

The tutor suggested substituting $\hat\epsilon=\epsilon+\delta$ in both terms of the deterministic jump, subtracting the original output and collecting $\delta$. Juan derived the [signed error multiplier](../notes/w19_ddim_sampling.md#how-far-does-one-prediction-error-move-the-sample) on his first attempt.

![Juan expands both deterministic updates, cancels the common terms and factors the change in the noise prediction out of the final difference.](../notes/figures/w19_day3_error_multiplier_handwritten.png)

The tutor checked the subtraction order. The two intermediate calculations on the page use $x_s-\hat x_s$. Juan’s final line correctly reverses both signs for $\hat x_s-x_s$. With $\delta=0.05$, the signed errors are $-0.01563083$ for $3\to2$ and $-0.03124481$ for $3\to1$. Both signs agree with the lower estimates in the spreadsheet.
