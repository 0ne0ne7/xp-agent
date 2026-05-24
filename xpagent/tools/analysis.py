from __future__ import annotations
import numpy as np
import pandas as pd
from scipy import stats
from xpagent.models.analysis import BayesianResult, FrequentistResult, SegmentResult


def frequentist_test(
    control: dict[str, int],
    treatment: dict[str, int],
) -> FrequentistResult:
    n1, x1 = control["n"], control["conversions"]
    n2, x2 = treatment["n"], treatment["conversions"]
    p1 = x1 / n1
    p2 = x2 / n2
    p_pool = (x1 + x2) / (n1 + n2)
    se = np.sqrt(p_pool * (1 - p_pool) * (1 / n1 + 1 / n2))
    z = (p2 - p1) / se if se > 0 else 0.0
    p_value = float(2 * (1 - stats.norm.cdf(abs(z))))
    se_diff = np.sqrt(p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2)
    return FrequentistResult(
        p_value=p_value,
        statistic=float(z),
        ci_low=float((p2 - p1) - 1.96 * se_diff),
        ci_high=float((p2 - p1) + 1.96 * se_diff),
        relative_lift=float((p2 - p1) / p1) if p1 > 0 else 0.0,
        significant=p_value < 0.05,
    )


def bayesian_analysis(
    control: dict[str, int],
    treatment: dict[str, int],
    n_samples: int = 100_000,
) -> BayesianResult:
    rng = np.random.default_rng(42)
    alpha_c = control["conversions"] + 1
    beta_c = control["n"] - control["conversions"] + 1
    alpha_t = treatment["conversions"] + 1
    beta_t = treatment["n"] - treatment["conversions"] + 1
    samples_c = rng.beta(alpha_c, beta_c, n_samples)
    samples_t = rng.beta(alpha_t, beta_t, n_samples)
    diff = samples_t - samples_c
    return BayesianResult(
        prob_treatment_better=float(np.mean(samples_t > samples_c)),
        expected_loss=float(np.mean(np.maximum(samples_c - samples_t, 0))),
        credible_interval_low=float(np.percentile(diff, 2.5)),
        credible_interval_high=float(np.percentile(diff, 97.5)),
    )


def cuped_adjustment(
    data: pd.DataFrame,
    covariate: str,
    metric: str,
) -> pd.DataFrame:
    theta = data[metric].cov(data[covariate]) / data[covariate].var()
    data = data.copy()
    data[f"{metric}_cuped"] = data[metric] - theta * (data[covariate] - data[covariate].mean())
    return data


def effect_size(delta: float, pooled_std: float) -> float:
    return delta / pooled_std if pooled_std != 0 else 0.0


def segment_breakdown(
    data: pd.DataFrame,
    dimensions: list[str],
) -> list[SegmentResult]:
    results = []
    for dim in dimensions:
        for val in data[dim].unique():
            subset = data[data[dim] == val]
            ctrl = subset[subset["variant"] == "control"]
            trt = subset[subset["variant"] == "treatment"]
            if len(ctrl) == 0 or len(trt) == 0:
                continue
            p_c = ctrl["converted"].mean()
            p_t = trt["converted"].mean()
            lift = (p_t - p_c) / p_c if p_c > 0 else 0.0
            results.append(SegmentResult(
                dimension=dim,
                value=str(val),
                relative_lift=float(lift),
                n_control=len(ctrl),
                n_treatment=len(trt),
            ))
    return results
