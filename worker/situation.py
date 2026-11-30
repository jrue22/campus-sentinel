"""
Campus Sentinel - situation builder
===================================
Reads every data stream and turns it into a short, numbered list of FACTS per campus.
The AI briefings (guidance.py) may only talk about these facts, and every claim they
make has to cite one of them by id (E1, E2, ...). Nothing here uses an LLM.

The rules are the same ones the dashboard uses in index.html, ported to Python:
  - symptom classifier (syndrome + pathogen type)          -> classify()
  - clusters: 3 reports = watch, 5 = alert, per residence     -> detect_clusters()
  - wastewater: 7-day vs 28-day geometric mean, 2x / 4x       -> wastewater_signals()
  - lineage and flu-clade shifts from sequencing              -> lineage_shifts()
  - social posts and news (already extracted by the NLP worker)
  - lab results: counted per campus only, never per person, and counts under 3 are hidden

test_parity.py checks that this file and the dashboard give the same clusters and signals.
"""

import datetime as dt
import json
import math
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)          # the website folder, one level up


# ---------------------------------------------------------------------------
# Config files shared with the website
# ---------------------------------------------------------------------------

def _js_object(path, name):
    """Read `window.NAME = {...}` or `[...]` from a .js config file as JSON (tolerant of comments,
    unquoted keys and trailing commas, which the website's config files use)."""
    text = open(path, encoding="utf-8").read()
    m = re.search(r"window\." + name + r"\s*=\s*", text)
    if not m:
        raise ValueError(f"{name} not found in {os.path.basename(path)}")
    i, depth, out, in_str, quote = m.end(), 0, [], False, ""
    while i < len(text):
        ch = text[i]
        if in_str:
            out.append(ch)
            if ch == "\\":
                out.append(text[i + 1]); i += 1
            elif ch == quote:
                in_str = False
        elif ch in "\"'":
            in_str, quote = True, ch
            out.append(ch)
        elif text.startswith("//", i):
            while i < len(text) and text[i] != "\n":
                i += 1
            continue
        else:
            out.append(ch)
            if ch in "[{":
                depth += 1
            elif ch in "]}":
                depth -= 1
                if depth == 0:
                    break
        i += 1
    js = "".join(out)
    # Outside strings only: quote bare keys, drop trailing commas, single -> double quotes.
    parts = re.split(r'("(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\')', js)
    for k in range(0, len(parts), 2):
        p = re.sub(r"([{,]\s*)([A-Za-z_]\w*)\s*:", r'\1"\2":', parts[k])
        parts[k] = re.sub(r",(\s*[}\]])", r"\1", p)
    for k in range(1, len(parts), 2):
        if parts[k].startswith("'"):
            parts[k] = json.dumps(parts[k][1:-1].replace("\\'", "'"))
    return json.loads(re.sub(r",(\s*[}\]])", r"\1", "".join(parts)))


def load_config(root=ROOT):
    campus = _js_object(os.path.join(root, "campus-config.js"), "CAMPUS_CONFIG")
    ww = os.path.join(root, "wastewater-config.js")
    cfg = {
        "campuses": campus["campuses"], "residences": campus["residences"],
        "activities": campus["activities"], "people": campus["people"],
        "targets": _js_object(ww, "WW_TARGETS"), "sites": _js_object(ww, "WW_SITES"),
    }
    for name, default in (("WW_LINEAGES", []), ("WW_FLU_CLADES", [])):
        try:
            cfg[name] = _js_object(ww, name)
        except ValueError:
            cfg[name] = default
    with open(os.path.join(root, "playbook.json"), encoding="utf-8") as f:
        cfg["playbook"] = json.load(f)
    cfg["campus_name"] = {c["id"]: c["name"] for c in cfg["campuses"]}
    cfg["res"] = {r["id"]: r for r in cfg["residences"]}
    cfg["target"] = {t["id"]: t for t in cfg["targets"]}
    cfg["site"] = {s["id"]: s for s in cfg["sites"]}
    return cfg


# ---------------------------------------------------------------------------
# Dates ("YYYY-MM-DD" text, local calendar, like the website)
# ---------------------------------------------------------------------------

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def today_str():
    return dt.date.today().isoformat()


def add_days(s, n):
    return (dt.date.fromisoformat(s) + dt.timedelta(days=n)).isoformat()


