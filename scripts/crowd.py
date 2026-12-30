"""Draws a year of GitHub contributions as a football crowd.

Every fan is one day. Weeks run left to right, Sunday is the back row, and
days with contributions glow. Uses only the Python standard library.

    GITHUB_TOKEN=... python3 scripts/crowd.py <user> <output.svg>
    python3 scripts/crowd.py --data calendar.json <output.svg>
"""
import datetime
import json
import math
import os
import random
import sys
import urllib.request

W, H = 1200, 470
LOOP = 9.0          # seconds in one full loop
WAVE = (0.4, 4.4)   # when the wave leaves the left and reaches the right
GOAL = 4.9          # when the ball hits the net
FRONT = 318         # y of the front row in the middle of the stand
LEVELS = ["NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE"]
COLOURS = ["#263d32", "#5fb35a", "#8fcf4a", "#b4e648", "#dcff5c"]
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"
QUERY = """query($login:String!){user(login:$login){contributionsCollection{contributionCalendar{
totalContributions weeks{contributionDays{date weekday contributionCount contributionLevel}}}}}}"""


def fetch(user):
    body = json.dumps({"query": QUERY, "variables": {"login": user}}).encode()
    req = urllib.request.Request("https://api.github.com/graphql", body, {
        "Authorization": "Bearer " + os.environ["GITHUB_TOKEN"], "User-Agent": "contribution-crowd"})
    with urllib.request.urlopen(req, timeout=30) as res:
        reply = json.load(res)
    if reply.get("errors") or not reply["data"]["user"]:
        sys.exit("GitHub did not return a calendar: %s" % reply.get("errors"))
    return reply["data"]["user"]["contributionsCollection"]["contributionCalendar"]


def keyframes(name, points):
    return "@keyframes %s{%s}" % (name, "".join("%.2f%%{%s}" % (100 * t / LOOP, css) for t, css in points))


def seat(week, weeks, row):
    """Screen position and size of a seat. The stand curves towards the viewer at both ends."""
    u = 2 * week / (weeks - 1) - 1
    size = 0.8 + 0.3 * u * u
    x = W / 2 + 562 * u * (0.8 + 0.1 * u * u) / 0.9
    return x, FRONT + 16 * u * u - (6 - row) * 32 * size, size


def stats(calendar):
    days = [d for w in calendar["weeks"] for d in w["contributionDays"]]
    best = max(days, key=lambda d: d["contributionCount"])
    run = longest = 0
    for d in days:
        run = run + 1 if d["contributionCount"] else 0
        longest = max(longest, run)
    say = lambda n, word: "%s %s%s" % (format(n, ","), word, "" if n == 1 else "s")
    out = [say(calendar["totalContributions"], "contribution") + " in the last year",
           say(sum(d["contributionCount"] > 0 for d in days), "active day")]
    if best["contributionCount"]:
        date = datetime.date.fromisoformat(best["date"])
        out += ["best day: %d on %d %s" % (best["contributionCount"], date.day, date.strftime("%b")),
                "longest streak: " + say(longest, "day")]
    return out


