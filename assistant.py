"""Assistant: grounded answers about the current schedule.

Uses Gemini or OpenAI if an API key is supplied, otherwise built-in rule-based answers.
Only numbers from the current results/grid summary are given to the model.
"""
import requests

SYSTEM = ("You are the CarbonShift assistant. CarbonShift shifts flexible compute jobs into low-carbon "
          "grid hours. Answer briefly using ONLY the numbers in the context. If the context lacks the "
          "answer, say so and suggest running the Scheduler page. Do not invent figures.")


def build_context(result, grid, ts) -> str:
    lines = [f"Grid: current {grid['now']:.0f} gCO2/kWh, average {grid['mean']:.0f}, range {grid['min']:.0f}-{grid['max']:.0f}.",
             f"Cleanest {grid['window_hours']}h window starts {grid['cleanest_start']:%a %d %b %H:%M} "
             f"(avg {grid['cleanest_avg']:.0f}); dirtiest starts {grid['dirtiest_start']:%a %d %b %H:%M} (avg {grid['dirtiest_avg']:.0f})."]
    if result:
        lines.append(f"Latest run ({result['method']}, {len(result['rows'])} jobs, capacity "
                     f"{'none' if not result['capacity_kw'] else str(result['capacity_kw']) + ' kW'}): baseline {result['baseline_kg']:.1f} kg, "
                     f"CarbonShift {result['optimised_kg']:.1f} kg, saved {result['saved_kg']:.1f} kg ({result['saved_pct']:.1f}%).")
        for r in sorted(result["rows"], key=lambda r: -r["saved_kg"])[:5]:
            lines.append(f"- {r['job']}: {r['power_kw']} kW, moved {ts[r['baseline_start']]:%a %H:%M} -> {ts[r['optimised_start']]:%a %H:%M}, saved {r['saved_kg']:.2f} kg")
    else:
        lines.append("No schedule has been run yet.")
    return "\n".join(lines)


def rule_based(question, result, grid, ts) -> str:
    q = question.lower()
    if any(w in q for w in ("best time", "when", "window", "cleanest", "greenest")):
        return (f"The cleanest {grid['window_hours']}-hour window starts {grid['cleanest_start']:%a %d %b at %H:%M} "
                f"(about {grid['cleanest_avg']:.0f} gCO2/kWh, versus {grid['dirtiest_avg']:.0f} at the dirtiest time).")
    if not result:
        return "Run a schedule on the Scheduler page first, then ask me about the results."
    if any(w in q for w in ("job", "most", "biggest", "which")):
        top = sorted(result["rows"], key=lambda r: -r["saved_kg"])[:3]
        return "Biggest savings: " + "; ".join(f"{r['job']} ({r['saved_kg']:.2f} kg)" for r in top) + "."
    if any(w in q for w in ("save", "saving", "saved", "reduc", "how much")):
        return (f"CarbonShift cuts emissions from {result['baseline_kg']:.1f} kg to {result['optimised_kg']:.1f} kg: "
                f"{result['saved_kg']:.1f} kg saved ({result['saved_pct']:.1f}%).")
    if any(w in q for w in ("capacity", "peak", "limit")):
        cap = f"{result['capacity_kw']} kW" if result["capacity_kw"] else "no limit"
        return (f"Capacity setting: {cap}. Peak load was {result['peak_kw_baseline']:.1f} kW at baseline and "
                f"{result['peak_kw_optimised']:.1f} kW after scheduling.")
    if any(w in q for w in ("how", "why", "work", "solver", "method")):
        return (f"Each job is placed in the lowest-carbon window between its earliest start and deadline, using {result['method']}. "
                "Longer deadline flexibility means bigger savings.")
    return ("I can answer questions about your savings, the cleanest time window, which jobs saved the most, "
            "peak capacity, or how the scheduler works.")


def _gemini(prompt, key, model):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    r = requests.post(url, params={"key": key}, timeout=30,
                      json={"contents": [{"parts": [{"text": prompt}]}]})
    r.raise_for_status()
    return r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()


def _openai(prompt, key, model):
    r = requests.post("https://api.openai.com/v1/chat/completions", timeout=30,
                      headers={"Authorization": f"Bearer {key}"},
                      json={"model": model, "messages": [{"role": "system", "content": SYSTEM},
                                                         {"role": "user", "content": prompt}]})
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"].strip()


def ask(question, result, grid, ts, gemini_key="", openai_key="",
        gemini_model="gemini-2.0-flash", openai_model="gpt-4o-mini"):
    """Return (answer, source label)."""
    prompt = f"{SYSTEM}\n\nContext:\n{build_context(result, grid, ts)}\n\nQuestion: {question}"
    try:
        if gemini_key:
            return _gemini(prompt, gemini_key, gemini_model), "Gemini"
        if openai_key:
            return _openai(prompt, openai_key, openai_model), "OpenAI"
    except Exception as e:
        return rule_based(question, result, grid, ts), f"built-in (AI call failed: {type(e).__name__})"
    return rule_based(question, result, grid, ts), "built-in"