def days_between(a, b):
    return (dt.date.fromisoformat(b) - dt.date.fromisoformat(a)).days


def local_date(iso):
    try:
        t = dt.datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
        return (t.astimezone() if t.tzinfo else t).date().isoformat()
    except (ValueError, TypeError):
        return None


def parse_time(iso):
    try:
        t = dt.datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
        return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)
    except (ValueError, TypeError):
        return None


# ---------------------------------------------------------------------------
# Classifier (same rules as index.html, section 2)
# ---------------------------------------------------------------------------

GI = ["nausea", "vomiting", "diarrhea", "blood", "cramps"]
RESP = ["cough", "sorethroat", "tonsils", "nose", "sob", "smell", "ear", "sinus"]
KNOWN = set(GI + RESP + ["fever", "chills", "aches", "fatigue", "headache", "glands", "stiffneck", "rash", "itchy", "eyes"])
CATS = ["viral", "bacterial", "fungal", "parasitic", "noninfectious"]

RULES = [
    ({"viral": 2}, lambda f: f["has"]("cough")),
    ({"viral": 2, "noninfectious": 1}, lambda f: f["has"]("nose")),
    ({"viral": 2}, lambda f: f["has"]("aches")),
    ({"viral": 3}, lambda f: f["has"]("smell")),
    ({"bacterial": 3}, lambda f: f["has"]("sorethroat") and f["fever"] and not f["has"]("cough")),
    ({"bacterial": 2}, lambda f: f["has"]("glands") and f["fever"]),
    ({"bacterial": 2}, lambda f: f["has"]("tonsils")),
    ({"viral": 1, "bacterial": 1}, lambda f: f["highFever"]),
    ({"viral": 3}, lambda f: f["has"]("vomiting") and f["has"]("diarrhea") and f["days"] <= 3),
    ({"bacterial": 4}, lambda f: f["has"]("blood")),
    ({"bacterial": 1}, lambda f: f["has"]("diarrhea") and f["fever"]),
    ({"parasitic": 4}, lambda f: f["has"]("diarrhea") and f["days"] > 7),
    ({"bacterial": 2, "viral": 1}, lambda f: f["gi"] and f["r"].get("sharedMeal")),
    ({"parasitic": 2, "bacterial": 1}, lambda f: f["gi"] and f["r"].get("travel")),
    ({"bacterial": 4}, lambda f: f["has"]("stiffneck") and f["fever"] and f["has"]("headache")),
    ({"viral": 2}, lambda f: f["has"]("rash") and f["fever"]),
    ({"fungal": 2, "noninfectious": 2}, lambda f: f["has"]("rash") and f["has"]("itchy") and not f["fever"]),
    ({"fungal": 1, "parasitic": 1, "noninfectious": 1}, lambda f: f["has"]("itchy") and not f["has"]("rash") and not f["fever"]),
    ({"noninfectious": 3}, lambda f: f["has"]("eyes") and f["has"]("nose") and not f["fever"]),
    ({"bacterial": 2}, lambda f: f["resp"] and f["days"] > 10),
    ({"bacterial": 1}, lambda f: f["has"]("ear") or f["has"]("sinus")),
    ({"viral": 1}, lambda f: f["r"].get("contacts") == "yes"),
    ({"noninfectious": 1}, lambda f: not f["fever"] and f["r"].get("severity") == "mild"),
]


def days_ill(r, today):
    end = (r.get("submittedAt") and local_date(r.get("submittedAt"))) or today
    return max(0, days_between(r["onset"], end)) if DATE_RE.match(str(r.get("onset") or "")) else 0


def classify(r, today):
    s = set(r.get("symptoms") or [])
    has = s.__contains__
    try:
        temp = float(r.get("maxTempF") or 0)
    except (TypeError, ValueError):
        temp = 0
    fever = has("fever") or temp >= 100
    f = {"has": has, "fever": fever, "highFever": temp >= 102.2, "days": days_ill(r, today),
         "gi": any(map(has, GI)), "resp": any(map(has, RESP)), "r": r}
    scores = dict.fromkeys(CATS, 0)
    for points, test in RULES:
        if test(f):
            for k, v in points.items():
                scores[k] += v
    total = sum(scores.values())
    category = "undetermined"
    if total > 0:
        category = "viral"
        for c in CATS:
            if scores[c] > scores[category]:
                category = c
    if has("stiffneck") and fever:
        syndrome = "neuro"
    elif f["gi"]:
        syndrome = "gi"
    elif fever and (has("cough") or has("sorethroat")):
        syndrome = "ili"
    elif f["resp"]:
        syndrome = "resp"
    elif has("rash") or has("itchy"):
        syndrome = "skin"
    else:
        syndrome = "other"
    return {"syndrome": syndrome, "category": category}


