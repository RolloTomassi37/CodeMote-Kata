# Anki Focus Sheet Sample Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build one importable Codemote-Kata Focus Sheet APKG for the 2025 H2 Manchester-encoding question, including the existing explanation, Codex Chinese analysis, independent English technical notes, packaged waveform media, and responsive previews.

**Architecture:** Keep the existing V4 builder unchanged. Add an isolated sample-content JSON, a template module, and a small builder CLI that merges the sample enrichment with the canonical question in `backend/seed/questions.json`. The builder emits one APKG, one standalone preview, one manifest, and local media under an ignored output directory.

**Tech Stack:** Python 3.11+, `genanki==0.13.1`, Python `unittest`, JSON, HTML/CSS, local SVG media, Node.js, Playwright 1.61.

## Global Constraints

- Do not modify or replace the existing V4 deck or `scripts/build_personal_anki.py`.
- Do not reuse previous hero images or remote visual assets.
- Preserve `Analysis`, `KnowledgeZh`, and `KnowledgeEn`; add new Focus Sheet fields without removing old fields.
- Anki review must make no Codex, DeepSeek, or other network request.
- Core card rendering must not depend on JavaScript.
- Use local system fonts and support Anki `.nightMode`.
- Empty optional fields must not leave empty headings or panels.
- Build only the Manchester sample in this plan; bulk generation is out of scope.

---

### Task 1: Canonical Sample Content

**Files:**
- Create: `data/anki/focus-sheet-manchester.json`
- Create: `scripts/test_focus_sheet_sample.py`
- Create: `scripts/build_focus_sheet_sample.py`

**Interfaces:**
- Consumes: `backend/seed/questions.json` and the canonical UID `2025-下半年-综合资料-d02fb06aaa-p0003-q1`.
- Produces: `load_sample(seed_path: Path, enrichment_path: Path) -> dict[str, Any]`.

- [ ] **Step 1: Write the failing content-loader test**

