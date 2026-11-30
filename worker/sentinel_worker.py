"""
Campus Sentinel - NLP worker
============================
Runs on your laptop (or any computer) and turns text into illness signals.

  python sentinel_worker.py live              # watch the demo feed and process new posts as they arrive
  python sentinel_worker.py ingest posts.csv  # process a file of collected posts (news, Reddit, transcripts...)
  python sentinel_worker.py rss URL [URL...]  # read news feeds (RSS or Atom); add --every 30 to re-check every 30 min
  python sentinel_worker.py rss demo-news.xml # the practice feed (made-up stories, marked as example data)
  python sentinel_worker.py test "text..."    # try the extractor on one sentence
  python sentinel_worker.py models            # list the models your API key can use
  python sentinel_worker.py guide             # write the AI briefing for every campus once
  python sentinel_worker.py guide --every 30  # ...every 30 minutes, AND answer personal guidance
                                              #    requests from the website within seconds
  python sentinel_worker.py guide --dry-run   # print the briefings without saving them

Add --keywords to any command to skip OpenAI and use the keyword method
(for guide: the rule-based briefings, built from the same playbook without a model).
Add --dry-run to rss to print the results without saving anything (no Firebase key needed).
Add --max-age 365 to rss to also analyze stories up to 365 days old (default 14; useful with --dry-run for testing).

What it writes: one document per post in the "media_extracted" collection with
the extracted fields only (source type, time, symptoms, place, onset). It never
stores the author, and for real sources it never stores the text itself.
The dashboard turns these into syndromes and pathogen types with its own rules.

Setup (see README.md in this folder):
  pip install -r requirements.txt
  set GOOGLE_APPLICATION_CREDENTIALS to your Firebase service-account key file
  set OPENAI_API_KEY (and OPENAI_MODEL / OPENAI_BASE_URL if ASU gives you others)
"""

import csv
import datetime as dt
import glob
import hashlib
import json
import os
import re
import sys
import threading
import time

from extract import extract
import newsfeed
from news_extract import extract_news

SOURCES = {"demo-feed", "news", "school", "reddit", "x", "tiktok", "youtube", "journal", "other"}


def now_iso():
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def find_key():
    """The Firebase key: GOOGLE_APPLICATION_CREDENTIALS if set, else service-account.json next to this file."""
    here = os.path.dirname(os.path.abspath(__file__))
    candidates = [os.environ.get("GOOGLE_APPLICATION_CREDENTIALS", ""),
                  os.path.join(here, "service-account.json"),
                  os.path.join(here, "service-account.json.json")]      # Windows hides extensions, so this happens
    for path in candidates:
        if path and os.path.isfile(path):
            return path
    others = sorted(glob.glob(os.path.join(here, "*firebase-adminsdk*.json")))
    if others:
        return others[0]                                                  # the file as Firebase named it
    sys.exit("Firebase key not found.\n"
             "  Download it: Firebase console > gear icon > Project settings > Service accounts > Generate new private key,\n"
             f"  then save it in {here} as service-account.json\n"
             "  (or set GOOGLE_APPLICATION_CREDENTIALS to its full path). Never upload this file to GitHub.")


def connect():
    """Connect to Firestore with the Admin SDK (bypasses the security rules, so keep the key private)."""
    import firebase_admin
    from firebase_admin import credentials, firestore
    if not firebase_admin._apps:
        key = find_key()
        print(f"Using Firebase key: {os.path.basename(key)}")
        firebase_admin.initialize_app(credentials.Certificate(key))
    return firestore.client()


def make_record(result, source, posted_at, demo):
    """The document stored for one post: extracted fields only."""
    return {
        "source": source if source in SOURCES else "other",
        "postedAt": posted_at,
        "processedAt": now_iso(),
        "isIllness": result["is_illness"],
        "who": result["who"],
        "symptoms": result["symptoms"],
        "place": result["place"],
        "pathogen": result["pathogen"],
        "campus": result["campus"],
        "onsetDaysAgo": result["onset_days_ago"],
        "confidence": result["confidence"],
        "method": result["method"],
        "placeCorrected": bool(result.get("place_corrected")),   # the grounding check changed the model's place
        "symptomsAdded": result.get("symptoms_added", []),      # the symptom check added these (the model missed them)
        "symptomsRemoved": result.get("symptoms_removed", []),  # ...and removed these (the text negates them)
        "demo": bool(demo),
    }


