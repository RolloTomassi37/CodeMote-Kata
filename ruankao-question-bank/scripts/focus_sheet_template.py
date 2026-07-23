"""Fields and templates for the standalone Focus Sheet Anki sample."""

from __future__ import annotations

import html
import re
from collections.abc import Mapping, Sequence
from typing import Any
from urllib.parse import urlparse


FIELD_NAMES = (
    "UID", "Year", "Season", "Subject", "Number", "Topic", "Recall",
    "Verified", "Status", "Question", "OptionA", "OptionB", "OptionC",
    "OptionD", "Answer", "Analysis", "KnowledgeZh", "KnowledgeEn",
    "Source", "Background", "BackgroundSource", "CardIndex", "CardTotal",
    "RecallCue", "AnswerSummary", "CodexAnalysisZh", "TechnicalNotesEn",
    "EnglishTerms", "ReferenceLinks", "DiagramMedia", "QualityNote",
    "AnalysisMeta", "DisplayTopic", "AnswerText",
)


CARD_CSS = r"""
:root {
  --fs-page: #eef1f4;
  --fs-surface: #ffffff;
  --fs-ink: #1d2a35;
  --fs-muted: #5d6b76;
  --fs-line: #ced6dd;
  --fs-primary: #4338ca;
  --fs-primary-soft: #eef2ff;
  --fs-teal: #0f766e;
  --fs-teal-soft: #e4f4f1;
  --fs-amber: #a84d08;
  --fs-amber-soft: #fff4d6;
  --fs-note: #f7f9fa;
}

* { box-sizing: border-box; }

.card {
  margin: 0;
  padding: 20px 12px 32px;
  color: var(--fs-ink);
  background: var(--fs-page);
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", sans-serif;
  text-align: left;
}

.nightMode {
  --fs-page: #17191f;
  --fs-surface: #22252d;
  --fs-ink: #f3f4f6;
  --fs-muted: #b8bec9;
  --fs-line: #454b57;
  --fs-primary: #a5b4fc;
  --fs-primary-soft: #30334a;
  --fs-teal: #6ee7d8;
  --fs-teal-soft: #243f3d;
  --fs-amber: #f6bd60;
  --fs-amber-soft: #493721;
  --fs-note: #292d36;
}

.fs-shell { width: 100%; max-width: 760px; margin: 0 auto; }

.fs-card {
  border: 1px solid var(--fs-line);
  border-radius: 8px;
  background: var(--fs-surface);
  overflow: hidden;
}

.fs-body,
.fs-footer { padding: 20px 22px; }

.fs-topbar {
  min-height: 58px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  border-bottom: 1px solid var(--fs-line);
  padding: 13px 22px;
}

.fs-brand {
  min-width: 0;
  display: flex;
  align-items: center;
  gap: 9px;
  color: var(--fs-primary);
  font-size: 13px;
  font-weight: 800;
}

.fs-brand-mark {
  width: 28px;
  height: 28px;
  flex: 0 0 28px;
  display: grid;
  place-items: center;
  border-radius: 6px;
  color: var(--fs-surface);
  background: var(--fs-primary);
  font-size: 15px;
  font-weight: 900;
}

.fs-counter {
  flex: 0 0 auto;
  color: var(--fs-muted);
  font-size: 12px;
  font-variant-numeric: tabular-nums;
}

.fs-header {
  border-bottom: 1px solid var(--fs-line);
  padding: 14px 22px;
}

.fs-footer { border-top: 1px solid var(--fs-line); }

.fs-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  color: var(--fs-muted);
  font-size: 12px;
  line-height: 1.35;
}

.fs-meta span {
  border: 1px solid var(--fs-line);
  border-radius: 6px;
  padding: 4px 7px;
}

.fs-meta .fs-recall { color: var(--fs-amber); border-color: var(--fs-amber); }
.fs-meta .fs-verified { color: var(--fs-teal); border-color: var(--fs-teal); }

.fs-question-type {
  margin-bottom: 10px;
  color: var(--fs-primary);
  font-size: 12px;
  font-weight: 800;
}

.fs-question {
  margin: 0 0 18px;
  color: var(--fs-ink);
  font-size: 21px;
  line-height: 1.55;
}

.fs-options { display: grid; gap: 9px; }

.fs-option {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  border: 1px solid var(--fs-line);
  border-radius: 6px;
  padding: 11px;
  background: var(--fs-note);
  line-height: 1.5;
}

.fs-option-key {
  width: 26px;
  height: 26px;
  flex: 0 0 26px;
  display: grid;
  place-items: center;
  border: 1px solid var(--fs-primary);
  border-radius: 6px;
  color: var(--fs-primary);
  font-size: 13px;
  font-weight: 700;
}

.fs-option-text,
.fs-question,
.fs-content,
.fs-section p,
.fs-section li,
.fs-source,
.fs-analysis-meta { overflow-wrap: anywhere; }

.fs-recall-cue {
  margin: 18px 0 0;
  border-left: 3px solid var(--fs-amber);
  padding: 9px 12px;
  color: var(--fs-ink);
  background: var(--fs-amber-soft);
  line-height: 1.55;
}

.fs-progress-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  color: var(--fs-muted);
  font-size: 12px;
}

.fs-footer-topic { min-width: 0; overflow-wrap: anywhere; }
.fs-progress-row progress { width: min(180px, 45%); accent-color: var(--fs-primary); }

.fs-section + .fs-section { margin-top: 22px; }

.fs-section h2 {
  margin: 0 0 9px;
  color: var(--fs-ink);
  font-size: 16px;
  line-height: 1.4;
}

.fs-section h3 { margin: 14px 0 5px; font-size: 14px; line-height: 1.4; }
.fs-section p { margin: 0; line-height: 1.6; }
.fs-section ul { margin: 8px 0 0; padding-left: 20px; }
.fs-section li + li { margin-top: 7px; }

.fs-existing-analysis,
.fs-codex-analysis,
.fs-english-notes { padding-left: 12px; }
.fs-existing-analysis { border-left: 3px solid var(--fs-muted); }
.fs-codex-analysis { border-left: 3px solid var(--fs-primary); }
.fs-codex-analysis h2,
.fs-codex-analysis h3 { color: var(--fs-primary); }
.fs-english-notes { border-left: 3px solid var(--fs-teal); }
.fs-english-notes h2,
.fs-english-notes h3 { color: var(--fs-teal); }

.fs-answer-summary {
  border: 1px solid var(--fs-teal);
  border-radius: 6px;
  padding: 14px;
  background: var(--fs-teal-soft);
}

.fs-answer-line { display: flex; align-items: baseline; gap: 10px; }
.fs-answer-letter {
  min-width: 28px;
  color: var(--fs-teal);
  font-size: 24px;
  line-height: 1;
}
.fs-answer-text { color: var(--fs-ink); font-size: 17px; font-weight: 700; }
.fs-answer-mnemonic { margin-top: 9px !important; color: var(--fs-muted); }
.fs-diagram { margin: 0; border: 1px solid var(--fs-line); border-radius: 6px; padding: 10px; }
.fs-wave-image { display: block; width: 100%; height: auto; }
.fs-terms { display: flex; flex-wrap: wrap; gap: 6px; list-style: none; padding: 0; }
.fs-terms li { border: 1px solid var(--fs-teal); border-radius: 6px; padding: 4px 7px; }
.fs-reference-links a { color: var(--fs-primary); }
.fs-quality-note {
  border-left: 3px solid var(--fs-amber);
  padding: 10px 12px;
  background: var(--fs-amber-soft);
}
.fs-source,
.fs-analysis-meta { color: var(--fs-muted); font-size: 13px; line-height: 1.5; }

@media (max-width: 560px) {
  .card { padding: 10px 6px 20px; }
  .fs-topbar,
  .fs-header,
  .fs-body,
  .fs-footer { padding: 16px; }
  .fs-topbar { min-height: 54px; }
  .fs-question { font-size: 19px; }
  .fs-progress-row { align-items: flex-start; flex-direction: column; }
  .fs-progress-row progress { width: 100%; }
}
"""