def js_round(x):
    """Round half up, like JavaScript's Math.round (Python's round() rounds half to even)."""
    return math.floor(x + 0.5)


SYNDROME_NAMES = {"ili": "flu-like illness", "resp": "colds and other respiratory illness", "gi": "stomach illness",
                  "skin": "rashes", "neuro": "meningitis-like illness", "other": "general illness"}


# ---------------------------------------------------------------------------
# Clusters (index.html section 3)
# ---------------------------------------------------------------------------

WINDOW_DAYS, RESIDENCE_WATCH, RESIDENCE_ALERT, CAMPUS_SIGNAL = 7, 3, 5, 5


def prepare_reports(reports, today):
    out = []
    for r in reports:
        if not r or not DATE_RE.match(str(r.get("onset") or "")) or not isinstance(r.get("symptoms"), list):
            continue
        clean = {**r, "symptoms": [s for s in r["symptoms"] if s in KNOWN],
                 "campuses": r["campuses"] if isinstance(r.get("campuses"), list) else []}
        clean["c"] = classify(clean, today)
        out.append(clean)
    return out


def detect_clusters(reports, cfg, today):
    start = add_days(today, -(WINDOW_DAYS - 1))
    prev = add_days(start, -WINDOW_DAYS)
    groups, by_campus = {}, {}
    for r in reports:
        cur = start <= r["onset"] <= today
        before = prev <= r["onset"] < start
        k = (r.get("residence"), r["c"]["syndrome"])
        g = groups.setdefault(k, {"current": [], "previous": 0})
        if cur:
            g["current"].append(r)
        elif before:
            g["previous"] += 1
        for campus in r["campuses"]:
            g2 = by_campus.setdefault((campus, r["c"]["syndrome"]), {"current": [], "previous": 0})
            if cur:
                g2["current"].append(r)
            elif before:
                g2["previous"] += 1
    out = []
    for (res, syn), g in groups.items():
        n = len(g["current"])
        neuro = syn == "neuro" and n > 0
        if n >= RESIDENCE_WATCH or neuro:
            out.append(_cluster("residence", res, None, syn, g, "alert" if (n >= RESIDENCE_ALERT or neuro) else "watch"))
    for (campus, syn), g in by_campus.items():
        if campus == "online" or syn == "other":
            continue
        if len(g["current"]) >= CAMPUS_SIGNAL:
            out.append(_cluster("campus", None, campus, syn, g, "watch"))
    out.sort(key=lambda c: (c["level"] != "alert", -c["count"]))
    return out


def _cluster(kind, res, campus, syn, g, level):
    tally = {}
    for r in g["current"]:
        tally[r["c"]["category"]] = tally.get(r["c"]["category"], 0) + 1
    category = max(tally, key=lambda k: tally[k]) if tally else "undetermined"
    count = len(g["current"])
    onsets = sorted(r["onset"] for r in g["current"])
    return {"kind": kind, "residenceId": res, "campusId": campus, "syndrome": syn, "level": level, "count": count,
            "previous": g["previous"], "rising": count >= 2 * max(1, g["previous"]), "category": category,
            "first": onsets[0] if onsets else None, "sharedMeal": sum(1 for r in g["current"] if r.get("sharedMeal"))}


# ---------------------------------------------------------------------------
# Wastewater (index.html section 3b)
# ---------------------------------------------------------------------------

WW_RECENT, WW_BASE, WW_WATCH, WW_ALERT, WW_MIN = 7, 28, 2, 4, 2


def _geo(vals):
    return math.exp(sum(math.log(v) for v in vals) / len(vals))


