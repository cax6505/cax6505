"""Draws a GitHub contribution graph that tilts into 3D, one block per active day.

Uses only the Python standard library. Writes graph-dark.svg and graph-light.svg.

    GITHUB_TOKEN=... python3 scripts/graph3d.py <user> <output folder>
    python3 scripts/graph3d.py --data calendar.json <output folder>
"""
import datetime
import json
import math
import os
import sys
import urllib.request

W = 1200
LOOP = 16.0
CELL, TILE, BLOCK = 20, 16, 18
SHORTEST, TALLEST = 24, 220
TILT = (1, 0, -.3, .6)    # the graph's plane seen from above, level from left to right
LEVELS = ["NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE"]
SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"
THEMES = {
    "dark": dict(levels=["#1b222b", "#17a34a", "#2cc95f", "#4be37b", "#8dffa6"], ink="#f0f6fc", soft="#9198a1",
                 shine="#eafff0", glow=.8, sides=(.7, .42)),
    "light": dict(levels=["#e6eaef", "#6fdc8c", "#34b85a", "#1f9443", "#0b5a23"], ink="#1f2328", soft="#59636e",
                  shine="#ffffff", glow=.45, sides=(.8, .6)),
}
QUERY = """query($login:String!){user(login:$login){contributionsCollection{contributionCalendar{
totalContributions weeks{contributionDays{date weekday contributionCount contributionLevel}}}}}}"""


def fetch(user):
    body = json.dumps({"query": QUERY, "variables": {"login": user}}).encode()
    req = urllib.request.Request("https://api.github.com/graphql", body, {
        "Authorization": "Bearer " + os.environ["GITHUB_TOKEN"], "User-Agent": "contribution-graph-3d"})
    with urllib.request.urlopen(req, timeout=30) as res:
        reply = json.load(res)
    if reply.get("errors") or not reply["data"]["user"]:
        sys.exit("GitHub did not return a calendar: %s" % reply.get("errors"))
    return reply["data"]["user"]["contributionsCollection"]["contributionCalendar"]


def keyframes(name, points):
    return "@keyframes %s{%s}" % (name, "".join("%.2f%%{%s}" % (100 * t / LOOP, css) for t, css in points))


def matrix(m):
    return "transform:matrix(%s)" % ",".join("%g" % v for v in m)


def shade(colour, k):
    return "#" + "".join("%02x" % round(int(colour[i:i + 2], 16) * k) for i in (1, 3, 5))


def lift(h):
    """The step across the tilted plane that looks like moving straight up by h."""
    a, b, c, d = TILT
    det = a * d - b * c
    return c * h / det, -a * h / det


def plural(n, word):
    return "%s %s%s" % (format(n, ","), word, "" if n == 1 else "s")