# ---------------------------------------------------------------------------
# live: watch media_posts and process each new post within seconds
# ---------------------------------------------------------------------------

def run_live(use_openai):
    db = connect()
    done = {ref.id for ref in db.collection("media_extracted").list_documents()}   # already processed
    print(f"Watching the demo feed. {len(done)} posts already processed. Press Ctrl+C to stop.")
    lock = threading.Lock()

    def handle(doc):
        with lock:
            if doc.id in done:
                return
            done.add(doc.id)
        post = doc.to_dict() or {}
        text = str(post.get("text", ""))[:500]
        if not text.strip():
            return
        result = extract(text, use_openai)
        db.collection("media_extracted").document(doc.id).set(
            make_record(result, "demo-feed", post.get("createdAt") or now_iso(), demo=True))
        tag = (", ".join(result["symptoms"]) or "no symptoms") + f" @ {result['place']}"
        if result.get("place_corrected"):
            tag += "  (place corrected: the model named a place the post doesn't mention)"
        if result.get("symptoms_added"):
            tag += f"  (symptom check added: {', '.join(result['symptoms_added'])})"
        if result.get("symptoms_removed"):
            tag += f"  (symptom check removed, text says no: {', '.join(result['symptoms_removed'])})"
        print(f"  {'ILL ' if result['is_illness'] else 'skip'} [{result['method']}] {text[:60]!r} -> {tag}")

    def on_snapshot(snapshot, changes, read_time):
        for change in changes:
            if change.type.name == "ADDED":
                threading.Thread(target=handle, args=(change.document,), daemon=True).start()

    watch = db.collection("media_posts").on_snapshot(on_snapshot)
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        watch.unsubscribe()
        print("Stopped.")


# ---------------------------------------------------------------------------
# ingest: process a CSV of collected posts
# Columns: source,posted_at,text   (posted_at as an ISO time, e.g. 2026-10-18T14:05:00Z)
# Optional column: demo (true/false) for synthetic background data
# ---------------------------------------------------------------------------

def run_ingest(path, use_openai):
    db = connect()
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    print(f"Processing {len(rows)} rows from {path}")
    batch, n, ill = db.batch(), 0, 0
    for i, row in enumerate(rows, 1):
        text = (row.get("text") or "").strip()
        if not text:
            continue
        result = extract(text, use_openai)
        # The id is a hash of source + time + text, so re-running the same file adds nothing new,
        # and the text itself is never stored.
        doc_id = hashlib.sha256(f"{row.get('source')}|{row.get('posted_at')}|{text}".encode()).hexdigest()[:24]
        demo = str(row.get("demo", "")).lower() in ("1", "true", "yes")
        batch.set(db.collection("media_extracted").document(doc_id),
                  make_record(result, row.get("source", "other"), row.get("posted_at") or now_iso(), demo))
        n += 1
        ill += result["is_illness"]
        if n % 400 == 0:
            batch.commit(); batch = db.batch()
            print(f"  {i} rows done")
    batch.commit()
    print(f"Done: {n} posts processed, {ill} about illness.")


# ---------------------------------------------------------------------------
# rss: read news feeds and process each new story once
# ---------------------------------------------------------------------------

NEWS_MAX_AGE_DAYS = 14        # older stories are skipped (the dashboard only shows 14 days)


def story_id(feed, story):
    """A stable id from the feed + the story's guid, so a story is only ever processed once."""
    return "news-" + hashlib.sha256(f"{feed}|{story['id']}".encode()).hexdigest()[:20]


def news_record(result, story, outlet, posted_at, demo):
    record = make_record(result, "news", posted_at, demo)
    record["outlet"] = outlet[:80]
    # The news screen (news_extract.py): is it health news, what kind, which disease, where
    record["healthTopic"] = result["health_topic"]
    record["reportType"] = result["report_type"]
    record["syndrome"] = result["syndrome"]
    record["region"] = result["region"]
    record["caseCount"] = result["case_count"]
    # For infectious-disease stories only, keep the public headline and link so the dashboard can
    # list them. (Social posts never store text; a published headline is public and links to the source.)
    if result["health_topic"] == "infectious_disease":
        record["headline"] = story["title"][:200]
        link = story["link"] if re.match(r"https?://", story["link"] or "") else ""
        record["link"] = link[:500]
    return record


