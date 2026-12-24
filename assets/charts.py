"""Draws the charts in assets/charts, light and dark. Standard library only.

    python3 assets/charts.py

Every number here is copied from docs/study.md and docs/study-2.md. The data cut-off is 24 December 2026, 03:48 UTC.
"""
import pathlib
import statistics

OUT = pathlib.Path(__file__).resolve().parent / "charts"
THEMES = {
    "light": dict(bg="#ffffff", ink="#191919", dim="#666666", grid="#e7e7e7", base="#c2c2c2", rest="#b4b4b4",
                  blue="#257de0", orange="#f47230", aqua="#00b894"),
    "dark": dict(bg="#191919", ink="#efefef", dim="#9c9c9c", grid="#303030", base="#474747", rest="#6e6e6e",
                 blue="#338ced", orange="#e76624", aqua="#00a888")}
W, LEFT = 880, 28
SOURCE = "One developer, macOS, mostly VS Code. Data to 24 December 2026."

IDLE = [("Caught in time", 7, True), ("Compacted by hand, after the hour", 6, False), ("Missed", 15, False)]
BREAKS = [("None", 46, True), ("1 to 25%", 32, True), ("26 to 50%", 26, False), ("51 to 75%", 9, False), ("76 to 100%", 10, False)]
USAGE = [("Reading cached context", 31.9, False), ("Claude's output", 22.2, False), ("Again: after a break over the cache time", 20.6, True),
         ("Caching new content", 19.0, False), ("Again: no visible cause", 2.2, True), ("Starting a session", 1.9, False),
         ("Again: switched model", 1.2, True), ("After a compaction", 1.0, False), ("Fresh input", 0.1, False)]
RUNS = [("Next work needs none of the 12 old files", [
            ("Resume", "blue", [0.3144, 0.3152, 0.3162, 0.3174]), ("/compact first", "orange", [0.1191, 0.1208, 0.1228, 0.1281]),
            ("Handover note", "aqua", [0.0481, 0.0482, 0.0484, 0.0505])]),
        ("Needs 3 of the 12", [
            ("Resume", "blue", [0.3265, 0.3311]), ("/compact first", "orange", [0.2059, 0.2159]),
            ("Handover note", "aqua", [0.1495, 0.1643, 0.1807])]),
        ("Needs all 12", [
            ("Resume", "blue", [0.3339, 0.3377]), ("/compact first", "orange", [0.3418, 0.4528]),
            ("Handover note", "aqua", [0.3906, 0.4191])])]
WARM = [(0, 100), (1, 84), (2, 79), (4, 64), (6, 49), (8, 43), (12, 33), (16, 34), (24, 33)]
NOTE = 27
LEAVE = [("Just resume", "blue", [0.3031, 0.3019, 0.3026, 0.2992], "Everything"),
         ("Structured note", "aqua", [0.1048, 0.1179, 0.1064, 0.1112], "No settings"),
         ("Short note", "aqua", [0.0965, 0.1101, 0.1096, 0.0975], "No settings"),
         ("Keep warm, 4 hours", "rest", [0.1028, 0.1030, 0.0993, 0.1015], "Everything"),
         ("/compact", "orange", [0.0882, 0.0937, 0.1007, 0.0919], "No settings"),
         ("/compact + instruction", "orange", [0.0845, 0.0884, 0.0930, 0.0820], "No settings")]


def text(x, y, s, size=15, fill="ink", weight=400, anchor="start"):
    s = s.replace("&", "&amp;").replace("<", "&lt;")
    return '<text x="%.1f" y="%.1f" font-size="%d" font-weight="%d" fill="{%s}" text-anchor="%s">%s</text>' % (x, y, size, weight, fill, anchor, s)


def line(x1, y1, x2, y2, colour="grid", width=1, dash=""):
    return '<path d="M%.1f %.1fL%.1f %.1f" stroke="{%s}" stroke-width="%s"%s/>' % (x1, y1, x2, y2, colour, width, ' stroke-dasharray="6 4"' if dash else "")


def hbar(x, y, w, h, colour):
    r = min(4, w / 2)
    return '<path d="M%.1f %.1fh%.1fa%g %g 0 0 1 %g %gv%.1fa%g %g 0 0 1 -%g %gh-%.1fz" fill="{%s}"/>' % (
        x, y, w - r, r, r, r, r, h - 2 * r, r, r, r, r, w - r, colour)


def column(x, base, w, h, colour):
    r = min(4, h / 2)
    return '<path d="M%.1f %.1fv-%.1fa%g %g 0 0 1 %g -%gh%.1fa%g %g 0 0 1 %g %gv%.1fz" fill="{%s}"/>' % (
        x, base, h - r, r, r, r, r, w - 2 * r, r, r, r, r, h - r, colour)


def head(title, sub):
    return [text(LEFT, 42, title, 22, weight=600), text(LEFT, 68, sub, 15, "dim")]


