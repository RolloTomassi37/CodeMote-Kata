from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import unicodedata
from pathlib import Path
from typing import Any

from docx import Document
from docx.oxml.ns import qn


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REPOSITORY = PROJECT_ROOT / "tmp" / "open-source-research" / "overtake"
DEFAULT_DATA = PROJECT_ROOT / "data"
REPOSITORY_URL = "https://gitee.com/overtake/soft_examination.git"
LICENSE = "LGPL-3.0"
YEARS = range(2009, 2017)

OPTION_FRAGMENT = re.compile(
    r"(?:^\s*|[ \t\u3000]{2,})"
    r"(?:(?:20\d{2}\s*年\s*)?[（(]\s*(\d{1,2})\s*[）)]\s*)?"
    r"([A-D])(?:[.．、]|(?=\s*$))\s*"
)
EXACT_MARKER = re.compile(
    r"^\s*(?:20\d{2}\s*年\s*)?[（(]\s*(\d{1,2})\s*[）)]\s*$"
)
ANSWER_BLOCK = re.compile(
    r"^\s*【\s*答案\s*】\s*[:：]?\s*(.*?)(?=【\s*解析\s*】|$)"
)
ANALYSIS_MARKER = re.compile(r"【\s*解析\s*】")


# Four questions are images in the source DOCX rather than selectable text. Keeping
# the transcription here makes the import deterministic and keeps its provenance.
IMAGE_QUESTION_OVERRIDES: dict[tuple[int, int], dict[str, Any]] = {
    (2009, 7): {
        "paragraphs": [56, 58, 60],
        "question_paragraphs": [56],
        "stem": (
            "设关系模式 R(U，F)，其中 R 上的属性集 U={A，B，C，D，E}，"
            "R 上的函数依赖集 F={A→B，DE→B，CB→E，E→A，B→D}。"
            "（7）为关系 R 的候选关键字。分解（8）是无损连接，并保持函数依赖的。"
        ),
        "options": {"A": "AB", "B": "DE", "C": "CE", "D": "DB"},
        "answer": "C",
        "analysis": (
            "使用属性闭包判断候选键：CE+ 可以推出 A、B、C、D、E，且 C、E 均不可约去，"
            "所以 CE 是候选键；其余选项不能推出全部属性。"
        ),
    },
    (2009, 8): {
        "paragraphs": [56, 58, 60],
        "question_paragraphs": [56],
        "stem": (
            "设关系模式 R(U，F)，其中 R 上的属性集 U={A，B，C，D，E}，"
            "R 上的函数依赖集 F={A→B，DE→B，CB→E，E→A，B→D}。"
            "（7）为关系 R 的候选关键字。分解（8）是无损连接，并保持函数依赖的。"
        ),
        "options": {
            "A": "ρ={R1(AC)，R2(ED)，R3(B)}",
            "B": "ρ={R1(AC)，R2(E)，R3(DB)}",
            "C": "ρ={R1(AC)，R2(ED)，R3(AB)}",
            "D": "ρ={R1(ABC)，R2(ED)，R3(ACE)}",
        },
        "answer": "D",
        "analysis": (
            "无损连接可用表格法（追赶法）判定，依赖保持则检查各子模式投影后的函数依赖闭包。"
            "原题解析判定选项 D 同时满足无损连接和保持函数依赖。"
        ),
    },
    (2010, 8): {
        "paragraphs": [85],
        "question_paragraphs": [85],
        "stem": (
            "若对关系 R(A，B，C，D) 和 S(C，D，E) 进行关系代数运算，"
            "则表达式 π₃,₄,₇(σ₄<₅(R×S)) 与（8）等价。"
        ),
        "options": {
            "A": "πC,D,E(σD<C(R×S))",
            "B": "πR.C,R.D,E(σR.D<S.C(R×S))",
            "C": "πC,D,E(σR.D<S.C(R×S))",
            "D": "πR.C,R.D,E(σD<C(R×S))",
        },
        "answer": "B",
        "analysis": (
            "R×S 的属性依次为 R.A、R.B、R.C、R.D、S.C、S.D、S.E。"
            "σ₄<₅ 表示 R.D<S.C，π₃,₄,₇ 表示投影 R.C、R.D、S.E，因此选 B。"
        ),
    },
    (2010, 16): {
        "paragraphs": [155],
        "question_paragraphs": [155],
        "stem": (
            "假设单个 CPU 的性能为 1，由 n 个这种 CPU 组成的多处理机系统的性能"
            " P=n/[1+(n-1)a]，其中 a 是表示开销的常数。当 a=0.1 时，性能上限是（16）。"
        ),
        "options": {"A": "5", "B": "10", "C": "15", "D": "20"},
        "answer": "B",
        "analysis": "令 n 趋于无穷大，P 的极限为 1/a；a=0.1 时性能上限为 10。",
    },
}