def wastewater_signals(samples, cfg, today):
    recent_start = add_days(today, -(WW_RECENT - 1))
    base_start = add_days(recent_start, -WW_BASE)
    groups = {}
    for s in samples:
        if not s or not DATE_RE.match(str(s.get("date") or "")):
            continue
        groups.setdefault((s.get("site"), s.get("target")), []).append(s)
    out = []
    for (site, target), rows in groups.items():
        if site not in cfg["site"] or target not in cfg["target"]:
            continue
        newest = {}
        for s in rows:
            kept = newest.get(s["date"])
            better = (kept is None or (kept.get("demo") and not s.get("demo")) or
                      (bool(kept.get("demo")) == bool(s.get("demo")) and str(s.get("submittedAt") or "") > str(kept.get("submittedAt") or "")))
            if better:
                newest[s["date"]] = s
        rows = []
        for s in newest.values():
            try:
                v = float(s.get("copiesPerL"))
            except (TypeError, ValueError):
                continue
            if v >= 0 and math.isfinite(v):
                rows.append(s)
        def pm(s):
            try:
                return float(s.get("pmmovPerL") or 0)
            except (TypeError, ValueError):
                return 0
        normalized = bool(rows) and all(pm(s) > 0 for s in rows)
        pts = [(s["date"], float(s["copiesPerL"]) / pm(s) if normalized else float(s["copiesPerL"])) for s in rows]
        recent = [v for d, v in pts if recent_start <= d <= today]
        base = [v for d, v in pts if base_start <= d < recent_start]
        if len(recent) < WW_MIN or len(base) < WW_MIN:
            continue
        detected = [v for _, v in pts if v > 0]
        floor = min(detected) / 2 if detected else 0
        level = lambda vals: 0 if all(v == 0 for v in vals) else _geo([v if v > 0 else floor for v in vals])
        r, b = level(recent), level(base)
        ratio = r / b if b > 0 else (math.inf if r > 0 else 0)
        lvl = "watch" if ratio == math.inf else "alert" if ratio >= WW_ALERT else "watch" if ratio >= WW_WATCH else None
        out.append({"site": site, "target": target, "level": lvl, "ratio": ratio,
                    "ratioText": "newly detected" if ratio == math.inf else f"{math.floor(ratio * 10) / 10:.1f}\u00d7 baseline"})
    rank = {"alert": 2, "watch": 1, None: 0}
    out.sort(key=lambda x: (-rank[x["level"]], -(x["ratio"] if x["ratio"] != math.inf else 1e9)))
    return out


def site_covers(site, cluster, cfg):
    if cluster.get("residenceId"):
        res = cfg["res"].get(cluster["residenceId"], {})
        if site["residences"]:
            return cluster["residenceId"] in site["residences"]
        return not res.get("offCampus") and site["campus"] == res.get("campus")
    return site["campus"] == cluster.get("campusId")


# ---------------------------------------------------------------------------
# Sequencing: SARS-CoV-2 lineages and influenza clades (index.html section 3e)
# ---------------------------------------------------------------------------

def lineage_shifts(docs, cfg):
    """Biggest rise in one lineage's share over the last 5 samples, per site and pathogen (>= 10 points)."""
    series = {}
    for d in docs:
        if not d or not DATE_RE.match(str(d.get("date") or "")) or not isinstance(d.get("lineages"), list):
            continue
        key = (d.get("site"), d.get("pathogen") or "sars2")
        kept = series.setdefault(key, {})
        old = kept.get(d["date"])
        if old is None or str(d.get("submittedAt") or "") > str(old.get("submittedAt") or ""):
            kept[d["date"]] = d
    out = []
    for (site, pathogen), by_date in series.items():
        named = cfg["WW_FLU_CLADES"] if pathogen != "sars2" else cfg["WW_LINEAGES"]
        samples = []
        for date in sorted(by_date):
            shares = {}
            for x in by_date[date]["lineages"]:
                try:
                    f = float(x.get("share"))
                except (TypeError, ValueError, AttributeError):
                    continue
                if f > 0 and isinstance(x.get("lineage"), str):
                    k = x["lineage"] if x["lineage"] in named[:5] else "Other"
                    shares[k] = shares.get(k, 0) + f
            total = sum(shares.values())
            if total > 0:
                samples.append((date, {k: v / total for k, v in shares.items()}))
        recent = samples[-8:][-5:]
        if len(recent) < 2:
            continue
        (d0, first), (d1, last) = recent[0], recent[-1]
        best = None
        for k, v in last.items():
            if k == "Other":
                continue
            change = v - first.get(k, 0)
            if best is None or change > best["change"]:
                best = {"lineage": k, "change": change, "from": first.get(k, 0), "to": v, "fromDate": d0, "toDate": d1}
        if best and best["change"] >= 0.1:
            out.append({"site": site, "pathogen": pathogen, **best})
    return out


