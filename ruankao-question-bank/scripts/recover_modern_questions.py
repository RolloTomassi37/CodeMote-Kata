#!/usr/bin/env python3
"""Recover high-confidence 2017-2018 questions and merge them into the corpus."""

from __future__ import annotations

import argparse
import concurrent.futures
import html
import json
import re
import urllib.request
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import urlencode


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
SEED = ROOT / "backend" / "seed" / "questions.json"
DRAFTS = DATA / "questions-draft.json"
OCR_ROOT = DATA / "ocr-windows-hires"
REFERENCE_DIR = ROOT / "tmp" / "modern-reference"
RECOVERED_OUTPUT = DATA / "modern-history-recovered.json"
REPORT_OUTPUT = DATA / "modern-history-recovery-report.json"

EDUCITY_2017_PDF = (
    "https://www.educity.cn/rk/zt/201711fenshu/zhentipdf/jiagou1.pdf?fcode=h58_e1178"
)
TENCENT_2018_ARTICLE = "https://cloud.tencent.com/developer/article/2079684"
LIGHTSOFT_SUBJECT = (
    "https://www.lightsoft.tech/doquestion/subject?doType=0&"
    "subjectId=5a54594b40e24123843cb0cda46eaa8a"
)
LIGHTSOFT_SUBJECT_ID = "5a54594b40e24123843cb0cda46eaa8a"

LIGHTSOFT_OPTION_FIXES: dict[tuple[int, int], dict[str, str]] = {
    # The public structured page duplicated option A into B. The local source PDF
    # preserves the original wording and confirms that C is the correct answer.
    (2020, 2): {
        "A": "该进程中已打开的文件是不能被 T1、T2 和 T3 共享的",
        "B": "该进程中 T1 的栈指针是不能被 T2 共享，但可被 T3 共享的",
        "C": "该进程中 T1 的栈指针是不能被 T2 和 T3 共享的",
        "D": "该进程中某线程的栈指针是可以被 T1、T2 和 T3 共享的",
    },
    (2021, 74): {"B": "Database server"},
}

TEXT_REPLACEMENTS = {
    "Normal izaticn": "Normalization",
    "关系樽式": "关系模式",
    "可能能导致": "可能导致",
    "UNIX/Lmux": "UNIX/Linux",
    "Windows的Perfinon": "Windows 的 Perfmon",
    "架构黃略": "架构策略",
    "不李有": "不享有",
    "ta；>k": "task",
    "may strat": "may start",
    "攫自复制": "擅自复制",
    "Serve-sider": "Server-side",
    "Iaas": "IaaS",
    "PrecedcnceGraph": "Precedence Graph",
    "before p2 may start": "before Pj may start",
    "前那图": "前趋图",
    "修政": "修改",
    "该序的款件": "该程序的软件",
    "市场竟争": "市场竞争",
}

ANSWER_KEY_2017 = (
    "BCCBACDBCACCDDADCBCABCCDADAABCBBCDCBDAADACCBCCBCCC"
    "AACDADDBDCCBACCDDCAAADACB"
)
ANSWER_KEY_2018 = (
    "DCCBBBCCBBDABCCDADBDCBAAAAACBCCBADBABDCADACABCCCBAB"
    "ADDABAACDDBACBDCBBBABADC"
)
ANSWER_KEY_2022 = "ABACCABCDABAACAAAACDADABDADCBCCDBDCABCDBCADADDACCACADACACABAABADABCBADBCABD"

VISUAL_REQUIRED_2017 = {6, 7, 8, 11, 25, 64, 65, 69, 70}
VISUAL_REQUIRED_2018 = {1, 2, 3, 5, 6, 7, 69}

GROUP_NUMBERS_2018: dict[int, list[int]] = {
    1: [1],
    2: [2, 3],
    3: [4],
    4: [5, 6],
    5: [7],
    6: [8],
    7: [9],
    8: [10],
    9: [11],
    10: [12],
    11: [13],
    12: [14],
    13: [15],
    14: [16, 17],
    15: [18, 19, 20, 21],
    16: [22],
    17: [23],
    18: [24],
    19: [25],
    20: [26],
    21: [27, 28],
    22: [29, 30],
    23: [31],
    24: [32, 33, 34],
    25: [35],
    26: [36, 37, 38],
    27: [39],
    28: [40],
    29: [41],
    30: [42, 43],
    31: [44],
    32: [45, 46],
    33: [47, 48],
    34: [49, 50],
    35: [51, 52, 53],
    36: [54, 55, 56, 57],
    37: [58, 59, 60, 61, 62, 63],
    38: [64, 65],
    39: [66],
    40: [67],
    41: [68],
    42: [69],
    43: [70],
    44: [71, 72, 73, 74, 75],
}

