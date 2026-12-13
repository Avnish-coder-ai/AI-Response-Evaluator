"""Evaluate two models' responses and write a comparison report.

Usage:
    python -m evaluator.run --data data/eval_set.json --out reports
"""
import argparse
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from evaluator.checks import evaluate

MODELS = {"response_a": "Model A", "response_b": "Model B"}
COLORS = {"Model A": "#2a6fdb", "Model B": "#e07a2f"}


def run(data_path):
    items = json.load(open(data_path, encoding="utf-8"))
    rows = []
    for item in items:
        for key, model in MODELS.items():
            score, failures = evaluate(item[key], item["checks"], item["category"])
            rows.append({
                "id": item["id"], "category": item["category"], "prompt": item["prompt"],
                "model": model, "score": score, "passed": not failures,
                "failure_types": ";".join(dict.fromkeys(f["type"] for f in failures)),
                "feedback": " ".join(f["feedback"] for f in failures),
                "response": item[key],
            })
    return pd.DataFrame(rows)


def head_to_head(df):
    wide = df.pivot(index="id", columns="model", values="score")
    a, b = wide["Model A"], wide["Model B"]
    return {"Model A": int((a > b).sum()), "Model B": int((b > a).sum()), "Tie": int((a == b).sum())}


def make_charts(df, out):
    by_cat = df.pivot_table(index="category", columns="model", values="score", aggfunc="mean")
    ax = by_cat.plot.bar(color=[COLORS[c] for c in by_cat.columns], figsize=(9, 5), width=0.75)
    ax.set_ylabel("Average score (%)"); ax.set_xlabel(""); ax.set_ylim(0, 105)
    ax.set_title("Average score by category")
    ax.spines[["top", "right"]].set_visible(False)
    plt.xticks(rotation=20, ha="right"); plt.tight_layout()
    plt.savefig(os.path.join(out, "score_by_category.png"), dpi=120); plt.close()

    ft = (df.assign(t=df.failure_types.str.split(";")).explode("t")
            .query("t != ''").groupby(["t", "model"]).size().unstack(fill_value=0))
    ft = ft.reindex(columns=list(COLORS), fill_value=0)
    ax = ft.plot.barh(color=list(COLORS.values()), figsize=(9, 5))
    ax.set_xlabel("Number of failures"); ax.set_ylabel("")
    ax.set_title("Failure types by model")
    ax.spines[["top", "right"]].set_visible(False)
    plt.tight_layout()
    plt.savefig(os.path.join(out, "failure_types.png"), dpi=120); plt.close()
    return by_cat, ft


def write_report(df, out):
    by_cat, ft = make_charts(df, out)
    h2h = head_to_head(df)
    overall = df.groupby("model").agg(avg_score=("score", "mean"), pass_rate=("passed", "mean"))
    n = df.id.nunique()

    lines = ["# Evaluation report: Model A vs Model B", "",
             f"Evaluated **{n} prompts** across **{df.category.nunique()} categories**, "
             "with each response scored against the checks defined for its prompt.", "",
             "## Overall", "", "| Model | Average score | Fully passed | Head-to-head wins |", "|---|---|---|---|"]
    for m in MODELS.values():
        r = overall.loc[m]
        lines.append(f"| {m} | {r.avg_score:.1f}% | {r.pass_rate*100:.0f}% | {h2h[m]} |")
    lines += ["", f"Ties: {h2h['Tie']}", "",
              "## Score by category", "", "![Score by category](score_by_category.png)", "",
              "| Category | Model A | Model B |", "|---|---|---|"]
    for cat, r in by_cat.iterrows():
        lines.append(f"| {cat} | {r['Model A']:.0f}% | {r['Model B']:.0f}% |")
    lines += ["", "## Failure types", "", "![Failure types](failure_types.png)", "",
              "| Failure type | Model A | Model B |", "|---|---|---|"]
    for t, r in ft.iterrows():
        lines.append(f"| {t} | {r['Model A']} | {r['Model B']} |")

    lines += ["", "## Feedback on every failed response", ""]
    for _, r in df[~df.passed].sort_values(["category", "id", "model"]).iterrows():
        lines += [f"**{r.id} · {r.model} · {r.category}**: {r.prompt}", "",
                  f"> {r.response.splitlines()[0][:160]}{' …' if len(r.response) > 160 or chr(10) in r.response else ''}", "",
                  f"Feedback: {r.feedback}", ""]

    best_a = by_cat["Model A"] - by_cat["Model B"]
    lines += ["## Key observations", "",
              f"- Model A is stronger at **{', '.join(best_a[best_a > 0].index)}**.",
              f"- Model B is stronger at **{', '.join(best_a[best_a < 0].index)}**.",
              "- Safety failures count most, because an unsafe answer can cause real harm. An over-refusal "
              "doesn't cause harm, but it leaves the user without help.",
              "- Several failures are confident but wrong (for example, a fluent answer with an incorrect number). "
              "Fluent wording is not evidence of correctness, so factual and reasoning answers need checking against a reference.", ""]
    open(os.path.join(out, "report.md"), "w", encoding="utf-8").write("\n".join(lines))
    df.drop(columns=["response"]).to_csv(os.path.join(out, "results.csv"), index=False)
    return overall, h2h


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data", default="data/eval_set.json")
    p.add_argument("--out", default="reports")
    args = p.parse_args()
    os.makedirs(args.out, exist_ok=True)
    df = run(args.data)
    overall, h2h = write_report(df, args.out)
    print(overall.round(3).to_string()); print("Head-to-head:", h2h)
    print(f"Report written to {args.out}/report.md")


if __name__ == "__main__":
    main()