OPTION_CORRECTIONS: dict[tuple[int, int], dict[str, Any]] = {
    (2016, 2): {
        "options": {"B": "文件系统"},
        "note": "上游 DOCX 漏掉 B 选项文字；同题早期试卷中该选项为“文件系统”。",
        "reference": "https://d1.amobbs.com/bbs_upload782111/files_9/ourdev_197775.pdf",
    }
}

ANALYSIS_CORRECTIONS: dict[tuple[int, int], str] = {
    (2016, 18): (
        "电子政务的行为主体通常划分为政府、企（事）业单位和居民，"
        "因此空缺处应为企（事）业单位，选 B。"
    ),
    (2016, 19): (
        "电子政务可按交互对象分为政府对政府、政府对企事业单位和政府对居民等类型。"
        "国家和地方人口信息的采集、处理和利用面向居民管理与服务，题目答案为政府对居民，选 B。"
    ),
}


TOPICS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("计算机组成与嵌入式", ("CPU", "指令", "Cache", "嵌入式", "存储器", "总线")),
    ("操作系统", ("进程", "线程", "PV操作", "死锁", "页面", "文件系统", "磁盘")),
    ("数据库", ("关系模式", "函数依赖", "SQL", "数据库", "范式", "关系代数", "事务")),
    ("计算机网络", ("网络", "TCP", "IP", "路由", "以太网", "协议", "交换机")),
    ("信息安全", ("加密", "安全", "攻击", "认证", "数字签名", "防火墙")),
    ("系统开发基础", ("需求", "测试", "软件工程", "生命周期", "维护", "逆向工程")),
    ("项目管理", ("项目", "工期", "关键路径", "成本估算", "风险管理")),
    ("UML与建模", ("UML", "用例", "类图", "状态图", "序列图", "构件图")),
    ("设计模式", ("设计模式", "代理模式", "工厂模式", "观察者", "中介者", "适配器")),
    ("软件架构", ("架构", "质量属性", "ATAM", "ABSD", "DSSA", "架构风格")),
    ("知识产权与标准化", ("著作权", "专利", "商标", "标准化", "侵权")),
    ("数学与经济管理", ("概率", "矩阵", "盈亏", "运筹", "数学模型", "线性规划")),
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Import 2009-2016 overtake DOCX questions")
    parser.add_argument("--repository", type=Path, default=DEFAULT_REPOSITORY)
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--strict", action=argparse.BooleanOptionalAction, default=True)
    return parser.parse_args()


def git_value(repository: Path, *arguments: str) -> str:
    try:
        result = subprocess.run(
            ["git", "-C", str(repository), *arguments],
            check=True,
            capture_output=True,
            text=True,
        )
        return result.stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def clean_text(value: str) -> str:
    value = unicodedata.normalize("NFKC", value.replace("\u00a0", " "))
    value = re.sub(r"[ \t]+", " ", value)
    return value.strip()


def normalized_stem(value: str) -> str:
    value = unicodedata.normalize("NFKC", value).lower()
    return re.sub(r"[^0-9a-z\u4e00-\u9fff]+", "", value)


def topic_for(value: str) -> str:
    lowered = value.lower()
    for topic, keywords in TOPICS:
        if any(keyword.lower() in lowered for keyword in keywords):
            return topic
    return "待分类"


def section_end(paragraphs: list[Any]) -> int:
    for index, paragraph in enumerate(paragraphs):
        if index > 300 and ("考试科目二" in paragraph.text or "案例分析" in paragraph.text):
            return index
    return len(paragraphs)


