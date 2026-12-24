"""Test 0 analyzer: reads Claude Code session files (read-only) and reports aggregates.

Standard library only. Output has counts, costs and ratios. It never prints or stores
prompt text, tool output, file paths, project names or session ids.

Usage:
    python3 -I compaction_analyzer.py --root ~/.claude/projects --out ./local-results

Thresholds are fixed in `docs/test-0-plan.md` and must not be changed after data.
Number 1 is defined there as: cache writes in the turn after a compaction PLUS the summary call,
as a share of total session cost. The summary call is not logged in transcripts, so it is
estimated (cold cache and warm cache cases). That cold/warm split is post-hoc: the plan did not
define it.
"""
import argparse
import json
import os
import re
import statistics
from collections import Counter, defaultdict
from datetime import datetime

# ---------------------------------------------------------------- prices
# USD per million tokens: (base input, 5m write, 1h write, cache read, output).
# Source: platform.claude.com/docs/en/about-claude/pricing (read 2026-12-22, re-read 2026-12-22).
# Cache read is 0.05x base on Opus 5.5/5.6 and Sonnet 5.5/5.6, 0.025x on Fable 5.1/5.2, 0.1x otherwise.
PRICES = {
    "claude-sonnet-5-5": (2.0, 2.5, 4.0, 0.10, 10.0),
    "claude-sonnet-5-6": (2.0, 2.5, 4.0, 0.10, 10.0),
    "claude-opus-5-5": (4.0, 5.0, 8.0, 0.20, 20.0),
    "claude-opus-5-6": (4.0, 5.0, 8.0, 0.20, 20.0),
    "claude-fable-5-2": (8.0, 10.0, 16.0, 0.20, 40.0),
    "claude-haiku-4-5": (1.0, 1.25, 2.0, 0.10, 5.0),
}
HAIKU55_LOW = (0.10, 0.125, 0.20, 0.01, 0.50)   # prompt up to 100,000 tokens
HAIKU55_HIGH = (0.50, 0.625, 1.0, 0.05, 2.50)   # prompt over 100,000 tokens
FAST_MODELS = {"claude-opus-5-5", "claude-opus-5-6", "claude-fable-5-2"}  # fast mode = 2x
GEO_US_MODELS = {"claude-sonnet-5-5", "claude-sonnet-5-6", "claude-opus-5-5",
                 "claude-opus-5-6", "claude-fable-5-2"}  # inference_geo "us" = 1.1x

# ------------------------------------------------- thresholds (set before data)
LONG_TURNS = 50
MIN_SESSIONS = 20
T1_PASS, T1_STOP = 0.10, 0.05      # compaction-caused cost share (rewrite + summary call)
T2_PASS, T2_STOP = 0.30, 0.15      # tool-result share of end-of-session context
T3_PASS, T3_STOP = 0.30, 0.10      # long sessions with auto-compaction

CHARS_PER_TOKEN_SUMMARY = 4.0      # estimate of summary output tokens from summary text length
TTL_5M, TTL_1H = 300.0, 3600.0

_MODEL_OK = re.compile(r"^claude-[a-z0-9.\-]{1,40}$")
_VERSION_OK = re.compile(r"^\d{1,3}\.\d{1,3}\.\d{1,4}$")
TRIGGERS = ("auto", "manual")


def safe_model(m):
    return m if isinstance(m, str) and _MODEL_OK.match(m) else "other"


def safe_trigger(t):
    return t if t in TRIGGERS else "other"


def price_key(model):
    """Return a PRICES key for a model id, or None if unknown."""
    if not isinstance(model, str):
        return None
    if model in PRICES:
        return model
    if model.startswith("claude-haiku-4-5"):
        return "claude-haiku-4-5"
    if model.startswith("claude-haiku-5-5"):
        return "claude-haiku-5-5"
    return None


def rates_for(model, prompt_tokens):
    key = price_key(model)
    if key is None:
        return None, None
    if key == "claude-haiku-5-5":
        return key, (HAIKU55_HIGH if prompt_tokens > 100000 else HAIKU55_LOW)
    return key, PRICES[key]