def draw(calendar, theme):
    weeks = calendar["weeks"]
    days = [d for w in weeks for d in w["contributionDays"]]
    best = max(days, key=lambda d: d["contributionCount"])
    top = max(best["contributionCount"], 1)
    run = streak = 0
    for d in days:
        run = run + 1 if d["contributionCount"] else 0
        streak = max(streak, run)
    active = sum(d["contributionCount"] > 0 for d in days)

    height = lambda day: SHORTEST + (TALLEST - SHORTEST) * math.sqrt(day["contributionCount"] / top)
    # Leave just enough room above for the tallest block, its bounce and the best-day label.
    ty = max([110] + [max(height(d) + 50, height(d) * 1.12 + 10) - TILT[1] * w * CELL - TILT[3] * d["weekday"] * CELL
                      for w, week in enumerate(weeks) for d in week["contributionDays"] if d["contributionCount"]])
    floor = ty + 7 * CELL * TILT[3]    # the front edge, which stays put while the graph tilts
    H = round(floor + 122)
    tilt, flat = TILT + (91, ty), (1, 0, 0, 1, 70, floor - 7 * CELL)
    names = "transform:translate(%gpx,%gpx)"
    names_tilt, names_flat = names % (91 + TILT[2] * 7 * CELL, floor + 20), names % (70, floor + 18)

    up = "transform:translate(calc(var(--x)*%g),calc(var(--y)*%g))"
    css = [
        keyframes("tilt", [(0, matrix(flat)), (.9, matrix(flat) + ";animation-timing-function:cubic-bezier(.6,0,.2,1)"),
                           (2.3, matrix(tilt)), (14.2, matrix(tilt) + ";animation-timing-function:cubic-bezier(.6,0,.2,1)"),
                           (15.5, matrix(flat)), (LOOP, matrix(flat))]),
        keyframes("names", [(0, names_flat), (.9, names_flat + ";animation-timing-function:cubic-bezier(.6,0,.2,1)"),
                            (2.3, names_tilt), (14.2, names_tilt + ";animation-timing-function:cubic-bezier(.6,0,.2,1)"),
                            (15.5, names_flat), (LOOP, names_flat)]),
        ".names{%s;animation:names %gs infinite}" % (names_tilt, LOOP),
        keyframes("shine", [(0, "opacity:0"), (.25, "opacity:.85"), (.9, "opacity:0"), (4, "opacity:0"), (4.25, "opacity:.85"),
                            (4.9, "opacity:0"), (LOOP, "opacity:0")]),
        keyframes("ripple", [(0, up % (0, 0)), (.25, up % (1, 1)), (.7, up % (0, 0)), (4, up % (0, 0)), (4.25, up % (1, 1)),
                             (4.7, up % (0, 0)), (LOOP, up % (0, 0))]),
        keyframes("late", [(0, "opacity:0"), (5.4, "opacity:0"), (5.8, "opacity:1"), (13, "opacity:1"), (13.3, "opacity:0"),
                           (LOOP, "opacity:0")]),
        ".plane{%s;animation:tilt %gs infinite}" % (matrix(tilt), LOOP),
        ".s{animation-duration:%gs;animation-iteration-count:infinite;transform-origin:0 0}" % LOOP,
        ".w{opacity:0;animation:shine %gs infinite backwards}" % LOOP,
        ".r{animation:ripple %gs infinite backwards}" % LOOP,
        ".late{animation:late %gs infinite}" % LOOP,
        ".t{%s}" % (up % (1, 1)),
    ]
    # One rise-and-sink timeline per week keeps every block in step with the shared loop.
    for w in range(len(weeks)):
        s, e = 2.3 + w * .05, 13.2 + (len(weeks) - w) * .004
        css.append(keyframes("t%d" % w, [(0, up % (0, 0)), (s, up % (0, 0) + ";animation-timing-function:ease-out"),
                                         (s + .45, up % (1.12, 1.12)), (s + .7, up % (1, 1)), (e, up % (1, 1)),
                                         (e + .7, up % (0, 0)), (LOOP, up % (0, 0))]))
        css.append(keyframes("s%d" % w, [(0, "transform:scaleY(0)"), (s, "transform:scaleY(0);animation-timing-function:ease-out"),
                                         (s + .45, "transform:scaleY(1.12)"), (s + .7, "transform:scaleY(1)"),
                                         (e, "transform:scaleY(1)"), (e + .7, "transform:scaleY(0)"), (LOOP, "transform:scaleY(0)")]))
        css.append(".T%d{animation-name:t%d}.S%d{animation-name:s%d}" % (w, w, w, w))
    for i, c in enumerate(theme["levels"]):
        css.append(".c%d{fill:%s}.f%d{fill:%s}.e%d{fill:%s}" % (i, c, i, shade(c, theme["sides"][0]), i, shade(c, theme["sides"][1])))

    ground, glows, blocks, tag = "", "", "", ""
    for w, week in enumerate(weeks):
        for day in week["contributionDays"]:
            x, y = w * CELL, day["weekday"] * CELL
            level = LEVELS.index(day["contributionLevel"])
            sweep = 'style="animation-delay:%.2fs' % (6.4 + w * .045 + day["weekday"] * .03)
            if not level:
                lx, ly = lift(5)
                ground += ('<g transform="translate(%d %d)"><rect class="c0 r" width="16" height="16" rx="3" %s;--x:%.1fpx;--y:%.1fpx"/></g>'
                           % (x, y, sweep, lx, ly))
                continue
            h = height(day)
            vx, vy = lift(h)
            if level >= 2:
                glows += '<circle cx="%d" cy="%d" r="%d" fill="url(#g)" class="late"/>' % (x + 8, y + 8, 30 + 12 * level)
            o = (TILE - BLOCK) / 2
            blocks += (
                f'<g transform="translate({x + o:g} {y + o:g})">'
                f'<g transform="matrix({BLOCK} 0 {vx:.2f} {vy:.2f} 0 {BLOCK})"><rect class="s S{w} f{level}" width="1" height="1"/></g>'
                f'<g transform="matrix(0 {BLOCK} {vx:.2f} {vy:.2f} {BLOCK} 0)"><rect class="s S{w} e{level}" width="1" height="1"/></g>'
                f'<g class="t s T{w}" style="--x:{vx:.1f}px;--y:{vy:.1f}px"><rect class="c{level}" width="{BLOCK}" height="{BLOCK}" rx="1"/>'
                f'<rect class="w" width="{BLOCK}" height="{BLOCK}" rx="1" fill="{theme["shine"]}" {sweep}"/></g></g>')
            if day is best:
                a, b, c, d, tx, _ = tilt
                sx, sy = a * (x + 8) + c * (y + 8) + tx, b * (x + 8) + d * (y + 8) + ty - h
                date = datetime.date.fromisoformat(day["date"])
                tag = ('<g class="late" font-family="%s"><path d="M%.0f %.0fv-22" stroke="%s" stroke-width="1.5"/>'
                       '<text x="%.0f" y="%.0f" text-anchor="middle" font-size="19" fill="%s"><tspan font-weight="700" fill="%s">%d</tspan> on %d %s</text></g>'
                       % (SANS, sx, sy - 6, theme["soft"], sx, sy - 35, theme["soft"], theme["ink"], day["contributionCount"],
                          date.day, date.strftime("%b")))

    # A month is named at its first full week, unless the next month starts too close to it.
    first = [datetime.date.fromisoformat(w["contributionDays"][0]["date"]) for w in weeks]
    starts = [w for w in range(len(weeks)) if w == 0 or first[w].month != first[w - 1].month]
    months = "".join('<text x="%d">%s</text>' % (w * CELL, first[w].strftime("%b"))
                     for w, after in zip(starts, starts[1:] + [len(weeks)]) if after - w >= 3)

    label = "%s in the last year, %s, longest streak %s." % (
        plural(calendar["totalContributions"], "contribution"), plural(active, "active day"), plural(streak, "day"))
    number = lambda x, n, text: (
        '<text x="%d" y="%d" font-size="44" font-weight="700" letter-spacing="-1" fill="%s">%s</text>'
        '<text x="%d" y="%d" font-size="17" fill="%s">%s</text>' % (x, H - 34, theme["ink"], format(n, ","), x, H - 9, theme["soft"], text))
    facts = (number(49, calendar["totalContributions"], "contributions in the last year")
             + number(349, active, "active days") + number(509, streak, "days in a row, at best"))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="{label}">
<style>{"".join(css)}@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>
<defs><radialGradient id="g"><stop stop-color="{theme["levels"][3]}" stop-opacity="{theme["glow"]}"/><stop offset="1" stop-color="{theme["levels"][3]}" stop-opacity="0"/></radialGradient></defs>
<g class="plane">{ground}{glows}{blocks}</g>
<g class="names" font-family="{SANS}" font-size="15" fill="{theme["soft"]}">{months}</g>
{tag}
<g font-family="{SANS}">{facts}</g>
</svg>
'''


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--data":
        with open(sys.argv[2]) as f:
            data = json.load(f)
    elif len(sys.argv) == 3:
        data = fetch(sys.argv[1])
    else:
        sys.exit(__doc__)
    for name, theme in THEMES.items():
        path = os.path.join(sys.argv[-1], "graph-%s.svg" % name)
        with open(path, "w") as f:
            f.write(draw(data, theme))
        print("Wrote %s (%d KB)" % (path, os.path.getsize(path) // 1024))