# ---------------------------------------------------------------------------
# Social posts and news (index.html section 3f)
# ---------------------------------------------------------------------------

MEDIA_PATHOGENS = {
    "norovirus": ("gi", "viral"), "rotavirus": ("gi", "viral"), "influenza": ("ili", "viral"), "covid": ("ili", "viral"),
    "rsv": ("resp", "viral"), "strep": ("ili", "bacterial"), "salmonella": ("gi", "bacterial"),
    "cryptosporidium": ("gi", "parasitic"), "measles": ("skin", "viral"), "mono": ("ili", "viral"),
    "pertussis": ("resp", "bacterial"), "valley_fever": ("resp", "fungal"), "hantavirus": ("resp", "viral"),
    "hepatitis_a": ("gi", "viral"), "ecoli": ("gi", "bacterial"), "listeria": ("gi", "bacterial"), "mpox": ("skin", "viral"),
    "tuberculosis": ("resp", "bacterial"), "west_nile": ("neuro", "viral"), "legionella": ("resp", "bacterial"),
    "meningococcal": ("neuro", "bacterial"), "chickenpox": ("skin", "viral"),
}


def media_syndrome(m, today):
    named = MEDIA_PATHOGENS.get(m.get("pathogen"))
    has_symptoms = any(s in KNOWN for s in (m.get("symptoms") or []))
    if named and not has_symptoms:
        return named[0]
    given = m.get("syndrome") if m.get("syndrome") in SYNDROME_NAMES else None
    if not named and not has_symptoms and given:
        return given
    if named:
        return named[0]
    pseudo = {"symptoms": [s for s in m.get("symptoms") or [] if s in KNOWN], "onset": today, "submittedAt": m.get("postedAt"),
              "severity": "moderate", "contacts": "yes" if m.get("who") == "close_contact" else "unsure"}
    syn = classify(pseudo, today)["syndrome"]
    return given if syn == "other" and given else syn


def place_campus(place, cfg):
    if not place:
        return None
    if place in cfg["res"]:
        return cfg["res"][place].get("campus")
    if place.startswith("campus-"):
        return place[7:]
    return None


def place_name(place, cfg):
    if place in cfg["res"]:
        return cfg["res"][place]["name"]
    c = place_campus(place, cfg)
    return (cfg["campus_name"].get(c, c) + " campus") if c else "an unnamed place"


# ---------------------------------------------------------------------------
# Lab results: aggregated per campus (worker only: lab data is private)
# ---------------------------------------------------------------------------

PCR_NAMES = {"flu_a": "influenza A", "flu_b": "influenza B", "sars_cov_2": "SARS-CoV-2", "rsv": "RSV",
             "rhino_entero": "rhinovirus/enterovirus", "hmpv": "hMPV", "adenovirus": "adenovirus", "mycoplasma": "Mycoplasma",
             "pertussis": "pertussis", "strep_a": "strep A", "noro_gi": "norovirus GI", "noro_gii": "norovirus GII",
             "rotavirus": "rotavirus", "sapovirus": "sapovirus", "salmonella": "Salmonella", "campylobacter": "Campylobacter",
             "shigella": "Shigella", "stec": "STEC E. coli", "giardia": "Giardia", "crypto": "Cryptosporidium"}
PCR_SYNDROME = {"flu_a": "ili", "flu_b": "ili", "sars_cov_2": "ili", "rsv": "resp", "rhino_entero": "resp", "hmpv": "resp",
                "adenovirus": "resp", "mycoplasma": "resp", "pertussis": "resp", "strep_a": "ili"}
ORG_SYNDROME = [("Salmonella", "gi"), ("Campylobacter", "gi"), ("Shigella", "gi"), ("Streptococcus pyogenes", "ili")]
SMALL = 3          # counts below this are shown as "fewer than 3" so no one can be singled out