def _mult(key, speed, geo):
    m = 1.0
    if speed == "fast" and key in FAST_MODELS:
        m *= 2.0
    if geo == "us" and key in GEO_US_MODELS:
        m *= 1.1
    return m


def price_parts(t):
    """USD cost of one normalised turn split by part, or None for an unknown model."""
    prompt = t["in"] + t["read"] + t["w5"] + t["w1"]
    key, r = rates_for(t["model"], prompt)
    if r is None:
        return None
    m = _mult(key, t["speed"], t["geo"]) / 1e6
    return {"in": t["in"] * r[0] * m, "w5": t["w5"] * r[1] * m, "w1": t["w1"] * r[2] * m,
            "read": t["read"] * r[3] * m, "out": t["out"] * r[4] * m}


def price_turn(t):
    p = price_parts(t)
    return None if p is None else sum(p.values())


def write_price(t):
    """Blended USD per cache-write token for this turn (its own 5m/1h mix)."""
    prompt = t["in"] + t["read"] + t["w5"] + t["w1"]
    key, r = rates_for(t["model"], prompt)
    if r is None:
        return None
    n = t["w5"] + t["w1"]
    m = _mult(key, t["speed"], t["geo"]) / 1e6
    if n == 0:
        return r[1] * m
    return (t["w5"] * r[1] + t["w1"] * r[2]) / n * m


def summary_call_usd(t_ref, pre_tokens, out_tokens):
    """Estimated USD of the (unlogged) summary call. Returns dict or None.

    cold: the whole pre-compaction context is processed uncached and written to cache (5m write
          price; cold_1h uses the 1h write price).
    warm: the context is read from cache at the cache-read price.
    Both add the summary output at the output price. Not counted: summary thinking tokens,
    the summarisation instruction, any later re-reads or re-writes of the summary itself.
    """
    key, r = rates_for(t_ref["model"], pre_tokens)
    if r is None:
        return None
    m = _mult(key, t_ref["speed"], t_ref["geo"]) / 1e6
    out = out_tokens * r[4] * m
    return {"cold": pre_tokens * r[1] * m + out, "cold_1h": pre_tokens * r[2] * m + out,
            "cold_plain": pre_tokens * r[0] * m + out,   # uncached input, no cache write
            "warm": pre_tokens * r[3] * m + out}


# ------------------------------------------------------------- normalise
def _int(v):
    return v if isinstance(v, int) and not isinstance(v, bool) else None


def _secs(ts):
    """ISO timestamp to epoch seconds, or None."""
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
    except (ValueError, AttributeError):
        return None


def normalise_assistant(obj, is_sub_path):
    """Turn a raw assistant entry into a flat record, or None if it has no usage."""
    m = obj.get("message")
    if not isinstance(m, dict):
        return None
    u = m.get("usage")
    if not isinstance(u, dict):
        return None
    model = m.get("model")
    if model == "<synthetic>":
        return None
    i, o = _int(u.get("input_tokens")), _int(u.get("output_tokens"))
    r, c = _int(u.get("cache_read_input_tokens")), _int(u.get("cache_creation_input_tokens"))
    complete = None not in (i, o, r, c)
    i, o, r, c = (x or 0 for x in (i, o, r, c))
    cc = u.get("cache_creation") if isinstance(u.get("cache_creation"), dict) else {}
    w1 = _int(cc.get("ephemeral_1h_input_tokens")) or 0
    w5 = _int(cc.get("ephemeral_5m_input_tokens")) or 0
    split_gap = 0
    if w1 + w5 < c:          # unsplit remainder counts as 5m (cheaper write); flagged
        split_gap = c - (w1 + w5)
        w5 += split_gap
    return {
        "id": m.get("id") if isinstance(m.get("id"), str) else obj.get("requestId"),
        "session": obj.get("sessionId") if isinstance(obj.get("sessionId"), str) else "?",
        "agent": obj.get("agentId") if isinstance(obj.get("agentId"), str) else None,
        "ts": obj.get("timestamp") if isinstance(obj.get("timestamp"), str) else "",
        "model": model if isinstance(model, str) else None,
        "side": bool(obj.get("isSidechain")) or is_sub_path,
        "in": i, "out": o, "read": r, "w5": w5, "w1": w1, "split_gap": split_gap,
        "speed": u.get("speed") if isinstance(u.get("speed"), str) else None,
        "geo": u.get("inference_geo") if isinstance(u.get("inference_geo"), str) else None,
        "complete": complete,
        "version": obj.get("version") if isinstance(obj.get("version"), str) else None,
        "entry": obj.get("entrypoint") if isinstance(obj.get("entrypoint"), str) else None,
    }