```python
from pathlib import Path
import sys
import unittest

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from build_focus_sheet_sample import load_sample


ROOT = Path(__file__).resolve().parents[1]


class FocusSheetSampleTests(unittest.TestCase):
    def test_load_sample_merges_canonical_question_and_enrichment(self) -> None:
        sample = load_sample(
            ROOT / "backend" / "seed" / "questions.json",
            ROOT / "data" / "anki" / "focus-sheet-manchester.json",
        )
        self.assertEqual(sample["id"], "2025-下半年-综合资料-d02fb06aaa-p0003-q1")
        self.assertEqual(sample["answer"], "C")
        self.assertEqual(sample["options"]["C"], "曼彻斯特编码")
        self.assertEqual(
            set(sample["codexAnalysisZh"]),
            {"考点定位", "逐项判断", "解题思路", "易错点", "延伸知识"},
        )
        self.assertGreaterEqual(len(sample["technicalNotesEn"]), 3)
        self.assertGreaterEqual(len(sample["references"]), 3)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run the focused test and verify it fails**

Run: `python -m unittest scripts/test_focus_sheet_sample.py -v`

Expected: FAIL because `build_focus_sheet_sample` does not exist.

- [ ] **Step 3: Add the enrichment JSON**

The JSON must contain these top-level keys and no duplicate copy of the canonical stem or options:

```json
{
  "uid": "2025-下半年-综合资料-d02fb06aaa-p0003-q1",
  "recallCue": "判断哪种编码在每一个码元内部都安排了可用于恢复时钟的固定跳变。",
  "answerSummary": "码元中点必跳变，接收端可从数据波形中恢复时钟。",
  "codexAnalysisZh": {
    "考点定位": "本题考查数字基带传输中的线路编码，以及“自同步”与“时钟恢复”的关系。判断关键不是编码名字，而是波形是否能稳定提供码元边界信息。",
    "逐项判断": [
      {"key": "A", "text": "归零码会在码元内回到零电平，跳变较多，但并非教材中“把时钟嵌入每个码元”的典型答案。"},
      {"key": "B", "text": "不归零码遇到连续相同比特时可能长时间不跳变，接收时钟容易漂移，不能稳定自同步。"},
      {"key": "C", "text": "曼彻斯特编码把一个比特分成两个半比特，并强制在中点改变电平；该固定跳变可供接收端恢复时钟。"},
      {"key": "D", "text": "定比码通过限制连续相同码元、改善跳变密度来辅助同步，但不等于每个原始比特内部都直接携带固定时钟跳变。"}
    ],
    "解题思路": "看到“自带同步时钟”时，先找“每个码元都有固定跳变”的编码。四个选项中，最典型的就是曼彻斯特编码。",
    "易错点": "不要因为归零码“会归零”就认定它一定能稳定恢复时钟；也不要把“定比码改善跳变密度”与“每比特强制中点跳变”混为一谈。",
    "延伸知识": "差分曼彻斯特编码同样在每个比特中点强制跳变，但数据值由比特边界处是否跳变表示。两种曼彻斯特约定可能交换 0/1 对应的跳变方向，真正稳定的判据是“中点必跳变”。"
  },
  "technicalNotesEn": [
    {"heading": "Core mechanism", "body": "Manchester coding divides each bit cell into two equal half-bit intervals. The signal must change level at the center of the bit cell, so the receiver can derive timing information from the data waveform itself."},
    {"heading": "Document-based insight", "body": "Microchip implementation notes treat the midpoint as a fixed timing event and recommend timer/counter-based generation at half-bit intervals. Clock-source accuracy therefore affects both data rate and waveform duty cycle."},
    {"heading": "Engineering trade-off", "body": "Compared with NRZ, Manchester coding provides stronger timing recovery, but it uses two signal elements per data bit and consumes more signaling bandwidth."}
  ],
  "englishTerms": ["self-clocking", "clock recovery", "mid-bit transition", "bit cell", "half-bit interval"],
  "references": [
    {"publisher": "Microchip", "title": "AN9164: Manchester Coding Basics", "url": "https://www.microchip.com/en-us/application-notes/an9164"},
    {"publisher": "Microchip", "title": "TB3218: Getting Started with CCL", "url": "https://ww1.microchip.com/downloads/en/AppNotes/TB3218-Getting-Started-with-CCL-90003218A.pdf"},
    {"publisher": "Microchip", "title": "TB3200: DALI Bus Communication", "url": "https://onlinedocs.microchip.com/oxy/GUID-0CDBB4BA-5972-4F58-98B2-3F0408F3E10B-en-US-1/GUID-910C4B97-3A38-4F04-A78A-DF74EE1A3612.html"}
  ],
  "qualityNote": "本题 D 项为“定比码”。差分曼彻斯特不是本题选项，只作为相邻概念辨析。",
  "analysisMeta": "Codex · Focus Sheet v1 · 2026-07-23"
}
```

- [ ] **Step 4: Implement the minimal loader**

```python
def load_sample(seed_path: Path, enrichment_path: Path) -> dict[str, Any]:
    questions = json.loads(seed_path.read_text(encoding="utf-8"))
    enrichment = json.loads(enrichment_path.read_text(encoding="utf-8"))
    question = next(
        (item for item in questions if item.get("id") == enrichment["uid"]),
        None,
    )
    if question is None:
        raise ValueError(f"sample question not found: {enrichment['uid']}")
    if question.get("answer") not in (question.get("options") or {}):
        raise ValueError("sample answer does not match an option")
    return {**question, **enrichment}