def lab_summary(results, patients, cfg, today, days=14):
    """{campus: [(pathogen, count)]}, counting each patient once per pathogen."""
    since = add_days(today, -(days - 1))
    where = {p.get("id"): (cfg["res"].get(p.get("residence")) or {}).get("campus") for p in patients}
    seen = {}
    for r in results:
        if not DATE_RE.match(str(r.get("collected") or "")) or r["collected"] < since:
            continue
        campus = where.get(r.get("patientId"))
        if not campus:
            continue
        d, found = r.get("data") or {}, []
        if r.get("kind") == "pcr":
            found = [(PCR_NAMES.get(t.get("id"), t.get("id")), PCR_SYNDROME.get(t.get("id"), "gi" if d.get("panel") == "gi" else None))
                     for t in d.get("targets") or [] if t.get("result") == "detected"]
        elif r.get("kind") == "culture" and d.get("organism") and "no growth" not in str(d["organism"]).lower():
            found = [(d["organism"], next((syn for k, syn in ORG_SYNDROME if k in d["organism"]), None))]
        elif r.get("kind") == "viral_genome":
            name = d.get("virus") or "virus"
            found = [(f"{name} {d.get('lineage') or d.get('clade') or ''}".strip(), "ili")]
        for f, syn in found:
            seen.setdefault(campus, {}).setdefault((f, syn), set()).add(r.get("patientId"))
    return {c: sorted(((k[0], k[1], len(v)) for k, v in m.items()), key=lambda x: -x[2]) for c, m in seen.items()}


def count_text(n):
    return f"{n} patients" if n >= SMALL else "fewer than 3 patients"


# ---------------------------------------------------------------------------
# Putting it together: numbered facts per campus
# ---------------------------------------------------------------------------

