from __future__ import annotations
import pandas as pd
from xpagent.claude_cli import call_claude
from xpagent.models.analysis import AnalysisReport
from xpagent.models.brief import ExperimentBrief
from xpagent.tools.health import check_srm
from xpagent.tools.analysis import (
    frequentist_test, bayesian_analysis, effect_size, segment_breakdown
)


class AnalysisAgent:
    def run(self, brief: ExperimentBrief, data: pd.DataFrame) -> AnalysisReport:
        ctrl = data[data["variant"] == "control"]
        trt = data[data["variant"] == "treatment"]

        srm = check_srm(len(ctrl), len(trt))
        if srm.status == "SRM_DETECTED":
            return AnalysisReport(
                exp_id=brief.exp_id,
                status="INVALID",
                srm=srm.model_dump(),
                narrative=(
                    f"Sample Ratio Mismatch detected (p={srm.p_value:.4f}). "
                    f"Control n={srm.control_n}, Treatment n={srm.treatment_n}. "
                    "Results are invalid — investigate traffic allocation before proceeding."
                ),
            )

        c = {"n": len(ctrl), "conversions": int(ctrl["converted"].sum())}
        t = {"n": len(trt),  "conversions": int(trt["converted"].sum())}
        freq = frequentist_test(c, t)
        bayes = bayesian_analysis(c, t)
        d = effect_size(
            delta=abs(t["conversions"] / t["n"] - c["conversions"] / c["n"]),
            pooled_std=0.05,
        )
        segments = segment_breakdown(data, ["device"]) if "device" in data.columns else []
        status = "VALID" if freq.significant else "INCONCLUSIVE"

        narrative = call_claude(
            f"Summarise this A/B experiment analysis in 2-3 sentences for a product manager:\n"
            f"Experiment: {brief.exp_id}, Metric: {brief.primary_metric}\n"
            f"Control: {c['n']} users, {c['conversions']} conversions ({c['conversions']/c['n']:.2%})\n"
            f"Treatment: {t['n']} users, {t['conversions']} conversions ({t['conversions']/t['n']:.2%})\n"
            f"p-value: {freq.p_value:.4f}, relative lift: {freq.relative_lift:.2%}\n"
            f"Bayesian P(treatment>control): {bayes.prob_treatment_better:.2%}\n"
            f"Status: {status}"
        )

        return AnalysisReport(
            exp_id=brief.exp_id,
            status=status,
            srm=srm.model_dump(),
            frequentist=freq,
            bayesian=bayes,
            effect_size_cohens_d=d,
            segments=segments,
            narrative=narrative,
        )