def key(x, y, colour, label):
    return '<rect x="%.1f" y="%.1f" width="12" height="12" rx="3" fill="{%s}"/>' % (x, y - 11, colour) + text(x + 19, y, label, 14, "dim")


def idle():
    out, x0, y = head("Idle compaction caught 7 of 28 long breaks", "Breaks over one hour, from sessions of 200,000 tokens or more, once the feature had reached the app"), 300, 100
    for label, n, accent in IDLE:
        out += [text(x0 - 14, y + 17, label, 15, anchor="end"), hbar(x0, y, n * 30, 24, "blue" if accent else "rest"),
                text(x0 + n * 30 + 10, y + 17, str(n), 15, weight=600)]
        y += 42
    out += [line(x0, 90, x0, y - 8, "base"), text(LEFT, y + 22, SOURCE, 13, "dim")]
    return y + 42, out, "Bar chart of 28 long breaks: 7 caught in time, 6 compacted by hand, 15 missed"


def breaks():
    out = head("After 63% of breaks, a quarter of the old files or fewer came up again",
               "123 breaks, by share of the files used before the break that were used or named after it")
    base, x0, slot = 330, 60, 160
    for v in (0, 10, 20, 30, 40, 50):
        y = base - v * 4.4
        out += [line(x0, y, W - LEFT, y, "base" if v == 0 else "grid"), text(x0 - 10, y + 5, str(v), 13, "dim", anchor="end")]
    for i, (label, n, accent) in enumerate(BREAKS):
        x = x0 + slot * i + slot / 2
        out += [column(x - 12, base, 24, n * 4.4, "blue" if accent else "rest"), text(x, base - n * 4.4 - 9, str(n), 15, weight=600, anchor="middle"),
                text(x, base + 24, label, 14, "dim", anchor="middle")]
    out += [key(LEFT, 390, "blue", "A quarter or fewer: 78 breaks"), key(LEFT + 260, 390, "rest", "More than a quarter: 45 breaks"),
            text(LEFT, 418, SOURCE, 13, "dim")]
    return 438, out, "Column chart of 123 breaks by share of old files needed again: none 46, 1 to 25% 32, 26 to 50% 26, 51 to 75% 9, 76 to 100% 10"


def cost():
    out = head("What coming back cost, every run", "US dollars at list price, from the last step before the break to the end of the task")
    x0, scale, y = 190, 1220, 104
    top = y - 8
    for title, arms in RUNS:
        out.append(text(LEFT, y + 12, title, 15, weight=600))
        y += 34
        for name, colour, vals in arms:
            m = statistics.median(vals)
            out += [text(x0 - 16, y + 5, name, 14, "dim", anchor="end"), line(x0, y, x0 + 0.5 * scale, y)]
            out += ['<circle cx="%.1f" cy="%.1f" r="5" fill="{%s}" stroke="{bg}" stroke-width="2"/>' % (x0 + v * scale, y + (i - (len(vals) - 1) / 2) * 5, colour) for i, v in enumerate(vals)]
            out += [line(x0 + m * scale, y - 13, x0 + m * scale, y + 13, "ink", 1.5), text(W - LEFT, y + 5, "$%.2f" % m, 14, weight=600, anchor="end")]
            y += 30
        y += 16
    y -= 12
    grid = [line(x0 + v * scale / 10, top + 40, x0 + v * scale / 10, y) for v in range(6)]
    out += [text(x0 + v * scale / 10, y + 20, "$0" if v == 0 else "$0.%d0" % v, 13, "dim", anchor="middle") for v in range(6)]
    out += [text(W - LEFT, 92, "Median", 13, "dim", anchor="end"),
            text(LEFT, y + 50, "Each dot is one run; the upright line is the median. Claude Sonnet 5.5, sessions of about 110,000 tokens, 25 runs.", 13, "dim")]
    return y + 70, out[:2] + grid + out[2:], ("Dot plot of 25 runs. Median cost with no old files needed: resume 0.32, compact 0.12, note 0.05 dollars. "
                                             "With 3 of 12: 0.33, 0.21, 0.16. With all 12: 0.34, 0.40, 0.40")