FRONT_TEMPLATE = r"""
<main class="fs-shell">
  <article class="fs-card" data-note-id="{{UID}}">
    <header class="fs-topbar">
      <div class="fs-brand"><span class="fs-brand-mark" aria-hidden="true">C</span><span>CODEMOTE-KATA</span></div>
      {{#CardTotal}}<div class="fs-counter" aria-label="Card progress">{{CardIndex}} / {{CardTotal}}</div>{{/CardTotal}}
    </header>
    <section class="fs-header">
      <div class="fs-meta">
        {{#Year}}<span>{{Year}}</span>{{/Year}}
        {{#Season}}<span>{{Season}}</span>{{/Season}}
        {{#Subject}}<span>{{Subject}}</span>{{/Subject}}
        {{#Number}}<span>{{Number}}</span>{{/Number}}
        {{#Recall}}<span class="fs-recall">{{Recall}}</span>{{/Recall}}
        {{#Verified}}<span class="fs-verified">{{Verified}}</span>{{/Verified}}
        {{#Status}}<span>{{Status}}</span>{{/Status}}
      </div>
    </section>
    <section class="fs-body">
      <div class="fs-question-type">SINGLE CHOICE · 单项选择</div>
      {{#Question}}<h1 class="fs-question">{{Question}}</h1>{{/Question}}
      <div class="fs-options">
        {{#OptionA}}<div class="fs-option"><span class="fs-option-key">A</span><span class="fs-option-text">{{OptionA}}</span></div>{{/OptionA}}
        {{#OptionB}}<div class="fs-option"><span class="fs-option-key">B</span><span class="fs-option-text">{{OptionB}}</span></div>{{/OptionB}}
        {{#OptionC}}<div class="fs-option"><span class="fs-option-key">C</span><span class="fs-option-text">{{OptionC}}</span></div>{{/OptionC}}
        {{#OptionD}}<div class="fs-option"><span class="fs-option-key">D</span><span class="fs-option-text">{{OptionD}}</span></div>{{/OptionD}}
      </div>
      {{#RecallCue}}<aside class="fs-recall-cue">{{RecallCue}}</aside>{{/RecallCue}}
    </section>
    <footer class="fs-footer"><div class="fs-progress-row">{{#DisplayTopic}}<span class="fs-footer-topic">{{DisplayTopic}}</span>{{/DisplayTopic}}{{#CardTotal}}<progress value="{{CardIndex}}" max="{{CardTotal}}"></progress>{{/CardTotal}}</div></footer>
  </article>
</main>
"""