def tool_result_chars(obj):
    """List of (tool_use_id, char_count) for tool_result blocks in a user entry. No text kept."""
    m = obj.get("message")
    if not isinstance(m, dict) or not isinstance(m.get("content"), list):
        return []
    out = []
    for b in m["content"]:
        if isinstance(b, dict) and b.get("type") == "tool_result":
            c, n = b.get("content"), 0
            if isinstance(c, str):
                n = len(c)
            elif isinstance(c, list):
                n = sum(len(x.get("text", "")) for x in c
                        if isinstance(x, dict) and isinstance(x.get("text"), str))
            tid = b.get("tool_use_id") if isinstance(b.get("tool_use_id"), str) else None
            out.append((tid, n))
    return out


def user_text_chars(obj):
    """Character count of a user entry's text (used only for the compaction summary length)."""
    m = obj.get("message")
    if not isinstance(m, dict):
        return 0
    c = m.get("content")
    if isinstance(c, str):
        return len(c)
    if isinstance(c, list):
        return sum(len(x.get("text", "")) for x in c if isinstance(x, dict) and isinstance(x.get("text"), str))
    return 0


# ----------------------------------------------------------------- reading
def iter_objs(root):
    """Yield (obj, is_sub_path) for each JSON line under root. Read-only.
    is_sub_path is True for files under a `subagents` folder."""
    bad = 0
    for d, _, fs in os.walk(root):
        if "pause-bench-" in d:      # sessions made by bench/pause_bench.py are not real work
            continue
        for f in sorted(fs):
            if not f.endswith(".jsonl"):
                continue
            p = os.path.join(d, f)
            sub = (os.sep + "subagents" + os.sep) in p
            try:
                fh = open(p, encoding="utf-8", errors="replace")
            except OSError:
                continue
            with fh:
                for ln in fh:
                    try:
                        o = json.loads(ln)
                    except ValueError:
                        bad += 1
                        continue
                    if isinstance(o, dict):
                        yield o, sub
    iter_objs.bad = bad


def before(objs, until):
    """Drop entries written at or after `until` (an ISO time in UTC), so a dated count can be repeated."""
    for o, sub in objs:
        if not isinstance(o.get("timestamp"), str) or o["timestamp"] < until:
            yield o, sub