```

- [ ] **Step 5: Run the test**

Run: `python -m unittest scripts/test_focus_sheet_sample.py -v`

Expected: one passing test.

- [ ] **Step 6: Commit**

```powershell
git add -- data/anki/focus-sheet-manchester.json scripts/test_focus_sheet_sample.py scripts/build_focus_sheet_sample.py
git commit -m "test: define Focus Sheet sample content"
```

### Task 2: Focus Sheet Template and Local Diagram

**Files:**
- Create: `scripts/focus_sheet_template.py`
- Create: `data/anki/media/_codemote_manchester.svg`
- Modify: `scripts/test_focus_sheet_sample.py`

**Interfaces:**
- Consumes: merged sample dictionary from Task 1.
- Produces: `FIELD_NAMES`, `CARD_CSS`, `FRONT_TEMPLATE`, `BACK_TEMPLATE`, `build_fields(sample, diagram_name)`, and `render_preview(template, fields)`.

- [ ] **Step 1: Add failing template tests**

```python
from focus_sheet_template import (
    BACK_TEMPLATE,
    CARD_CSS,
    FIELD_NAMES,
    FRONT_TEMPLATE,
    build_fields,
    render_preview,
)


def test_focus_sheet_template_preserves_content_layers(self) -> None:
    sample = load_sample(
        ROOT / "backend" / "seed" / "questions.json",
        ROOT / "data" / "anki" / "focus-sheet-manchester.json",
    )
    fields = build_fields(sample, "_codemote_manchester.svg")
    front = render_preview(FRONT_TEMPLATE, fields)
    back = render_preview(BACK_TEMPLATE, fields)
    self.assertNotIn("曼彻斯特编码</b>", front)
    self.assertIn("题库已有解析", back)
    self.assertIn("Codex 中文深度解析", back)
    self.assertIn("English Technical Notes", back)
    self.assertIn("_codemote_manchester.svg", back)
    self.assertIn(".nightMode", CARD_CSS)
    self.assertNotIn("http://", CARD_CSS)
    self.assertNotIn("https://", CARD_CSS)
    self.assertIn("CodexAnalysisZh", FIELD_NAMES)
