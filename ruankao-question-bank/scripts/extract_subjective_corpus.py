"""Extract case-analysis and essay questions into the subjective seed corpus.

The extractor deliberately prefers incomplete drafts over publishing material whose
reference answers or image dependencies cannot be verified.
"""

from __future__ import annotations

import argparse
import copy
import difflib
import json
import re
from pathlib import Path
from typing import Any, Iterable


ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
SEED_DIR = ROOT / "backend" / "seed"

CHINESE_NUMBERS = "一二三四五六七八九"
PAGE_MARKER_RE = re.compile(r"(?m)^===== PAGE (\d{4}) =====\s*$")
CASE_HEADER_RE = re.compile(
    rf"(?m)^[ \t\[\u3010(\uff08t]*[\u8bd5試][\u9898題]\s*([{CHINESE_NUMBERS}])"
    r"(?:\s*[\]\u3011)\uff09]?)\s*(?=\r?$|\n|[\uff08(])[^\r\n]*"
)
NUMBERED_CASE_HEADER_RE = re.compile(
    r"(?m)^[ \t]*([1-5])\s*[\u3001.\uff0e。,\uff0c]\s*(?=\u9605\s*\u8bfb|\u9b29\s*\u8bfb)[^\r\n]*"
)
ESSAY_HEADER_RE = re.compile(
    rf"(?m)^[ \t]*[\u8bd5試][\u9898題]\s*([{CHINESE_NUMBERS}])\s*[\u3001:：]?\s*"
    r"(\u8bba[^\r\n]+)"
)
ESSAY_TOPIC_RE = re.compile(
    r"请\s*(?:围\s*绕|以)\s*[“\"']([^\u201d\"'\r\n]+)[”\"'](?:\s*为\s*题|\s*论\s*题)?"
)
ESSAY_REQUIREMENT_RE = re.compile(
    r"(?m)^[ \t]*(?:[\uff08(]?([123])[\uff09)]|([123lI\u4e28\u4e0a&])[.\uff0e\u3001。,\uff0c]?)\s*"
    r"(?=(?:\u6982\u8981|\u7b80\u8981|\u8be6\u7ec6|\u7ed3\u5408|\u5177\u4f53|\u8bf7|\u9610\u8ff0|\u8bba\u8ff0|\u8bf4\u660e|\u5206\u6790|\u6536\u96c6|\u4ecb\u7ecd|\u53d9\u8ff0))"
)
REFERENCE_RE = re.compile(r"(?:\u53c2\s*\u8003\s*)?\u7b54\s*\u6848\s*[\uff1a:]", re.I)
MEDIA_PATTERNS = (
    "见下图",
    "如下图",
    "图中",
    "架构图",
    "用例图",
    "数据流图",
    "类图",
    "时序图",
    "部署图",
    "填图",
    "表中空白",
    "图1",
    "图 1",
)


def clean_text(value: str) -> str:
    value = value.replace("\r\n", "\n").replace("\r", "\n")
    value = value.replace("\u3000", " ").replace("\x0c", "\n")
    value = re.sub(r"[ \t]+", " ", value)
    value = re.sub(r" *\n *", "\n", value)
    value = re.sub(r"\n{3,}", "\n\n", value)
    return value.strip()


def compact(value: str) -> str:
    return re.sub(r"\s+", "", value)


def page_at(text: str, offset: int) -> int:
    page = 1
    for marker in PAGE_MARKER_RE.finditer(text, 0, offset):
        page = int(marker.group(1))
    return page


def strip_page_markers(value: str) -> str:
    value = PAGE_MARKER_RE.sub("\n", value)
    lines = []
    for line in value.splitlines():
        stripped = line.strip()
        if stripped.startswith(("软考达人", "軟考达人", "六软考题库")):
            continue
        if stripped.startswith("效提分的软考") or stripped == "00d0r0n01n":
            continue
        if stripped in {"的", "0"}:
            continue
        if re.search(r"\d{4}年.*系统架构设计.*试卷", stripped):
            continue
        lines.append(line)
    return clean_text("\n".join(lines))


def source_value(source: dict[str, Any], *keys: str, default: Any = "") -> Any:
    for key in keys:
        if key in source:
            return source[key]
    return default