# ----------------------------------------------------------------- analysis
def collect(objs):
    """Single pass. Returns dict of raw collections (turns deduped by message id,
    boundaries deduped by uuid)."""
    turns, dup_count, conflicts, nonusage = {}, 0, 0, 0
    anon_turns = []
    bounds, bound_uuids, bound_dups, summaries = [], set(), 0, []
    tool_results = {}   # (session, tool_use_id) -> (ts, chars)
    anon_tool = []
    for o, sub in objs:
        t = o.get("type")
        if t == "assistant":
            rec = normalise_assistant(o, sub)
            if rec is None:
                nonusage += 1
                continue
            if rec["id"] is None:
                anon_turns.append(rec)
                continue
            old = turns.get(rec["id"])
            if old is None:
                turns[rec["id"]] = rec
            else:
                dup_count += 1
                if (old["in"], old["read"], old["w5"], old["w1"]) != (rec["in"], rec["read"], rec["w5"], rec["w1"]):
                    conflicts += 1
                old["out"] = max(old["out"], rec["out"])   # streamed repeats: output grows
        elif t == "system" and o.get("subtype") == "compact_boundary":
            uid = o.get("uuid") if isinstance(o.get("uuid"), str) else None
            if uid is not None:
                if uid in bound_uuids:
                    bound_dups += 1
                    continue
                bound_uuids.add(uid)
            cm = o.get("compactMetadata") if isinstance(o.get("compactMetadata"), dict) else {}
            bounds.append({
                "session": o.get("sessionId") if isinstance(o.get("sessionId"), str) else "?",
                "agent": o.get("agentId") if isinstance(o.get("agentId"), str) else None,
                "ts": o.get("timestamp") if isinstance(o.get("timestamp"), str) else "",
                "trigger": safe_trigger(cm.get("trigger")),
                "precomputed": cm.get("precomputed") is True,
                "pre": _int(cm.get("preTokens")) or 0,
                "post": _int(cm.get("postTokens")) or 0,
                "dur": (_int(cm.get("durationMs")) or 0) / 1000.0,
                "side": bool(o.get("isSidechain")) or sub,
            })
        elif t == "user":
            if o.get("isCompactSummary"):
                summaries.append({
                    "session": o.get("sessionId") if isinstance(o.get("sessionId"), str) else "?",
                    "ts": o.get("timestamp") if isinstance(o.get("timestamp"), str) else "",
                    "side": bool(o.get("isSidechain")) or sub,
                    "chars": user_text_chars(o)})
            if not (bool(o.get("isSidechain")) or sub):
                sid = o.get("sessionId") if isinstance(o.get("sessionId"), str) else "?"
                ts = o.get("timestamp") if isinstance(o.get("timestamp"), str) else ""
                for tid, n in tool_result_chars(o):
                    if tid is None:
                        anon_tool.append((sid, ts, n))
                    else:
                        tool_results.setdefault((sid, tid), (ts, n))
    for k, rec in enumerate(anon_turns):
        turns["anon-%d" % k] = rec
    return {"turns": turns, "dups": dup_count, "conflicts": conflicts, "nonusage": nonusage,
            "anon_turns": len(anon_turns), "bounds": bounds, "bound_dups": bound_dups,
            "summaries": summaries, "tool_results": tool_results, "anon_tool": anon_tool}


def _median(xs):
    return statistics.median(xs) if xs else None


def _ttl_in_use(before):
    """TTL (seconds) the conversation's cache was written with: from the latest turn that wrote."""
    for t in reversed(before):
        if t["w5"] + t["w1"] > 0:
            return TTL_1H if t["w1"] >= t["w5"] else TTL_5M
    return TTL_5M


def pair_summaries(bounds, summ_by, sid):
    """Match each compaction boundary to its summary entry (id(boundary) -> summary).

    If a session chain has as many summary entries as boundaries, pair them in time order.
    Otherwise accept the nearest summary within 5 seconds. Unpaired boundaries use a fallback."""
    pairs = {}
    for side in (False, True):
        bl = sorted((b for b in bounds if b["side"] == side), key=lambda x: x["ts"])
        sl = sorted(summ_by.get((sid, side), []), key=lambda x: x["ts"])
        if bl and len(bl) == len(sl):
            for b, s in zip(bl, sl):
                pairs[id(b)] = s
            continue
        for b in bl:
            tb = _secs(b["ts"])
            near = [s for s in sl if tb is not None and _secs(s["ts"]) is not None and abs(_secs(s["ts"]) - tb) <= 5.0]
            if near:
                pairs[id(b)] = min(near, key=lambda s: abs(_secs(s["ts"]) - tb))
    return pairs