def option_fragments(text: str) -> list[tuple[str, str, int | None]]:
    matches = list(OPTION_FRAGMENT.finditer(text))
    fragments: list[tuple[str, str, int | None]] = []
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        fragments.append(
            (
                match.group(2),
                clean_text(text[match.end() : end]),
                int(match.group(1)) if match.group(1) else None,
            )
        )
    return fragments


def previous_nonempty(paragraphs: list[Any], index: int, distance: int = 3) -> int | None:
    lower = max(-1, index - distance - 1)
    for candidate in range(index - 1, lower, -1):
        if paragraphs[candidate].text.strip():
            return candidate
    return None


def parse_option_sets(paragraphs: list[Any], end: int) -> list[dict[str, Any]]:
    sets: list[dict[str, Any]] = []
    active: dict[str, Any] | None = None
    for paragraph_index, paragraph in enumerate(paragraphs[:end]):
        for key, value, inline_number in option_fragments(paragraph.text):
            if key == "A":
                number = inline_number
                marker_index = previous_nonempty(paragraphs, paragraph_index)
                if number is None and marker_index is not None:
                    marker = EXACT_MARKER.match(paragraphs[marker_index].text)
                    if marker:
                        number = int(marker.group(1))
                active = {
                    "number": number,
                    "start": paragraph_index,
                    "end": paragraph_index,
                    "options": {"A": value},
                    "option_paragraphs": {"A": paragraph_index},
                }
                continue
            if active is None or key in active["options"]:
                continue
            active["options"][key] = value
            active["option_paragraphs"][key] = paragraph_index
            active["end"] = paragraph_index
            if key == "D" and list(active["options"]) == list("ABCD"):
                sets.append(active)
                active = None
    return sets


def parse_answer_groups(
    paragraphs: list[Any], option_sets: list[dict[str, Any]], end: int
) -> list[dict[str, Any]]:
    answer_paragraphs: list[tuple[int, str]] = []
    for index, paragraph in enumerate(paragraphs[:end]):
        match = ANSWER_BLOCK.search(paragraph.text)
        if match:
            letters = "".join(re.findall(r"[A-D]", match.group(1).upper()))
            answer_paragraphs.append((index, letters))

    groups: list[dict[str, Any]] = []
    previous_answer = -1
    used_starts: set[int] = set()
    for answer_index, letters in answer_paragraphs:
        candidates = [
            option_set
            for option_set in option_sets
            if previous_answer < option_set["start"] < answer_index
            and option_set["start"] not in used_starts
        ]
        if candidates:
            groups.append(
                {
                    "answer_index": answer_index,
                    "previous_answer": previous_answer,
                    "letters": letters,
                    "sets": candidates,
                }
            )
            used_starts.update(item["start"] for item in candidates)
        previous_answer = answer_index
    return groups


def find_stem_index(paragraphs: list[Any], group: dict[str, Any]) -> int:
    numbers = {item["number"] for item in group["sets"] if item["number"] is not None}
    first_option = group["sets"][0]["start"]
    lower = group["previous_answer"] + 1
    for index in range(first_option - 1, lower - 1, -1):
        text = paragraphs[index].text.strip()
        if not text or EXACT_MARKER.match(text):
            continue
        placeholders = {
            int(number)
            for number in re.findall(r"[（(]\s*(\d{1,2})\s*[）)]", text)
        }
        if placeholders & numbers:
            return index
    for index in range(first_option - 1, lower - 1, -1):
        text = paragraphs[index].text.strip()
        if text and not EXACT_MARKER.match(text) and not ANALYSIS_MARKER.match(text):
            return index
    return first_option


def extract_media(
    document: Any,
    paragraphs: list[Any],
    end: int,
    year: int,
    media_root: Path,
) -> dict[int, list[str]]:
    media_by_paragraph: dict[int, list[str]] = {}
    target = media_root / str(year)
    for paragraph_index, paragraph in enumerate(paragraphs[:end]):
        for image_index, blip in enumerate(paragraph._p.xpath(".//a:blip"), start=1):
            relation_id = blip.get(qn("r:embed"))
            if not relation_id or relation_id not in document.part.related_parts:
                continue
            part = document.part.related_parts[relation_id]
            blob = part.blob
            digest = hashlib.sha256(blob).hexdigest()[:12]
            suffix = Path(str(part.partname)).suffix.lower() or ".bin"
            filename = f"{year}-p{paragraph_index:04d}-{image_index}-{digest}{suffix}"
            output = target / filename
            output.parent.mkdir(parents=True, exist_ok=True)
            if not output.exists() or output.read_bytes() != blob:
                output.write_bytes(blob)
            relative = output.relative_to(PROJECT_ROOT).as_posix()
            media_by_paragraph.setdefault(paragraph_index, []).append(relative)
    return media_by_paragraph


