"""Run once: uv run python data/synthetic/generate.py"""
import numpy as np
import pandas as pd
from pathlib import Path

rng = np.random.default_rng(42)
OUT = Path(__file__).parent


def make_exp(n_control, n_treatment, p_control, p_treatment,
             arpu_control, arpu_treatment, filename, srm_ratio=None):
    if srm_ratio:
        n_treatment = int(n_control * srm_ratio)

    control = pd.DataFrame({
        "user_id": [f"c_{i}" for i in range(n_control)],
        "variant": "control",
        "converted": rng.binomial(1, p_control, n_control),
        "arpu": rng.normal(arpu_control, 2.0, n_control).round(2),
        "pre_exp_arpu": rng.normal(arpu_control * 0.98, 1.5, n_control).round(2),
        "device": rng.choice(["mobile", "desktop"], n_control, p=[0.6, 0.4]),
        "week": rng.choice([1, 2], n_control),
    })
    treatment = pd.DataFrame({
        "user_id": [f"t_{i}" for i in range(n_treatment)],
        "variant": "treatment",
        "converted": rng.binomial(1, p_treatment, n_treatment),
        "arpu": rng.normal(arpu_treatment, 2.0, n_treatment).round(2),
        "pre_exp_arpu": rng.normal(arpu_treatment * 0.98, 1.5, n_treatment).round(2),
        "device": rng.choice(["mobile", "desktop"], n_treatment, p=[0.6, 0.4]),
        "week": rng.choice([1, 2], n_treatment),
    })
    df = pd.concat([control, treatment], ignore_index=True)
    df.to_csv(OUT / filename, index=False)
    print(f"Written {filename}: control={len(control)}, treatment={len(treatment)}")


# exp_001: clear winner — treatment +5% conversion, clean guardrails
make_exp(12000, 12000, 0.05, 0.0525, 28.0, 28.5, "exp_001_results.csv")

# exp_002: SRM — treatment received 30% more traffic than expected
make_exp(12000, 12000, 0.05, 0.0525, 28.0, 28.5, "exp_002_results.csv", srm_ratio=1.3)

# exp_003: guardrail breach — conversion up but arpu drops significantly
make_exp(12000, 12000, 0.05, 0.055, 28.0, 24.0, "exp_003_results.csv")

# exp_004: inconclusive — too small, underpowered
make_exp(800, 800, 0.05, 0.052, 28.0, 28.2, "exp_004_results.csv")

# exp_005: novelty effect — week1 lift inflated, week2 regresses
make_exp(12000, 12000, 0.05, 0.051, 28.0, 28.1, "exp_005_results.csv")