def analyse(col):
    """Compute per-session metrics and pooled results from collect() output."""
    by_sess = defaultdict(list)
    for t in col["turns"].values():
        by_sess[t["session"]].append(t)
    bounds_by = defaultdict(list)
    for b in col["bounds"]:
        bounds_by[b["session"]].append(b)
    summ_by = defaultdict(list)
    for s in col["summaries"]:
        summ_by[(s["session"], s["side"])].append(s)
    tr_by = defaultdict(list)
    for (sid, _), (ts, n) in col["tool_results"].items():
        tr_by[sid].append((ts, n))
    for sid, ts, n in col["anon_tool"]:
        tr_by[sid].append((ts, n))

    unknown_models = Counter()
    unknown_tokens = Counter()
    split_gap_tokens = 0
    total_tokens = Counter()
    per_model = defaultdict(Counter)
    versions = set()
    sessions = []
    for sid, turns in by_sess.items():
        turns.sort(key=lambda x: x["ts"])
        cost = 0.0
        unpriced = 0
        parts = Counter()
        for t in turns:
            p = price_parts(t)
            t["cost"] = None if p is None else sum(p.values())
            t["parts"] = p
            if p is None:
                unpriced += 1
                unknown_models[safe_model(t["model"]) if t["model"] else "unknown"] += 1
                unknown_tokens["tokens"] += t["in"] + t["read"] + t["w5"] + t["w1"] + t["out"]
            else:
                cost += t["cost"]
            split_gap_tokens += t["split_gap"]
            if t["version"] and _VERSION_OK.match(t["version"]):
                versions.add(t["version"])
            for k in ("in", "out", "read", "w5", "w1"):
                total_tokens[k] += t[k]
                per_model[safe_model(t["model"]) if t["model"] else "unknown"][k] += t[k]
        main = [t for t in turns if not t["side"]]
        chains = defaultdict(list)
        for t in turns:
            chains[(t["agent"] if t["side"] else None)].append(t)
        z = lambda: {"rewrite_low": 0.0, "rewrite_mid": 0.0, "cold": 0.0, "cold_1h": 0.0, "cold_plain": 0.0,
                     "warm": 0.0, "est": 0.0}
        comp, comp_main = z(), z()
        events = []
        post_ids = set()
        pairs = pair_summaries(bounds_by.get(sid, []), summ_by, sid)
        for b in sorted(bounds_by.get(sid, []), key=lambda x: x["ts"]):
            chain = chains.get(b["agent"] if b["side"] else None, [])
            after = next((t for t in chain if t["ts"] > b["ts"]), None)
            before = [t for t in chain if t["ts"] <= b["ts"]][-10:]
            ev = {"trigger": b["trigger"], "matched": False, "side": b["side"]}
            events.append(ev)
            ref = before[-1] if before else after
            if after is None or ref is None:
                continue
            wp = write_price(after)
            if wp is None:
                ev["unknown_model"] = True
                continue
            # summary output tokens: from the summary entry's text length if one is found,
            # otherwise the postTokens figure (flagged)
            summ = pairs.get(id(b))
            if summ is not None:
                out_tok = summ["chars"] / CHARS_PER_TOKEN_SUMMARY
                ev["summary_from_entry"] = True
            else:
                out_tok = b["post"]
                ev["summary_from_entry"] = False
            sc = summary_call_usd(ref, b["pre"], out_tok)
            if sc is None:
                ev["unknown_model"] = True
                continue
            ev["matched"] = True
            post_ids.add(after["id"])
            gross = (after["w5"] + after["w1"]) * wp
            base_w = _median([x["w5"] + x["w1"] for x in before]) or 0
            net = max(after["w5"] + after["w1"] - base_w, 0) * wp
            # post-hoc warm/cold estimate for this event: gap between the last logged turn and the
            # start of the summary call, against the TTL the conversation was written with
            t_last, t_b = _secs(ref["ts"]), _secs(b["ts"])
            ttl = _ttl_in_use(before)
            if t_last is None or t_b is None:
                state = "unknown"
            else:
                gap = (t_b - b["dur"]) - t_last
                state = "warm" if gap <= ttl else "cold"
            ev["state"] = state
            est = sc["warm"] if state == "warm" else sc["cold"]   # unknown counts as cold (higher)
            for tgt in ((comp,) if b["side"] else (comp, comp_main)):
                tgt["rewrite_low"] += net
                tgt["rewrite_mid"] += gross
                tgt["cold"] += sc["cold"]
                tgt["cold_1h"] += sc["cold_1h"]
                tgt["cold_plain"] += sc["cold_plain"]
                tgt["warm"] += sc["warm"]
                tgt["est"] += est
        for t in turns:
            if t["parts"] is None:
                continue
            for k, v in t["parts"].items():
                if k in ("w5", "w1") and t["id"] in post_ids:
                    parts["write_after_compaction"] += v
                elif k in ("w5", "w1"):
                    parts["write_other"] += v
                else:
                    parts[k] += v
        last_b = max((b["ts"] for b in bounds_by.get(sid, []) if not b["side"]), default="")
        tr = [n for ts, n in tr_by.get(sid, []) if ts > last_b]
        ctx = (main[-1]["in"] + main[-1]["read"] + main[-1]["w5"] + main[-1]["w1"]) if main else 0
        sessions.append({
            "main_turns": len(main), "all_turns": len(turns), "cost": cost, "unpriced": unpriced,
            "comp": comp, "comp_main": comp_main, "events": events, "parts": dict(parts),
            "tr_chars": sum(tr), "ctx_end": ctx,
            "side_cost": sum(t["cost"] or 0 for t in turns if t["side"]),
        })
    return {"sessions": sessions, "unknown_models": unknown_models, "unknown_tokens": unknown_tokens,
            "split_gap_tokens": split_gap_tokens, "total_tokens": total_tokens,
            "per_model": per_model, "versions": versions}