def media_in_range(media: dict[int, list[str]], start: int, end: int) -> list[str]:
    return [path for index in range(start, end + 1) for path in media.get(index, [])]


def text_in_range(
    paragraphs: list[Any], media: dict[int, list[str]], start: int, end: int
) -> str:
    values: list[str] = []
    for index in range(start, end + 1):
        text = clean_text(paragraphs[index].text)
        if text:
            values.append(text)
        values.extend(f"[图片: {path}]" for path in media.get(index, []))
    return "\n".join(values)


def group_analysis(paragraphs: list[Any], start: int, end: int) -> str:
    values: list[str] = []
    first = paragraphs[start].text
    marker = ANALYSIS_MARKER.search(first)
    if marker:
        tail = clean_text(first[marker.end() :])
        if tail:
            values.append(tail)
    for index in range(start + 1, end + 1):
        text = clean_text(paragraphs[index].text)
        if text:
            values.append(text)
    return "\n".join(values)


def source_record(path: Path, repository: Path, revision: str, year: int, count: int) -> dict[str, Any]:
    relative = path.relative_to(repository).as_posix()
    return {
        "source_id": f"overtake-{year}-comprehensive",
        "year": year,
        "season": "下半年",
        "subject": "综合知识",
        "is_recall": False,
        "is_authentic_exam": True,
        "source_label": "开源历年真题详解 DOCX",
        "verification_note": "题目与答案来自 DOCX；进入正式库前仍需逐题校验。",
        "canonical": False,
        "relative_path": relative,
        "absolute_path": str(path.resolve()),
        "file_name": path.name,
        "page_count": 0,
        "size_bytes": path.stat().st_size,
        "paragraph_count": count,
        "source_repository": REPOSITORY_URL,
        "source_revision": revision,
        "license": LICENSE,
    }


def candidate_from_set(
    year: int,
    path: Path,
    group: dict[str, Any],
    option_set: dict[str, Any],
    answer: str,
    stem: str,
    analysis: str,
    analysis_end: int,
    media: dict[int, list[str]],
    revision: str,
) -> dict[str, Any]:
    number = option_set["number"]
    question_media = media_in_range(media, group["stem_index"], group["answer_index"] - 1)
    analysis_media = media_in_range(media, group["answer_index"], analysis_end)
    options = dict(option_set["options"])
    option_media: dict[str, list[str]] = {}
    for option_index, key in enumerate("ABCD"):
        option_start = option_set["option_paragraphs"][key]
        option_end = (
            option_set["option_paragraphs"]["ABCD"[option_index + 1]] - 1
            if option_index + 1 < 4
            else group["answer_index"] - 1
        )
        option_media[key] = media_in_range(media, option_start, option_end)
    corrections: list[dict[str, str]] = []
    option_correction = OPTION_CORRECTIONS.get((year, number))
    if option_correction:
        options.update(option_correction["options"])
        corrections.append(
            {
                "type": "option-repair",
                "note": option_correction["note"],
                "reference": option_correction["reference"],
            }
        )
    corrected_analysis = ANALYSIS_CORRECTIONS.get((year, number))
    if corrected_analysis:
        analysis = corrected_analysis
        corrections.append(
            {
                "type": "analysis-supplement",
                "note": "上游解析为空；根据题目答案补充简要解析，待二次校验。",
                "reference": "",
            }
        )
    missing_without_media = [
        key for key in "ABCD" if not options.get(key) and not option_media.get(key)
    ]
    image_options = [key for key in "ABCD" if not options.get(key) and option_media.get(key)]
    if missing_without_media:
        status = "历史候选-选项缺失"
    elif image_options:
        status = "历史候选-选项为图片"
    elif not analysis:
        status = "历史候选-解析缺失"
    elif corrections:
        status = "历史候选-人工修正待校验"
    elif question_media:
        status = "历史候选-含图待校验"
    else:
        status = "历史候选-待校验"
    raw_block = text_in_range(
        group["paragraphs"], media, group["stem_index"], analysis_end
    )
    return {
        "id": f"overtake-{year}-q{number:03d}",
        "year": year,
        "season": "下半年",
        "subject": "综合知识",
        "number": f"第 {number} 题",
        "topic": topic_for(stem + "\n" + analysis),
        "isRecall": False,
        "verified": False,
        "status": status,
        "stem": stem,
        "options": options,
        "answer": answer,
        "analysis": analysis,
        "knowledgeZh": "",
        "knowledgeEn": "",
        "source": f"{path.name}，DOCX 段落 {group['stem_index'] + 1}-{analysis_end + 1}",
        "sourceId": f"overtake-{year}-comprehensive",
        "sourcePage": 0,
        "rawBlock": raw_block,
        "sourceRepository": REPOSITORY_URL,
        "sourceRevision": revision,
        "sourcePath": path.name,
        "sourceParagraphStart": group["stem_index"] + 1,
        "sourceParagraphEnd": analysis_end + 1,
        "questionMedia": question_media,
        "optionMedia": option_media,
        "analysisMedia": analysis_media,
        "corrections": corrections,
        "transcription": "docx-text",
        "license": LICENSE,
    }


