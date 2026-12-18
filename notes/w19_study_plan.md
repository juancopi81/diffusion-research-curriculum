# Week 19 — Can we skip 950 denoiser calls?

**Proposed for December 16–22, 2026 · Six sessions · 5 h 30 min**

You ended Week 18 by asking [what happens to the Gaussian approximation when the step gets large](../proofs/w18_ema_worked_example.md#why-step-size-matters-in-ddpm). Now try to get from $x_{1000}$ to $x_{980}$ in one call. What would that call have to do differently from the first step of your DDPM sampler?

This week you’ll build and check a DDIM sampler in [Nano-Diffusion](../mini_projects/nano_diffusion/README.md). By the end, you should be able to take one jump on paper, point to it in your code, and defend one observation from a 50-call run. The [Week 20 notebook](../CURRICULUM.md#weeks-1920--sampling-methods-ddpm-sampler--ddim) will handle the broader comparison.

## How we’ll work

In [Week 17](w17_study_plan.md) you traced a paper equation into your sampler. In [Week 18](w18_study_plan.md) you made a prediction about one stroke, then checked how typical it was across the grid. We’ll use both approaches. You try the calculation, write the sampler, and read the images first. We’ll review one question at a time. I’ll handle setup, independent checks, figures, and note cleanup.

The dates can move. Reading, discussion, and review fit inside each session. Count machine time separately. **Sunday, December 20** is free or up to 45 minutes for one unfinished step. If a check fails, resume there before interpreting samples.

### Day 1 · Wed Dec 16 · 35 min — Where does the first step land?

**First 10 minutes, paper closed.** Open [`sample_loop` and `single_step_reverse`](../mini_projects/nano_diffusion/sample.py). Imagine changing only the loop to `range(1000, 0, -20)`. After the first call, what noise level does the returned tensor represent? What label would the second call give it? Bring a sketch of those two calls. That’s enough for a short first sitting.

Then read [DDIM §4.2 and Figure 2](https://arxiv.org/html/2010.02502v4#S4.SS2). Draw the paper’s three-step example with the middle noisy state omitted. Compare [Equations 4–5](https://arxiv.org/html/2010.02502v4#S2.E4) with [Week 15’s two ways to make a noisy image](w15_forward_process_discrete.md#what-agreement-between-the-two-methods-means). In this paper $\alpha_t$ is our cumulative $\bar\alpha_t$, stored in `alpha_bar[t]`.

**Stop when** you can explain why keeping the same distribution of $x_t$ given $x_0$ at each retained time lets us reuse the noise predictor. Does that force the two samplers to follow the same path between times?

### Day 2 · Thu Dec 17 · 50 min — Build a jump you can check by hand

Use the [three-step schedule](../mini_projects/nano_diffusion/diffusion.py) with $\bar\alpha=(1,0.9,0.72,0.504)$. Take $x_0=0.5$ and a known noise draw $\epsilon=-0.4$. Use the [direct forward formula](w15_forward_process_discrete.md#the-direct-conditional-distribution) twice, once at time 3 and once at time 1, using that same draw. Set your $x_1$ aside as a check.

Now cover $x_0$. Given only $x_3$ and a predictor that returns the known draw, work out how to reach $x_1$ directly. Compare with your saved value. Try landing at time zero too. Then check [Equation 9](https://arxiv.org/html/2010.02502v4#S3.E9) and [Equation 12](https://arxiv.org/html/2010.02502v4#S4.E12) with $\sigma_t=0$ against your work.

**Stop with** a handwritten rule for a deterministic jump from $t$ to $s<t$ and one sentence on why a learned prediction might miss your target. Keep the numerical example for Day 4.

### Day 3 · Fri Dec 18 · 60 min — Put randomness back in

Read [DDIM §4.1](https://arxiv.org/html/2010.02502v4#S4.SS1) and [Equation 16 in the arXiv version](https://arxiv.org/html/2010.02502v4#S5.E16). Label the clean estimate, the part that uses predicted noise, and the fresh draw $z$. Use both endpoints $t,s$ to find the noise scale. If you simply set $z=0$ in your DDPM step, would you get deterministic DDIM? Check the other coefficients before deciding.

Return to [your Week 16 scalar example](w16_hf_ddpm_training.md#tracing-one-reverse-step). Use $t=2$, $s=1$, $\bar\alpha_2=0.64$, $\bar\alpha_1=0.8$, $x_2=0.9$, predicted noise $0.3$, and $z=-0.6$. Work it once at $\eta=0$ and once at $\eta=1$. Check the latter against your old DDPM sample and its [posterior variance](w17_ddpm_posterior_and_objective.md#day-2--deriving-the-clean-conditioned-posterior).

**Stop with** the two results and a prediction about what will change if you keep the starting noise fixed and cut the number of calls. Name one observation that would make you reconsider.

**Optional stretch, last 10 minutes.** Add $0.05$ to the noise prediction in Day 2’s example. Holding $x_3$ fixed, how much does the deterministic output move for $3\to2$ versus $3\to1$? Compare each with its own unperturbed result. Try to derive the multiplier on the prediction error. We can test it in code even if the digits are hard to read.

### Day 4 · Sat Dec 19 · 70 min — Implement the step and the loop

Start with the inputs to a single $t\to s$ step. Add it beside the [existing DDPM step](../mini_projects/nano_diffusion/sample.py), keeping the original available as a control. Let the caller choose $\eta$ between 0 and 1, supply the starting tensor, and pass a generator for fresh noise. Loop over pairs of retained times. For MNIST, [`TinyDenoiser`](../mini_projects/nano_diffusion/model.py) divides each input time by $T=1000$, so pass the original timestep labels even on a shorter path.

| Check | What should hold |
| --- | --- |
| Known noise, $3\to1$, $\eta=0$ | Match Day 2’s independently constructed $x_1$. Changing the reverse generator leaves the answer unchanged and consumes no draw. |
| Adjacent step, $\eta=1$ | Match `single_step_reverse` with the same input, prediction, and fresh draw to floating-point tolerance. This checks our DDPM variance choice. |
| Skipped step, $3\to1$, $\eta=0.5$ | Check the noise scale against Equation 16 using the two retained times. This catches code that works only at the two extremes. |
| Last jump, $s=0$ | Return the clean estimate without drawing noise, even from $t>1$. |
| Short path $3\to1\to0$ | The model sees times 3 and 1 exactly once each. The result has the input shape and finite values. |

**Stop when** those checks and the original `uv run python sample.py` checks pass from `mini_projects/nano_diffusion/`. If time runs short, keep the verified step and finish the loop before the pilot.

### Day 5 · Mon Dec 21 · 75 min — Separate the two changes

Follow the [Week 18 reload command](../mini_projects/nano_diffusion/README.md#sample-from-saved-weights). Freeze the epoch-30 **EMA weights** from `mnist_ema_30ep_2026-12-01_13-18-54_30ep.pt` under `scratch/nano_diffusion/`. This gives us [two familiar tiles](../mini_projects/nano_diffusion/experiments/ddpm_ema_mnist/README.md#what-changed-in-the-samples). Keep the saved linear schedule, six CPU threads, and seed 16. Reproduce the original EMA grid before using the new sampler.

Use the same 16 starting noise images $x_{1000}$ in all three runs. Leave A’s random draws in their original order. For B and C, recreate A’s initial batch with a separate generator reset to seed 16. Show the grids in the same order on $[-1,1]$.

| Run | Sampling path | Question |
| --- | --- | --- |
| A · DDPM | All 1,000 steps, original sampler | Can we reproduce the saved grid exactly? |
| B · DDIM, $\eta=0$ | All 1,000 steps | What changes with the sampling rule at the same number of calls? |
| C · DDIM, $\eta=0$ | $1000,980,\ldots,20,0$ | Compared with B, what changes when we skip steps? |

Count actual denoiser evaluations (NFE) per batch. Run C should take **50 calls**, a 20-fold reduction. Measure the elapsed time separately, from the first model call through the last update. Repeat C from the same starting tensor with a different reverse generator and check that the output matches.

**Stop with** three grids and a short run record in `mini_projects/nano_diffusion/experiments/ddim_mnist/README.md`. Include the command, checkpoint and weight choice, seed, time indices, $\eta$, NFE, runtime, and any failed checks. Keep the full tensors in `scratch/`.

### Day 6 · Tue Dec 22 · 40 min — What can we say about large steps?

With notes closed, explain a single $1000\to980$ jump. Then revisit row 3, column 2 and row 1, column 3. Look for a joined stroke, a gap, or a nearly blank tile. A matching position identifies the same starting noise. The final digit can change. Scan all 16 positions before drawing a conclusion.

Compare A with B, then B with C. Revisit your [Day 3 prediction about legibility](../proofs/w19_ddim_worked_example.md#prediction-before-comparing-1000-and-50-calls). Which difference, if any, can you attribute to using fewer steps? Return to your [Week 18 question](../proofs/w18_ema_worked_example.md#why-step-size-matters-in-ddpm). These grids can show a failure at this seed. They cannot tell us on their own whether a Gaussian approximation caused it. An inconclusive visual result is worth recording.

If a surprising visual difference survives your own check, an agent can repeat just that comparison with a second seed. Bring it to the regular review only if you can verify it and it changes your interpretation or next experiment. [Phase 3 study guidance](../CURRICULUM.md#phase-3--diffusion-in-depth-ddpmddimcfg-weeks-1728)

## Closing the week

Review the [DDIM sampling note](w19_ddim_sampling.md) and the run record. The [worked example](../proofs/w19_ddim_worked_example.md) keeps your reasoning, references, hints, and corrections beside each attempt. Close after your read-through with one finding, its limit, and the comparison you want to run next.

**Week 20** will reuse the sampler in `notebooks/w20_ddpm_vs_ddim_steps.ipynb`. Compare equal call budgets as well as elapsed time, legibility, and failure modes across step counts. Keep this week’s evidence for the [controlled ablations report](../CURRICULUM.md#weeks-2324-checkpoint-4--controlled-ablations-report). The [text and sprite examples](../papers/README.md#radar) can wait until after that sampler comparison.
