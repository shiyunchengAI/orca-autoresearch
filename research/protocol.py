"""研究者与三位 Orca 工作者之间的交接格式。仅检查结构和引用关系。"""

import re
import unicodedata
from urllib.parse import urlsplit


ROLES = ("antigravity", "codex", "claude")
TITLES = ("文献与反例", "证据核验与假设", "独立评审")
PROMPTS = (
    """从指定种子及已有调研报告提取证据，再追踪引用和竞争工作。检查上一轮拒绝原因。
范围含表示与存储、索引、混合查询与优化、流处理与更新、事务、分布式、评测和治理。
区分多模型与多模态。按本轮目标选切口，标出漏查方向。最多检索 8 篇补充论文。
至少两篇不同原始文献，核对标题、链接和正文位置。无法读取的种子要逐个记录原因。
sources 用 P1、P2…，可加更多条。只写已查证证据，真实不足则报告失败。""",
    """读取上游文献表，独立复核原文，查最相近论文和反例，比较数据、基线与适用边界。
提出 1 至 3 个可证伪问题，每个关联至少两篇复核过的论文。Q1、Q2…按建议优先级排序。
与过去被否定的问题进行语义去重。聚焦轮以选中问题为线索，具体化为可执行方案。
写明证伪条件、混淆因素、可测指标。将既有结论和推测分开。""",
    """独立审查每个问题，检索最强相关工作，核对反例及证据位置，指出可能导致拒稿的理由。
逐个返回 KEEP（值得进一步查证）、REVISE（需补证）、REJECT（已有覆盖或逻辑缺陷）。
KEEP 不等于已证明新颖。每项必须记录查新查询式、最接近工作的原文链接和证据位置。
给出最佳 KEEP 的编号，若没有则填 NONE。reason 和 risk 是给用户的一句话，各不超过 35 字。""",
)
SCHEMAS = (
    {"seeds": [{"id": "S1", "finding": "论文贡献及原文位置，或不可读原因"}],
     "queries": ["检索库、检索式及日期"], "uncovered": "未覆盖范围",
     "sources": [{"id": "P1", "title": "题名", "url": "原文 URL", "location": "章节或表号",
                  "claim": "原文支持的结论", "limit": "适用边界"}]},
    {"ideas": [{"id": "Q1", "label": "方向简称", "question": "科研问题", "papers": ["P1", "P2"],
                "verification": "逐篇复核及差异", "hypothesis": "假设", "confounder": "替代解释",
                "baseline": "基线与数据", "metric": "指标", "falsifier": "证伪条件",
                "plan": "最小实验方案和资源估计"}]},
    {"reviews": [{"id": "Q1", "verdict": "KEEP/REVISE/REJECT", "query": "查新检索式与日期",
                  "url": "最接近的论文 URL", "location": "原文位置", "objection": "最强反证",
                  "rationale": "判定依据与补证要求"}],
     "recommend": "Q1 或 NONE", "reason": "推荐理由", "risk": "主要不确定性"},
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def key(value):
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", value).casefold())


def check_shape(value, template, field="root"):
    if isinstance(template, dict):
        require(isinstance(value, dict), f"{field} 应为对象")
        for k, sub in template.items():
            check_shape(value.get(k), sub, k)
    elif isinstance(template, list):
        require(isinstance(value, list) and value, f"{field} 不能为空")
        for v in value:
            check_shape(v, template[0], field)
    else:
        require(isinstance(value, str) and value.strip() and value == value.strip()
                and (field in ("id", "papers") or value != template)
                and value.casefold() not in {"todo", "tbd", "待核验", "未知", "..."},
                f"{field} 缺失或仍为占位内容")
        if field == "url":
            link = urlsplit(value)
            require(link.scheme in ("https", "http") and link.hostname and link.path.strip("/")
                    and not re.search(r"\s", value), "缺少论文原文链接")


def index(rows):
    result = {row["id"]: row for row in rows}
    require(len(rows) == len(result), "编号重复")
    return result


def validate(step, data, inputs, previous):
    check_shape(data, SCHEMAS[step])
    if step == 0:
        require(set(index(data["seeds"])) == set(index(inputs["seeds"])), "种子清单不一致")
        papers = index(data["sources"])
        require(len(papers) >= 2 and all(re.fullmatch(r"P[1-9]\d*", i) for i in papers),
                "至少两篇原始文献且编号须为 P1、P2 等")
        for field in ("url", "title"):
            require(len({key(p[field]) for p in papers.values()}) == len(papers), f"重复 {field}")
    elif step == 1:
        papers = index(previous[0]["sources"])
        ideas = index(data["ideas"])
        require(1 <= len(ideas) <= 3 and all(re.fullmatch("Q[123]", i) for i in ideas), "问题编号应为 Q1 至 Q3")
        seen = {key(entry["question"]) for entry in inputs["history"] if entry["verdict"] == "REJECT"}
        for item in ideas.values():
            refs = set(item["papers"])
            require(len(refs) >= 2 and refs <= papers.keys(), "至少关联两篇不同且已登记的文献")
            question = key(item["question"])
            require(question and question not in seen, "问题重复或曾被拒绝")
            seen.add(question)
            require(len(item["label"]) <= 15 and item["label"].isprintable(), "方向简称限 15 字")
    else:
        reviews = index(data["reviews"])
        require(reviews.keys() == index(previous[1]["ideas"]).keys(), "缺失或多余的评审")
        require(all(r["verdict"] in ("KEEP", "REVISE", "REJECT") for r in reviews.values()),
                "未知评审结论")
        keep = {i for i, r in reviews.items() if r["verdict"] == "KEEP"}
        require(data["recommend"] in (keep or {"NONE"}), "推荐结果必须符合评审结论")
        require(all(len(data[f]) <= 35 and data[f].isprintable() for f in ("reason", "risk")),
                "理由及风险各限 35 字单行")
