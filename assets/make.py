"""Draws every image in this folder. Standard library only.

    python3 assets/make.py

The hero is a chart: each ice block is as long as its median break cost in docs/results.md.
Fonts (Bricolage Grotesque, JetBrains Mono) are under the SIL Open Font License and are embedded,
because GitHub shows SVG images without access to outside files.
"""
import base64
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
NIGHT, INK, ICE, SKY, BEAK, SNOW, DIM = "#0A1826", "#13293D", "#CFEFFF", "#5CC8FF", "#FFB224", "#FFFFFF", "#8FB3CC"
COSTS = [("resume", "just come back", 0.316), ("/compact", "tidy up before you go", 0.122),
         ("handover note", "leave a note, start fresh", 0.048)]


def fonts():
    css = ""
    for name in ("display", "mono"):
        data = base64.b64encode((HERE / "fonts" / (name + ".woff2")).read_bytes()).decode()
        css += "@font-face{font-family:%s;src:url(data:font/woff2;base64,%s) format('woff2')}" % (name, data)
    return css + ".d{font-family:display,system-ui,sans-serif;font-weight:800}.m{font-family:mono,ui-monospace,monospace}"


BODY = "M100 8c48 0 70 34 70 88v58c0 34-24 50-70 50s-70-16-70-50V96c0-54 22-88 70-88Z"
WINGS = ("M34 104C16 122 8 146 12 164c2 8 10 8 15 2l17-24ZM166 104c18 18 26 42 22 60-2 8-10 8-15 2l-17-24Z")


def penguin(mood="calm", extra="", rim=False):
    """The mark, in a 200 x 220 box. Its face is a terminal prompt. `rim` outlines it for dark backgrounds."""
    halo = '<path d="%s%s" fill="none" stroke="%s" stroke-width="13" stroke-linejoin="round"/>' % (BODY, WINGS, ICE) if rim else ""
    left = {"calm": '<path d="M70 62 86 75 70 88"/>', "strain": '<path d="M68 62 86 75 68 88"/>',
            "smug": '<path d="M68 80 Q78 66 88 80"/>'}[mood]
    right = {"calm": '<path class="cur" d="M112 88H132"/>', "strain": '<path d="M132 62 114 75 132 88"/>',
             "smug": '<path d="M112 80 Q122 66 132 80"/>'}[mood]
    return """<g>{halo}
<path d="M62 196h32a8 8 0 0 1 0 16H56a8 8 0 0 1 6-16ZM106 196h32a8 8 0 0 1 6 16h-38a8 8 0 0 1 0-16Z" fill="{beak}"/>
<path d="{wings}" fill="{ink}"/>
<path d="{body}" fill="{ink}"/>
<path d="M100 118c30 0 46 14 46 40 0 24-16 36-46 36s-46-12-46-36c0-26 16-40 46-40Z" fill="{snow}"/>
<rect x="46" y="44" width="108" height="62" rx="26" fill="{snow}"/>
<g fill="none" stroke="{ink}" stroke-width="9" stroke-linecap="round" stroke-linejoin="round">{left}{right}</g>
<path d="M86 98h28c5 0 7 5 4 9l-13 15c-3 3-7 3-10 0L82 107c-3-4-1-9 4-9Z" fill="{beak}"/>
{extra}</g>""".format(beak=BEAK, ink=INK, snow=SNOW, left=left, right=right, extra=extra, halo=halo, wings=WINGS, body=BODY)


def svg(w, h, body, css="", label=""):
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" role="img" '
            'aria-label="%s"><style>%s</style>%s</svg>\n' % (w, h, w, h, label, css, body))


BLINK = ".cur{animation:b 1.2s steps(1) infinite}@keyframes b{50%{opacity:0}}"
CALM = "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"