def override_candidate(
    year: int,
    number: int,
    path: Path,
    paragraphs: list[Any],
    media: dict[int, list[str]],
    revision: str,
) -> dict[str, Any]:
    override = IMAGE_QUESTION_OVERRIDES[(year, number)]
    all_media = [path for index in override["paragraphs"] for path in media.get(index, [])]
    question_media = [
        path for index in override["question_paragraphs"] for path in media.get(index, [])
    ]
    start = min(override["paragraphs"])
    end = max(override["paragraphs"])
    return {
        "id": f"overtake-{year}-q{number:03d}",
        "year": year,
        "season": "下半年",
        "subject": "综合知识",
        "number": f"第 {number} 题",
        "topic": topic_for(override["stem"] + override["analysis"]),
        "isRecall": False,
        "verified": False,
        "status": "历史候选-图片转写待校验",
        "stem": override["stem"],
        "options": override["options"],
        "answer": override["answer"],
        "analysis": override["analysis"],
        "knowledgeZh": "",
        "knowledgeEn": "",
        "source": f"{path.name}，DOCX 图片段落 {start + 1}-{end + 1}",
        "sourceId": f"overtake-{year}-comprehensive",
        "sourcePage": 0,
        "rawBlock": text_in_range(paragraphs, media, start, end),
        "sourceRepository": REPOSITORY_URL,
        "sourceRevision": revision,
        "sourcePath": path.name,
        "sourceParagraphStart": start + 1,
        "sourceParagraphEnd": end + 1,
        "questionMedia": question_media,
        "optionMedia": {key: [] for key in "ABCD"},
        "analysisMedia": all_media,
        "corrections": [
            {
                "type": "image-transcription",
                "note": "题干、选项和答案由 DOCX 内嵌图片人工转写，原图继续保留。",
                "reference": "",
            }
        ],
        "transcription": "manual-from-source-image",
        "license": LICENSE,
    }