```

- [ ] **Step 2: Run the focused test and verify it fails**

Run: `python -m unittest scripts.test_focus_sheet_sample.FocusSheetSampleTests.test_focus_sheet_template_preserves_content_layers -v`

Expected: FAIL because `focus_sheet_template` does not exist.

- [ ] **Step 3: Create the deterministic diagram media**

Create a `520x176` SVG with:

- `DATA` row for `1 0 1 1`.
- `NRZ` row showing a long unchanged level for repeated `1` bits.
- `Manchester` row using low-to-high for `1` and high-to-low for `0`.
- Dashed midpoint guides and the visible label `固定中点跳变`.
- No scripts, remote links, fonts, filters, gradients, or embedded raster data.

- [ ] **Step 4: Implement the template module**

Use the exact field order:

```python
FIELD_NAMES = (
    "UID", "Year", "Season", "Subject", "Number", "Topic", "Recall",
    "Verified", "Status", "Question", "OptionA", "OptionB", "OptionC",
    "OptionD", "Answer", "Analysis", "KnowledgeZh", "KnowledgeEn",
    "Source", "CardIndex", "CardTotal", "RecallCue", "AnswerSummary",
    "CodexAnalysisZh", "TechnicalNotesEn", "EnglishTerms",
    "ReferenceLinks", "DiagramMedia", "QualityNote", "AnalysisMeta",
)
```

`build_fields` must HTML-escape canonical question data, render the five Chinese sections with semantic headings, render external references as ordinary anchor tags, and set the diagram field to:

```html
<img class="fs-wave-image" src="_codemote_manchester.svg" alt="NRZ 与曼彻斯特编码波形对比">
```

The front template must contain only metadata, question, four options, recall cue, and progress. The back template must contain the answer summary, conditional diagram, existing analysis, Chinese deep analysis, English technical notes, terms, conditional references, conditional quality note, source, and analysis version.

The CSS must implement the approved Focus Sheet colors, `8px` maximum card radius, fixed option-key dimensions, `max-width: 760px`, `overflow-wrap: anywhere`, responsive mobile padding, and `.nightMode` colors. Do not include a hero section, background image, gradient, remote font, or fixed-height text container.

- [ ] **Step 5: Run all Python tests**

Run: `python -m unittest scripts/test_focus_sheet_sample.py -v`

Expected: all tests pass.

- [ ] **Step 6: Commit**

```powershell
git add -- data/anki/media/_codemote_manchester.svg scripts/focus_sheet_template.py scripts/test_focus_sheet_sample.py
git commit -m "feat: add Anki Focus Sheet template"
```

### Task 3: APKG Builder and Structural Validation

**Files:**
- Modify: `scripts/build_focus_sheet_sample.py`
- Modify: `scripts/test_focus_sheet_sample.py`
- Create: `scripts/validate_focus_sheet_sample.py`

**Interfaces:**
- Consumes: Task 1 loader and Task 2 template module.
- Produces: `build_sample(seed_path: Path, enrichment_path: Path, diagram_path: Path, output_dir: Path) -> dict[str, Any]` and CLI output under `output/anki/focus-sheet-sample/`.

- [ ] **Step 1: Add a failing end-to-end package test**

```python
def test_build_sample_packages_one_note_and_diagram(self) -> None:
    with tempfile.TemporaryDirectory() as temporary:
        manifest = build_sample(
            ROOT / "backend" / "seed" / "questions.json",
            ROOT / "data" / "anki" / "focus-sheet-manchester.json",
            ROOT / "data" / "anki" / "media" / "_codemote_manchester.svg",
            Path(temporary),
        )
        apkg = Path(manifest["apkg"])
        preview = Path(manifest["preview"])
        self.assertTrue(apkg.exists())
        self.assertTrue(preview.exists())
        self.assertEqual(manifest["noteCount"], 1)
        with zipfile.ZipFile(apkg) as archive:
            media = json.loads(archive.read("media"))
            self.assertIn("_codemote_manchester.svg", media.values())