BACK_TEMPLATE = r"""
<main class="fs-shell">
  <article class="fs-card">
    <header class="fs-topbar">
      <div class="fs-brand"><span class="fs-brand-mark" aria-hidden="true">C</span><span>CODEMOTE-KATA</span></div>
      {{#CardTotal}}<div class="fs-counter" aria-label="Card progress">{{CardIndex}} / {{CardTotal}}</div>{{/CardTotal}}
    </header>
    <section class="fs-body fs-content">
      {{#Answer}}<section class="fs-section fs-answer-summary"><h2>答案摘要</h2><div class="fs-answer-line"><b class="fs-answer-letter">{{Answer}}</b>{{#AnswerText}}<span class="fs-answer-text">{{AnswerText}}</span>{{/AnswerText}}</div>{{#AnswerSummary}}<p class="fs-answer-mnemonic">{{AnswerSummary}}</p>{{/AnswerSummary}}</section>{{/Answer}}
      {{#DiagramMedia}}<figure class="fs-section fs-diagram">{{DiagramMedia}}</figure>{{/DiagramMedia}}
      {{#Analysis}}<section class="fs-section fs-existing-analysis"><h2>题库已有解析</h2><p>{{Analysis}}</p></section>{{/Analysis}}
      {{#KnowledgeZh}}<section class="fs-section"><h2>题库中文知识点</h2><p>{{KnowledgeZh}}</p></section>{{/KnowledgeZh}}
      {{#KnowledgeEn}}<section class="fs-section" lang="en"><h2>Existing English Notes</h2><p>{{KnowledgeEn}}</p></section>{{/KnowledgeEn}}
      {{#CodexAnalysisZh}}<section class="fs-section fs-codex-analysis"><h2>Codex 中文深度解析</h2>{{CodexAnalysisZh}}</section>{{/CodexAnalysisZh}}
      {{#TechnicalNotesEn}}<section class="fs-section fs-english-notes" lang="en"><h2>English Technical Notes</h2>{{TechnicalNotesEn}}</section>{{/TechnicalNotesEn}}
      {{#EnglishTerms}}<section class="fs-section" lang="en"><h2>English Terms</h2>{{EnglishTerms}}</section>{{/EnglishTerms}}
      {{#ReferenceLinks}}<section class="fs-section fs-reference-links"><h2>References</h2>{{ReferenceLinks}}</section>{{/ReferenceLinks}}
      {{#QualityNote}}<section class="fs-section fs-quality-note"><h2>质量说明</h2><p>{{QualityNote}}</p></section>{{/QualityNote}}
      {{#Source}}<section class="fs-section fs-source"><h2>来源</h2><p>{{Source}}</p></section>{{/Source}}
      {{#AnalysisMeta}}<footer class="fs-section fs-analysis-meta">{{AnalysisMeta}}</footer>{{/AnalysisMeta}}
    </section>
    <footer class="fs-footer"><div class="fs-progress-row">{{#DisplayTopic}}<span class="fs-footer-topic">{{DisplayTopic}}</span>{{/DisplayTopic}}{{#CardTotal}}<progress value="{{CardIndex}}" max="{{CardTotal}}"></progress>{{/CardTotal}}</div></footer>
  </article>
</main>
"""


