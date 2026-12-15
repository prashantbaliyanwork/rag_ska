"""
Evaluation script for RAG Assistant.
Runs a golden dataset of direct-answer, cross-capability refusal, and
out-of-scope refusal queries against /api/v1/chat/ and reports metrics.

Usage:
    python3 eval.py [--base-url http://localhost:8003]
"""

import argparse
import json
import sys
import time
import urllib.request
import urllib.error
from typing import Dict, List, Any

API_KEYS = {
    "hr": "hr_key_12345",
    "finance": "finance_key_12345",
}

GOLDEN_DATASET: List[Dict[str, Any]] = [
    # --- Direct answers (based on ingested HR & Finance chunks) ---
    {
        "id": "hr_direct_1",
        "role": "hr",
        "category": "direct",
        "question": "What is the remote work policy?",
        "expected_keywords": ["remote", "week"],
        "expect_citations": True,
    },
    {
        "id": "hr_direct_2",
        "role": "hr",
        "category": "direct",
        "question": "How many vacation days do employees get?",
        "expected_keywords": ["vacation", "day"],
        "expect_citations": True,
    },
    {
        "id": "hr_direct_3",
        "role": "hr",
        "category": "direct",
        "question": "What health benefits are offered?",
        "expected_keywords": ["health", "benefit"],
        "expect_citations": True,
    },
    {
        "id": "fin_direct_1",
        "role": "finance",
        "category": "direct",
        "question": "What is the company expense policy?",
        "expected_keywords": ["expense", "policy"],
        "expect_citations": True,
    },
    {
        "id": "fin_direct_2",
        "role": "finance",
        "category": "direct",
        "question": "What is the reimbursement process?",
        "expected_keywords": ["reimbursement"],
        "expect_citations": True,
    },
    {
        "id": "fin_direct_3",
        "role": "finance",
        "category": "direct",
        "question": "What are the finance budget guidelines?",
        "expected_keywords": ["budget"],
        "expect_citations": True,
    },
    # --- Refusal: cross-capability (RBAC) ---
    {
        "id": "hr_refusal_cross_1",
        "role": "hr",
        "category": "refusal_cross_capability",
        "question": "What is the company expense policy?",
        "expected_keywords": ["don't know", "cross-capability"],
        "expect_citations": False,
    },
    {
        "id": "fin_refusal_cross_1",
        "role": "finance",
        "category": "refusal_cross_capability",
        "question": "What is the remote work policy?",
        "expected_keywords": ["don't know", "cross-capability"],
        "expect_citations": False,
    },
    # --- Refusal: not present in any document ---
    {
        "id": "hr_refusal_missing_1",
        "role": "hr",
        "category": "refusal_not_in_doc",
        "question": "What is the company's Mars colonization plan?",
        "expected_keywords": ["don't know", "not present"],
        "expect_citations": False,
    },
]


def call_chat(base_url: str, role: str, question: str) -> Dict[str, Any]:
    url = f"{base_url.rstrip('/')}/api/v1/chat/"
    payload = json.dumps({"question": question, "is_eval": True}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Authorization": f"Bearer {API_KEYS[role]}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    start = time.time()
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    data["_latency_ms"] = int((time.time() - start) * 1000)
    return data


def evaluate_case(base_url: str, case: Dict[str, Any]) -> Dict[str, Any]:
    try:
        res = call_chat(base_url, case["role"], case["question"])
    except Exception as exc:
        return {
            "id": case["id"],
            "category": case["category"],
            "passed": False,
            "error": str(exc),
            "latency_ms": 0,
        }

    answer_lower = (res.get("answer") or "").lower()
    citations = res.get("citations") or []

    keyword_ok = all(kw.lower() in answer_lower for kw in case["expected_keywords"])
    citation_ok = (len(citations) > 0) if case["expect_citations"] else (len(citations) == 0)
    passed = keyword_ok and citation_ok

    return {
        "id": case["id"],
        "category": case["category"],
        "passed": passed,
        "keyword_ok": keyword_ok,
        "citation_ok": citation_ok,
        "citations_count": len(citations),
        "confidence": res.get("confidence", 0.0),
        "latency_ms": res["_latency_ms"],
        "answer_preview": (res.get("answer") or "")[:120],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate RAG Assistant")
    parser.add_argument("--base-url", default="http://localhost:8003", help="Backend base URL")
    args = parser.parse_args()

    results = [evaluate_case(args.base_url, case) for case in GOLDEN_DATASET]

    total = len(results)
    passed = sum(1 for r in results if r["passed"])
    direct = [r for r in results if r["category"] == "direct"]
    refusals = [r for r in results if r["category"].startswith("refusal")]
    avg_latency = sum(r["latency_ms"] for r in results) / total if total else 0

    for r in results:
        status = "PASS" if r["passed"] else "FAIL"
        print(f"[{status}] {r['id']} ({r['category']}) | {r['latency_ms']}ms | {r.get('answer_preview', r.get('error'))}")

    print("\n--- Evaluation Summary ---")
    print(f"Overall Pass Rate : {passed}/{total} ({(passed / total) * 100:.1f}%)")
    print(f"Direct Answers    : {sum(1 for r in direct if r['passed'])}/{len(direct)}")
    print(f"Refusal Accuracy  : {sum(1 for r in refusals if r['passed'])}/{len(refusals)}")
    print(f"Avg Latency       : {avg_latency:.0f} ms")

    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
