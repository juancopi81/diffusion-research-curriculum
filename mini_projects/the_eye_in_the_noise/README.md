# When does noise look back?

[Play or download the 32-second film](when_does_noise_look_back.mp4). The gold patch contains the same 2,048 dots in every shot of the eye. You can follow it with the sound off. With headphones, listen for grains of sound crowding together as the patch shrinks.

## Suggested X post

> I gave Codex my notes on inverse CDFs and change of variables. It made them look back at me.
>
> This eye starts as 131,072 dots of uniform noise. Follow the 2,048 gold ones. Where do you think they’ll land?

**Video description**  
A silver eye with a gold glint disperses into dots. A ruler shows its left half squeezing into the first quarter. On a grid of blue-gray dots, a gold rectangle shrinks as the iris forms. The gold dots end up in the glint, occupying 16% of their starting area.

## Why the ruler and the eye belong together

**The ruler.** A uniform draw $U$ picks a rank. For any one-dimensional target CDF $F$, its quantile function $F^{-1}$ puts that rank at a value with the desired distribution. For the film, choose $F(x)=\sqrt{x}$ on $[0,1]$. Its inverse squares the rank, so $X=U^2$. Exactly half the probability ends up between $0$ and $1/4$ because $U^2\leq 1/4$ precisely when $U\leq 1/2$. [Week 3 notes on universality](../../notes/w03_stat110_normal_dist.md)

**The density.** For a small interval around $u>0$, the map $x=u^2$ multiplies its length by $2u$. The probability inside moves with the interval. Dividing by its new length gives the output density $f_X(x)=1/(2\sqrt{x})$ for $0<x<1$. In two dimensions the Jacobian determinant measures how the map changes area. Smaller area with the same mass means higher average density. [Week 6 notes on transformations](../../notes/w06_stat110_transformations_convolutions.md)

**The eye.** Treat each pixel’s brightness as the relative probability of a dot landing there. Forward heat diffusion spreads that density across a periodic unit square. The score $\nabla\log p_t$ points toward greater density at each blur level. For the heat equation $\partial_t p_t=\tfrac12\Delta p_t$, the probability-flow velocity is $-\tfrac12\nabla\log p_t$ in forward time. Integrating toward earlier times carries dots uphill. Here the eye supplies the density and we calculate its score. Generative diffusion models can learn a time-dependent score from examples. [Song et al., *Score-Based Generative Modeling through Stochastic Differential Equations*](https://arxiv.org/abs/2011.13456)

## What the camera measures

- Each of the 512 × 256 source cells contains one jittered point. That keeps exactly 65,536 dots in each half. The ruler displays an equal-sized subset from each half so the stippling remains legible.
- One fixed 64 × 32 block supplies all 2,048 gold dots. We chose this block for where it lands in the iris. The on-screen area comes from transporting 512 points around its boundary. It ends at **15.70%** of its original area, a **6.37×** increase in average density.
- The target is an original AI-generated eye engraving. The solver resizes it to 880 × 495, smooths by one pixel, and adds a background of 1% of mean brightness to keep the score finite. At the initial heat time, the density differs from uniform by less than 0.000001 everywhere. At the end, the particle histogram is within 0.0053 total variation of the prepared target on a 24 × 24 grid.
- The eye on screen is rendered from the particle positions at every step. Each dot keeps its identity. In the score, the first spray of percussive grains also uses squared uniform draws to cluster its attacks in time.

## Rebuild

From the repository root, with the project environment and an FFmpeg build that includes libx264 and AAC:

```sh
uv run python mini_projects/the_eye_in_the_noise/film.py
```

The default output is the MP4 beside this file. The [transport solver](transport.py), [film renderer](film.py), [sound synthesizer](sound.py), and [target engraving](eye.png) contain everything specific to the film.
