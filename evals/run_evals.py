"""A17 eval: sends the 8 cases to POST /enrich and prints the score on the "category" field.
Run (with the API running): python evals/run_evals.py
On OpenRouter this uses 8 of the 50 free daily calls (more if a repair is needed)."""
import json
import re
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

API = "http://localhost:8000/enrich"
HERE = Path(__file__).resolve().parent
PROMPT_VERSION = re.search(r'PROMPT_VERSION = "(.+?)"', (HERE.parent / "llm" / "client.py").read_text()).group(1)

cases = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))
results, passed = [], 0
for case in cases:
    request = urllib.request.Request(API, data=json.dumps(case["input"]).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            status, answer = response.status, json.loads(response.read())
    except urllib.error.HTTPError as e:
        status, answer = e.code, json.loads(e.read() or b"{}")
    ok = status == 200 and answer.get("category") == case["expected_category"]
    passed += ok
    results.append({"id": case["id"], "note": case["note"], "expected": case["expected_category"],
                    "status": status, "got": answer, "pass": ok})
    print(f"{'PASS' if ok else 'FAIL'}  case {case['id']}  expected={case['expected_category']:<12} "
          f"got={answer.get('category', answer.get('error'))}  confidence={answer.get('confidence')}")

score = f"{passed}/{len(cases)} ({round(100 * passed / len(cases))}%)"
print(f"\nscore={score}  prompt={PROMPT_VERSION}  date={date.today()}")
failed = [r["id"] for r in results if not r["pass"]]
print("failed cases:", failed or "none")
(HERE / "results.json").write_text(json.dumps(
    {"date": str(date.today()), "prompt_version": PROMPT_VERSION, "score": score, "results": results},
    indent=2, ensure_ascii=False), encoding="utf-8")
