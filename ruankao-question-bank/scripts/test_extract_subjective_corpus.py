import unittest

from scripts.extract_subjective_corpus import (
    is_publishable,
    merge_case_answers,
    parse_case_section,
    parse_essay_section,
)


CASE_SOURCE = {
    "source_id": "2022-case",
    "year": 2022,
    "season": "下半年",
    "subject": "案例分析",
    "is_recall": False,
    "file_name": "2022案例分析.pdf",
}

ESSAY_SOURCE = {
    "source_id": "2022-essay",
    "year": 2022,
    "season": "下半年",
    "subject": "论文写作",
    "is_recall": False,
    "file_name": "2022论文.pdf",
}


class SubjectiveExtractionTest(unittest.TestCase):
    def test_parse_case_section_splits_material_and_requirements(self):
        text = """===== PAGE 0002 =====
试题一
某公司拟开发在线系统，需要进行架构评估。
[问题1]（10分）
指出适合采用的架构风格。
[问题2]（15分）
说明该架构风格的主要优点。
===== PAGE 0003 =====
试题二
另一段案例材料。
[问题1]（25分）
说明应采用的设计方法。
"""

        items = parse_case_section(text, CASE_SOURCE)

        self.assertEqual(len(items), 2)
        self.assertEqual(items[0]["itemNumber"], "试题一")
        self.assertEqual(items[0]["prompt"], "某公司拟开发在线系统，需要进行架构评估。")
        self.assertEqual([item["id"] for item in items[0]["requirements"]], ["q1", "q2"])
        self.assertEqual(items[0]["requirements"][1]["maxScore"], 15)
        self.assertEqual(items[0]["sourcePageStart"], 2)
        self.assertEqual(items[1]["sourcePageStart"], 3)

    def test_merge_case_answers_aligns_each_requirement(self):
        question_text = """试题一
案例材料。
[问题1]（10分）
指出架构风格。
[问题2]（15分）
说明理由。
"""
        answer_text = """试题一
[问题1]（10分）
指出架构风格。
参考答案：仓库风格。
[问题2]（15分）
说明理由。
参考答案：数据集中存储，便于构件共享。
"""
        items = parse_case_section(question_text, CASE_SOURCE)

        merged = merge_case_answers(items, answer_text)

        self.assertEqual(merged[0]["referenceAnswer"]["responses"]["q1"], "仓库风格。")
        self.assertIn("便于构件共享", merged[0]["referenceAnswer"]["responses"]["q2"])
        self.assertTrue(is_publishable(merged[0]))

    def test_parse_essay_section_splits_topics_and_three_requirements(self):
        text = """===== PAGE 0002 =====
试题一 论数据分片技术及其应用
数据分片可以缓解单个数据库节点的压力。
请围绕“论数据分片技术及其应用”论题，依次从以下三个方面进行论述。
1. 概要叙述你参与的软件项目以及承担的工作。
2. 说明三种常见数据分片方式。
3. 结合项目说明实施过程和效果。
===== PAGE 0003 =====
试题二 论微服务架构及其应用
微服务将单体系统拆分为独立服务。
请围绕该论题从以下三个方面进行论述。
1. 概要叙述项目背景。
2. 说明微服务架构的主要特点。
3. 说明项目中的实施效果。
"""

        items = parse_essay_section(text, ESSAY_SOURCE)

        self.assertEqual(len(items), 2)
        self.assertEqual(items[0]["title"], "论数据分片技术及其应用")
        self.assertEqual(items[0]["itemType"], "essay")
        self.assertEqual(len(items[0]["requirements"]), 3)
        self.assertTrue(is_publishable(items[0]))

    def test_recall_and_media_dependent_items_are_quality_gated(self):
        recall_source = dict(CASE_SOURCE, is_recall=True)
        item = parse_case_section("试题一\n见下图完成架构图填空。\n[问题1]（25分）\n填写图中空白。", recall_source)[0]

        self.assertTrue(item["isRecall"])
        self.assertFalse(is_publishable(item))

    def test_parse_case_section_accepts_numbered_headers_and_ocr_question_numbers(self):
        text = """1、阅读以下关于架构评估的叙述，回答问题1和问题2。
某公司需要评估系统架构。
〖问题03分）
说明 ATAM 的主要活动。
〖问题|解析〗
参与者介绍、业务动机、架构介绍和质量属性效用树。
〖问题2]02分）
说明风险点的含义。
〖问题2解析〗
风险点是架构设计中潜在问题的决策。
"""

        items = parse_case_section(text, CASE_SOURCE)

        self.assertEqual(len(items), 1)
        self.assertEqual([item["id"] for item in items[0]["requirements"]], ["q1", "q2"])
        self.assertIn("ATAM", items[0]["requirements"][0]["prompt"])
        self.assertIn("业务动机", items[0]["referenceAnswer"]["responses"]["q1"])
        self.assertTrue(is_publishable(items[0]))

    def test_parse_essay_section_accepts_common_ocr_number_markers(self):
        text = """试題一论模型驱动架构及其应用
模型驱动架构将业务模型与底层实现分离。
请围绕“模型驱动架构及其应用”论题，从以下三个方面论述。
l.概要叙述你参与的项目。
2说明模型驱动架构的主要内容。
&结合项目说明实施效果。
"""

        items = parse_essay_section(text, ESSAY_SOURCE)

        self.assertEqual(len(items), 1)
        self.assertEqual(len(items[0]["requirements"]), 3)
        self.assertTrue(is_publishable(items[0]))

    def test_parse_essay_section_recovers_numbered_topic_without_exam_header(self):
        text = """1、论负载均衡技术在 Web 系统中的应用
负载均衡可以提高 Web 系统的处理能力。
请围绕“负载均衡技术在 Web 系统中的应用”论题，依次论述。
1.概要叙述你参与的项目。
2.说明三种常见的负载均衡算法。
3.结合项目说明实施过程和效果。
"""

        items = parse_essay_section(text, ESSAY_SOURCE)

        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["title"], "负载均衡技术在 Web 系统中的应用")
        self.assertEqual(len(items[0]["requirements"]), 3)
        self.assertTrue(is_publishable(items[0]))


if __name__ == "__main__":
    unittest.main()
