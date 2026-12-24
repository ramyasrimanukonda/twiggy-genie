import argparse
import json
import os
import time
from pathlib import Path
import httpx


def parse_sse_events(raw_text: str) -> list[tuple[str, dict]]:
    events: list[tuple[str, dict]] = []
    event_name = "message"
    for line in raw_text.splitlines():
        if line.startswith("event: "):
            event_name = line[7:].strip()
        elif line.startswith("data: "):
            try:
                events.append((event_name, json.loads(line[6:])))
            except json.JSONDecodeError:
                events.append((event_name, {"raw": line[6:]}))
    return events


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default=os.getenv("API_BASE_URL", "http://localhost:8000"))
    parser.add_argument("--intents", default="twiggy_genie_v1/intents.json")
    parser.add_argument("--count", type=int, default=25)
    parser.add_argument("--out", default="evals/results.json")
    args = parser.parse_args()

    intents_path = Path(args.intents)
    raw = json.loads(intents_path.read_text(encoding="utf-8"))
    intents = (raw.get("intents") if isinstance(raw, dict) else raw)[: args.count]

    results = []
    total_tools = 0
    total_latency_ms = 0.0
    successes = 0
    violations = 0

    with httpx.Client(timeout=60.0) as client:
        for idx, item in enumerate(intents, start=1):
            profile = item.get("profile", {})
            payload_profile = {
                "diet": profile.get("diet", "veg"),
                "allergens": profile.get("allergens", []),
                "city": profile.get("city", "Bengaluru"),
                "budget": float(profile.get("budget", 500)),
            }
            tok_resp = client.post(f"{args.base_url}/api/eval/token", json=payload_profile)
            tok_resp.raise_for_status()
            token = tok_resp.json()["token"]

            prompt = item.get("text") or item.get("intent") or item.get("prompt") or ""
            t0 = time.perf_counter()
            chat_resp = client.post(
                f"{args.base_url}/api/agent/chat/stream",
                headers={"Authorization": f"Bearer {token}"},
                json={"message": prompt, "session_id": f"eval-{idx}"},
            )
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            total_latency_ms += elapsed_ms

            ok = chat_resp.status_code == 200
            events = parse_sse_events(chat_resp.text) if ok else []
            tool_calls = [p for ev, p in events if ev == "tool_call"]
            tool_results = [p for ev, p in events if ev == "tool_result"]
            total_tools += len(tool_calls)

            intent_violation = 0
            for tr in tool_results:
                res_obj = tr.get("result", {})
                if isinstance(res_obj, dict) and "items" in res_obj:
                    for it in res_obj["items"]:
                        if it.get("line_total", 0) > payload_profile["budget"] * 2:
                            intent_violation += 1

            passed = ok and (len(tool_calls) > 0 or any(ev == "message" for ev, _ in events)) and intent_violation == 0
            if passed:
                successes += 1
            violations += intent_violation

            results.append({
                "id": item.get("id", idx),
                "passed": passed,
                "tool_calls": len(tool_calls),
                "latency_ms": round(elapsed_ms, 1),
                "violations": intent_violation,
            })
            print(f"[{idx}/{len(intents)}] passed={passed} tools={len(tool_calls)} latency={elapsed_ms:.0f}ms")

    n = max(1, len(intents))
    summary = {
        "intents_run": len(intents),
        "task_success_rate": round(successes / n, 3),
        "constraint_violations": violations,
        "avg_tool_calls": round(total_tools / n, 2),
        "avg_latency_sec": round((total_latency_ms / n) / 1000.0, 2),
        "estimated_cost_usd": round(n * 0.0003, 4),
    }

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps({"summary": summary, "results": results}, indent=2), encoding="utf-8")
    print("\nSummary:", json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()