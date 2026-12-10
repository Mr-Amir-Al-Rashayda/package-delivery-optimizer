"""Self-contained, escaped HTML/SVG views; no network assets or plotting dependency."""
from html import escape
from .model import Problem

COLORS = ("#057a75", "#b64f31", "#6259a6", "#c08313", "#2e72af", "#a94377")


def render_svg(problem: Problem, result: dict, chart_id: str = "route-chart") -> str:
    width, height = 1100, 660
    left, top, plot_width, plot_height = 74, 142, 620, 430
    scale = min(plot_width / problem.width, plot_height / problem.height)
    def point(x, y):
        return left + x * scale, top + plot_height - y * scale
    def fmt(x):
        return f"{x:.2f}"
    packages = problem.by_id
    missing = set(result["unassigned"])
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" aria-labelledby="{escape(chart_id)}-title {escape(chart_id)}-desc">',
           f'<title id="{escape(chart_id)}-title">Package delivery routes</title>',
           f'<desc id="{escape(chart_id)}-desc">{escape(result["algorithm"].upper())}: {result["status"]}; '
           f'{len(missing)} unassigned packages. Routes include the return to the depot.</desc>',
           '<rect width="1100" height="660" fill="#f8f7f2"/>',
           '<g font-family="Segoe UI,Arial,sans-serif" fill="#202d32">',
           '<text x="54" y="43" font-size="13" letter-spacing="2" fill="#057a75">LOCAL PACKAGE DELIVERY / ROUTE EXPLORER</text>',
           f'<text x="54" y="88" font-size="32" font-weight="700">{result["algorithm"].upper()} · {result["distance_km"]:.2f} km</text>',
           f'<text x="54" y="116" font-size="15">{result["status"].upper()} · '
           f'{len(packages) - len(missing)}/{len(packages)} packages · seed {escape(str(result["seed"]))} · heuristic result</text>']
    for step in range(6):
        x = problem.width * step / 5
        y = problem.height * step / 5
        px, base_y = point(x, 0)
        _, py = point(0, y)
        end_x, _ = point(problem.width, 0)
        svg += [f'<path d="M {fmt(px)} {top} V {top + plot_height} M {left} {fmt(py)} H {fmt(end_x)}" stroke="#dce1de" fill="none"/>',
                f'<text x="{fmt(px)}" y="{base_y + 24}" text-anchor="middle" font-size="11" fill="#617176">{x:g}</text>',
                f'<text x="{left - 12}" y="{py + 4}" text-anchor="end" font-size="11" fill="#617176">{y:g}</text>']
    for i, route in enumerate(result["routes"]):
        if not route["package_ids"]:
            continue
        color = COLORS[i % len(COLORS)]
        ids = route["package_ids"]
        coords = [point(0, 0)] + [point(packages[pid].x, packages[pid].y) for pid in ids] + [point(0, 0)]
        points = " ".join(f"{fmt(x)},{fmt(y)}" for x, y in coords)
        svg.append(f'<g class="vehicle-{i + 1}"><polyline points="{points}" fill="none" stroke="{color}" stroke-width="2.5" stroke-linejoin="round" opacity="0.82"><title>Vehicle {i + 1}: depot → {escape(" → ".join(map(str, ids)))} → depot</title></polyline>')
        for order, pid in enumerate(ids, 1):
            p = packages[pid]
            x, y = point(p.x, p.y)
            svg += [f'<circle cx="{fmt(x)}" cy="{fmt(y)}" r="6" fill="{color}" stroke="#fff" stroke-width="2"><title>Package {pid}; stop {order}; priority {p.priority}; {p.weight:g} kg</title></circle>',
                    f'<text x="{x + 9:.2f}" y="{y - 8:.2f}" font-size="12" font-weight="600">{pid}</text>']
        svg.append('</g>')
    for pid in sorted(missing):
        p = packages[pid]
        x, y = point(p.x, p.y)
        svg += [f'<circle cx="{fmt(x)}" cy="{fmt(y)}" r="7" stroke="#a72e37" stroke-width="2" fill="#f8f7f2"><title>Unassigned package {pid}; {p.weight:g} kg; priority {p.priority}</title></circle>',
                f'<text x="{x + 10:.2f}" y="{y - 8:.2f}" fill="#a72e37" font-size="12">{pid}</text>']
    x, y = point(0, 0)
    svg += [f'<rect x="{x-6}" y="{y-6}" width="12" height="12" fill="#202d32" stroke="#fff" stroke-width="2"/>',
            f'<text x="{x + 12}" y="{y - 12}" font-size="12">DEPOT (0, 0)</text>',
            '<text x="740" y="153" font-size="12" letter-spacing="1.4" fill="#617176">FLEET / LOAD AND DISTANCE</text>']
    # Show the first ten vehicle summaries; full details remain in HTML and JSON.
    for i, route in enumerate(result["routes"][:10]):
        y = 187 + i * 32
        svg += [f'<rect x="741" y="{y - 11}" width="10" height="10" fill="{COLORS[i % len(COLORS)]}"/>',
                f'<text x="763" y="{y}" font-size="14">V{i + 1} · {route["load_kg"]:g}/{route["capacity_kg"]:g} kg · {route["distance_km"]:.1f} km</text>']
    svg += [f'<text x="740" y="541" font-size="13">Weighted priority inversions: {result["priority_inversions"]}</text>',
            '<text x="740" y="566" font-size="12" fill="#617176">Hover over stops for sequence and priority.</text>',
            '<text x="54" y="632" font-size="12" fill="#617176">Coordinates in km · Straight-line distances · Routes return to depot · No optimality guarantee</text>',
            '</g></svg>']
    return "\n".join(svg)


