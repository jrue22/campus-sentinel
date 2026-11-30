"""
Self-test for the AI guidance guardrails (no API key, no Firebase needed):

    python selftest.py

Uses a frozen copy of the demo data (selftest_data.json) and a FAKE model that returns
answers we control, so we can check that the checker in guidance.py:
  - keeps grounded statements and advice,
  - drops invented numbers, unknown fact or playbook ids, and diagnosis wording,
  - falls back to the rules version when the model fails or too little survives,
and that situation.py finds the demo outbreaks (norovirus at Hassayampa, flu clade K downtown...).
"""
import datetime as dt
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import guidance as G
import situation as S

HERE = os.path.dirname(os.path.abspath(__file__))


class FakeModel:
    """Looks like the OpenAI client: client.chat.completions.create(...) -> .choices[0].message.content"""
    def __init__(self, reply):
        self.reply, self.chat, self.completions, self.prompts = reply, self, self, []

    def create(self, **kw):
        self.prompts.append(kw["messages"][1]["content"])
        if isinstance(self.reply, Exception):
            raise self.reply
        content = json.dumps(self.reply)
        msg = type("M", (), {"content": content})
        return type("R", (), {"choices": [type("C", (), {"message": msg})]})


def check(name, ok):
    print(("PASS " if ok else "FAIL ") + name)
    return bool(ok)


def main():
    data = json.load(open(os.path.join(HERE, "selftest_data.json"), encoding="utf-8"))
    cfg = S.load_config()
    sit = S.build(data, cfg, today=data["_today"], now=dt.datetime.fromisoformat(data["_now"]))
    t = sit["campuses"]["tempe"]
    results = [
        check("Tempe is at alert level", t["level"] == "alert"),
        check("Norovirus cluster at Hassayampa found", any(e["kind"] == "reports" and "Hassayampa" in e["text"] for e in t["evidence"])),
        check("Flu clade K shift found downtown", any("clade K" in e["text"] for e in sit["campuses"]["downtown"]["evidence"])),
        check("Lab counts under 3 are hidden", all(re.search(r"fewer than 3 patients|found in ([3-9]|\d\d+) patients", e["text"])
                                                  for c in sit["campuses"].values() for e in c["evidence"] if e["kind"] == "lab")),
    ]
    good = {"headline": "Norovirus-like illness at Hassayampa",
            "summary": "Reports and wastewater point to a stomach bug at Hassayampa Academic Village.",
            "happening": [{"text": "8 reports of stomach illness at Hassayampa this week, and norovirus in its sewer line is 5.7x baseline.", "evidence": ["E1", "E2"]},
                          {"text": "An invented 42 cases.", "evidence": ["E1"]},
                          {"text": "Cites a fact that doesn't exist.", "evidence": ["E99"]}],
            "settings": [{"setting": "residence", "advice": "Disinfect bathrooms with a bleach-based cleaner.", "playbook": ["gi-clean"], "evidence": ["E1"]},
                         {"setting": "dining", "advice": "Wash with soap before you eat; don't serve food for others for 48 hours after symptoms stop.", "playbook": ["gi-dining"], "evidence": ["E1"]},
                         {"setting": "gym", "advice": "Take an unproven drug.", "playbook": ["made-up"], "evidence": []},
                         {"setting": "everyone", "advice": "You probably have norovirus.", "playbook": ["gi-wash"], "evidence": []}],
            "care": "If you can't keep fluids down, contact {health}."}
    doc = G.campus_briefing(t, cfg, FakeModel(good), "fake-model")
    results += [
        check("grounded briefing is used (method openai)", doc["method"] == "openai"),
        check("invented number dropped", not any("42" in h["text"] for h in doc["happening"])),
        check("unknown fact id dropped", all("E99" not in h["evidence"] for h in doc["happening"])),
        check("unknown playbook id dropped", all(s["setting"] != "gym" for s in doc["settings"])),
        check("diagnosis wording dropped", not any("probably have" in s["advice"] for s in doc["settings"])),
        check("{health} filled in", "{health}" not in doc["care"] and "Health" in doc["care"]),
        check("sources attached", len(doc["sources"]) > 0),
    ]
    doc2 = G.campus_briefing(t, cfg, FakeModel(TimeoutError("gateway timeout")), "fake-model")
    results.append(check("model failure falls back to rules", doc2["method"] == "rules" and doc2["settings"]))
    bad = dict(good, settings=[good["settings"][2], good["settings"][3]])
    results.append(check("too little left -> rules", G.campus_briefing(t, cfg, FakeModel(bad), "m")["method"] == "rules"))
    calm = {"campus": "x", "name": "Quiet", "level": "calm", "evidence": [], "reports7d": 0}
    fm = FakeModel(good)
    results.append(check("all quiet -> no model call", G.campus_briefing(calm, cfg, fm, "m")["method"] == "rules" and not fm.prompts))
    req = {"campus": "tempe", "residence": "tempe-hassayampa", "person": "resident", "activities": ["dining", "<script>"]}
    pa = G.personal_guidance(sit, req, cfg, None)
    results += [
        check("personal rules answer has actions", pa["method"] == "rules" and len(pa["actions"]) > 0),
        check("unknown activity ignored", G.clean_request(req, cfg)["activities"] == ["dining"]),
    ]
    print(f"\n{sum(results)} of {len(results)} checks passed.")
    sys.exit(0 if all(results) else 1)


if __name__ == "__main__":
    main()