def item_base(
    source: dict[str, Any], item_number: str, item_type: str, index: int, start: int, end: int, raw: str
) -> dict[str, Any]:
    year = int(source_value(source, "year", default=0))
    season = str(source_value(source, "season", default=""))
    subject = "案例分析" if item_type == "case" else "论文"
    suffix = "case" if item_type == "case" else "essay"
    season_code = "h1" if "上" in season else "h2"
    source_id = str(source_value(source, "source_id", "sourceId"))
    paper_id = str(source_value(source, "paperId", default=f"paper-{year}-{season_code}-{suffix}"))
    return {
        "id": f"{suffix}-{year}-{season_code}-{index:02d}",
        "paperId": paper_id,
        "year": year,
        "season": season,
        "subject": subject,
        "itemNumber": item_number,
        "itemType": item_type,
        "title": "",
        "topic": "",
        "prompt": "",
        "requirements": [],
        "referenceAnswer": {"kind": item_type},
        "scoringPoints": [],
        "isRecall": bool(source_value(source, "is_recall", "isRecall", default=False)),
        "verified": False,
        "status": "草稿",
        "source": str(source_value(source, "file_name", "source", default=source_id)),
        "sourceId": source_id,
        "sourcePageStart": page_at(raw, start),
        "sourcePageEnd": page_at(raw, max(start, end - 1)),
        "rawBlock": "",
    }


def _case_headers(text: str) -> list[re.Match[str]]:
    matches = list(CASE_HEADER_RE.finditer(text)) + list(NUMBERED_CASE_HEADER_RE.finditer(text))
    matches.sort(key=lambda match: match.start())
    if matches:
        return matches
    # OCR occasionally reads the numeral dash in "试题一" as a long dash.
    fallback = re.compile(r"(?m)^[ \t]*试题\s*[—―-]\s*$")
    return list(fallback.finditer(text))


def _case_header_number(header: re.Match[str], fallback_index: int) -> tuple[str, int]:
    token = header.group(1) if header.lastindex else ""
    if token in CHINESE_NUMBERS:
        return token, CHINESE_NUMBERS.index(token) + 1
    if token.isdigit() and 1 <= int(token) <= len(CHINESE_NUMBERS):
        number = int(token)
        return CHINESE_NUMBERS[number - 1], number
    return CHINESE_NUMBERS[fallback_index - 1], fallback_index


def _case_markers(block: str) -> list[dict[str, Any]]:
    line_pattern = re.compile(r"(?m)^[ \t]*[^\r\n]{0,4}[\u95ee問]\s*[\u9898題][^\r\n]{0,26}$")
    markers: list[dict[str, Any]] = []
    question_sequence = 0
    last_question_number = 0
    used_question_numbers: set[int] = set()
    for match in line_pattern.finditer(block):
        raw = match.group(0).strip()
        suffix_match = re.search(r"[\u95ee問]\s*[\u9898題](.*)", raw)
        suffix = suffix_match.group(1).strip() if suffix_match else ""
        has_bracket = bool(re.match(r"^[\u3016【\[\uff08(\u3014{t]", raw))
        if not has_bracket and not re.match(r"^[\u95ee問]\s*[\u9898題]\s*[0-9I|\u4e28\u6708\u56e2\u5f15\u5201]", raw):
            continue

        kind = "answer" if re.search(r"解\s*[析柘]|标\s*准\s*答|参\s*考\s*答", raw) else "question"
        number_match = re.match(r"\s*([1-9])", suffix)
        number = int(number_match.group(1)) if number_match else 0
        if kind == "question":
            question_sequence += 1
            if number == 0 or number in used_question_numbers:
                number = question_sequence
            used_question_numbers.add(number)
            last_question_number = number
        elif number == 0:
            number = last_question_number

        score_matches = re.findall(r"(\d{1,2})\s*\u5206", raw)
        score = int(score_matches[-1]) if score_matches else 0
        markers.append(
            {"start": match.start(), "end": match.end(), "kind": kind, "number": number, "score": score, "raw": raw}
        )
    return markers