```

- [ ] **Step 2: Run the end-to-end test and verify it fails**

Run: `python -m unittest scripts.test_focus_sheet_sample.FocusSheetSampleTests.test_build_sample_packages_one_note_and_diagram -v`

Expected: FAIL because `build_sample` is not defined.

- [ ] **Step 3: Implement the builder**

Use stable IDs distinct from V4:

```python
MODEL_ID = 2307202601
DECK_ID = 2307202602
MODEL_NAME = "Codemote-Kata · Focus Sheet v1"
DECK_NAME = "软考高级::系统架构设计师::Focus Sheet 样例"
```

The builder must:

1. Load and validate the sample.
2. Copy `_codemote_manchester.svg` into the output directory.
3. Build one `genanki.Note` using `FIELD_NAMES` and a stable GUID derived from `focus-sheet-v1:<UID>`.
4. Package only that SVG as media.
5. Write `Codemote-Kata_系统架构设计师_Focus-Sheet_曼彻斯特样例.apkg`.
6. Write `Focus-Sheet-曼彻斯特样例预览.html` with separate front and back sections.
7. Write `build-manifest.json` containing absolute output paths, one note, one card, one media item, field count, UID, model name, and deck name.

- [ ] **Step 4: Implement structural validation**

`scripts/validate_focus_sheet_sample.py` must open the APKG, locate `collection.anki2` or `collection.anki21`, read the SQLite note/card counts, inspect the media map, and fail unless:

```python
assert note_count == 1
assert card_count == 1
assert "_codemote_manchester.svg" in media_map.values()
assert len(model["flds"]) == len(FIELD_NAMES)
assert "CodexAnalysisZh" in {field["name"] for field in model["flds"]}
```

It must print a UTF-8 JSON result with `valid`, `notes`, `cards`, `media`, `fields`, `apkg`, and `errors`.

- [ ] **Step 5: Run tests, build, and validate**

Run:

```powershell
python -m unittest scripts/test_focus_sheet_sample.py -v
python scripts/build_focus_sheet_sample.py
python scripts/validate_focus_sheet_sample.py
```

Expected: tests pass; builder reports one note; validator prints `"valid": true`.

- [ ] **Step 6: Commit**

```powershell
git add -- scripts/build_focus_sheet_sample.py scripts/test_focus_sheet_sample.py scripts/validate_focus_sheet_sample.py
git commit -m "feat: build Focus Sheet sample deck"
```

### Task 4: Desktop, Mobile, and Night-Mode Verification

**Files:**
- Create: `scripts/verify_focus_sheet_preview.mjs`
- Generated: `output/anki/focus-sheet-sample/preview-desktop-front.png`
- Generated: `output/anki/focus-sheet-sample/preview-mobile-front.png`
- Generated: `output/anki/focus-sheet-sample/preview-mobile-back.png`
- Generated: `output/anki/focus-sheet-sample/preview-mobile-night.png`
- Generated: `output/anki/focus-sheet-sample/visual-verification.json`

**Interfaces:**
- Consumes: the standalone preview from Task 3.
- Produces: screenshots and machine-readable visual checks.

- [ ] **Step 1: Create the Playwright verifier**

The script must resolve Playwright from the bundled runtime. Try the top-level
package first, then the pnpm package path used by this Windows installation:

```javascript
const runtimeModules = path.join(
  os.homedir(), ".cache", "codex-runtimes", "codex-primary-runtime",
  "dependencies", "node", "node_modules",
);
const playwrightCandidates = [
  path.join(runtimeModules, "playwright"),
  path.join(
    runtimeModules, ".pnpm", "playwright@1.61.1",
    "node_modules", "playwright",
  ),
];
const playwrightPath = playwrightCandidates.find(candidate => {
  try {
    require.resolve(candidate);
    require.resolve("playwright-core", {
      paths: [path.join(candidate, "node_modules"), path.dirname(candidate)],
    });
    return true;
  } catch {
    return false;
  }
});
assert.ok(playwrightPath, "bundled Playwright runtime not found");
```

For each viewport, it must open the local preview with `pathToFileURL`, collect `pageerror` events, assert that `.fs-option` occurs four times on the front, assert that the back contains `.fs-existing-analysis`, `.fs-codex-analysis`, and `.fs-english-notes`, and calculate:

```javascript
const horizontalOverflow = await page.evaluate(
  () => document.documentElement.scrollWidth - window.innerWidth,
);
assert.ok(horizontalOverflow <= 1);
```

The night-mode screenshot must add `nightMode` to `document.body.classList` before capture and assert that the computed card background differs from light mode.

- [ ] **Step 2: Run visual verification**

Run: `node scripts/verify_focus_sheet_preview.mjs`

Expected: four screenshot paths, zero page errors, and horizontal overflow no greater than `1px` at `390x844` and `430x932`.

- [ ] **Step 3: Inspect the mobile back screenshot**

Open `output/anki/focus-sheet-sample/preview-mobile-back.png` and confirm:

- No text overlaps or clipping.
- The waveform is legible and not broken.
- Existing, Chinese, and English analysis layers are visually distinct.
- Reference URLs wrap without horizontal scrolling.
- Footer follows content rather than covering it.

- [ ] **Step 4: Run final verification**

Run:

```powershell
python -m unittest scripts/test_focus_sheet_sample.py -v
python scripts/build_focus_sheet_sample.py
python scripts/validate_focus_sheet_sample.py
node scripts/verify_focus_sheet_preview.mjs
git diff --check
```

Expected: all commands succeed and `git diff --check` prints no output.

- [ ] **Step 5: Commit**

```powershell
git add -- scripts/verify_focus_sheet_preview.mjs
git commit -m "test: verify Focus Sheet card rendering"
```