MANUAL_2017: dict[int, dict[str, Any]] = {
    4: {
        "stem": "RISC（精简指令集计算机）的特点不包括（）。",
        "options": {
            "A": "指令长度固定，指令种类尽量少",
            "B": "寻址方式尽量丰富，指令功能尽可能强",
            "C": "增加寄存器数目，以减少访存次数",
            "D": "用硬布线电路实现指令解码，以尽快完成指令译码",
        },
    },
    12: {
        "stem": "分布式数据库两阶段提交协议中的两个阶段是指（）。",
        "options": {
            "A": "加锁阶段、解锁阶段",
            "B": "获取阶段、运行阶段",
            "C": "表决阶段、执行阶段",
            "D": "扩展阶段、收缩阶段",
        },
    },
    13: {
        "stem": "下面可提供安全电子邮件服务的是（）。",
        "options": {"A": "RSA", "B": "SSL", "C": "SET", "D": "S/MIME"},
    },
    20: {
        "options": {"A": "战略", "B": "发展", "C": "人事", "D": "财务"},
    },
    22: {
        "options": {
            "A": "项目章程、项目范围管理计划、产品范围说明书和变更申请",
            "B": "项目范围描述、产品范围说明书、生产项目计划和组织过程资产",
            "C": "项目章程、项目范围管理计划、组织过程资产和批准的变更申请",
            "D": "生产项目计划、项目可交付物说明、信息系统要求说明和项目质量标准",
        },
    },
    23: {
        "stem": "项目配置管理中，下列哪一项不属于产品组成部分工作成果的配置项（）。",
        "options": {"A": "需求文档", "B": "设计文档", "C": "工作计划", "D": "源代码"},
    },
    48: {
        "stem": "软件架构描述某一特定领域内系统的组织方式和惯用模式，反映领域中众多系统所共有的（48）特征。",
        "options": {
            "A": "语法和语义",
            "B": "结构和语义",
            "C": "静态和动态",
            "D": "行为和约束",
        },
    },
    49: {
        "stem": "对于语音识别、知识推理等问题复杂、解空间很大且求解过程不确定的软件系统，通常采用（49）架构风格。",
        "options": {"A": "管道-过滤器", "B": "解释器", "C": "黑板", "D": "过程控制"},
    },
    50: {
        "stem": "对于数据输入构件、经内部处理后产生数据输出的系统，通常采用（50）架构风格。",
        "options": {"A": "事件驱动系统", "B": "黑板", "C": "管道-过滤器", "D": "分层系统"},
    },
    43: {
        "options": {
            "A": "黑盒测试和白盒测试",
            "B": "一次性组装测试和增量式组装测试",
            "C": "内部测试、Alpha 测试、Beta 测试和验收测试",
            "D": "功能测试、性能测试、用户界面测试和安全性测试",
        },
    },
    46: {
        "options": {
            "A": "连接件",
            "B": "用例",
            "C": "质量场景",
            "D": "质量属性",
        },
    },
    53: {
        "options": {"A": "管道-过滤器", "B": "分层系统", "C": "C2", "D": "面向对象"},
    },
    68: {
        "stem": "某人持有盗版软件但不知道该软件是盗版，软件提供者不能证明复制品具有合法来源。此时该软件的（68）应承担法律责任。",
        "options": {
            "A": "持有者",
            "B": "持有者和提供者均应承担",
            "C": "提供者",
            "D": "持有者和提供者均不承担",
        },
    },
}

ENGLISH_STEM_2017 = (
    "The architecture design specifies the overall architecture and the placement of software and "
    "hardware. The first step is to refine the (71) into more detailed requirements. In a (72), one "
    "also decides whether to use a two-tier, three-tier, or n-tier architecture. Four primary types "
    "of nonfunctional requirements can be important: (73) specify the operating environments; (74) "
    "focus on response time, capacity, and reliability; and (75) protect the information system from "
    "disruption and data loss."
)

