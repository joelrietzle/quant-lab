"""Render standalone HTML from computed snapshots; no browser-side financial arithmetic."""

from html import escape
from pathlib import Path


def interval(event):
    if "bounds" not in event:
        return ""
    lo, hi = event["bounds"]
    if not (-1200 <= lo <= hi <= 1200):
        raise ValueError("example exceeds chart domain")
    # The fixture axes are fixed across all four time slices.
    left = 50 + lo / 24
    width = (hi - lo) / 24
    series = "retired" if event["state"] == "SUPERSEDED" else event["remaining"].lower()
    return f"""<div class="band {series}"><b>{escape(event["issuer"])}</b>
    <div class="axis"><div class="segment" style="left:{left:.3f}%;width:{width:.3f}%"></div></div>
    <span>{lo:+,} to {hi:+,}</span></div>"""


def conclusion(row):
    if row["state"] == "SUPERSEDED":
        return "Superseded by " + row["superseded_by"]
    if "amends" in row:
        return "Review correction to " + row["amends"]
    if row["cue"] == "RELIABILITY_HOLD":
        return "Reliability notice takes priority"
    if "remaining" in row:
        annual = {"BOTH_UP": "raised", "BOTH_DOWN": "lowered"}.get(
            row["annual"], row["annual"].lower()
        )
        return f"Annual {annual} · remainder {row['remaining'].lower()}"
    if "reported_bp" in row:
        return f"Sales {row['reported_bp'] / 100:+.2f}% · ex-milestone {row['excluding_milestone_bp'] / 100:+.2f}%"
    return row.get("hold", "Needs review")


def panel(snapshot):
    events = snapshot["events"]
    t = snapshot["as_of"]

    def row(r):
        return f"""<tr><td><strong>{escape(r["issuer"])}</strong> · {escape(r["id"])}</td><td>+{r["received"]}s</td>
        <td>{r["delay"]}s</td><td><span class="tag {r["state"]}">{r["state"]}</span></td><td>{escape(conclusion(r))}</td></tr>"""

    stats = [("Received", len(events))] + [
        (s.title(), sum(r["state"] == s for r in events))
        for s in ["CHECKED", "HOLD", "SUPERSEDED"]
    ]
    return f"""<article id="t{t}" {"hidden" if t != 60 else ""}>
        <div class="stats">{"".join(f"<div>{label}<b>{n:02d}</b></div>" for label, n in stats)}</div>
        <section><header><h2>Remaining revenue · revision bounds</h2><small>USD millions</small></header>
        {"".join(interval(e) for e in events)}
        <div class="band"><i></i><div class="scale"><span>−1,200</span><span>0</span><span>+1,200</span></div></div>
        <p>Ranges that cross zero are inconclusive. Gray rows preserve superseded evidence.</p></section>
        <section><header><h2>Evidence journal</h2><small>As of +{t}s</small></header>
        <div class="scroll"><table><thead><tr><th>Disclosure</th><th>Received</th><th>Delay</th><th>State</th><th>Finding</th></tr></thead>
        <tbody>{"".join(row(r) for r in events)}</tbody></table></div></section></article>"""


def page(snapshots):
    controls = "".join(
        f'''<button aria-pressed="{str(t == 60).lower()}" data-at="t{t}">+{t}s</button>'''
        for t in (s["as_of"] for s in snapshots)
    )
    return (
        Path(__file__)
        .with_name("dashboard.html")
        .read_text()
        .replace("<!-- CONTROLS -->", controls)
        .replace("<!-- PANELS -->", "".join(panel(s) for s in snapshots))
    )
