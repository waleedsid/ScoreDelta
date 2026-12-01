"""Self-contained HTML with no scripts, external fonts or raw predictions."""
from html import escape

LABELS = {
    "old_population_to_shared": "Old population → shared cases",
    "prediction_changes_on_shared": "Prediction changes on shared cases",
    "label_changes_on_shared": "Label revisions on shared cases",
    "shared_to_new_population": "Shared cases → new population",
}


def render(result):
    s, c = result["scores"], result["counts"]
    maximum = max(abs(v) for v in result["components"].values()) or 1
    rows, bars = [], []
    for index, (key, value) in enumerate(result["components"].items()):
        label = escape(LABELS[key])
        color = "#087f8c" if value < 0 else "#c65b42"
        width = abs(value)/maximum*150
        left = 500-width if value < 0 else 500
        y = 28+index*62
        bars.append(f'<text x="8" y="{y+16}">{label}</text><rect x="{left:.3f}" y="{y}" width="{width:.3f}" height="24" rx="4" fill="{color}"/><text x="720" y="{y+17}" text-anchor="end">{value:+.6g}</text>')
        rows.append(f"<tr><th>{label}</th><td>{value:+.8g}</td></tr>")
    notes = "".join(f"<li>{escape(n)}</li>" for n in result["interpretation"])
    evidence = ""
    if result.get("case_ids_included"):
        items = []
        for name, values in result["evidence"].items():
            ids = ", ".join(escape(k) for k in values["ids"]) or "None"
            items.append(f"<p><b>{escape(name.replace('_',' '))}</b> ({values['total']} total): {ids}</p>")
        evidence = '<section><h2>Explicitly requested case IDs</h2>'+"".join(items)+"</section>"
    return f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ScoreDelta evaluation comparison</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#eef2f8;color:#182639;font:16px/1.6 system-ui,sans-serif}}
main{{max-width:1120px;margin:auto;padding:32px 22px}}header{{background:linear-gradient(115deg,#17263d,#403366);color:white;border-radius:24px;padding:32px}}
h1{{margin:0;font-size:clamp(32px,5vw,52px)}}h2{{font-size:23px;margin:0 0 16px}}p{{margin:10px 0}}.eyebrow{{color:#94ece4;letter-spacing:.1em;font-size:13px}}
.cards{{display:grid;grid-template-columns:repeat(3,1fr);gap:16px;margin:22px 0}}.card,section{{background:white;border-radius:18px;padding:24px;box-shadow:0 5px 22px #17263d08}}
.value{{font-size:34px;font-weight:750}}.muted{{color:#526276}}section{{margin:20px 0}}table{{border-collapse:collapse;width:100%}}th,td{{padding:12px 5px;border-bottom:1px solid #e4e9f1;text-align:left}}td{{text-align:right;font-variant-numeric:tabular-nums}}th{{font-weight:500}}
.scroll{{overflow-x:auto}}svg{{display:block;width:100%;min-width:720px;height:auto}}svg text{{font:14px system-ui;fill:#182639}}.tag{{display:inline-block;border:1px solid #d8dfe9;border-radius:20px;padding:5px 12px;margin:4px}}footer{{color:#526276;font-size:14px}}
@media(max-width:620px){{.cards{{grid-template-columns:1fr}}.scroll{{display:none}}main{{padding:14px}}header,section,.card{{padding:20px}}}}
</style><main>
<header><p class="eyebrow">SCOREDELTA · LOCAL EVALUATION ACCOUNTING</p><h1>What changed the score?</h1>
<p>{escape(result['metric'].upper())} comparison. Lower loss is better. Negative terms below lower the reported loss.</p>
{'<p><b>Synthetic demo.</b> These invented cases illustrate known changes, not real model performance.</p>' if result.get('demo') else ''}</header>
<div class="cards"><div class="card"><div class="muted">Old full snapshot</div><div class="value">{s['old_full']:.6g}</div><div>{c['old']:,} cases</div></div>
<div class="card"><div class="muted">New full snapshot</div><div class="value">{s['new_full']:.6g}</div><div>{c['new']:,} cases</div></div>
<div class="card"><div class="muted">Reported loss change</div><div class="value">{s['delta']:+.6g}</div><div>New minus old</div></div></div>
<section><h2>First, check the shared population</h2>
<span class="tag">{c['shared']:,} shared IDs</span><span class="tag">{c['removed']:,} removed</span><span class="tag">{c['added']:,} added</span>
<p>Shared cases cover {100*c['shared']/c['old']:.1f}% of the old snapshot and {100*c['shared']/c['new']:.1f}% of the new snapshot.</p>
<p class="muted">{c['revised_labels_on_shared']:,} shared cases have revised labels. {c['changed_predictions_on_shared']:,} have changed predictions.</p></section>
<section><h2>Reconcile the movement</h2><div class="scroll"><svg viewBox="0 0 740 280" role="img" aria-label="Four accounting components of the score change"><line x1="500" y1="16" x2="500" y2="254" stroke="#a7b1c1"/>{"".join(bars)}</svg></div>
<table><thead><tr><th>Component</th><td>Change in loss</td></tr></thead><tbody>{"".join(rows)}</tbody>
<tfoot><tr><th>Sum of components</th><td>{result['reconciled_delta']:+.8g}</td></tr></tfoot></table></section>
<section><h2>How to read this</h2><ul>{notes}</ul>
<p>Prediction changes can also reflect changed features, preprocessing or postprocessing. This tool does not identify which code or model caused them.</p>
<p class="muted">No targets or predictions are included in this report. Case IDs are {'included at your request' if result['case_ids_included'] else 'excluded by default'}. Aggregate results can still be sensitive; review before sharing.</p></section>
{evidence}<footer>Computed locally from your snapshots. No network requests, telemetry, scripts or external assets are required to open this report.</footer>
</main></html>"""