def logo():
    body = """<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#A9E4FF"/>
<stop offset="1" stop-color="{sky}"/></linearGradient><clipPath id="c"><rect width="256" height="256" rx="58"/></clipPath></defs>
<g clip-path="url(#c)"><rect width="256" height="256" fill="url(#g)"/>
<path d="M-10 214c50-16 90-12 138-6s90 8 140-6v70H-10Z" fill="{snow}"/>
<g transform="translate(28 22)">{p}</g></g>""".format(sky=SKY, snow="#E3F4FF", p=penguin())
    return svg(256, 256, body, BLINK + CALM, "pingu logo: a penguin whose face is a terminal prompt")


def hero(h=640, corner=28):
    w, x0, full = 1280, 330, 620
    note = ('<g transform="translate(150 120) rotate(10)"><rect width="46" height="56" rx="5" fill="%s" stroke="%s" '
            'stroke-width="4"/><path d="M10 16h26M10 27h26M10 38h16" stroke="%s" stroke-width="4" stroke-linecap="round"/></g>'
            % (SNOW, INK, SKY))
    out = ['<defs><linearGradient id="n" x1="0" y1="0" x2="0" y2="1"><stop stop-color="%s"/><stop offset="1" stop-color="#12344F"/>'
           '</linearGradient><linearGradient id="i" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#F2FBFF"/><stop offset=".5" '
           'stop-color="%s"/><stop offset="1" stop-color="#8AD6FF"/></linearGradient><clipPath id="c"><rect width="%d" height="%d" '
           'rx="%d"/></clipPath></defs><g clip-path="url(#c)"><rect width="%d" height="%d" fill="url(#n)"/>'
           '<g transform="translate(0 %d)">' % (NIGHT, ICE, w, h, corner, w, h, (h - 640) // 2)]
    for i, (x, y, r) in enumerate([(36, 40, 2), (250, 30, 1.5), (560, 26, 1.5), (840, 150, 2), (960, 44, 1.5), (1010, 150, 2),
                                   (1190, 70, 2), (1130, 190, 1.5), (420, 178, 1.5), (30, 190, 1.5)]):
        out.append('<circle class="s" style="animation-delay:-%.1fs" cx="%d" cy="%d" r="%s" fill="%s"/>' % (i * 0.7, x, y, r, ICE))
    out.append('<text class="d" x="60" y="104" font-size="60" fill="%s">Welcome back. That’ll be $0.32.</text>' % SNOW)
    out.append('<text class="m" x="62" y="146" font-size="21" fill="%s">What it costs to come back to a big Claude Code session</text>' % DIM)
    for i, (name, sub, cost) in enumerate(COSTS):
        y, size = 196 + i * 132, full * cost / COSTS[0][2]
        out.append('<text class="d" x="60" y="%d" font-size="29" fill="%s">%s</text><text class="m" x="60" y="%d" font-size="17" '
                   'fill="%s">%s</text>' % (y + 52, SNOW, name, y + 78, DIM, sub))
        out.append('<path d="M%d %dH%d" stroke="#2B5877" stroke-width="3" stroke-linecap="round"/>' % (x0, y + 108, w - 60))
        out.append('<g class="block"><rect x="%d" y="%d" width="%.1f" height="70" rx="8" fill="url(#i)"/><path d="M%d %dh%.1f" '
                   'stroke="#fff" stroke-width="4" stroke-linecap="round" opacity=".8"/></g>'
                   % (x0, y + 36, size, x0 + 10, y + 46, max(size - 20, 8)))
        mood = ("strain", "calm", "smug")[i]
        sweat = ('<path class="w" d="M176 34c7 10 10 15 10 20a10 10 0 0 1-20 0c0-5 3-10 10-20Z" fill="%s"/>' % SKY) if i == 0 else ""
        out.append('<g class="go go%d"><path d="M%.1f %dh26" stroke="%s" stroke-width="4"/><g transform="translate(%.1f %d) scale(.56)">'
                   '<g class="wad" style="animation-duration:%ss">%s</g></g><text class="m num" x="%.1f" y="%d" font-size="30" '
                   'fill="%s">$%.2f</text></g>'
                   % (i, x0 + size, y + 82, BEAK, x0 + size + 16, y - 12, (1.1, .7, .45)[i],
                      penguin(mood, sweat if i == 0 else note if i == 2 else "", rim=True), x0 + size + 146, y + 80, SNOW, cost))
    out.append('<text class="m" x="60" y="615" font-size="17" fill="%s">12 real runs, Claude Sonnet 5.5, median cost at list price. '
               'The work after the break did not need the old files.</text></g></g>' % DIM)
    css = (fonts() + ".s{animation:t 5s ease-in-out infinite}@keyframes t{50%{opacity:.25}}"
           ".wad{animation:wd 1s ease-in-out infinite;transform-origin:100px 212px}@keyframes wd{0%,100%{transform:rotate(-4deg)}50%{transform:rotate(4deg)}}"
           ".w{animation:sw 1.1s ease-in infinite}@keyframes sw{to{transform:translateY(34px);opacity:0}}"
           ".block{transform-box:fill-box;transform-origin:0 50%;animation:gr 9s cubic-bezier(.3,.1,.3,1) infinite}"
           "@keyframes gr{0%{transform:scaleX(0)}34%,100%{transform:scaleX(1)}}"
           ".num{animation:nu 9s infinite}@keyframes nu{0%,30%{opacity:0}36%,100%{opacity:1}}")
    for i, (_, _, cost) in enumerate(COSTS):
        css += (".go%d{animation:go%d 9s cubic-bezier(.3,.1,.3,1) infinite}@keyframes go%d{0%%{transform:translateX(-%.1fpx)}34%%,100%%"
                "{transform:none}}" % (i, i, i, full * cost / COSTS[0][2]))
    return svg(w, h, "".join(out), css + BLINK + CALM,
               "Three penguins pull ice blocks sized by cost. Resume 0.32 dollars, compact first 0.12, handover note 0.05")


# One real run of `python3 pingu.py`, 23 December 2026. True marks context loaded a second time.
USAGE = [("Reading cached context", 32.2, False), ("Claude's output", 23.8, False), ("Caching new content", 19.1, False),
         ("Again: after a pause", 12.7, True), ("Again: gaps inside subagents", 5.1, True),
         ("Again: switched model", 1.5, True), ("Again: other", 2.4, True), ("Starting up, compaction, input", 3.2, False)]


def terminal():
    w, h, cmd = 1280, 640, "python3 pingu.py"
    out = ['<rect width="%d" height="%d" rx="28" fill="%s"/><path d="M0 60V28a28 28 0 0 1 28-28h1224a28 28 0 0 1 28 28v32Z" '
           'fill="%s"/>' % (w, h, NIGHT, INK)]
    out += ['<circle cx="%d" cy="30" r="9" fill="%s"/>' % (38 + i * 30, c) for i, c in enumerate(("#FF6B5E", BEAK, "#4FD18B"))]
    out.append('<text class="m" x="60" y="114" font-size="25" fill="%s">&gt;</text>' % BEAK)
    for i, ch in enumerate(cmd):
        out.append('<text class="m in" style="--d:%.2fs" x="%d" y="114" font-size="25" fill="%s">%s</text>'
                   % (0.3 + i * 0.06, 92 + i * 15, SNOW, ch))
    top = max(v for _, v, _ in USAGE)
    for i, (label, v, again) in enumerate(USAGE):
        y, d = 176 + i * 45, 1.6 + i * 0.12
        out.append('<g class="in" style="--d:%.2fs"><text class="m" x="60" y="%d" font-size="22" fill="%s">%s</text>'
                   '<text class="m" x="1220" y="%d" font-size="22" text-anchor="end" fill="%s">%.1f%%</text></g>'
                   '<rect class="bar" style="--d:%.2fs" x="490" y="%d" width="%.1f" height="24" rx="5" fill="%s"/>'
                   % (d, y, BEAK if again else SNOW, label, y, BEAK if again else SNOW, v, d, y - 18, 620 * v / top,
                      BEAK if again else SKY))
    out.append('<g class="in" style="--d:2.9s"><text class="d" x="60" y="592" font-size="40" fill="%s">21.7%% was context I had '
               'already paid to load.</text></g>' % BEAK)
    css = (fonts() + ".in{animation:in 10s var(--d) both infinite}@keyframes in{0%{opacity:0}1%,100%{opacity:1}}"
           ".bar{transform-box:fill-box;transform-origin:0 50%;animation:ba 10s var(--d) cubic-bezier(.2,.7,.2,1) both infinite}"
           "@keyframes ba{0%{transform:scaleX(0)}9%,100%{transform:none}}")
    return svg(w, h, "".join(out), css + CALM, "Terminal output of pingu: 21.7 percent of cost was context loaded a second time")


# Counts from docs/results.md. One penguin is one break.
def crowd(title, sub, groups, foot, colour, label):
    """A picture where every break is a penguin. groups: (name, count, mood, colour)."""
    w, h = 1280, 640
    out = ['<defs>' + "".join('<g id="p%d">%s</g>' % (i, penguin(m, rim=True).replace(ICE, c).replace("cur", "still"))
                              for i, (_, _, m, c) in enumerate(groups)) + '</defs><rect width="%d" height="%d" rx="28" fill="%s"/>' % (w, h, NIGHT)]
    out.append('<text class="d" x="60" y="98" font-size="52" fill="%s">%s</text>' % (SNOW, title))
    out.append('<text class="m" x="62" y="138" font-size="20" fill="%s">%s</text>' % (DIM, sub))
    per = 25 if sum(g[1] for g in groups) > 90 else 12
    size = 890 / per
    lines = sum(-(-g[1] // per) for g in groups)
    step = min(size * 1.19, (392 - 18 * (len(groups) - 1)) / lines)
    size = min(size, step * 1.06)
    y, k = 172, 0
    for i, (name, count, _, c) in enumerate(groups):
        out.append('<text class="d" x="60" y="%d" font-size="25" fill="%s">%s</text><text class="m" x="60" y="%d" font-size="18" '
                   'fill="%s">%d breaks</text>' % (y + 26, c, name, y + 52, DIM, count))
        for j in range(count):
            out.append('<use class="in" style="--d:%.2fs" href="#p%d" transform="translate(%.1f %.1f) scale(%.3f)"/>'
                       % (0.4 + k * 0.012, i, 350 + j % per * size, y + j // per * step, 0.17 * step / 44))
            k += 1
        y += max(-(-count // per) * step, 60) + 18
    out.append('<text class="d" x="60" y="604" font-size="34" fill="%s">%s</text>' % (colour, foot))
    css = fonts() + ".in{animation:in 10s var(--d) both infinite}@keyframes in{0%{opacity:0}2%,100%{opacity:1}}"
    return svg(w, h, "".join(out), css + CALM, label)


def idle():
    return crowd("Claude Code has a safety net for breaks.",
                 "38 long breaks from big sessions, one developer. One penguin is one break.",
                 [("caught in time", 7, "smug", SKY), ("I compacted by hand", 7, "calm", ICE), ("missed, paid again", 24, "strain", BEAK)],
                 "It caught 7 of my 38.", BEAK, "38 long breaks: idle compaction caught 7, 7 were compacted by hand, 24 were missed")


def breaks():
    return crowd("I came back. What did I need?",
                 "124 real breaks from Claude Code. One penguin is one break. Old files needed again:",
                 [("none", 46, "smug", SKY), ("a quarter or fewer", 32, "smug", SKY), ("some", 36, "calm", ICE), ("nearly all", 10, "strain", BEAK)],
                 "6 in 10 needed a quarter of the old files, or fewer.", SKY,
                 "124 breaks: 46 needed no old files, 32 a quarter or fewer, 36 some, 10 nearly all")


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--wide":      # square corners, 16:9, for video and social cards
        pathlib.Path(sys.argv[2]).write_text(hero(720, 0), encoding="utf-8")
        return
    for name, draw in (("logo", logo), ("hero", hero), ("usage", terminal), ("breaks", breaks), ("idle", idle)):
        (HERE / (name + ".svg")).write_text(draw(), encoding="utf-8")
        print("wrote", name + ".svg")


if __name__ == "__main__":
    main()
