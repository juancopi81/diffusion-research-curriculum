# Nano-Diffusion on MNIST

Train a small DDPM to predict the noise added to 28 × 28 images. With EMA enabled, the same training run produces two sample grids per epoch. One uses the parameters Adam just updated. The other uses a running average of those parameters.

## Train

From the repository root, run `uv sync` once, then enter the project directory.

```sh
cd mini_projects/nano_diffusion
```

Choose one command. The first runs the two-epoch raw baseline, the second adds EMA, and the third extends the EMA experiment to 30 epochs from the same initialization.

```sh
OMP_NUM_THREADS=6 uv run python train.py
OMP_NUM_THREADS=6 uv run python train.py --config configs/mnist_ema_control.json
OMP_NUM_THREADS=6 uv run python train.py --config configs/mnist_ema_30ep.json
```

The first run downloads the MNIST training images and checks their checksum. Each run prints the path of its local checkpoint under `scratch/nano_diffusion/` at the repository root. The checkpoint contains the resolved config, losses, timings, grids, update count, final epoch, and final model weights. Earlier epochs have saved images. Only the final epoch has saved weights.

## Sample from saved weights

Run this from `mini_projects/nano_diffusion/`. The example uses the December 1 checkpoint. For a new run, replace the path on the first line with the one printed by `train.py`.

```sh
mnist_checkpoint=../../scratch/nano_diffusion/mnist_ema_30ep_2026-12-01_13-18-54_30ep.pt
OMP_NUM_THREADS=6 uv run python - "$mnist_checkpoint" <<'PY'
import sys

import torch
from diffusion import make_linear_schedule
from model import TinyDenoiser
from train import TrainConfig, sample_grid

run = torch.load(sys.argv[1], map_location="cpu", weights_only=True)
cfg = TrainConfig(**run["config"])
betas, alpha_bar = make_linear_schedule(cfg.T, cfg.beta_start, cfg.beta_end)

for name, key in (("raw", "model_state_dict"), ("ema", "ema_model_state_dict")):
    if run[key] is None:
        continue
    model = TinyDenoiser(timesteps=cfg.T, channels=cfg.channels)
    model.load_state_dict(run[key])
    grid = sample_grid(
        model=model,
        n_samples=cfg.n_samples,
        sample_seed=cfg.seed,
        image_shape=cfg.image_shape,
        alpha_bar=alpha_bar,
        betas=betas,
    )
    reference = run[f"{name}_sample_grids"][-1]
    print(name, tuple(grid.shape), "exact match", torch.equal(grid, reference))
PY
```

Each call to `sample_grid` restarts its own random generator. The two denoisers see identical starting noise and reverse-step draws. On the reference setup, both lines print `(16, 1, 28, 28) exact match True`. The raw-only run prints one line.

## Results

- [Two-epoch baseline](experiments/ddpm_baseline_mnist/README.md)
- [Thirty-epoch comparison of raw and EMA samples](experiments/ddpm_ema_mnist/README.md)
