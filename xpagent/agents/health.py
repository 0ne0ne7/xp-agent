from __future__ import annotations
from datetime import date
import pandas as pd
from xpagent.claude_cli import call_claude
from xpagent.models.brief import ExperimentBrief
from xpagent.models.health import (
    GuardrailStatus, HealthReport, SRMResult, NoveltyResult, StoppingDecision
)
from xpagent.tools.health import (
    check_srm, monitor_guardrails, detect_novelty_effect, sequential_test
)


class HealthAgent:
    def run(self, brief: ExperimentBrief, data: pd.DataFrame) -> HealthReport:
        ctrl = data[data["variant"] == "control"]
        trt  = data[data["variant"] == "treatment"]

        srm = check_srm(len(ctrl), len(trt))
        if srm.status == "SRM_DETECTED":
            return HealthReport(
                date=date.today().isoformat(),
                overall_status="PAUSED",
                srm=srm,
                guardrails={},
                novelty_effect=NoveltyResult(detected=False),
                early_stop=StoppingDecision(recommended=False, reason="paused due to SRM"),
                actions=["PAUSED: SRM detected — investigate traffic allocation immediately."],
            )

        guardrails = monitor_guardrails(
            metrics={
                "arpu":        float(trt["arpu"].mean()),
                "return_rate": float((trt["converted"] == 0).mean()),
            },
            thresholds={"arpu": {"min": 25.0}, "return_rate": {"max": 0.05}},
        )

        if "week" in data.columns:
            w1c = data[(data["variant"] == "control")   & (data["week"] == 1)]
            w2c = data[(data["variant"] == "control")   & (data["week"] == 2)]
            w1t = data[(data["variant"] == "treatment") & (data["week"] == 1)]
            w2t = data[(data["variant"] == "treatment") & (data["week"] == 2)]
            w1_lift = float(w1t["converted"].mean() - w1c["converted"].mean()) if len(w1c) and len(w1t) else 0.0
            w2_lift = float(w2t["converted"].mean() - w2c["converted"].mean()) if len(w2c) and len(w2t) else 0.0
            novelty = detect_novelty_effect({"lift": w1_lift, "n": len(w1c)}, {"lift": w2_lift, "n": len(w2c)})
        else:
            novelty = NoveltyResult(detected=False)

        stop = sequential_test(
            cumulative_n=len(ctrl) + len(trt),
            cumulative_conversions_c=int(ctrl["converted"].sum()),
            cumulative_conversions_t=int(trt["converted"].sum()),
            total_n_planned=brief.sample_size_per_variant * 2,
        )

        any_red   = any(s == GuardrailStatus.RED   for s in guardrails.values())
        any_amber = any(s == GuardrailStatus.AMBER for s in guardrails.values())
        overall   = "RED" if any_red else ("AMBER" if any_amber else "GREEN")

        actions_prompt = (
            f"List 1-3 concrete monitoring actions for an A/B experiment health check. "
            f"Return as plain bullet points.\n"
            f"Overall status: {overall}\n"
            f"Guardrails: { {k: v.value for k, v in guardrails.items()} }\n"
            f"Novelty effect: {novelty.detected}\n"
            f"Early stop recommended: {stop.recommended}"
        )
        actions_text = call_claude(actions_prompt)
        actions = [line.lstrip("•- ").strip() for line in actions_text.splitlines() if line.strip()]

        return HealthReport(
            date=date.today().isoformat(),
            overall_status=overall,
            srm=srm,
            guardrails=guardrails,
            novelty_effect=novelty,
            early_stop=stop,
            actions=actions,
        )
