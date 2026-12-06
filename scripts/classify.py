#!/usr/bin/env python3
"""Classify CI logs, JUnit XML, or GitHub Actions JSON into flaky archetypes.

Usage:
  python3 scripts/classify.py < log.txt
  python3 scripts/classify.py log.txt
  python3 scripts/classify.py junit.xml --format junit --json
  python3 scripts/classify.py gha-jobs.json --format gha-json
"""
import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List, Optional, Tuple

RULES: List[Tuple[str, List[str]]] = [
    ("Time / Timezone / Clock", ["timezone", r"\bdst\b", "midnight", r"\bdate\b", "expired", r"\butc\b", "month-end", r"\bclock\b"]),
    ("Async / Race", ["timeout", "timed out", r"\bawait\b", "promise", r"\brace\b", r"\bsleep\b", "event loop", "webhook", "not yet"]),
    ("Test Order / Shared State", ["already exists", "duplicate", "unique constraint", "leftover", "dirty", r"\border\b", "depends", "shared state"]),
    ("Randomness / Seed", ["random", r"\bseed\b", "shuffle", "uuid", r"\bhash\b", "ordering", "non-deterministic"]),
    ("Network / External", ["connection", "econnreset", r"\b502\b", r"\b503\b", r"\bdns\b", "socket", "network", "rate limit", r"\b429\b"]),
    ("Resource Leak / Port", ["address already in use", r"\bport\b", "too many open files", "no space", r"\bleak\b", "out of memory", r"\boom\b"]),
    ("UI Timing", ["element not found", "stale", "detached", "playwright", "cypress", "locator", "visible", "animation"]),
]