def leave():
    out = head("Every way of preparing for a break cost about a third of resuming", "US dollars at list price for one break. Study 2: four sessions, six options each")
    x0, scale, y = 210, 1300, 122
    top, right = y - 18, x0 + 0.32 * 1300
    rows = []
    for name, colour, vals, kept in LEAVE:
        m = statistics.median(vals)
        rows += [text(x0 - 16, y + 5, name, 14, "dim", anchor="end"), line(x0, y, right, y)]
        rows += ['<circle cx="%.1f" cy="%.1f" r="5" fill="{%s}" stroke="{bg}" stroke-width="2"/>' % (x0 + v * scale, y + (i - 1.5) * 5, colour) for i, v in enumerate(vals)]
        rows += [line(x0 + m * scale, y - 13, x0 + m * scale, y + 13, "ink", 1.5), text(right + 62, y + 5, "$%.2f" % m, 14, weight=600, anchor="end"),
                 text(W - LEFT, y + 5, kept, 14, anchor="end")]
        y += 34
    y -= 12
    out += [line(x0 + v * scale / 10, top, x0 + v * scale / 10, y) for v in range(4)] + rows
    out += [text(x0 + v * scale / 10, y + 20, "$0" if v == 0 else "$0.%d0" % v, 13, "dim", anchor="middle") for v in range(4)]
    out += [text(right + 62, 98, "Median", 13, "dim", anchor="end"), text(W - LEFT, 98, "What Claude still knew", 13, "dim", anchor="end"),
            text(LEFT, y + 50, "Each dot is one session. All six kept every rule, decision and warning we asked about. Claude Sonnet 5.5, about 105,000 tokens.", 13, "dim")]
    return y + 70, out, ("Dot plot, four sessions per option. Median cost: resume 0.30 dollars, structured note 0.11, short note 0.10, keep warm for 4 hours 0.10, "
                         "compact 0.09, compact with an instruction 0.09. Only resume and keep warm still knew the plain settings")


def usage():
    out = head("24% of usage was context loaded a second time", "Share of cost at list price, by what the tokens were for. 23 sessions")
    out += [key(LEFT, 98, "orange", "Loaded again"), key(LEFT + 140, 98, "blue", "Everything else")]
    x0, y = 330, 118
    y0 = y - 8
    for label, v, again in USAGE:
        out += [text(x0 - 14, y + 15, label, 14, anchor="end"), hbar(x0, y, max(v * 14.5, 2), 20, "orange" if again else "blue"),
                text(x0 + max(v * 14.5, 2) + 9, y + 15, "%.1f%%" % v, 14, weight=600)]
        y += 32
    out += [line(x0, y0, x0, y - 4, "base"), text(LEFT, y + 22, SOURCE, 13, "dim")]
    return y + 42, out, "Bar chart of usage by cause. Loaded again: 20.6% after a break, 2.2% no visible cause, 1.2% switched model"


def warm():
    out = head("Keeping the cache warm could nearly match a note (simulated)",
               "Cost of 123 real breaks if a small message had kept the cache alive, as a share of what reloading cost")
    x0, x1, base = 76, W - 40, 350
    X, Y = lambda h: x0 + (x1 - x0) * h / 24, lambda v: base - v * 2.4
    for v in (0, 25, 50, 75, 100):
        out += [line(x0, Y(v), x1, Y(v), "base" if v == 0 else "grid"), text(x0 - 10, Y(v) + 5, "%d%%" % v, 13, "dim", anchor="end")]
    for h in (0, 4, 8, 12, 16, 20, 24):
        out.append(text(X(h), base + 22, str(h), 13, "dim", anchor="middle"))
    out += [text((x0 + x1) / 2, base + 46, "Hours you keep it warm before giving up", 14, "dim", anchor="middle"),
            '<path d="M%s" fill="none" stroke="{blue}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>'
            % "L".join("%.1f %.1f" % (X(h), Y(v)) for h, v in WARM)]
    out += ['<circle cx="%.1f" cy="%.1f" r="4.5" fill="{blue}" stroke="{bg}" stroke-width="2"/>' % (X(h), Y(v)) for h, v in WARM]
    out += [line(x0, Y(NOTE), x1, Y(NOTE), "dim", 1.5, dash="1"), text(x1, Y(NOTE) + 20, "Handover note, estimated: 27%", 14, "dim", anchor="end"),
            text(X(12), Y(33) - 14, "12 hours: 33%", 14, weight=600, anchor="middle"),
            text(LEFT, base + 78, "Arithmetic on past breaks, not a test. Both figures leave out quality. " + SOURCE, 13, "dim")]
    return base + 98, out, "Simulated line chart. Keeping warm for 0 hours costs 100% of reloading, 4 hours 64%, 8 hours 43%, 12 hours 33%, 24 hours 33%. A note is estimated at 27%"


def main():
    OUT.mkdir(exist_ok=True)
    for draw in (idle, breaks, cost, leave, usage, warm):
        h, body, label = draw()
        for theme, colours in THEMES.items():
            svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" role="img" aria-label="%s" '
                   'font-family="system-ui,-apple-system,\'Segoe UI\',sans-serif"><rect width="%d" height="%d" fill="{bg}"/>%s</svg>\n'
                   % (W, h, W, h, label, W, h, "".join(body)))
            for name, value in colours.items():
                svg = svg.replace("{%s}" % name, value)
            (OUT / ("%s-%s.svg" % (draw.__name__, theme))).write_text(svg, encoding="utf-8")
        print("wrote", draw.__name__)


if __name__ == "__main__":
    main()