def _ratio(num, den):
    return None if not den else num / den


def summarise(col, ana):
    sess = ana["sessions"]
    long_ = [s for s in sess if s["main_turns"] >= LONG_TURNS]
    out = {"sessions_total": len(sess), "sessions_long": len(long_)}
    n_turns = len(col["turns"])
    out["turns_deduped"] = n_turns
    out["usage_complete_pct"] = _ratio(sum(1 for t in col["turns"].values() if t["complete"]), n_turns)
    out["duplicate_entries_dropped"] = col["dups"]
    out["duplicate_groups_with_conflicting_input_cache"] = col["conflicts"]
    out["assistant_entries_without_usage_or_synthetic"] = col["nonusage"]
    out["entries_without_message_id"] = col["anon_turns"]
    out["cost_usd_logged_all_sessions"] = sum(s["cost"] for s in sess)
    out["unknown_models"] = dict(ana["unknown_models"])
    out["unknown_model_tokens"] = ana["unknown_tokens"]["tokens"]
    out["cache_write_tokens_without_5m_1h_split"] = ana["split_gap_tokens"]
    out["tokens"] = dict(ana["total_tokens"])
    out["tokens_by_model"] = {m: dict(c) for m, c in ana["per_model"].items()}
    out["claude_code_versions_seen"] = sorted(ana["versions"], key=lambda v: tuple(int(x) for x in v.split(".")))
    out["compact_boundaries"] = len(col["bounds"])
    out["compact_boundary_duplicates_dropped"] = col["bound_dups"]
    out["compact_summaries_seen"] = len(col["summaries"])
    out["boundary_triggers"] = dict(Counter(b["trigger"] for b in col["bounds"]))

    # number 1, as the test plan defines it: rewrite writes after compaction + summary call,
    # share of total session cost. Summary call is unlogged, so it is added to numerator AND
    # denominator. Cases: cold, warm, estimated per event (post-hoc), over two denominators.
    def case(key, scope):
        rows = [(s["comp"] if scope == "all" else s["comp_main"]) for s in long_]
        num = sum(r["rewrite_mid"] + r[key] for r in rows)
        base = sum((s["cost"] if scope == "all" else s["cost"] - s["side_cost"]) for s in long_)
        den = base + sum(r[key] for r in rows)
        return _ratio(num, den)
    n1 = {"cases": {}}
    for key in ("cold", "warm", "est"):
        for scope in ("all", "main"):
            n1["cases"]["%s_%s" % (key, scope)] = case(key, scope)
    n1["sensitivity_cold_1h_write_all"] = case("cold_1h", "all")
    n1["sensitivity_cold_plain_input_all"] = case("cold_plain", "all")   # no cache write on summary call
    tot = sum(s["cost"] for s in long_)
    main_tot = sum(s["cost"] - s["side_cost"] for s in long_)
    n1["rewrite_only_low_all"] = _ratio(sum(s["comp"]["rewrite_low"] for s in long_), tot)
    n1["rewrite_only_mid_all"] = _ratio(sum(s["comp"]["rewrite_mid"] for s in long_), tot)
    n1["rewrite_only_mid_main"] = _ratio(sum(s["comp_main"]["rewrite_mid"] for s in long_), main_tot)
    n1["summary_usd_cold"] = sum(s["comp"]["cold"] for s in long_)
    n1["summary_usd_warm"] = sum(s["comp"]["warm"] for s in long_)
    n1["summary_usd_est"] = sum(s["comp"]["est"] for s in long_)
    n1["rewrite_usd_mid"] = sum(s["comp"]["rewrite_mid"] for s in long_)
    n1["per_session_median_cold_all"] = _median([
        (s["comp"]["rewrite_mid"] + s["comp"]["cold"]) / (s["cost"] + s["comp"]["cold"])
        for s in long_ if s["cost"] > 0])
    n1["per_session_median_warm_all"] = _median([
        (s["comp"]["rewrite_mid"] + s["comp"]["warm"]) / (s["cost"] + s["comp"]["warm"])
        for s in long_ if s["cost"] > 0])
    evs = [e for s in long_ for e in s["events"]]
    n1["events_matched"] = sum(1 for e in evs if e["matched"])
    n1["events_unmatched"] = sum(1 for e in evs if not e["matched"])
    n1["events_est_warm"] = sum(1 for e in evs if e.get("state") == "warm")
    n1["events_est_cold"] = sum(1 for e in evs if e.get("state") == "cold")
    n1["events_est_unknown_counted_cold"] = sum(1 for e in evs if e.get("state") == "unknown")
    n1["events_summary_from_entry"] = sum(1 for e in evs if e.get("summary_from_entry"))
    n1["events_summary_fallback_postTokens"] = sum(1 for e in evs if e["matched"] and not e.get("summary_from_entry"))
    out["n1_compaction_cost_share"] = n1

    # step 5: cost split by cause, long sessions pooled (USD, logged turns only)
    split = Counter()
    for s in long_:
        for k, v in s["parts"].items():
            split[k] += v
    out["cost_split_by_cause_usd"] = {
        "fresh_input": split["in"], "output": split["out"], "cache_read": split["read"],
        "cache_write_first_turn_after_compaction": split["write_after_compaction"],
        "cache_write_other": split["write_other"],
        "summary_call_estimated_cold": n1["summary_usd_cold"],
        "summary_call_estimated_warm": n1["summary_usd_warm"],
    }

    # number 2: tool-result share of end-of-session context (estimate). The plan fixes neither
    # median vs pooled nor chars per token, so all four variants are reported.
    n2 = {}
    for name, cpt in (("4_chars_per_token", 4.0), ("3_chars_per_token", 3.0)):
        rs = [min(s["tr_chars"] / cpt / s["ctx_end"], 1.0) for s in long_ if s["ctx_end"] > 0]
        pooled = _ratio(sum(min(s["tr_chars"] / cpt, s["ctx_end"]) for s in long_ if s["ctx_end"] > 0),
                        sum(s["ctx_end"] for s in long_ if s["ctx_end"] > 0))
        n2[name] = {"median": _median(rs), "pooled": pooled}
    out["n2_tool_result_share_end_context"] = n2

    def has(s, only_auto):
        return any((e["trigger"] == "auto") or not only_auto for e in s["events"])
    out["n3_long_with_auto_compaction"] = _ratio(sum(1 for s in long_ if has(s, True)), len(long_))
    out["n3_long_with_any_compaction"] = _ratio(sum(1 for s in long_ if has(s, False)), len(long_))
    return out