def _local_tag(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def extract_from_junit(raw: str) -> Tuple[str, List[str]]:
    """Extract failing test names and failure/error text from JUnit XML."""
    root = ET.fromstring(raw)
    snippets: List[str] = []
    evidence_items: List[str] = []

    for elem in root.iter():
        tag = _local_tag(elem.tag)
        if tag == "testcase":
            name = elem.attrib.get("name", "<unknown>")
            classname = elem.attrib.get("classname", "")
            full_name = f"{classname}::{name}" if classname else name
            for child in elem:
                child_tag = _local_tag(child.tag)
                if child_tag in ("failure", "error"):
                    msg = child.attrib.get("message", "")
                    body = (child.text or "").strip()
                    combined = " ".join(part for part in (full_name, msg, body) if part)
                    snippets.append(combined)
                    evidence_items.append(f"JUnit {child_tag} in {full_name}: {(msg or body)[:120]}".strip())
        elif tag in ("system-out", "system-err"):
            if elem.text and elem.text.strip():
                snippets.append(elem.text.strip())

    return "\n".join(snippets), evidence_items


def extract_from_gha_json(raw: str) -> Tuple[str, List[str]]:
    """Extract failing job/step/annotation text from GitHub Actions JSON."""
    data = json.loads(raw)
    snippets: List[str] = []
    evidence_items: List[str] = []

    def walk(obj: object, path: str = "") -> None:
        if isinstance(obj, dict):
            conclusion = str(obj.get("conclusion", "")).lower()
            if conclusion in ("success", "skipped", "neutral"):
                return
            name = obj.get("name") or obj.get("title") or obj.get("message") or ""
            if conclusion in ("failure", "timed_out", "cancelled") and name:
                evidence_items.append(f"GHA {conclusion}: {name}")
                snippets.append(str(name))
            for key in ("message", "raw_details", "summary", "text", "error", "log", "logs"):
                val = obj.get(key)
                if isinstance(val, str) and val.strip():
                    snippets.append(val)
            for k, v in obj.items():
                walk(v, f"{path}.{k}" if path else k)
        elif isinstance(obj, list):
            for item in obj:
                walk(item, path)
        elif isinstance(obj, str) and path.endswith(("logs", "errors", "lines")):
            snippets.append(obj)

    walk(data)
    return "\n".join(snippets), evidence_items


def detect_format(raw: str) -> str:
    stripped = raw.lstrip()
    if stripped.startswith("<"):
        return "junit"
    if stripped.startswith("{") or stripped.startswith("["):
        return "gha-json"
    return "text"


def score_text(text: str) -> Tuple[List[Tuple[str, int, List[str]]], str]:
    lowered = text.lower()
    results: List[Tuple[str, int, List[str]]] = []
    for name, patterns in RULES:
        matched = [pat.replace(r"\b", "") for pat in patterns if re.search(pat, lowered)]
        results.append((name, len(matched), matched))
    results.sort(key=lambda item: -item[1])

    top_score = results[0][1]
    second_score = results[1][1] if len(results) > 1 else 0
    if top_score >= 3 and (top_score - second_score) >= 2:
        confidence = "High"
    elif top_score >= 1:
        confidence = "Med" if (top_score - second_score) >= 1 else "Low"
    else:
        confidence = "Low"
    return results, confidence


def classify_input(raw: str, fmt: str = "auto") -> Dict[str, object]:
    if not raw.strip():
        raise ValueError("Input is empty; provide a CI log, JUnit XML, or GitHub Actions JSON.")

    resolved_fmt = detect_format(raw) if fmt == "auto" else fmt
    extracted_evidence: List[str] = []
    warning: Optional[str] = None

    if resolved_fmt == "junit":
        try:
            text, extracted_evidence = extract_from_junit(raw)
        except ET.ParseError as exc:
            if fmt != "auto":
                raise
            warning = f"Warning: auto-detected junit failed to parse ({exc}); falling back to text."
            resolved_fmt = "text"
            text = raw
        else:
            if not text.strip():
                text = raw
    elif resolved_fmt == "gha-json":
        try:
            text, extracted_evidence = extract_from_gha_json(raw)
        except json.JSONDecodeError as exc:
            if fmt != "auto":
                raise
            warning = f"Warning: auto-detected gha-json failed to parse ({exc}); falling back to text."
            resolved_fmt = "text"
            text = raw
        else:
            if not text.strip():
                text = raw
    elif resolved_fmt == "text":
        text = raw
    else:
        raise ValueError(f"Unsupported format: {resolved_fmt}")

    scored, confidence = score_text(text)
    top_name, top_score, top_keywords = scored[0]

    result: Dict[str, object] = {
        "format": resolved_fmt,
        "top_archetype": top_name if top_score > 0 else "Unclassified",
        "top_score": top_score,
        "confidence": confidence,
        "matched_keywords": top_keywords,
        "evidence": extracted_evidence[:10],
        "scores": [{"archetype": name, "score": s, "keywords": kw} for name, s, kw in scored],
        "reference": "references/archetypes.md",
    }
    if warning:
        result["warning"] = warning
    return result


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Classify CI logs, JUnit XML, or GitHub Actions JSON into a flaky test archetype."
    )
    parser.add_argument("file", nargs="?", help="Path to log/XML/JSON file (reads stdin if omitted)")
    parser.add_argument(
        "--format",
        choices=("auto", "text", "junit", "gha-json"),
        default="auto",
        help="Input format (default: auto)",
    )
    parser.add_argument("--json", action="store_true", help="Output structured JSON")
    args = parser.parse_args(argv)

    try:
        if args.file:
            raw = Path(args.file).read_text(encoding="utf-8", errors="replace")
        else:
            raw = sys.stdin.read()
        result = classify_input(raw, fmt=args.format)
    except (OSError, ET.ParseError, json.JSONDecodeError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    warning = result.pop("warning", None)
    if warning:
        print(warning, file=sys.stderr)

    if args.json:
        print(json.dumps(result, indent=2))
        return 0

    print(f"Input format: {result['format']}")
    print(f"Top archetype: {result['top_archetype']} (score {result['top_score']}, confidence {result['confidence']})")
    if result["matched_keywords"]:
        print(f"Matched keywords: {', '.join(result['matched_keywords'])}")
    if result["evidence"]:
        print("Extracted evidence:")
        for item in result["evidence"]:
            print(f"  - {item}")
    print("All scores:")
    for entry in result["scores"]:
        print(f"  {entry['archetype']}: {entry['score']}")
    print(f"See {result['reference']} for checklist for top archetype.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