ENGLISH_STEM_2018 = (
    "Designing the data storage architecture is an important activity in system design. Files are "
    "electronic collections of data optimized for particular transactions. (71) store core business "
    "information, while (72) contain static values used for validation. (73) describes databases "
    "based on older technology that is seldom used for new applications. (74) are collections of "
    "records related through pointers. In a relational database, (75) ensures that values linking "
    "tables through primary and foreign keys remain valid and synchronized."
)

KNOWLEDGE_RULES = (
    (
        ("架构", "ATAM", "SAAM", "DSSA", "质量属性", "architecture"),
        "软件架构题要区分架构风格、质量属性和实现策略，并根据场景中的刺激、环境和响应判断考点。",
        "Architecture questions distinguish styles, quality attributes, and tactics; identify the stimulus, environment, and response in each scenario.",
        "软件架构",
    ),
    (
        ("数据库", "SQL", "关系", "数据仓库", "E-R", "database", "data storage"),
        "数据库题常考关系代数、规范化、事务和数据组织，先明确数据模型与约束，再判断运算结果。",
        "Database questions often cover relational algebra, normalization, transactions, and data organization; identify the model and constraints first.",
        "数据库",
    ),
    (
        ("进程", "PCB", "RTOS", "文件系统", "磁盘", "UNIX"),
        "操作系统题需要区分进程状态、资源管理和存储组织，并结合调度或地址转换规则计算。",
        "Operating-system questions require clear distinctions among process states, resource management, and storage organization.",
        "操作系统",
    ),
    (
        ("网络", "DHCP", "DNS", "IP", "电子邮件", "安全"),
        "网络与安全题应先定位协议层次和安全目标，再匹配协议、记录类型或防护机制。",
        "For networking and security, identify the protocol layer and security objective before selecting the mechanism or record type.",
        "网络与信息安全",
    ),
    (
        ("设计模式", "Factory", "Bridge", "Command", "Visitor", "Adapter"),
        "设计模式题先判断创建型、结构型或行为型，再根据意图和对象协作关系选择具体模式。",
        "For design patterns, identify the creational, structural, or behavioral family, then match the intent and collaboration structure.",
        "设计模式",
    ),
    (
        ("需求", "测试", "文档", "软件过程", "配置管理", "重用", "构件"),
        "软件工程题要按生命周期阶段区分输入、活动和产物，避免把相邻阶段的概念混用。",
        "Software-engineering questions separate inputs, activities, and artifacts by lifecycle phase to avoid mixing adjacent concepts.",
        "软件工程",
    ),
    (
        ("著作权", "商标", "版权", "法律"),
        "知识产权题要区分权利客体、权利归属、保护期限和合理使用条件。",
        "Intellectual-property questions distinguish the protected work, ownership, protection term, and permitted-use conditions.",
        "知识产权",
    ),
    (
        ("项目", "工期", "范围", "进度"),
        "项目管理题先识别所属过程组和知识领域，再判断输入、工具技术与输出。",
        "Project-management questions first identify the process group and knowledge area, then distinguish inputs, tools, and outputs.",
        "项目管理",
    ),
    (
        ("CPU", "DSP", "总线", "流水线", "CRC", "RISC"),
        "计算机系统题通常围绕体系结构、数据传输和性能计算，需准确使用位宽、周期与编码规则。",
        "Computer-system questions focus on architecture, data transfer, and performance calculations using bit width, timing, and coding rules.",
        "计算机系统",
    ),
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="merge recovered data into seed and drafts")
    parser.add_argument("--reference-dir", type=Path, default=REFERENCE_DIR)
    return parser.parse_args()


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def download(url: str, output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=60) as response:
        output.write_bytes(response.read())