_CONDITIONAL = re.compile(r"{{#([A-Za-z][A-Za-z0-9_]*)}}(.*?){{/\1}}", re.DOTALL)
_FIELD = re.compile(r"{{([A-Za-z][A-Za-z0-9_]*)}}")


def _escaped(value: Any) -> str:
    return html.escape(str(value or ""), quote=True).replace("\n", "<br>")


def _section_content(value: Any) -> str:
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes)):
        items = []
        for item in value:
            if isinstance(item, Mapping):
                key = _escaped(item.get("key"))
                text = _escaped(item.get("text"))
                prefix = f"<b>{key}</b> " if key else ""
                items.append(f"<li>{prefix}{text}</li>")
            else:
                items.append(f"<li>{_escaped(item)}</li>")
        return "<ul>" + "".join(items) + "</ul>"
    return f"<p>{_escaped(value)}</p>"


def _format_chinese_sections(sections: Any) -> str:
    if not isinstance(sections, Mapping):
        return ""
    rendered = []
    for heading, content in sections.items():
        if content:
            rendered.append(
                '<section class="fs-deep-section">'
                f"<h3>{_escaped(heading)}</h3>{_section_content(content)}</section>"
            )
    return "".join(rendered)


def _format_technical_notes(notes: Any) -> str:
    if not isinstance(notes, Sequence) or isinstance(notes, (str, bytes)):
        return ""
    rendered = []
    for note in notes:
        if isinstance(note, Mapping) and note.get("body"):
            rendered.append(
                '<section class="fs-technical-note">'
                f"<h3>{_escaped(note.get('heading'))}</h3>"
                f"<p>{_escaped(note['body'])}</p></section>"
            )
    return "".join(rendered)


def _format_terms(terms: Any) -> str:
    if not isinstance(terms, Sequence) or isinstance(terms, (str, bytes)):
        return ""
    items = [f"<li>{_escaped(term)}</li>" for term in terms if term]
    return f'<ul class="fs-terms">{"".join(items)}</ul>' if items else ""