def build(data, cfg, today=None, now=None):
    """data: {reports, wastewater, lineages, media, lab_results, lab_patients} (lists of dicts)."""
    today = today or today_str()
    now = now or dt.datetime.now(dt.timezone.utc)
    reports = prepare_reports(data.get("reports", []), today)
    clusters = detect_clusters(reports, cfg, today)
    ww = wastewater_signals(data.get("wastewater", []), cfg, today)
    shifts = lineage_shifts(data.get("lineages", []), cfg)
    labs = lab_summary(data.get("lab_results", []), data.get("lab_patients", []), cfg, today)

    week_start = add_days(today, -6)
    campuses = {}
    for cp in cfg["campuses"]:
        cid, ev = cp["id"], []

        def add(kind, level, text, syndrome=None, place=None, link=None, short=""):
            ev.append({"id": "", "kind": kind, "level": level, "text": text, "short": short or text[:80], "syndrome": syndrome,
                       "place": place or "campus", **({"link": link} if link else {})})

        for c in clusters:
            in_campus = (c["campusId"] == cid) if c["kind"] == "campus" else \
                (cfg["res"].get(c["residenceId"]) or {}).get("campus") == cid
            if not in_campus:
                continue
            where = place_name(c["residenceId"], cfg) if c["residenceId"] else cfg["campus_name"][cid] + " campus (all places)"
            ww_agree = [s for s in ww if s["level"] and c["syndrome"] in cfg["target"][s["target"]]["syndromes"]
                        and site_covers(cfg["site"][s["site"]], c, cfg)]
            add("reports", c["level"],
                f"{c['count']} anonymous reports of {SYNDROME_NAMES[c['syndrome']]} at {where} in the last 7 days "
                f"({c['previous']} the week before{', rising' if c['rising'] else ''}); most look "
                f"{'undetermined' if c['category'] == 'undetermined' else c['category']}"
                + (f"; {c['sharedMeal']} mention a shared meal" if c["sharedMeal"] else "")
                + ("; wastewater on the same sewer line agrees" if ww_agree else "") + ".",
                c["syndrome"], c["residenceId"], short=f"{SYNDROME_NAMES[c['syndrome']].capitalize()} at {where.replace(' (all places)', '')}")
        for s in ww:
            site = cfg["site"][s["site"]]
            if s["level"] and site["campus"] == cid:
                t = cfg["target"][s["target"]]
                covers = ", ".join(place_name(r, cfg) for r in site["residences"]) or "the whole campus"
                add("wastewater", s["level"], f"{t['name']} in wastewater at {site['name']} (covers {covers}) is {s['ratioText']} "
                    f"over the last 7 days compared with the 4 weeks before.", t["syndromes"][0],
                    site["residences"][0] if len(site["residences"]) == 1 else None,
                    short=f"{t['name']} rising in wastewater ({covers if site['residences'] else 'campus sewer'})")
        for sh in shifts:
            site = cfg["site"].get(sh["site"])
            if not site or site["campus"] != cid:
                continue
            flu = sh["pathogen"] != "sars2"
            what = (cfg["target"].get(sh["pathogen"], {}).get("name", sh["pathogen"]) + " clade") if flu else "SARS-CoV-2 lineage"
            add("genomics", "watch" if sh["to"] >= 0.5 else "info",
                f"Sequencing at {site['name']}: {what} {sh['lineage']} rose from {js_round(sh['from'] * 100)}% to "
                f"{js_round(sh['to'] * 100)}% of samples between {sh['fromDate']} and {sh['toDate']}.",
                "ili", short=f"{what[0].upper() + what[1:]} {sh['lineage']} spreading")
        # Social posts (last 3 days) and news (last 7 days) naming a place on this campus
        posts, stories = {}, []
        for m in data.get("media", []):
            t = parse_time(m.get("postedAt"))
            if not t or not m.get("isIllness"):
                continue
            mc = m.get("campus") or place_campus(m.get("place"), cfg)
            if mc != cid:
                continue
            age_days = (now - t).total_seconds() / 86400
            syn = media_syndrome(m, today)
            if m.get("source") == "news":
                if age_days <= 7 and m.get("headline"):
                    stories.append((t, m, syn))
            elif age_days <= 3:
                posts[syn] = posts.get(syn, 0) + 1
        for syn, n in sorted(posts.items(), key=lambda x: -x[1]):
            if n >= 2:
                add("social", "info", f"{n} social posts in the last 3 days describe {SYNDROME_NAMES[syn]} on or near the "
                    f"{cfg['campus_name'][cid]} campus (read by the NLP worker; not verified).", syn)
        for t, m, syn in sorted(stories, key=lambda x: x[0], reverse=True)[:3]:
            add("news", "info", f"News ({m.get('outlet') or 'local outlet'}, {local_date(m.get('postedAt'))}): "
                f"\"{str(m['headline'])[:140]}\".", syn, m.get("place") if m.get("place") in cfg["res"] else None, m.get("link"))
        for name, syn, n in labs.get(cid, [])[:3]:
            add("lab", "info", f"Clinic lab results, last 14 days: {name} found in {count_text(n)} "
                f"linked to this campus (counts only, no personal details).", syn)
        week = [r for r in reports if r["onset"] >= week_start and (r.get("residence") in cfg["res"] and
                cfg["res"][r["residence"]].get("campus") == cid or cid in r["campuses"])]
        order = {"alert": 0, "watch": 1, "info": 2}
        ev.sort(key=lambda e: order[e["level"]])
        for i, e in enumerate(ev, 1):
            e["id"] = f"E{i}"
        level = "alert" if any(e["level"] == "alert" for e in ev) else "watch" if any(e["level"] == "watch" for e in ev) else "calm"
        campuses[cid] = {"campus": cid, "name": cp["name"], "level": level, "evidence": ev, "reports7d": len(week)}
    return {"today": today, "builtAt": now.isoformat(), "campuses": campuses}


# ---------------------------------------------------------------------------
# Reading the database
# ---------------------------------------------------------------------------

def load_live(db, include_lab=True):
    today = today_str()
    read = lambda q: [{"id": d.id, **(d.to_dict() or {})} for d in q.stream()]
    since_iso = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=14)).isoformat()
    data = {
        "reports": read(db.collection("reports").where("onset", ">=", add_days(today, -28))),
        "wastewater": read(db.collection("wastewater").where("date", ">=", add_days(today, -70))),
        "lineages": read(db.collection("lineages").where("date", ">=", add_days(today, -70))),
        "media": read(db.collection("media_extracted").where("postedAt", ">=", since_iso)),
        "lab_results": [], "lab_patients": [],
    }
    if include_lab:
        data["lab_results"] = read(db.collection("lab_results").where("collected", ">=", add_days(today, -14)))
        data["lab_patients"] = read(db.collection("lab_patients"))
    return data