def read_feed(source, use_openai, db, done, cache, demo_shift=None, only_new=True, max_age=NEWS_MAX_AGE_DAYS):
    """Process the new stories in one feed. Returns (stories read, about illness)."""
    xml_text = newsfeed.fetch(source, cache)
    if xml_text is None:
        print(f"  {source}: no change since last check")
        return 0, 0
    try:
        outlet, stories = newsfeed.parse(xml_text)
    except Exception as e:
        save_debug(xml_text)
        raise ValueError(f"couldn't read the feed ({e}). The response starts: {xml_text[:150]!r}")
    now = dt.datetime.now(dt.timezone.utc)
    n = ill = seen = old = 0
    if not stories:
        save_debug(xml_text)
        print(f"  {source}: the feed has no stories. The response starts: {xml_text[:150]!r}")
    for story in stories:
        sid = story_id(source, story)
        if only_new and sid in done:
            seen += 1
            continue
        published = story["published"] or now
        if demo_shift is not None:
            published = published + demo_shift                      # practice feed: move the dates up to today
        if now - published > dt.timedelta(days=max_age):
            old += 1
            print(f"  old  {story['title'][:70]!r} (published {published:%Y-%m-%d}, more than {max_age:g} days ago)")
            continue
        result = extract_news(newsfeed.story_text(story), use_openai)
        posted_at = published.strftime("%Y-%m-%dT%H:%M:%S.000Z")
        if db is not None:
            db.collection("media_extracted").document(sid).set(
                news_record(result, story, outlet, posted_at, demo=demo_shift is not None))
        done.add(sid)
        n += 1
        ill += result["is_illness"]
        print(f"  {news_tag(result)} [{result['method']}] {story['title'][:70]!r} -> {news_detail(result)}")
    print(f"  {outlet or source}: {len(stories)} stories in the feed, {n} analyzed, {ill} illness signals"
          + (f", {seen} already seen" if seen else "") + (f", {old} too old" if old else ""))
    return n, ill


def news_tag(r):
    """SIGNAL = infectious disease with current cases or an exposure; HEALTH = other health news; skip = not health."""
    return "SIGNAL" if r["is_illness"] else "health" if r["health_topic"] != "not_health" else "skip  "


def news_detail(r):
    if r["health_topic"] == "not_health":
        return "not health news"
    bits = [r["health_topic"].replace("_", " "), r["report_type"].replace("_", " ")]
    if r["pathogen"] != "none":
        bits.append(r["pathogen"])
    if r["syndrome"] not in ("none", "other"):
        bits.append(r["syndrome"])
    if r["case_count"]:
        bits.append(f"{r['case_count']} sick")
    bits.append(f"@ {r['place'] if r['place'] != 'unknown' else r['region']}")
    return ", ".join(bits)