def parse_case_section(text: str, source: dict[str, Any]) -> list[dict[str, Any]]:
    headers = _case_headers(text)
    items: list[dict[str, Any]] = []
    for index, header in enumerate(headers, start=1):
        end = headers[index].start() if index < len(headers) else len(text)
        block = text[header.end() : end]
        markers = _case_markers(block)
        questions = [marker for marker in markers if marker["kind"] == "question"]
        if not questions:
            continue

        numeral, ordinal = _case_header_number(header, index)
        item_number = f"试题{numeral}"
        item = item_base(source, item_number, "case", ordinal, header.start(), end, text)
        item["prompt"] = strip_page_markers(block[: questions[0]["start"]])
        item["title"] = item_number
        item["topic"] = item["prompt"].split("\n", 1)[0][:80]
        item["rawBlock"] = strip_page_markers(text[header.start() : end])

        parsed_requirements = []
        responses: dict[str, str] = {}
        for question in questions:
            marker_index = markers.index(question)
            next_marker = markers[marker_index + 1] if marker_index + 1 < len(markers) else None
            requirement_end = next_marker["start"] if next_marker else len(block)
            prompt = strip_page_markers(block[question["end"] : requirement_end])
            reference = REFERENCE_RE.search(prompt)
            if reference:
                responses[f"q{question['number']}"] = clean_text(prompt[reference.end() :])
                prompt = clean_text(prompt[: reference.start()])
            elif next_marker and next_marker["kind"] == "answer":
                answer_index = marker_index + 1
                answer_end = markers[answer_index + 1]["start"] if answer_index + 1 < len(markers) else len(block)
                answer = strip_page_markers(block[next_marker["end"] : answer_end])
                if answer:
                    responses[f"q{question['number']}"] = answer
            parsed_requirements.append(
                {
                    "id": f"q{question['number']}",
                    "label": f"问题{question['number']}",
                    "prompt": prompt,
                    "maxScore": question["score"],
                }
            )
        item["requirements"] = parsed_requirements
        item["referenceAnswer"] = {"kind": "case", "responses": responses}
        item["scoringPoints"] = [
            {"requirementId": key, "text": value, "score": 0} for key, value in responses.items()
        ]
        items.append(item)
    return items


def parse_essay_section(text: str, source: dict[str, Any]) -> list[dict[str, Any]]:
    headers = list(ESSAY_HEADER_RE.finditer(text))
    items: list[dict[str, Any]] = []
    for index, header in enumerate(headers, start=1):
        end = headers[index].start() if index < len(headers) else len(text)
        block = text[header.end() : end]
        requirement_matches = list(ESSAY_REQUIREMENT_RE.finditer(block))
        if len(requirement_matches) < 3:
            continue

        item_number = f"试题{header.group(1)}"
        item = item_base(source, item_number, "essay", index, header.start(), end, text)
        title = clean_text(header.group(2)).rstrip("。，, ")
        item["title"] = title
        item["topic"] = title
        item["prompt"] = strip_page_markers(block[: requirement_matches[0].start()])
        item["rawBlock"] = strip_page_markers(text[header.start() : end])

        parsed_requirements = []
        scoring_points = []
        seen_numbers: set[int] = set()
        for req_index, match in enumerate(requirement_matches):
            requirement_end = (
                requirement_matches[req_index + 1].start()
                if req_index + 1 < len(requirement_matches)
                else len(block)
            )
            token = match.group(1) or match.group(2)
            number = {"l": 1, "I": 1, "丨": 1, "上": 1, "&": 3}.get(token, int(token) if token.isdigit() else 0)
            if number not in (1, 2, 3) or number in seen_numbers:
                continue
            prompt = strip_page_markers(block[match.end() : requirement_end])
            prompt = re.split(r"(?m)^\s*[\u3016\[\u3010]?解\s*[析柘][\u3017\]\u3011]?", prompt, maxsplit=1)[0].strip()
            parsed_requirements.append(
                {"id": f"q{number}", "label": f"写作要求{number}", "prompt": prompt, "maxScore": 0}
            )
            scoring_points.append({"requirementId": f"q{number}", "text": prompt, "score": 0})
            seen_numbers.add(number)
            if len(seen_numbers) == 3:
                break
        item["requirements"] = parsed_requirements
        item["scoringPoints"] = scoring_points
        item["referenceAnswer"] = {"kind": "essay"}
        items.append(item)

    existing_titles = {compact(item["title"]).lstrip("论") for item in items}
    topic_matches = list(ESSAY_TOPIC_RE.finditer(text))
    for topic_index, topic_match in enumerate(topic_matches, start=1):
        title = clean_text(topic_match.group(1)).rstrip("。，, ")
        title_key = compact(title).lstrip("论")
        if not title_key or title_key in existing_titles:
            continue
        block_end = topic_matches[topic_index].start() if topic_index < len(topic_matches) else len(text)
        block = text[topic_match.end() : block_end]
        requirement_matches = list(ESSAY_REQUIREMENT_RE.finditer(block))
        if len(requirement_matches) < 3:
            continue

        numeral = CHINESE_NUMBERS[min(topic_index - 1, len(CHINESE_NUMBERS) - 1)]
        item_number = f"试题{numeral}"
        item = item_base(source, item_number, "essay", topic_index, topic_match.start(), block_end, text)
        item["title"] = title
        item["topic"] = title
        item["prompt"] = clean_text(topic_match.group(0))
        item["rawBlock"] = strip_page_markers(text[topic_match.start() : block_end])

        parsed_requirements = []
        scoring_points = []
        seen_numbers: set[int] = set()
        for match_index, match in enumerate(requirement_matches):
            token = match.group(1) or match.group(2)
            number = {"l": 1, "I": 1, "丨": 1, "上": 1, "&": 3}.get(token, int(token) if token.isdigit() else 0)
            if number not in (1, 2, 3) or number in seen_numbers:
                continue
            requirement_end = (
                requirement_matches[match_index + 1].start()
                if match_index + 1 < len(requirement_matches)
                else len(block)
            )
            prompt = strip_page_markers(block[match.end() : requirement_end])
            prompt = re.split(r"(?m)^\s*[\u3016\[\u3010]?解\s*[析柘][\u3017\]\u3011]?", prompt, maxsplit=1)[0].strip()
            parsed_requirements.append(
                {"id": f"q{number}", "label": f"写作要求{number}", "prompt": prompt, "maxScore": 0}
            )
            scoring_points.append({"requirementId": f"q{number}", "text": prompt, "score": 0})
            seen_numbers.add(number)
            if len(seen_numbers) == 3:
                break
        item["requirements"] = parsed_requirements
        item["scoringPoints"] = scoring_points
        item["referenceAnswer"] = {"kind": "essay"}
        items.append(item)
        existing_titles.add(title_key)

    items.sort(key=lambda item: (item["sourcePageStart"], item["id"]))
    deduplicated: list[dict[str, Any]] = []
    for item in items:
        key = compact(item["title"]).lstrip("论")
        duplicate_index = next(
            (
                index
                for index, existing in enumerate(deduplicated)
                if difflib.SequenceMatcher(None, key, compact(existing["title"]).lstrip("论")).ratio() >= 0.82
            ),
            None,
        )
        if duplicate_index is None:
            deduplicated.append(item)
            continue
        existing = deduplicated[duplicate_index]
        existing_quality = (len(existing["requirements"]), len(existing["prompt"]))
        item_quality = (len(item["requirements"]), len(item["prompt"]))
        if item_quality > existing_quality:
            deduplicated[duplicate_index] = item

    for index, item in enumerate(deduplicated, start=1):
        item["id"] = f"essay-{item['year']}-{'h1' if '上' in item['season'] else 'h2'}-{index:02d}"
        item["itemNumber"] = f"试题{CHINESE_NUMBERS[index - 1]}"
    return deduplicated