def draw(calendar):
    rng = random.Random(7)
    weeks = calendar["weeks"]
    n = len(weeks)
    css = [
        keyframes("jump", [(0, "transform:none"), (.22, "transform:translateY(-17px)"), (.55, "transform:none"),
                           (LOOP, "transform:none")]),
        keyframes("arms", [(0, "transform:scaleY(0)"), (.16, "transform:scaleY(1)"), (.42, "transform:scaleY(1)"),
                           (.6, "transform:scaleY(0)"), (LOOP, "transform:scaleY(0)")]),
        keyframes("party", [(0, "transform:none"), (GOAL, "transform:none")] + [
            (GOAL + .1 + i * .19, "transform:translateY(%dpx)" % (-11 if i % 2 == 0 else 0)) for i in range(12)]
            + [(LOOP, "transform:none")]),
        keyframes("cheer", [(0, "transform:scaleY(0)"), (GOAL, "transform:scaleY(0)"), (GOAL + .12, "transform:scaleY(1)"),
                            (GOAL + 2.1, "transform:scaleY(1)"), (GOAL + 2.4, "transform:scaleY(0)"), (LOOP, "transform:scaleY(0)")]),
        ".j{animation:jump %gs ease-out infinite backwards}.a{animation:arms %gs infinite backwards}" % (LOOP, LOOP),
        ".p{animation:party %gs infinite}.r{animation:cheer %gs infinite}" % (LOOP, LOOP),
    ]
    css += [".l%d{color:%s}" % (i, c) for i, c in enumerate(COLOURS)]

    # The crowd, back row first so nearer fans overlap the ones behind.
    fans = []
    for row in range(7):
        for w, week in enumerate(weeks):
            day = next((d for d in week["contributionDays"] if d["weekday"] == row), None)
            if not day:
                continue
            x, y, size = seat(w, n, row)
            level = LEVELS.index(day["contributionLevel"])
            delay = WAVE[0] + (WAVE[1] - WAVE[0]) * w / (n - 1) + row * .012
            style = 'style="animation-delay:%.2fs"' % delay
            if level:
                inner = ('<g class="p" style="animation-delay:%.2fs"><use href="#f"/><use href="#h" class="a" %s/>'
                         '<use href="#h" class="r"/></g>' % (rng.random() * .16, style))
            else:
                inner = '<use href="#f"/>'
            fans.append('<g transform="translate(%.1f %.1f) scale(%.2f)"><g class="j l%d" %s>%s</g></g>'
                        % (x, y, size, level, style, inner))

    # The tiers under the crowd.
    tiers = ""
    for row in range(7):
        top = [seat(w, n, row) for w in range(n)]
        line = "L".join("%.0f %.0f" % (x, y + 9 * s) for x, y, s in top[::4])
        tiers += '<path d="M-20 %.0fL%sL1220 %.0f"/>' % (top[0][1] + 11, line, top[-1][1] + 11)

    # Month names along the front of the stand.
    months, last = "", None
    for w, week in enumerate(weeks):
        date = datetime.date.fromisoformat(week["contributionDays"][0]["date"])
        if date.month != last and 0 < w < n - 1:
            x, y, _ = seat(w, n, 6)
            months += '<text x="%.0f" y="%.0f">%s</text>' % (x, y + 27, date.strftime("%b"))
        last = date.month

    # LED board: the message repeats so the scroll has no visible seam.
    message = "".join(s.upper() + "   ///   " for s in stats(calendar))
    width = len(message) * 12.0
    copies = math.ceil(W / width) + 1
    led = "".join('<text x="%.1f" y="389" textLength="%.1f" xml:space="preserve">%s</text>' % (i * width, width, message)
                  for i in range(copies))
    css.append("@keyframes led{to{transform:translateX(-%.1fpx)}}.led{animation:led %.1fs linear infinite}" % (width, width / 60))

    # Ball: rolls under the wave, hits the net, then fades and starts again.
    spin = 1080 / 12 / math.pi * 180
    css.append(keyframes("roll", [
        (0, "transform:translateX(-30px);opacity:1"), (WAVE[0], "transform:translateX(24px);opacity:1"),
        (WAVE[1], "transform:translateX(1040px);opacity:1"), (GOAL, "transform:translateX(1158px);opacity:1"),
        (GOAL + .3, "transform:translateX(1146px);opacity:1"), (LOOP - .8, "transform:translateX(1146px);opacity:1"),
        (LOOP - .5, "transform:translateX(1146px);opacity:0"), (LOOP, "transform:translateX(-30px);opacity:0")]))
    css.append(keyframes("spin", [(0, "transform:none"), (GOAL, "transform:rotate(%.0fdeg)" % (spin / 3)),
                                  (LOOP, "transform:rotate(%.0fdeg)" % (spin / 3))]))
    css.append(keyframes("net", [(0, "transform:none"), (GOAL - .02, "transform:none"), (GOAL + .1, "transform:skewX(-9deg)"),
                                 (GOAL + .3, "transform:skewX(4deg)"), (GOAL + .5, "transform:none"), (LOOP, "transform:none")]))

    # Confetti after the goal.
    confetti = ""
    for i in range(56):
        x, y0 = rng.uniform(30, 1170), rng.uniform(-100, -20)
        start, fall = GOAL + rng.uniform(0, .7), rng.uniform(1.9, 2.8)
        if i < 8:
            css.append("@keyframes c%d{0%%{transform:none;opacity:1}%.1f%%{transform:translate(%dpx,%dpx) rotate(%ddeg);opacity:1}"
                       "%.1f%%,100%%{transform:translate(%dpx,%dpx) rotate(%ddeg);opacity:0}}"
                       % (i, 26, rng.randint(-50, 50), 430, rng.randint(300, 800), 31, rng.randint(-50, 50), 500, 900))
        confetti += ('<rect x="%.0f" y="%.0f" width="7" height="12" rx="1.5" fill="%s" style="transform-box:fill-box;'
                     'transform-origin:center;animation:c%d %gs %.2fs linear infinite backwards"/>'
                     % (x, y0, rng.choice(["#d6ff4f", "#ff8a4c", "#6cc5ff", "#f3f7ef", "#ffd166"]), i % 8, LOOP, start))

    beams = ""
    for i, (x, lean) in enumerate([(120, 150), (420, 40), (780, -40), (1080, -150)]):
        css.append("@keyframes b%d{from{transform:rotate(%ddeg)}to{transform:rotate(%ddeg)}}" % (i, -5, 5))
        beams += ('<g transform="translate(%d 12)"><path d="M-8 0H8L%d 400H%dZ" fill="url(#beam)" style="animation:b%d %.1fs '
                  'ease-in-out infinite alternate"/><rect x="-26" y="-6" width="52" height="12" rx="4" fill="#f4ffe0"/></g>'
                  % (x, lean + 110, lean - 110, i, 5 + i * .8))

    mesh = "".join("M%d 402L%d 448" % (x, x + 6) for x in range(1130, 1200, 10)) + "".join("M1124 %dH1200" % y for y in range(410, 450, 9))
    label = "A stadium crowd where every fan is a day of my year on GitHub. " + ", ".join(stats(calendar)) + "."
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="{label}">
<style>{"".join(css)}@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}.a,.r{{display:none}}}}</style>
<defs>
<linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#0a1020"/><stop offset="1" stop-color="#0b1311"/></linearGradient>
<linearGradient id="beam" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#eaffd0" stop-opacity=".2"/><stop offset="1" stop-color="#eaffd0" stop-opacity="0"/></linearGradient>
<g id="f"><path d="M-8.5 11V3.5Q-8.5-2.5 0-2.5T8.5 3.5V11Z" fill="currentColor"/><circle cy="-8" r="5" fill="currentColor"/></g>
<path id="h" d="M-7 1L-10.500-14M7 1L10.500-14" stroke="currentColor" stroke-width="3.400" stroke-linecap="round"/>
<clipPath id="card"><rect width="{W}" height="{H}" rx="22"/></clipPath>
</defs>
<g clip-path="url(#card)">
<rect width="{W}" height="{H}" fill="url(#sky)"/>
<g fill="none" stroke="#1a2b24" stroke-width="3">{tiers}</g>
{"".join(fans)}
{beams}
<g font-family="{MONO}" font-size="13" fill="#9db3a6" text-anchor="middle">{months}</g>
<rect y="366" width="{W}" height="34" fill="#050a08"/><path d="M0 366H{W}M0 400H{W}" stroke="#2b4338" stroke-width="2"/>
<g class="led" font-family="{MONO}" font-size="20" font-weight="700" fill="#ff8a4c">{led}</g>
<rect y="401" width="{W}" height="69" fill="#143326"/>
<path d="{"".join("M%d 401h75v69h-75z" % x for x in range(0, W, 150))}" fill="#112b20"/><path d="M0 452H{W}" stroke="#4c7a62" stroke-width="2"/>
<g style="transform-origin:1160px 452px;animation:net {LOOP}s infinite"><path d="{mesh}" stroke="#f3f7ef" stroke-width="1" opacity=".45"/></g>
<path d="M1124 452V404H1204" fill="none" stroke="#f3f7ef" stroke-width="5" stroke-linejoin="round"/>
<g style="animation:roll {LOOP}s linear infinite"><g transform="translate(0 440)"><ellipse cy="12" rx="11" ry="3" opacity=".4"/><g style="animation:spin {LOOP}s linear infinite">
<circle r="12" fill="#fff"/><path d="M0-5L4.800-1.500L3 4H-3L-4.800-1.500ZM-3-11.600L0-9L3-11.600ZM11-4.500L8.500-2.500L10 3L11.900 1ZM-11-4.500L-8.500-2.500L-10 3L-11.900 1ZM5 10.900L5 8L9 7.500ZM-5 10.900L-5 8L-9 7.500Z" fill="#0b1311"/></g></g></g>
{confetti}
</g></svg>
'''


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--data":
        with open(sys.argv[2]) as f:
            data = json.load(f)
    elif len(sys.argv) == 3:
        data = fetch(sys.argv[1])
    else:
        sys.exit(__doc__)
    svg = draw(data)
    with open(sys.argv[-1], "w") as f:
        f.write(svg)
    print("Wrote %s (%d KB)" % (sys.argv[-1], len(svg) // 1024))