def band(v, p, s):
    return "pass" if v >= p else ("stop" if v < s else "middle")


RULE_CASES = ("cold_all", "warm_all")


def judge(res):
    """Apply the fixed thresholds. Returns (verdict, lines). Never edit the thresholds.

    Number 1 uses the rule-defined figure (rewrite + summary call). Only the two rule cases are
    banded: cold_all and warm_all (total session cost). If they fall in different bands the result
    is 'unresolved'. est_all (post-hoc) and the main-chain cases are reported but never decide.
    Number 2 is 'unresolved' if its four variants differ, because the plan fixed neither the
    median-vs-pooled choice nor chars per token.
    """
    lines = []
    cases = res["n1_compaction_cost_share"]["cases"]
    b1s = {k: band(cases[k], T1_PASS, T1_STOP) for k in RULE_CASES if cases.get(k) is not None}
    b1 = next(iter(set(b1s.values()))) if len(set(b1s.values())) == 1 else "unresolved"
    lines.append("n1 rule cases: " + ", ".join("%s %.4f %s" % (k, cases[k], b1s[k]) for k in sorted(b1s)))
    lines.append("n1 reported only (not banded): " + ", ".join(
        "%s %.4f" % (k, v) for k, v in sorted(cases.items()) if k not in RULE_CASES and v is not None))
    n2v = res["n2_tool_result_share_end_context"]
    b2s = {"%s_%s" % (a, c): band(n2v[a][c], T2_PASS, T2_STOP) for a in n2v for c in ("median", "pooled")
           if n2v[a][c] is not None}
    b2 = next(iter(set(b2s.values()))) if len(set(b2s.values())) == 1 else "unresolved"
    lines.append("n2 variants: " + ", ".join("%s %s" % (k, b2s[k]) for k in sorted(b2s)))
    n3 = res["n3_long_with_auto_compaction"]
    b3 = band(n3, T3_PASS, T3_STOP) if n3 is not None else "unresolved"
    lines.append("n3 %s -> %s" % ("%.4f" % n3 if n3 is not None else "n/a", b3))
    lines.append("bands: n1=%s n2=%s n3=%s" % (b1, b2, b3))
    if res["sessions_long"] < MIN_SESSIONS:
        tail = ("cost share settled under the rule: " + b1) if b1 != "unresolved" else "cost share inconclusive"
        return "STOP: insufficient sample (%d long sessions, need %d); %s" % (
            res["sessions_long"], MIN_SESSIONS, tail), lines
    if b1 == "stop":
        return "STOP", lines
    if b1 == "unresolved":
        return "UNRESOLVED", lines
    others = (b2, b3)
    if b1 == "pass" and "pass" in others:
        return "PASS", lines
    if b1 == "pass" and "unresolved" in others:
        return "UNRESOLVED", lines
    return "MIDDLE BAND", lines


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=os.path.expanduser("~/.claude/projects"))
    ap.add_argument("--out", required=True, help="local, gitignored folder for aggregate JSON")
    a = ap.parse_args()
    col = collect(iter_objs(a.root))
    ana = analyse(col)
    res = summarise(col, ana)
    res["unparseable_lines"] = getattr(iter_objs, "bad", 0)
    verdict, lines = judge(res)
    res["verdict"], res["verdict_lines"] = verdict, lines
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "aggregate.json"), "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=2, sort_keys=True, default=str)
    with open(os.path.join(a.out, "sessions_anon.csv"), "w", encoding="utf-8") as fh:
        fh.write("idx,main_turns,all_turns,cost_usd,rewrite_low,rewrite_mid,summary_cold,summary_warm,events,tr_chars,ctx_end\n")
        for i, s in enumerate(sorted(ana["sessions"], key=lambda s: -s["main_turns"])):
            fh.write("%d,%d,%d,%.4f,%.4f,%.4f,%.4f,%.4f,%d,%d,%d\n" % (
                i, s["main_turns"], s["all_turns"], s["cost"], s["comp"]["rewrite_low"],
                s["comp"]["rewrite_mid"], s["comp"]["cold"], s["comp"]["warm"], len(s["events"]),
                s["tr_chars"], s["ctx_end"]))
    print("verdict:", verdict)
    for l in lines:
        print(l)
    print("wrote aggregate.json and sessions_anon.csv to the output folder")


if __name__ == "__main__":
    main()