def _format_references(references: Any) -> str:
    if not isinstance(references, Sequence) or isinstance(references, (str, bytes)):
        return ""
    links = []
    for reference in references:
        if not isinstance(reference, Mapping) or not reference.get("url"):
            continue
        url = str(reference["url"]).strip()
        parsed_url = urlparse(url)
        if parsed_url.scheme.lower() not in {"https", "http"} or not parsed_url.netloc:
            continue
        publisher = _escaped(reference.get("publisher"))
        title = _escaped(reference.get("title"))
        label = ": ".join(part for part in (publisher, title) if part)
        links.append(
            f'<li><a href="{_escaped(url)}" rel="noopener noreferrer">'
            f"{label}</a></li>"
        )
    return "<ul>" + "".join(links) + "</ul>" if links else ""


def build_fields(sample: Mapping[str, Any], diagram_name: str) -> dict[str, str]:
    """Convert Task 1's merged sample into the ordered Focus Sheet field map."""
    options = sample.get("options") or {}
    answer = str(sample.get("answer") or "")
    verified = bool(sample.get("verified"))
    status = str(sample.get("status") or "").strip()
    if verified and status in {"已校验", "已完成"}:
        status = ""
    values = {
        "UID": _escaped(sample.get("id") or sample.get("uid")),
        "Year": _escaped(sample.get("year")),
        "Season": _escaped(sample.get("season")),
        "Subject": _escaped(sample.get("subject")),
        "Number": _escaped(sample.get("number")),
        "Topic": _escaped(sample.get("topic")),
        "Recall": "回忆题" if sample.get("isRecall") else "",
        "Verified": "已校验" if verified else "",
        "Status": _escaped(status),
        "Question": _escaped(sample.get("stem")),
        "OptionA": _escaped(options.get("A")),
        "OptionB": _escaped(options.get("B")),
        "OptionC": _escaped(options.get("C")),
        "OptionD": _escaped(options.get("D")),
        "Answer": _escaped(sample.get("answer")),
        "Analysis": _escaped(sample.get("analysis")),
        "KnowledgeZh": _escaped(sample.get("knowledgeZh")),
        "KnowledgeEn": _escaped(sample.get("knowledgeEn")),
        "Source": _escaped(sample.get("source")),
        "Background": "",
        "BackgroundSource": "",
        "CardIndex": _escaped(sample.get("cardIndex", 1)),
        "CardTotal": _escaped(sample.get("cardTotal", 1)),
        "RecallCue": _escaped(sample.get("recallCue")),
        "AnswerSummary": _escaped(sample.get("answerSummary")),
        "CodexAnalysisZh": _format_chinese_sections(sample.get("codexAnalysisZh")),
        "TechnicalNotesEn": _format_technical_notes(sample.get("technicalNotesEn")),
        "EnglishTerms": _format_terms(sample.get("englishTerms")),
        "ReferenceLinks": _format_references(sample.get("references")),
        "DiagramMedia": (
            f'<img class="fs-wave-image" src="{_escaped(diagram_name)}" '
            'alt="NRZ 与曼彻斯特编码波形对比">'
            if diagram_name
            else ""
        ),
        "QualityNote": _escaped(sample.get("qualityNote")),
        "AnalysisMeta": _escaped(sample.get("analysisMeta")),
        "DisplayTopic": _escaped(sample.get("displayTopic")),
        "AnswerText": _escaped(options.get(answer)),
    }
    return {field: values[field] for field in FIELD_NAMES}


def render_preview(template: str, fields: Mapping[str, str]) -> str:
    """Render the small Mustache subset used by this template for local previews."""
    rendered = template
    while True:
        rendered, replacements = _CONDITIONAL.subn(
            lambda match: match.group(2) if fields.get(match.group(1)) else "",
            rendered,
        )
        if not replacements:
            break
    return _FIELD.sub(lambda match: fields.get(match.group(1), ""), rendered)