def save_debug(text):
    """Keep the raw response next to this file, so a feed problem can be looked at."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "feed-debug.xml")
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"  (saved the raw response as {os.path.basename(path)})")


def run_rss(sources, use_openai, every_min=None, dry_run=False, drip_min=None, max_age=NEWS_MAX_AGE_DAYS):
    db = None if dry_run else connect()
    done = set() if db is None else {ref.id for ref in db.collection("media_extracted").list_documents()}
    cache = {}
    web = [s for s in sources if re.match(r"https?://", s)]
    files = [s for s in sources if s not in web]

    # Practice feed files: example data. All stories are re-dated so the newest one is "now",
    # and they are processed again on every run (so they never go stale).
    for path in files:
        outlet, stories = newsfeed.parse(newsfeed.fetch(path))
        dates = [s["published"] for s in stories if s["published"]]
        if drip_min:
            run_drip(path, stories, outlet, use_openai, db, drip_min)
            continue
        shift = (dt.datetime.now(dt.timezone.utc) - max(dates)) if dates else dt.timedelta(0)
        print(f"Practice feed {path}: {outlet} ({len(stories)} stories, re-dated to end now)")
        read_feed(path, use_openai, db, done, None, demo_shift=shift, only_new=False)

    if not web:
        return
    while True:
        print(f"Checking {len(web)} feed(s) at {dt.datetime.now().strftime('%H:%M')}")
        for url in web:
            try:
                read_feed(url, use_openai, db, done, cache, max_age=max_age)
            except Exception as e:                                   # one broken feed shouldn't stop the others
                print(f"  ! {url}: {type(e).__name__}: {str(e)[:150]}")
        if not every_min:
            return
        print(f"Next check in {every_min} minutes. Press Ctrl+C to stop.")
        try:
            time.sleep(every_min * 60)
        except KeyboardInterrupt:
            print("Stopped.")
            return


def run_drip(path, stories, outlet, use_openai, db, drip_min):
    """Live demo: release the practice stories one at a time, oldest first, each stamped 'now'."""
    stories = sorted(stories, key=lambda s: s["published"] or dt.datetime.now(dt.timezone.utc))
    print(f"Dripping {len(stories)} practice stories from {outlet}, one every {drip_min} min. Ctrl+C to stop.")
    try:
        for i, story in enumerate(stories, 1):
            result = extract_news(newsfeed.story_text(story), use_openai)
            sid = story_id(path, story)
            if db is not None:
                db.collection("media_extracted").document(sid).set(
                    news_record(result, story, outlet, now_iso(), demo=True))
            print(f"  {i}/{len(stories)} {news_tag(result)} {story['title'][:70]!r} -> {news_detail(result)}")
            if i < len(stories):
                time.sleep(drip_min * 60)
    except KeyboardInterrupt:
        print("Stopped.")


def option(name, default=None):
    """The number after a flag, e.g. option('--every') for '--every 30'."""
    if name in sys.argv:
        i = sys.argv.index(name)
        if i + 1 < len(sys.argv):
            try:
                return float(sys.argv[i + 1])
            except ValueError:
                sys.exit(f"{name} needs a number of minutes, e.g. {name} 30")
    return default


def run_test(text, use_openai):
    print(json.dumps(extract(text, use_openai), indent=2))


# ---------------------------------------------------------------------------
# guide: AI briefings per campus, and personal guidance on request
# ---------------------------------------------------------------------------

REQUEST_MAX_AGE_MIN = 10      # older unanswered requests are marked expired (nobody is waiting for them)
MODEL_CALLS_PER_MIN = 20      # beyond this, personal requests get the rules version (protects your API budget)


def run_guide(use_openai, every_min=None, dry_run=False):
    import situation as S
    import guidance as G
    cfg = S.load_config()
    db = connect()
    client = G.make_client() if use_openai else None
    model = G.default_model()
    print(f"AI guidance with {'model ' + model if client else 'rules only (--keywords)'}."
          + (" Dry run: nothing is saved." if dry_run else ""))
    lock = threading.Lock()
    state = {"sit": None, "at": 0.0, "cache": {}, "calls": []}

    def situation_now(max_age_s=300):
        if state["sit"] is None or time.time() - state["at"] > max_age_s:
            state["sit"] = S.build(S.load_live(db), cfg)
            state["at"] = time.time()
        return state["sit"]

    def briefings():
        with lock:
            sit = situation_now(max_age_s=0)
        for cid, cs in sit["campuses"].items():
            ref = db.collection("ai_guidance").document(cid)
            old = (ref.get().to_dict() or {}) if not dry_run else {}
            h = G.facts_hash(cs["evidence"], cs["level"])
            same = old.get("factsHash") == h and (old.get("method") == "openai" or client is None)
            if same:
                if not dry_run:
                    ref.update({"checkedAt": now_iso()})
                print(f"  {cs['name']:<17} {cs['level']:<5} unchanged since {old.get('generatedAt', '?')[:16]} (no model call)")
                continue
            doc = G.campus_briefing(cs, cfg, client, model)
            doc.update({"generatedAt": now_iso(), "checkedAt": now_iso()})
            flag = f"\n      note: {doc['checks'][0]}" + (f" (+{len(doc['checks']) - 1} more)" if len(doc["checks"]) > 1 else "") if doc["checks"] else ""
            print(f"  {cs['name']:<17} {cs['level']:<5} {doc['method']:<6} {doc['headline']!r}{flag}")
            if dry_run:
                print(json.dumps({k: doc[k] for k in ("summary", "happening", "settings", "checks")}, indent=2)[:3000])
            else:
                ref.set(doc)

    def answer(snap):
        req = snap.to_dict() or {}
        created = req.get("createdAt") or ""
        try:
            age_min = (dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(created.replace("Z", "+00:00"))).total_seconds() / 60
        except ValueError:
            age_min = 1e9
        if age_min > REQUEST_MAX_AGE_MIN:
            snap.reference.update({"status": "expired"})
            return
        with lock:
            sit = situation_now()
            clean = G.clean_request(req, cfg)
            if not clean["campus"]:
                snap.reference.update({"status": "error", "error": "unknown campus"})
                return
            key = json.dumps(clean, sort_keys=True) + G.facts_hash(sit["campuses"][clean["campus"]]["evidence"])
            cached = state["cache"].get(key)
            state["calls"] = [t for t in state["calls"] if time.time() - t < 60]
            busy = len(state["calls"]) >= MODEL_CALLS_PER_MIN
            hit = cached is not None
            if cached is None:
                use = None if busy else client
                if use is not None:
                    state["calls"].append(time.time())
                cached = G.personal_guidance(sit, clean, cfg, use, model)
                if cached["method"] == "openai" or client is None:
                    state["cache"][key] = cached
        snap.reference.update({"status": "done", "answer": cached, "answeredAt": now_iso()})
        print(f"  request {snap.id[:8]}: {clean['campus']}/{clean['residence'] or '-'}/{clean['person']} "
              f"{','.join(clean['activities']) or '-'} -> {cached['method']}{' (cached, no model call)' if hit else ''}")

    briefings()
    if not every_min:
        return
    if not dry_run:
        def on_requests(snaps, changes, read_time):
            for ch in changes:
                if ch.type.name == "ADDED":
                    try:
                        answer(ch.document)
                    except Exception as e:
                        print(f"  ! request {ch.document.id[:8]}: {type(e).__name__}: {str(e)[:150]}")
                        try:
                            ch.document.reference.update({"status": "error", "error": "the worker could not answer"})
                        except Exception:
                            pass
        db.collection("ai_requests").where("status", "==", "new").on_snapshot(on_requests)
        print("Answering personal guidance requests from the website as they arrive.")
    print(f"Next briefings in {every_min:g} minutes. Press Ctrl+C to stop.")
    while True:
        time.sleep(every_min * 60)
        print(f"[{dt.datetime.now():%H:%M}] Refreshing briefings")
        try:
            briefings()
        except Exception as e:
            print(f"  ! briefings failed: {type(e).__name__}: {str(e)[:150]}")


def main(cmd, args, use_openai):
    if cmd == "live":
        run_live(use_openai)
    elif cmd == "ingest" and len(args) > 1:
        run_ingest(args[1], use_openai)
    elif cmd == "rss" and len(args) > 1:
        run_rss(args[1:], use_openai, every_min=option("--every"), dry_run="--dry-run" in sys.argv,
                drip_min=option("--drip"), max_age=option("--max-age", NEWS_MAX_AGE_DAYS))
    elif cmd == "test" and len(args) > 1:
        run_test(" ".join(args[1:]), use_openai)
    elif cmd == "guide":
        run_guide(use_openai, every_min=option("--every"), dry_run="--dry-run" in sys.argv)
    elif cmd == "models":
        from extract import list_models
        print("\n".join(list_models()))
    else:
        print(__doc__)


if __name__ == "__main__":
    # Words that aren't flags or the numbers after --every / --drip
    args = [a for i, a in enumerate(sys.argv[1:], 1)
            if not a.startswith("--") and sys.argv[i - 1] not in ("--every", "--drip", "--max-age")]
    use_openai = "--keywords" not in sys.argv
    if not args:
        print(__doc__); sys.exit(0)
    cmd = args[0]
    try:
        main(cmd, args, use_openai)
    except KeyboardInterrupt:          # Ctrl+C anywhere (even mid-request): stop cleanly, no traceback
        print("\nStopped. Anything already saved stays saved; run the command again to pick up where it left off.")
        sys.exit(130)