def _answer_after_prompt(question_prompt: str, answer_block: str) -> str:
    marker = REFERENCE_RE.search(answer_block)
    if marker:
        return clean_text(answer_block[marker.end() :])

    question = compact(question_prompt)
    candidate = compact(answer_block)
    if not question or not candidate:
        return ""
    if candidate.startswith(question):
        return clean_text(candidate[len(question) :])

    # The answer-detail PDFs repeat each question before the answer. OCR makes an
    # exact prefix comparison unreliable, so compare plausible leading slices.
    minimum = max(8, int(len(question) * 0.55))
    maximum = min(len(candidate), max(minimum, int(len(question) * 1.65)))
    best_ratio = 0.0
    best_end = 0
    step = max(1, (maximum - minimum) // 30)
    for end in range(minimum, maximum + 1, step):
        ratio = difflib.SequenceMatcher(None, question, candidate[:end]).ratio()
        if ratio > best_ratio:
            best_ratio = ratio
            best_end = end
    if best_ratio < 0.58 or len(candidate) - best_end < 4:
        return ""
    return clean_text(candidate[best_end:])


def merge_case_answers(items: list[dict[str, Any]], answer_text: str) -> list[dict[str, Any]]:
    merged = copy.deepcopy(items)
    answer_source = {
        "source_id": "answer-detail",
        "year": items[0]["year"] if items else 0,
        "season": items[0]["season"] if items else "",
        "subject": "案例分析",
    }
    answer_items = parse_case_section(answer_text, answer_source)
    answer_by_number = {item["itemNumber"]: item for item in answer_items}

    for index, item in enumerate(merged):
        answer_item = answer_by_number.get(item["itemNumber"])
        if answer_item is None and index < len(answer_items):
            answer_item = answer_items[index]
        if answer_item is None:
            continue
        answer_requirements = {req["id"]: req for req in answer_item["requirements"]}
        responses: dict[str, str] = {}
        scoring_points: list[dict[str, Any]] = []
        for requirement in item["requirements"]:
            answer_requirement = answer_requirements.get(requirement["id"])
            if answer_requirement is None:
                continue
            answer = answer_item.get("referenceAnswer", {}).get("responses", {}).get(requirement["id"], "")
            if not answer:
                answer = _answer_after_prompt(requirement["prompt"], answer_requirement["prompt"])
            if answer:
                responses[requirement["id"]] = answer
                scoring_points.append(
                    {
                        "requirementId": requirement["id"],
                        "text": answer,
                        "score": requirement.get("maxScore", 0),
                    }
                )
        item["referenceAnswer"] = {"kind": "case", "responses": responses}
        item["scoringPoints"] = scoring_points
    return merged


def has_media_dependency(item: dict[str, Any]) -> bool:
    content = "\n".join(
        [item.get("prompt", "")]
        + [requirement.get("prompt", "") for requirement in item.get("requirements", [])]
    )
    return any(pattern in content for pattern in MEDIA_PATTERNS)


def is_publishable(item: dict[str, Any]) -> bool:
    if item.get("isRecall") or has_media_dependency(item):
        return False
    if not clean_text(item.get("prompt", "")) or not item.get("requirements"):
        return False
    if item.get("itemType") == "case":
        if len(item["requirements"]) < 2:
            return False
        if [requirement["id"] for requirement in item["requirements"]] != [
            f"q{index}" for index in range(1, len(item["requirements"]) + 1)
        ]:
            return False
        responses = item.get("referenceAnswer", {}).get("responses", {})
        return all(clean_text(responses.get(req["id"], "")) for req in item["requirements"])
    if item.get("itemType") == "essay":
        return (
            bool(clean_text(item.get("title", "")))
            and [requirement["id"] for requirement in item["requirements"][:3]] == ["q1", "q2", "q3"]
            and len(item["requirements"]) >= 3
            and all(
            clean_text(requirement.get("prompt", "")) for requirement in item["requirements"][:3]
            )
        )
    return False


def load_source_text(source: dict[str, Any]) -> str:
    source_id = source["source_id"]
    text_path = DATA_DIR / "text" / f"{source_id}.txt"
    if text_path.exists():
        return text_path.read_text(encoding="utf-8")

    page_dir = DATA_DIR / "ocr-windows" / source_id
    pages = []
    for page_path in sorted(page_dir.glob("page-*.json")):
        page = json.loads(page_path.read_text(encoding="utf-8"))
        pages.append(f"===== PAGE {int(page['page_number']):04d} =====\n{page.get('plain_text', '')}")
    return "\n\n".join(pages)


def carve_subject_section(text: str, subject: str) -> str:
    if subject == "案例分析":
        starts = [match.start() for match in re.finditer("案例分析", text)]
        if starts:
            start = starts[-1]
            essay = re.search(r"论文(?:写作)?", text[start + 4 :])
            end = start + 4 + essay.start() if essay else len(text)
            return text[start:end]
    if subject == "论文":
        starts = [match.start() for match in re.finditer(r"论文(?:写作)?", text)]
        if starts:
            return text[starts[-1] :]
    return text


def choose_sources(sources: Iterable[dict[str, Any]], subject: str) -> list[dict[str, Any]]:
    explicit_label = subject if subject == "案例分析" else "论文写作"
    grouped: dict[tuple[int, str], list[dict[str, Any]]] = {}
    fallbacks: dict[tuple[int, str], list[dict[str, Any]]] = {}
    for source in sources:
        key = (int(source["year"]), source["season"])
        if source["subject"] == explicit_label:
            grouped.setdefault(key, []).append(source)
        elif source["subject"] in ("综合资料", "待分类"):
            fallbacks.setdefault(key, []).append(source)

    selected = []
    for key in sorted(set(grouped) | set(fallbacks)):
        candidates = grouped.get(key) or fallbacks.get(key, [])
        candidates = [source for source in candidates if load_source_text(source).strip()]
        if not candidates:
            continue
        selected.append(sorted(candidates, key=lambda source: (not source.get("canonical", False), source["source_id"]))[0])
    return selected


def find_answer_text(source: dict[str, Any], sources: list[dict[str, Any]], own_text: str) -> str:
    if "解析" in source.get("file_name", "") or "答案" in source.get("file_name", ""):
        return own_text
    candidates = [
        candidate
        for candidate in sources
        if candidate["year"] == source["year"]
        and candidate["season"] == source["season"]
        and candidate["subject"] in ("综合资料", "待分类")
    ]
    candidates.sort(key=lambda candidate: (not candidate.get("canonical", False), candidate["source_id"]))
    for candidate in candidates:
        text = load_source_text(candidate)
        if text.strip():
            return carve_subject_section(text, "案例分析")
    return ""


def paper_for(source: dict[str, Any], subject: str, items: list[dict[str, Any]]) -> dict[str, Any]:
    year = int(source["year"])
    season = source["season"]
    kind = "case" if subject == "案例分析" else "essay"
    season_code = "h1" if "上" in season else "h2"
    published = any(item["status"] == "已发布" for item in items)
    return {
        "id": f"paper-{year}-{season_code}-{kind}",
        "sourceId": source["source_id"],
        "year": year,
        "season": season,
        "subject": subject,
        "title": f"{year}年{season}系统架构设计师{subject}",
        "instructions": "案例分析按小问作答后对照参考答案自评。"
        if subject == "案例分析"
        else "选择一道论题，按题目要求完成标题、摘要和正文。",
        "isRecall": bool(source.get("is_recall", False)),
        "verified": published and not source.get("is_recall", False),
        "status": "已发布" if published else "草稿",
    }


def build_corpus(sources: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    papers: list[dict[str, Any]] = []
    published_items: list[dict[str, Any]] = []
    draft_items: list[dict[str, Any]] = []

    for subject in ("案例分析", "论文"):
        for source in choose_sources(sources, subject):
            raw_text = load_source_text(source)
            text = raw_text if source["subject"] in (subject, "论文写作") else carve_subject_section(raw_text, subject)
            if subject == "案例分析":
                items = parse_case_section(text, source)
                answer_text = find_answer_text(source, sources, raw_text)
                if answer_text:
                    items = merge_case_answers(items, answer_text)
            else:
                items = parse_essay_section(text, source)

            for item in items:
                item["status"] = "已发布" if is_publishable(item) else "草稿"
                item["verified"] = item["status"] == "已发布" and not item["isRecall"]
                item.pop("sourceId", None)
                if item["status"] == "已发布":
                    published_items.append(item)
                else:
                    draft_items.append(item)
            papers.append(paper_for(source, subject, items))

    return papers, published_items, draft_items


def validate_corpus(papers: list[dict[str, Any]], published: list[dict[str, Any]], drafts: list[dict[str, Any]]) -> None:
    paper_ids = {paper["id"] for paper in papers}
    item_ids: set[str] = set()
    for item in published + drafts:
        if item["id"] in item_ids:
            raise ValueError(f"duplicate subjective item id: {item['id']}")
        item_ids.add(item["id"])
        if item["paperId"] not in paper_ids:
            raise ValueError(f"missing paper for item: {item['id']}")
    for item in published:
        if not is_publishable(item):
            raise ValueError(f"published item failed quality gate: {item['id']}")


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def summary_for(papers: list[dict[str, Any]], published: list[dict[str, Any]], drafts: list[dict[str, Any]]) -> dict[str, Any]:
    rows = []
    for paper in papers:
        paper_published = [item for item in published if item["paperId"] == paper["id"]]
        paper_drafts = [item for item in drafts if item["paperId"] == paper["id"]]
        rows.append(
            {
                "paperId": paper["id"],
                "year": paper["year"],
                "season": paper["season"],
                "subject": paper["subject"],
                "published": len(paper_published),
                "draft": len(paper_drafts),
            }
        )
    return {
        "paperCount": len(papers),
        "publishedCount": len(published),
        "draftCount": len(drafts),
        "byPaper": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="validate extraction without writing output files")
    args = parser.parse_args()

    sources = json.loads((DATA_DIR / "sources.json").read_text(encoding="utf-8"))
    papers, published, drafts = build_corpus(sources)
    validate_corpus(papers, published, drafts)
    summary = summary_for(papers, published, drafts)

    if not args.check:
        write_json(SEED_DIR / "papers.json", papers)
        write_json(SEED_DIR / "subjective-items.json", published)
        write_json(DATA_DIR / "subjective-drafts.json", drafts)
        write_json(DATA_DIR / "subjective-import-summary.json", summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