def import_year(
    path: Path, year: int, revision: str, media_root: Path, strict: bool
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    document = Document(path)
    paragraphs = document.paragraphs
    end = section_end(paragraphs)
    media = extract_media(document, paragraphs, end, year, media_root)
    option_sets = parse_option_sets(paragraphs, end)
    groups = parse_answer_groups(paragraphs, option_sets, end)
    for group in groups:
        group["paragraphs"] = paragraphs
        group["stem_index"] = find_stem_index(paragraphs, group)
    groups.sort(key=lambda item: item["stem_index"])

    candidates: list[dict[str, Any]] = []
    mapped_numbers: set[int] = set()
    mapping_errors: list[dict[str, Any]] = []
    for group_index, group in enumerate(groups):
        analysis_end = (
            groups[group_index + 1]["stem_index"] - 1
            if group_index + 1 < len(groups)
            else end - 1
        )
        override_starts = sorted(
            min(value["paragraphs"])
            for (override_year, _), value in IMAGE_QUESTION_OVERRIDES.items()
            if override_year == year
        )
        next_override = next(
            (
                start
                for start in override_starts
                if group["answer_index"] < start <= analysis_end
            ),
            None,
        )
        if next_override is not None:
            analysis_end = next_override - 1
        stem = clean_text(paragraphs[group["stem_index"]].text)
        analysis = group_analysis(paragraphs, group["answer_index"], analysis_end)
        if len(group["letters"]) != len(group["sets"]):
            mapping_errors.append(
                {
                    "answerParagraph": group["answer_index"] + 1,
                    "answers": group["letters"],
                    "questionNumbers": [item["number"] for item in group["sets"]],
                }
            )
            continue
        for option_set, answer in zip(group["sets"], group["letters"]):
            number = option_set["number"]
            if number is None:
                mapping_errors.append(
                    {"answerParagraph": group["answer_index"] + 1, "reason": "missing number"}
                )
                continue
            mapped_numbers.add(number)
            candidates.append(
                candidate_from_set(
                    year,
                    path,
                    group,
                    option_set,
                    answer,
                    stem,
                    analysis,
                    analysis_end,
                    media,
                    revision,
                )
            )

    for (override_year, number) in IMAGE_QUESTION_OVERRIDES:
        if override_year == year:
            candidates.append(
                override_candidate(year, number, path, paragraphs, media, revision)
            )
            mapped_numbers.add(number)

    candidates.sort(key=lambda item: int(item["number"].split()[1]))
    missing = sorted(set(range(1, 76)) - mapped_numbers)
    duplicates = sorted(
        number for number in mapped_numbers if sum(item["number"] == f"第 {number} 题" for item in candidates) > 1
    )
    if strict and (len(candidates) != 75 or missing or duplicates or mapping_errors):
        raise ValueError(
            f"{year} failed validation: count={len(candidates)}, missing={missing}, "
            f"duplicates={duplicates}, mapping_errors={mapping_errors}"
        )
    stats = {
        "year": year,
        "paragraphs": len(paragraphs),
        "comprehensiveParagraphs": end,
        "textOptionSets": len(option_sets),
        "imageOverrides": sum(1 for item in IMAGE_QUESTION_OVERRIDES if item[0] == year),
        "candidates": len(candidates),
        "questionMedia": sum(bool(item["questionMedia"]) for item in candidates),
        "imageOptionQuestions": sum(
            any(not item["options"].get(key) and item["optionMedia"].get(key) for key in "ABCD")
            for item in candidates
        ),
        "emptyOptions": sum(
            any(
                not item["options"].get(key) and not item["optionMedia"].get(key)
                for key in "ABCD"
            )
            for item in candidates
        ),
        "missingAnswers": sum(not item["answer"] for item in candidates),
        "missingAnalysis": sum(not item["analysis"] for item in candidates),
        "mappingErrors": mapping_errors,
    }
    return candidates, stats


def attach_duplicates(candidates: list[dict[str, Any]]) -> int:
    ready_path = PROJECT_ROOT / "backend" / "seed" / "questions.json"
    if not ready_path.exists():
        return 0
    ready = json.loads(ready_path.read_text(encoding="utf-8"))
    ready_stems = {
        (int(item["year"]), normalized_stem(item["stem"])): item["id"]
        for item in ready
        if item.get("stem")
    }
    count = 0
    for item in candidates:
        duplicate = ready_stems.get((item["year"], normalized_stem(item["stem"])))
        item["duplicateOf"] = duplicate or ""
        if duplicate:
            count += 1
    return count


def write_report(
    output: Path,
    revision: str,
    candidates: list[dict[str, Any]],
    yearly: list[dict[str, Any]],
    duplicate_count: int,
) -> None:
    rows = [
        "| 年份 | 文本题 | 图片转写 | 候选题 | 含题目图片 | 图片选项题 | 真缺选项 | 缺答案 | 缺解析 |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for item in yearly:
        rows.append(
            f"| {item['year']} | {item['textOptionSets']} | {item['imageOverrides']} | "
            f"{item['candidates']} | {item['questionMedia']} | {item['imageOptionQuestions']} | "
            f"{item['emptyOptions']} | "
            f"{item['missingAnswers']} | {item['missingAnalysis']} |"
        )
    statuses: dict[str, int] = {}
    for item in candidates:
        statuses[item["status"]] = statuses.get(item["status"], 0) + 1
    status_lines = "\n".join(f"- `{key}`：{value} 道" for key, value in sorted(statuses.items()))
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        "# Overtake 2009-2016 历史题导入报告\n\n"
        f"- 来源：[{REPOSITORY_URL}]({REPOSITORY_URL})\n"
        f"- 固定版本：`{revision}`\n"
        f"- 上游许可证：`{LICENSE}`\n"
        f"- 本次范围：2009-2016 年系统架构设计师综合知识选择题\n"
        f"- 候选题总数：{len(candidates)} 道\n"
        f"- 与当前正式题精确同题干：{duplicate_count} 道\n\n"
        "## 年度结果\n\n"
        + "\n".join(rows)
        + "\n\n## 质量状态\n\n"
        + status_lines
        + "\n\n## 已知待办\n\n"
        "- 2016 年第 2 题的 B 选项在上游 DOCX 中只有字母；已参考同题早期试卷补为“文件系统”，并记录修正来源。\n"
        "- 2011 年第 8 题、2012 年第 69 题的四个选项均为图片，已按 A-D 写入 `optionMedia`。\n"
        "- 2016 年第 18、19 题的上游解析为空，已根据答案补充简要解析并标记为人工修正。\n"
        "- 2009 年第 7、8 题和 2010 年第 8、16 题来自 DOCX 内嵌图片，已人工转写并保留原图，仍需二次校验。\n"
        "- 本批次是历史候选层，不会自动覆盖 `backend/seed/questions.json` 或当前 MySQL 正式题。\n"
        "- 中英文知识点暂留空，待题干、选项和解析校验通过后再按批次补充。\n",
        encoding="utf-8",
    )


def main() -> None:
    args = parse_args()
    repository = args.repository.resolve()
    data_root = args.data.resolve()
    source_root = repository / "真题整理"
    if not source_root.exists():
        raise FileNotFoundError(
            f"missing {source_root}; clone with: git clone {REPOSITORY_URL} {repository}"
        )

    revision = git_value(repository, "rev-parse", "HEAD")
    media_root = data_root / "overtake-history-media"
    candidates: list[dict[str, Any]] = []
    sources: list[dict[str, Any]] = []
    yearly: list[dict[str, Any]] = []
    for year in YEARS:
        matches = list(source_root.glob(f"{year}年系统架构师考试题详解.docx"))
        if len(matches) != 1:
            raise FileNotFoundError(f"expected one DOCX for {year}, found {len(matches)}")
        path = matches[0]
        imported, stats = import_year(path, year, revision, media_root, args.strict)
        candidates.extend(imported)
        yearly.append(stats)
        sources.append(source_record(path, repository, revision, year, stats["paragraphs"]))

    duplicate_count = attach_duplicates(candidates)
    candidates.sort(key=lambda item: (item["year"], int(item["number"].split()[1])))
    data_root.mkdir(parents=True, exist_ok=True)
    (data_root / "overtake-history-sources.json").write_text(
        json.dumps(sources, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (data_root / "overtake-history-drafts.json").write_text(
        json.dumps(candidates, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    summary = {
        "sourceRepository": REPOSITORY_URL,
        "sourceRevision": revision,
        "license": LICENSE,
        "years": list(YEARS),
        "sources": len(sources),
        "candidates": len(candidates),
        "textQuestions": sum(item["textOptionSets"] for item in yearly),
        "imageTranscriptions": sum(item["imageOverrides"] for item in yearly),
        "questionMedia": sum(item["questionMedia"] for item in yearly),
        "imageOptionQuestions": sum(item["imageOptionQuestions"] for item in yearly),
        "emptyOptions": sum(item["emptyOptions"] for item in yearly),
        "missingAnswers": sum(item["missingAnswers"] for item in yearly),
        "missingAnalysis": sum(item["missingAnalysis"] for item in yearly),
        "duplicatesWithReady": duplicate_count,
        "yearly": yearly,
    }
    (data_root / "overtake-history-summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    write_report(
        PROJECT_ROOT / "docs" / "overtake-history-import.md",
        revision,
        candidates,
        yearly,
        duplicate_count,
    )
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