def render_html(problem: Problem, results: list[dict], *, comparison: list[dict] | None = None) -> str:
    sections = []
    if comparison is not None:
        summary_rows = []
        for row in comparison:
            distance = row["complete_distance_km"]
            objective = row["complete_objective"]
            def show(stats):
                return f"{stats['min']:.2f} / {stats['median']:.2f} / {stats['max']:.2f}" if stats else "N/A: no complete runs"
            summary_rows.append(f"<tr><th scope='row'>{escape(row['algorithm'].upper())}</th>"
                                f"<td>{row['complete_runs']}/{row['runs']} ({row['completion_rate']:.0%})</td>"
                                f"<td>{row['incomplete_runs']}</td><td>{show(distance)}</td><td>{show(objective)}</td></tr>")
        sections.append('<section id="comparison"><h2>Seed comparison</h2>'
                        '<p>All seeds use identical algorithm settings. Distance and objective statistics include complete deliveries only. '
                        'Partial schedules are counted separately; lower partial distance does not mean better full delivery.</p>'
                        '<div class="scroll"><table><thead><tr><th>Algorithm</th><th>Complete / total</th><th>Incomplete</th>'
                        '<th>Complete distance km: min / median / max</th><th>Complete objective: min / median / max</th>'
                        '</tr></thead><tbody>' + ''.join(summary_rows) + '</tbody></table></div></section>')
    for index, result in enumerate(results):
        controls = []
        rows = []
        for route in result["routes"]:
            vehicle = route["vehicle"]
            controls.append(f'<label><input type="checkbox" checked data-vehicle="{vehicle}">Vehicle {vehicle}</label>')
            sequence = " → ".join(map(str, route["package_ids"]))
            rows.append(f'<tr><th scope="row">{vehicle}</th><td>{route["load_kg"]:g} / {route["capacity_kg"]:g}</td>'
                        f'<td>{route["distance_km"]:.2f}</td><td>{"Depot → " + sequence + " → Depot" if sequence else "Unused"}</td></tr>')
        diagnostics = "".join(f'<li>{escape(message)}</li>' for message in result["diagnostics"])
        unassigned = ", ".join(map(str, result["unassigned"])) or "None"
        sections.append(f'<section id="result-{index}"><h2>{result["algorithm"].upper()} · seed {escape(str(result["seed"]))} · {result["status"]}</h2>'
                        f'<p>Search time: {result["duration_seconds"]:.3f} seconds · '
                        f'{result["evaluations"]:,} candidate evaluations · objective {result["objective"]:.2f}</p>'
                        f'{render_svg(problem, result, f"chart-{index}")}<div class="controls">{"".join(controls)}</div>'
                        f'<p><strong>Unassigned:</strong> {unassigned}. Incomplete results are partial schedules, not feasible full deliveries.</p>'
                        f'<ul>{diagnostics}</ul><div class="scroll"><table><thead><tr><th>Vehicle</th><th>Load / capacity (kg)</th><th>Distance (km)</th><th>Delivery sequence</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div></section>')
    return """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Package Delivery Optimizer — Route Explorer</title><style>
:root{color-scheme:light}*{box-sizing:border-box}body{margin:0;background:#f8f7f2;color:#202d32;font:16px/1.6 system-ui,sans-serif}main{max-width:1180px;margin:0 auto;padding:32px 24px 64px}h1{font-size:clamp(28px,5vw,46px);letter-spacing:-.04em;margin:0}h2{margin:12px 0}header{padding-bottom:24px;border-bottom:1px solid #dce1de}header small{color:#057a75;letter-spacing:.1em}section{margin-top:36px}svg{display:block;width:100%;height:auto}p{max-width:90ch;color:#4d5e64}.controls{display:flex;gap:20px;flex-wrap:wrap}label,input{cursor:pointer}input{accent-color:#057a75;margin-right:8px}table{border-collapse:collapse;width:100%;text-align:left}th,td{padding:12px;border-bottom:1px solid #dce1de;vertical-align:top}thead{color:#057a75}.scroll{overflow:auto}footer{margin-top:40px;font-size:13px;color:#617176}.hidden-route{opacity:.06}button{font:inherit;padding:8px 14px;border:1px solid #9caaa6;border-radius:4px;background:transparent;cursor:pointer}@media print{.controls,button{display:none}section{break-before:page}}
</style><main><header><small>ENCS3340 / APPLIED OPTIMIZATION</small><h1>Package Delivery Optimizer</h1><p>Capacity-aware routing with simulated annealing and a genetic algorithm. Toggle vehicle routes or hover over stops to inspect a result. Coordinates use Euclidean distance; this is a research prototype, not a road-routing service.</p><button onclick="window.print()">Print / save as PDF</button></header>""" + "".join(sections) + """<footer>Academic project by Amir Al-Rashayda and Mahmoud Zabade. Maintained edition: explicit feasibility, reproducible seeds, and independent route validation.</footer></main><script>
document.querySelectorAll('input[data-vehicle]').forEach(input=>input.addEventListener('change',()=>{input.closest('section').querySelectorAll('.vehicle-'+input.dataset.vehicle).forEach(route=>route.classList.toggle('hidden-route',!input.checked));}));
</script></html>"""