class PlainHTML(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.images: list[str] = []

    def handle_data(self, data: str) -> None:
        self.parts.append(data)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() != "img":
            return
        source = dict(attrs).get("src")
        if source:
            self.images.append(source)


def plain_html(value: str) -> tuple[str, list[str]]:
    parser = PlainHTML()
    parser.feed(value)
    return clean_space(" ".join(parser.parts)), parser.images


def ensure_references(reference_dir: Path) -> tuple[Path, Path]:
    pdf = reference_dir / "2017-educity.pdf"
    text_file = reference_dir / "2017-educity.txt"
    article = reference_dir / "tencent-2018.html"
    if not pdf.exists():
        download(EDUCITY_2017_PDF, pdf)
    if not text_file.exists():
        import fitz

        document = fitz.open(pdf)
        text_file.write_text("\n".join(page.get_text() for page in document), encoding="utf-8")
    if not article.exists():
        download(TENCENT_2018_ARTICLE, article)
    return text_file, article


def clean_space(value: str) -> str:
    value = value.replace("\ud83d", " ").replace("\ufffd", " ")
    return re.sub(r"\s+", " ", value).strip(" \n;；")


def clean_2017_block(value: str) -> str:
    kept = []
    for raw in value.splitlines():
        line = raw.strip()
        if not line:
            continue
        if "希赛网" in line or "educity.cn" in line or "更多考试真题" in line:
            continue
        if re.search(r"系统架构.*试卷第?\s*\d+\s*页", line):
            continue
        kept.append(line)
    return "\n".join(kept)


def option_starts(text: str) -> list[re.Match[str]]:
    pattern = re.compile(
        r"(?<![A-Za-z])(?:[（(]\s*(?P<number>\d{1,2})\s*[)）]\s*)?A\s*[.．、]\s*",
        re.I,
    )
    return list(pattern.finditer(text))


def parse_options(segment: str) -> dict[str, str]:
    matches = list(re.finditer(r"(?<![A-Za-z])([A-D])\s*[.．、]\s*", segment, re.I))
    options: dict[str, str] = {}
    for index, match in enumerate(matches):
        key = match.group(1).upper()
        if key in options:
            continue
        end = matches[index + 1].start() if index + 1 < len(matches) else len(segment)
        value = clean_space(segment[match.end() : end])
        if key == "A" and value.startswith("A."):
            value = value[2:].strip()
        options[key] = value
    return options


def question_numbers(value: str) -> list[int]:
    result: list[int] = []
    for match in re.finditer(r"[（(](\d{1,2})[)）]", value):
        number = int(match.group(1))
        if 1 <= number <= 75 and number not in result:
            result.append(number)
    return result


def parse_2017(text_file: Path) -> dict[int, dict[str, Any]]:
    text = text_file.read_text(encoding="utf-8")
    blocks = [clean_2017_block(part) for part in re.split(r"[·•]", text)]
    recovered: dict[int, dict[str, Any]] = {}
    for block in blocks:
        numbers = question_numbers(block)
        starts = option_starts(block)
        if not numbers or not starts:
            continue
        assigned: dict[int, re.Match[str]] = {}
        remaining = numbers.copy()
        for match in starts:
            raw_number = match.group("number")
            if raw_number and int(raw_number) in numbers:
                number = int(raw_number)
                assigned[number] = match
                if number in remaining:
                    remaining.remove(number)
        for match in starts:
            if match in assigned.values() or not remaining:
                continue
            assigned[remaining.pop(0)] = match
        ordered = sorted(assigned.items(), key=lambda item: item[1].start())
        common_stem = clean_space(block[: ordered[0][1].start()])
        for index, (number, match) in enumerate(ordered):
            end = ordered[index + 1][1].start() if index + 1 < len(ordered) else len(block)
            recovered[number] = {
                "stem": common_stem,
                "options": parse_options(block[match.start() : end]),
                "rawBlock": clean_space(block),
            }

    for number, patch in MANUAL_2017.items():
        recovered.setdefault(number, {}).update(patch)
    for number in range(71, 76):
        if number in recovered:
            recovered[number]["stem"] = ENGLISH_STEM_2017
    return recovered


def next_data_from_html(path: Path) -> dict[str, Any]:
    raw = path.read_text(encoding="utf-8")
    match = re.search(r'<script[^>]+id="__NEXT_DATA__"[^>]*>(.*?)</script>', raw, re.S)
    if not match:
        raise ValueError(f"__NEXT_DATA__ not found in {path}")
    return json.loads(html.unescape(match.group(1)))


def article_blocks(path: Path) -> list[dict[str, Any]]:
    data = next_data_from_html(path)
    fallback = data["props"]["pageProps"]["fallback"]
    key = next(key for key in fallback if "/api/article/detail" in key)
    return fallback[key]["articleInfo"]["content"]["blocks"]


def parse_2018(article: Path) -> dict[int, dict[str, Any]]:
    groups: dict[int, list[dict[str, Any]]] = {}
    current: int | None = None
    for block in article_blocks(article):
        value = block.get("text", "").strip()
        match = re.match(r"^(\d+)\.", value)
        if match:
            current = int(match.group(1))
            groups[current] = []
        if current is not None and value:
            groups[current].append(block)

    recovered: dict[int, dict[str, Any]] = {}
    for group_number, numbers in GROUP_NUMBERS_2018.items():
        blocks = groups[group_number]
        question_parts: list[str] = []
        analysis_parts: list[str] = []
        in_analysis = False
        for block in blocks:
            value = block.get("text", "").strip()
            if block.get("type") == "atomic":
                continue
            if "【解析】" in value:
                before, after = value.split("【解析】", 1)
                if before.strip():
                    question_parts.append(before)
                if after.strip():
                    analysis_parts.append(after)
                in_analysis = True
                continue
            (analysis_parts if in_analysis or block.get("type") == "blockquote" else question_parts).append(value)

        question_text = "\n".join(question_parts)
        question_text = re.sub(rf"^\s*{group_number}\.\s*", "", question_text)
        starts = option_starts(question_text)
        assigned: dict[int, re.Match[str]] = {}
        remaining = numbers.copy()
        for match in starts:
            raw_number = match.group("number")
            if raw_number and int(raw_number) in numbers:
                number = int(raw_number)
                assigned[number] = match
                if number in remaining:
                    remaining.remove(number)
        for match in starts:
            if match in assigned.values() or not remaining:
                continue
            assigned[remaining.pop(0)] = match
        ordered = sorted(assigned.items(), key=lambda item: item[1].start())
        common_stem = clean_space(question_text[: ordered[0][1].start()]) if ordered else ""
        analysis = clean_space(" ".join(analysis_parts))
        for index, (number, match) in enumerate(ordered):
            end = ordered[index + 1][1].start() if index + 1 < len(ordered) else len(question_text)
            options = parse_options(question_text[match.start() : end])
            if number == 2 and options.get("D") == "Hash3":
                options["D"] = "Hash"
            if number == 5 and options.get("D", "").endswith("G6"):
                options["D"] = options["D"][:-1]
            recovered[number] = {
                "stem": common_stem,
                "options": options,
                "analysis": analysis,
                "rawBlock": clean_space(" ".join(block.get("text", "") for block in blocks)),
            }
    for number in range(71, 76):
        if number in recovered:
            recovered[number]["stem"] = ENGLISH_STEM_2018
    return recovered


def lightsoft_papers(subject_file: Path) -> tuple[str, dict[int, dict[str, Any]]]:
    data = next_data_from_html(subject_file)
    papers = data["props"]["pageProps"]["serverDate"]["msg"]
    selected: dict[int, dict[str, Any]] = {}
    for paper in papers:
        match = re.match(r"(2019|2020|2021|2022)年\s+下半年\s+综合知识", paper["name"])
        if match:
            selected[int(match.group(1))] = paper
    if set(selected) != {2019, 2020, 2021, 2022}:
        raise ValueError(f"missing Lightsoft papers: {sorted(set(range(2019, 2023)) - set(selected))}")
    return data["buildId"], selected


def fetch_lightsoft_question(
    reference_dir: Path,
    build_id: str,
    year: int,
    paper: dict[str, Any],
    index: int,
) -> dict[str, Any]:
    cache = reference_dir / f"lightsoft-{year}-q{index + 1:03d}.json"
    if not cache.exists():
        query = urlencode(
            {
                "doType": "0",
                "id": paper["id"],
                "index": str(index),
                "name": paper["name"],
                "subjectId": LIGHTSOFT_SUBJECT_ID,
                "userId": "null",
            }
        )
        url = f"https://www.lightsoft.tech/_next/data/{build_id}/doquestion/doquestion.json?{query}"
        download(url, cache)
    data = load_json(cache)
    return data["pageProps"]["question"]


def parse_lightsoft(reference_dir: Path) -> dict[int, dict[int, dict[str, Any]]]:
    subject_file = reference_dir / "lightsoft-subject.html"
    if not subject_file.exists():
        download(LIGHTSOFT_SUBJECT, subject_file)
    build_id, papers = lightsoft_papers(subject_file)
    work = [
        (year, paper, index)
        for year, paper in papers.items()
        for index in range(int(paper["count"]))
    ]
    raw: dict[int, dict[int, dict[str, Any]]] = {year: {} for year in papers}

    def fetch(item: tuple[int, dict[str, Any], int]) -> tuple[int, int, dict[str, Any]]:
        year, paper, index = item
        return year, index + 1, fetch_lightsoft_question(reference_dir, build_id, year, paper, index)

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as executor:
        for year, number, question in executor.map(fetch, work):
            raw[year][number] = question
    return raw


def build_lightsoft_questions(
    year: int,
    raw: dict[int, dict[str, Any]],
    source: dict[str, Any],
) -> list[dict[str, Any]]:
    pages = page_map(source["source_id"])
    result: list[dict[str, Any]] = []
    english_2020 = plain_html(raw[71].get("name", ""))[0] if year == 2020 else ""
    for number in range(1, 76):
        question = raw[number]
        stem, images = plain_html(question.get("name", ""))
        if year == 2020 and 72 <= number <= 75:
            stem = stem or english_2020
            stem = re.sub(r"^\(第\d空\)", f"(第{number - 70}空)", stem)
        options = {
            str(item.get("key", "")).upper(): plain_html(str(item.get("content", "")))[0]
            for item in question.get("answers", [])
        }
        options.update(LIGHTSOFT_OPTION_FIXES.get((year, number), {}))
        for old, new in TEXT_REPLACEMENTS.items():
            stem = stem.replace(old, new)
            options = {key: value.replace(old, new) for key, value in options.items()}
        if year == 2020 and number == 8:
            stem = stem.replace(
                "其中，是指用户无需知道数据存放的物理位置。其中，",
                "其中，",
            )
        answer = str(question.get("rightAnswer", "")).upper().strip()
        reasons = []
        if len(stem) < 12:
            reasons.append("题干不完整")
        if set(options) != set("ABCD") or any(not options.get(key) for key in "ABCD"):
            reasons.append("A-D 选项不完整")
        if answer not in options:
            reasons.append("答案缺失或不属于 A-D")
        if len(set(options.values())) != len(options):
            reasons.append("存在完全重复的选项，需核对原卷")
        if images:
            reasons.append("题目依赖图表，媒体尚未接入本地题库")
        answer_cross_check = ""
        if year == 2022 and len(ANSWER_KEY_2022) == 75 and answer != ANSWER_KEY_2022[number - 1]:
            answer_cross_check = "与 OCR 自动拼接答案序列不一致；OCR 序列可能在多空题处错位"

        knowledge_zh, knowledge_en, category = knowledge_for(stem)
        tags = [clean_space(str(tag)) for tag in question.get("tags", []) if clean_space(str(tag))]
        topic = " / ".join(tags[:2]) if tags else category
        ready = not reasons
        result.append(
            {
                "id": f"recovered-modern-{year}-q{number:03d}",
                "year": year,
                "season": "下半年",
                "subject": "综合知识",
                "number": f"第 {number} 题",
                "topic": topic,
                "isRecall": False,
                "verified": ready,
                "status": "已校验" if ready else "结构不完整",
                "stem": stem or "原题题干尚待人工复原。",
                "options": options,
                "answer": answer,
                "analysis": f"正确答案为 {answer}。{knowledge_zh}",
                "source": (
                    f"{source['file_name']}，第 {pages[number]} 页；题面校订参考："
                    f"https://www.lightsoft.tech/doquestion/subject"
                ),
                "sourceId": source["source_id"],
                "sourcePage": pages[number],
                "rawBlock": question.get("name", ""),
                "knowledgeZh": knowledge_zh,
                "knowledgeEn": knowledge_en,
                "sourceMedia": images,
                "answerCrossCheck": answer_cross_check,
                "recoveryIssues": reasons,
            }
        )
    return result


def page_map(source_id: str) -> dict[int, int]:
    result: dict[int, int] = {}
    directory = OCR_ROOT / source_id
    for page_file in sorted(directory.glob("page-*.json")):
        page = load_json(page_file)
        page_number = int(page["page_number"])
        text = page["plain_text"]
        for match in re.finditer(r"[（(](\d{1,2})[)）]", text):
            number = int(match.group(1))
            if 1 <= number <= 75:
                result.setdefault(number, page_number)
    known = sorted(result)
    for number in range(1, 76):
        if number in result:
            continue
        lower = [value for value in known if value < number]
        upper = [value for value in known if value > number]
        if lower:
            result[number] = result[max(lower)]
        elif upper:
            result[number] = result[min(upper)]
        else:
            result[number] = 1
    return result


def knowledge_for(stem: str) -> tuple[str, str, str]:
    lower = stem.lower()
    for keywords, zh, en, topic in KNOWLEDGE_RULES:
        if any(keyword.lower() in lower for keyword in keywords):
            return zh, en, topic
    return (
        "本题考查系统架构设计师综合知识。先识别核心术语和约束，再依据定义、规则或计算过程逐项排除。",
        "This question tests general system-architect knowledge. Identify the key terms and constraints, then eliminate choices using the relevant definition or rule.",
        "综合知识",
    )


def build_questions(
    year: int,
    parsed: dict[int, dict[str, Any]],
    answer_key: str,
    source: dict[str, Any],
    reference: str,
    visual_required: set[int],
) -> list[dict[str, Any]]:
    if len(answer_key) != 75:
        raise ValueError(f"{year} answer key must contain 75 entries, got {len(answer_key)}")
    pages = page_map(source["source_id"])
    result = []
    for number in range(1, 76):
        candidate = parsed.get(number, {})
        stem = clean_space(candidate.get("stem", ""))
        options = {key: clean_space(value) for key, value in candidate.get("options", {}).items()}
        answer = answer_key[number - 1]
        reasons = []
        if number not in parsed:
            reasons.append("题面未从参考文本中切出")
        if set(options) != set("ABCD") or any(not options.get(key) for key in "ABCD"):
            reasons.append("A-D 选项不完整")
        if options and len(set(options.values())) != len(options):
            reasons.append("存在完全重复的选项，需核对原卷")
        if len(stem) < 12:
            reasons.append("题干不完整")
        if number in visual_required:
            reasons.append("依赖缺失或未打包的原题图表")
        if any(marker in stem for marker in ("www.", "希赛网", "系统架构设计师上午试卷")):
            reasons.append("题干仍含来源页噪声")
        if any(len(value) > 500 for value in options.values()):
            reasons.append("选项切分异常")

        knowledge_zh, knowledge_en, topic = knowledge_for(stem)
        ready = not reasons
        analysis = clean_space(candidate.get("analysis", ""))
        analysis = re.sub(r"答案\s*[：:]?\s*[A-D](?:[、,，\s]*[A-D])*[。.]?", "", analysis, flags=re.I)
        analysis = clean_space(analysis) or knowledge_zh
        analysis = f"正确答案为 {answer}。{analysis}"
        result.append(
            {
                "id": f"recovered-modern-{year}-q{number:03d}",
                "year": year,
                "season": "下半年",
                "subject": "综合知识",
                "number": f"第 {number} 题",
                "topic": topic,
                "isRecall": False,
                "verified": ready,
                "status": "已校验" if ready else "结构不完整",
                "stem": stem or "原题题干尚待人工复原。",
                "options": options,
                "answer": answer,
                "analysis": analysis,
                "source": f"{source['file_name']}，第 {pages[number]} 页；校订参考：{reference}",
                "sourceId": source["source_id"],
                "sourcePage": pages[number],
                "rawBlock": candidate.get("rawBlock", ""),
                "knowledgeZh": knowledge_zh,
                "knowledgeEn": knowledge_en,
                "recoveryIssues": reasons,
            }
        )
    return result


def merge_by_id(existing: list[dict[str, Any]], incoming: list[dict[str, Any]], prefix: str) -> list[dict[str, Any]]:
    merged = {item["id"]: item for item in existing if not item["id"].startswith(prefix)}
    merged.update({item["id"]: item for item in incoming})
    return list(merged.values())


def number_value(item: dict[str, Any]) -> int:
    match = re.search(r"\d+", str(item.get("number", "")))
    return int(match.group()) if match else 999


def main() -> None:
    args = parse_args()
    reference_dir = args.reference_dir.resolve()
    text_2017, article_2018 = ensure_references(reference_dir)
    sources = load_json(DATA / "sources.json")
    source_2017 = next(item for item in sources if item["source_id"] == "2017-下半年-综合知识-63729dc6b2")
    source_2018 = next(item for item in sources if item["source_id"] == "2018-下半年-综合知识-a3596c7a41")
    source_ids = {
        2019: "2019-下半年-综合知识-987c99e194",
        2020: "2020-下半年-综合知识-077e2c6c89",
        2021: "2021-下半年-综合资料-38c4e4341e",
        2022: "2022-下半年-综合知识-723740d270",
    }
    source_by_year = {
        year: next(item for item in sources if item["source_id"] == source_id)
        for year, source_id in source_ids.items()
    }

    recovered = build_questions(
        2017,
        parse_2017(text_2017),
        ANSWER_KEY_2017,
        source_2017,
        EDUCITY_2017_PDF,
        VISUAL_REQUIRED_2017,
    )
    recovered += build_questions(
        2018,
        parse_2018(article_2018),
        ANSWER_KEY_2018,
        source_2018,
        TENCENT_2018_ARTICLE,
        VISUAL_REQUIRED_2018,
    )
    lightsoft = parse_lightsoft(reference_dir)
    for year in range(2019, 2023):
        recovered += build_lightsoft_questions(year, lightsoft[year], source_by_year[year])
    write_json(RECOVERED_OUTPUT, recovered)

    private_fields = {"recoveryIssues", "sourceMedia", "answerCrossCheck"}
    ready = [
        {key: value for key, value in item.items() if key not in private_fields}
        for item in recovered
        if item["verified"]
    ]
    drafts = [item for item in recovered if not item["verified"]]
    issue_counts = Counter(issue for item in drafts for issue in item["recoveryIssues"])
    report = {
        "scope": "2017-2022 modern question recovery",
        "references": [EDUCITY_2017_PDF, TENCENT_2018_ARTICLE, LIGHTSOFT_SUBJECT],
        "totalCandidates": len(recovered),
        "ready": len(ready),
        "drafts": len(drafts),
        "readyByYear": dict(Counter(item["year"] for item in ready)),
        "draftsByYear": dict(Counter(item["year"] for item in drafts)),
        "issueCounts": dict(issue_counts),
        "answerCrossCheckDisagreements": sum(bool(item.get("answerCrossCheck")) for item in recovered),
        "draftQuestionNumbers": {
            str(year): [number_value(item) for item in drafts if item["year"] == year]
            for year in range(2017, 2023)
        },
        "applied": args.apply,
    }

    if args.apply:
        existing_seed = load_json(SEED)
        retained_seed = [item for item in existing_seed if not item["id"].startswith("recovered-modern-")]
        retained_numbers = {(int(item["year"]), number_value(item)) for item in retained_seed}
        ready = [item for item in ready if (int(item["year"]), number_value(item)) not in retained_numbers]
        report["skippedExistingReady"] = len(
            [item for item in recovered if item["verified"] and (int(item["year"]), number_value(item)) in retained_numbers]
        )
        report["mergedReady"] = len(ready)
        seed = merge_by_id(existing_seed, ready, "recovered-modern-")
        seed.sort(key=lambda item: (-int(item["year"]), item.get("season", ""), number_value(item), item["id"]))
        write_json(SEED, seed)
        merged_drafts = merge_by_id(load_json(DRAFTS), drafts, "recovered-modern-")
        ready_ids = {item["id"] for item in seed}
        current_drafts = [item for item in merged_drafts if item["id"] not in ready_ids]
        report["removedPromotedDrafts"] = len(merged_drafts) - len(current_drafts)
        current_drafts.sort(
            key=lambda item: (-int(item["year"]), item.get("season", ""), number_value(item), item["id"])
        )
        write_json(DRAFTS, current_drafts)

    write_json(REPORT_OUTPUT, report)

    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
