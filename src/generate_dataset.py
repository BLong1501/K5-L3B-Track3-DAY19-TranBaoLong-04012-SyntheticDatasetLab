"""Dataset generation and verifier-filtering pipeline for LAB 19.

Supports Gemini, Groq, OpenAI (or OpenAI-compatible), and local Ollama
using Python's standard library only (zero external dependencies).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from env import TextToSQLEnv
from tasks import TASKS

SYSTEM_PROMPT = (
    "You are an expert SQLite assistant. Given a SQLite database schema and a question, "
    "return ONLY a single valid read-only SQLite SELECT query that answers the question. "
    "Do not include explanations or markdown unless necessary."
)


def build_user_prompt(obs: dict) -> str:
    return (
        f"Database Schema:\n{obs['schema']}\n\n"
        f"Question:\n{obs['question']}\n\n"
        "Return ONLY the SQLite SELECT query:"
    )


def _post_json(
    url: str,
    payload: dict,
    headers: dict[str, str],
    timeout: int = 60,
    max_retries: int = 3,
) -> dict:
    data = json.dumps(payload).encode("utf-8")
    safe_url = url.split("?key=")[0] + ("?key=REDACTED" if "?key=" in url else "")
    for attempt in range(max_retries + 1):
        req = urllib.request.Request(url, data=data, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            if exc.code in {429, 503} and attempt < max_retries:
                wait_s = 2 ** (attempt + 1)
                print(f"  [retry {attempt + 1}/{max_retries}] HTTP {exc.code}, waiting {wait_s}s...", flush=True)
                time.sleep(wait_s)
                continue
            raise RuntimeError(f"HTTP {exc.code} from {safe_url}: {body}") from exc
    raise RuntimeError(f"Failed request to {safe_url}")


def call_llm(
    provider: str,
    model: str,
    user_prompt: str,
    temperature: float,
    base_url: str | None = None,
) -> str:
    """Call an LLM provider and return the raw text response."""
    if provider == "gemini":
        api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
        if not api_key:
            raise RuntimeError("Missing GEMINI_API_KEY (or GOOGLE_API_KEY) environment variable.")
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model}:generateContent?key={api_key}"
        )
        payload = {
            "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {"temperature": temperature, "maxOutputTokens": 2048},
        }
        res = _post_json(url, payload, {"Content-Type": "application/json"})
        candidates = res.get("candidates", [])
        if not candidates:
            return ""
        parts = candidates[0].get("content", {}).get("parts", [])
        return "".join(p.get("text", "") for p in parts)

    if provider in {"openai", "groq"}:
        env_var = "GROQ_API_KEY" if provider == "groq" else "OPENAI_API_KEY"
        api_key = os.environ.get(env_var)
        if not api_key:
            raise RuntimeError(f"Missing {env_var} environment variable.")
        default_base = (
            "https://api.groq.com/openai/v1" if provider == "groq" else "https://api.openai.com/v1"
        )
        url = f"{(base_url or default_base).rstrip('/')}/chat/completions"
        payload = {
            "model": model,
            "temperature": temperature,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
        }
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        }
        res = _post_json(url, payload, headers)
        return res["choices"][0]["message"]["content"]

    if provider == "ollama":
        url = f"{(base_url or 'http://localhost:11434').rstrip('/')}/api/chat"
        payload = {
            "model": model,
            "stream": False,
            "options": {"temperature": temperature},
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
        }
        res = _post_json(url, payload, {"Content-Type": "application/json"})
        return res.get("message", {}).get("content", "")

    raise ValueError(f"Unsupported provider: {provider}")


def default_model_for(provider: str) -> str:
    return {
        "gemini": "gemini-3.5-flash",
        "groq": "llama-3.1-8b-instant",
        "openai": "gpt-4o-mini",
        "ollama": "qwen2.5:3b",
    }[provider]


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate and filter Text-to-SQL dataset.")
    parser.add_argument(
        "--provider",
        choices=["gemini", "groq", "openai", "ollama"],
        required=True,
        help="LLM provider to use for rollouts.",
    )
    parser.add_argument("--model", default=None, help="Model name override.")
    parser.add_argument("--base-url", default=None, help="Optional OpenAI-compatible/Ollama base URL.")
    parser.add_argument("--rollouts", type=int, default=3, help="Rollouts per task (default: 3).")
    parser.add_argument("--temperature", type=float, default=0.7, help="Sampling temperature.")
    parser.add_argument("--sleep", type=float, default=0.5, help="Seconds to sleep between calls.")
    parser.add_argument("--out-dir", default="dataset", help="Output directory for dataset files.")
    args = parser.parse_args()

    model = args.model or default_model_for(args.provider)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    env = TextToSQLEnv()
    kept: list[dict] = []
    rejected: list[dict] = []
    per_task: dict[str, dict] = {}

    for task in TASKS:
        task_id = task["id"]
        per_task[task_id] = {"difficulty": task["difficulty"], "pass": 0, "fail": 0}
        for k in range(1, args.rollouts + 1):
            obs = env.reset(task)
            prompt = build_user_prompt(obs)
            try:
                raw_sql = call_llm(
                    provider=args.provider,
                    model=model,
                    user_prompt=prompt,
                    temperature=args.temperature,
                    base_url=args.base_url,
                )
                step_res = env.step(raw_sql)
                passed = step_res.passed
                reason = step_res.reason
                extracted_sql = step_res.details.get("extracted_sql", raw_sql.strip())
            except Exception as exc:  # noqa: BLE001
                raw_sql = ""
                extracted_sql = ""
                passed = False
                reason = f"Generation error: {exc}"

            record = {
                "task_id": task_id,
                "difficulty": task["difficulty"],
                "rollout": k,
                "question": task["question"],
                "sql": extracted_sql,
                "raw_response": raw_sql,
                "passed": passed,
                "reason": reason,
                "provider": args.provider,
                "model": model,
            }

            if passed:
                kept.append(record)
                per_task[task_id]["pass"] += 1
            else:
                rejected.append(record)
                per_task[task_id]["fail"] += 1

            status = "PASS" if passed else "FAIL"
            print(f"[{task_id} #{k}] {status} - {reason}")
            if args.sleep > 0:
                time.sleep(args.sleep)

    env.close()

    total = len(kept) + len(rejected)
    mixed_tasks = [
        tid for tid, c in per_task.items() if c["pass"] > 0 and c["fail"] > 0
    ]
    stats = {
        "provider": args.provider,
        "model": model,
        "rollouts_per_task": args.rollouts,
        "temperature": args.temperature,
        "total_rollouts": total,
        "kept_count": len(kept),
        "rejected_count": len(rejected),
        "pass_rate": round(len(kept) / total, 4) if total else 0.0,
        "tasks_with_both_pass_and_fail": mixed_tasks,
        "per_task": per_task,
    }

    with (out_dir / "kept.jsonl").open("w", encoding="utf-8") as f:
        for row in kept:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    with (out_dir / "rejected.jsonl").open("w", encoding="utf-8") as f:
        for row in rejected:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    with (out_dir / "stats.json").open("w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)

    print("\n=== Summary ===")
    print(json.dumps(stats, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
