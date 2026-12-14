"""研究者与三位 Orca 工作者之间的交接格式。仅检查结构和引用关系。"""

import re
import unicodedata
from datetime import date
from urllib.parse import unquote, urlsplit


ROLES = ("antigravity", "codex", "claude")
TITLES = ("文献与反例", "证据核验与假设", "独立评审")
SKILLS = {
    "problem": {"name": "research-problem-triage",
                "sha256": "e761ba20ea433bd3543b056e932cc92b4d5ef9795198cb960cbaeba20a35fda3"},
    "idea": {"name": "research-idea-taste",
             "sha256": "eb8fdd17e8a6c1e109f98d64571951b795d833f27f13865d2a40d6a12dc9b240"},
}
DIAGNOSTICS = {
    "problem": {"impact": "A1 现实意义", "knowledge": "A2 科研意义", "gap": "B 未解性",
                "testability": "C 可验证性", "resources": "D 可行性", "durability": "E 持久性",
                "fit": "F 个人适配"},
    "idea": {"match": "问题匹配", "insight": "洞察", "necessity": "必要性", "simplicity": "简洁",
             "prediction": "可证伪预测", "baseline": "基线公平", "alternatives": "替代解释",
             "boundary": "边界与泛化", "contribution": "增量与意义", "pitch": "叙事"},
}
# These are search routes. A SIGMOD paper can be formally published in PACMMOD.
CONFERENCES = ("SIGMOD", "VLDB", "ICDE", "PODS", "CIDR", "EDBT", "SIGIR",
               "KDD", "WWW", "ACM MM", "CVPR", "ICCV", "NeurIPS", "OSDI", "SOSP")
JOURNALS = ("TODS", "VLDBJ", "TKDE", "TOIS", "TPAMI", "TMM", "TIST")
PORTALS = ("acm.org", "sigmod.org", "ieee.org", "vldb.org", "springer.com",
           "dblp.org", "openalex.org", "crossref.org", "thecvf.com", "usenix.org")
PROMPTS = (
    f"""先从实际工作负载、失败现象、矛盾结果或新应用需求出发，独立检索会议与期刊。
探索方向、会刊与入口均开放。会议示例 {', '.join(CONFERENCES)}。期刊示例 {', '.join(JOURNALS)}。
至少两个不同入口，可用其他学科的正式来源。每条查询的 route 填 conference 或 journal。
queries 每次记录 R1、R2…、目标会议或期刊、实际查询入口 URL、检索式与年份范围、日期和筛选说明。
状态 hit 表示纳入原文，empty 表示完成检索但无合格工作，blocked 表示无法查询，应换入口重查。
另可沿引文、预印本、历史报告和用户种子扩展。种子为空时输出 seeds 空数组。
来源 origin 填对应的 R 编号、S 编号、citation、prior 或 preprint。venue 写实际发表处，year 写年份字符串。
独立检索纳入的论文需在会议或期刊正文核实，区分主会、研讨会、预印本，注明正式 DOI 或其他稳定标识。
同一工作有多个版本只留一条，尽量采用正式版。检查上一轮拒绝原因。
区分多模型与多模态。标出漏查方向，并主动寻找推翻当前判断的证据。试跑最多精读 8 篇外部文献。
至少两篇不同原始文献，核对标题、链接和正文位置。无法读取的种子要逐个记录原因。
sources 用 P1、P2…，可加更多条。只写已查证证据，真实不足则报告失败。""",
    """读取上游文献表，独立复核原文，查最相近论文和反例，比较数据、基线与适用边界。
每个候选关联至少两篇复核过的论文，至少一篇来自独立会议或期刊检索。
核对发表处、版本、检索记录与原文是否对应。不能用同一工作不同版本充数。Q1、Q2…按建议优先级排序。
与历史同阶段否决记录进行语义去重。写明证伪条件、混淆因素和可测指标。将已有结果和推测分开。""",
    """独立审查本轮每个候选，换关键词或索引检索最强相关工作，核对反例及证据位置，指出可能导致拒稿的理由。
检查相邻领域是否已有等价问题。区分未检出、未能访问与确有反证。证据不足时标为 REVISE。
为每一维给出 SUPPORTED（有可复查支持）、OPEN（证据不足或当前条件未落实）或 REFUTED（直接反证）。
注明理由及证据编号，使用该候选引用的 P 编号，或用 REVIEW 指代本次查新原文。仅 OPEN 可用空证据列表。
证据不足不等于被推翻。每个候选写出最小补证动作与改变结论的条件。
diagnostics 按 Skill 逐项给出依据。score 使用字符串 0、1、2 或 未知，方案轮 scope 填设计、实测或证明。
按本轮投入目标评判设计。方案轮在 evidence 说明哪些尚未实测。branches 写支持、推翻、结果不确定时各做什么。
程序由 checks 生成结论。全部 SUPPORTED 才可 KEEP。有 REFUTED 则 REJECT，其他为 REVISE。
诊断不求和。关键判断依据不足用 OPEN。问题轮的 A1、A2、B、C、D 逐项与同名 checks 核对，
部分支持或未知时保留 OPEN，持久性和个人适配单列风险。暂时缺少资源先缩小范围，不据此否决问题。
方案轮审查设计本身是否匹配、有洞察、可证伪、有公平基线和区分性对照。关键设计不明时用 OPEN。
给出最佳 KEEP 的编号，若没有则填 NONE。reason、risk、action 分别写给用户的理由、最大不确定性和足以改判的最小测试，各不超过 20 字。""",
)
SCHEMAS = (
    {"seeds": [{"id": "S1", "finding": "论文贡献及原文位置，或不可读原因"}],
     "queries": [{"id": "R1", "target": "会议或期刊缩写", "route": "conference/journal", "entry": "实际检索页面 URL",
                  "query": "检索式与时间范围", "date": "YYYY-MM-DD", "status": "hit/empty/blocked",
                  "note": "筛选依据或受阻原因"}], "uncovered": "未覆盖范围",
     "sources": [{"id": "P1", "title": "题名", "origin": "来源编号或渠道", "venue": "发表处及类别",
                  "year": "年份", "identifier": "DOI 或其他稳定标识", "url": "原文 URL", "location": "章节或表号",
                  "claim": "原文支持的结论", "limit": "适用边界"}]},
    {"ideas": [{"id": "Q1", "label": "方向简称", "question": "科研问题", "papers": ["P1", "P2"],
                "verification": "逐篇复核及差异", "hypothesis": "假设", "confounder": "替代解释",
                "baseline": "基线与数据", "metric": "指标", "falsifier": "证伪条件",
                "plan": "最低成本验证与资源估计"}]},
    {"reviews": [{"id": "Q1", "query": "查新检索式与日期", "next_test": "最小补证动作与改变结论的条件",
                  "url": "最接近的论文 URL", "location": "原文位置", "objection": "最强反证",
                  "rationale": "判定依据与补证要求"}],
     "recommend": "Q1 或 NONE", "reason": "推荐理由", "risk": "主要不确定性", "action": "最低成本的改判测试"},
)

CRITERIA = {
    "problem": {
        "reality": "现象是否在明确的真实或代表性负载中出现，是否排除了测量伪差？",
        "impact": "影响谁、出现频率和损失多大，解决后能改变什么决策？",
        "knowledge": "科研意义是什么？正反结果分别能修正哪个假设、解释或保证？",
        "gap": "最强已有工作在相同条件下仍未回答什么？结论相反时差异来自哪里？",
        "testability": "能否取得数据、基线和观测手段，区分主要解释，失败是否也能回答问题？",
        "resources": "小验证和主研究分别需要什么资源，现有条件能否支撑下一步？",
    },
    "idea": {
        "mechanism": "方案是否作用于已定位的瓶颈，成立的必要条件和可观察预测是什么？",
        "advantage": "相比最强基线和最简单替代方案，独特增量是什么？",
        "headroom": "扣除必要开销后是否仍可能达标？对理论主张，前提、保证与适用范围是否成立？",
        "resources": "数据、实现、显存、时间和费用是否支持最小验证，估计依据是什么？",
        "discrimination": "对照、消融、重复测量与停止条件能否区分真实机制、噪声和替代解释？",
    },
}
DETAILS = {
    "problem": {"impact": "工作负载、受影响对象、频率和损失的证据或缺口",
                "knowledge": "正反结果分别改变什么领域认识",
                "gap": "最接近工作已经回答和仍未回答的部分", "access": "数据、真值和测量可得性"},
    "idea": {"cause": "根因证据和仍待验证的解释", "insight": "洞察与设计依据", "method": "具体干预方法",
             "prediction": "机制和竞争解释对同一干预的不同预测", "boundary": "在哪些条件下会失效",
             "delta": "相对强基线及简单替代的区别",
             "headroom": "收益上界、额外成本及假设依据", "resources": "最小资源需求与可得性",
             "threshold": "最小有意义净收益与质量约束及其依据", "control": "公平对照、消融和重复测量"},
}
STAGE_TASK = {
    "problem": "提出 1 至 3 个独立于具体方法的科研问题。先验证问题是否存在、重要、未解且可回答。补证时回应原争议。",
    "idea": "针对 inputs.json 的 problem 原样复制 question 和 metric，给出 1 至 3 个不同方法。拒绝的方法可替换，保留原问题。先设计最便宜、最可能推翻方案的测试。"
}


def schema(step, stage):
    if step == 0:
        return SCHEMAS[0]
    if step == 1:
        return {"ideas": [{**SCHEMAS[1]["ideas"][0], **DETAILS[stage]}]}
    checks = {k: {"state": "SUPPORTED/OPEN/REFUTED", "basis": "说明证据如何支持结论或缺什么",
                  "refs": ["P1"]} for k in CRITERIA[stage]}
    diagnosis = {"score": "0/1/2/未知", "basis": "一句具体理由或证据缺口"}
    review = {**SCHEMAS[2]["reviews"][0], "checks": checks,
              "branches": {"support": "支持时的行动", "fail": "推翻时的行动", "uncertain": "不确定时如何补证"}}
    if stage == "idea":
        diagnosis["scope"] = "设计/实测/证明"
        review.update(potential="是否值得小试及依据", evidence="证据充分度与未验证假设",
                      readiness="论文就绪度及最大缺口")
    review["diagnostics"] = {k: diagnosis.copy() for k in DIAGNOSTICS[stage]}
    return {**SCHEMAS[2], "reviews": [review]}


def verdict(review):
    states = {check["state"] for check in review["checks"].values()}
    if "REFUTED" in states:
        return "REJECT"
    return "KEEP" if states == {"SUPPORTED"} else "REVISE"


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
        require(isinstance(value, list) and (value or field in ("seeds", "refs")), f"{field} 应为有效清单")
        for v in value:
            check_shape(v, template[0], field)
    else:
        require(isinstance(value, str) and value.strip() and value == value.strip()
                and (field in ("id", "papers", "refs") or value != template)
                and value.casefold() not in {"todo", "tbd", "待核验", "..."}
                and (value != "未知" or field == "score"),
                f"{field} 缺失或仍为占位内容")
        if field in ("url", "entry"):
            link = urlsplit(value)
            require(link.scheme in ("https", "http") and link.hostname and (field == "entry" or link.path.strip("/"))
                    and not re.search(r"\s", value), f"请核对 {field} 链接")


def index(rows):
    result = {row["id"]: row for row in rows}
    require(len(rows) == len(result), "编号重复")
    return result


def work_id(identifier):
    value = unquote(identifier).strip().casefold()
    value = re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", value)
    value = re.sub(r"^(?:https?://arxiv\.org/(?:abs|pdf)/|arxiv:\s*)", "", value)
    return re.sub(r"^(\d{4}\.\d{4,5})(?:v\d+)?(?:\.pdf)?$", r"\1", value).rstrip("/")


def audit_search(data):
    queries = index(data["queries"])
    seeds = set(index(data["seeds"]))
    used = {p["origin"] for p in data["sources"]}
    require(used <= (seeds | set(queries) | {"citation", "prior", "preprint"}), "出现未登记的文献来源")
    routes = {"conference": set(), "journal": set()}
    for ref, q in queries.items():
        require(re.fullmatch(r"R[1-9]\d*", ref), "检索编号应为 R1、R2 等")
        require(q["status"] in {"hit", "empty", "blocked"}, "检索状态无效")
        require((ref in used) == (q["status"] == "hit"), "检索命中与收录论文不对应")
        require(date.fromisoformat(q["date"]) <= date.today(), "检索日期不能晚于今天")
        target = q["target"]
        route = q["route"]
        require(route in routes, "请注明会议或期刊路线")
        if target in CONFERENCES + JOURNALS:
            require(route == ("conference" if target in CONFERENCES else "journal"), "请核对独立检索路线")
        if q["status"] == "blocked":
            continue
        host = urlsplit(q["entry"]).hostname.lower()
        portal = next((domain for domain in PORTALS if host == domain or host.endswith("." + domain)), None)
        routes[route].add(portal or host.removeprefix("www."))
    require(all(routes.values()) and len(set.union(*routes.values())) >= 2,
            "会议和期刊须各完成独立检索，并使用两个不同入口。访问受阻不能计为零命中")
    require(used & queries.keys(), "需纳入至少一篇独立检索发现的论文")
    ids = set()
    for p in data["sources"]:
        require(p["year"].isascii() and p["year"].isdigit() and 1900 <= int(p["year"]) <= date.today().year,
                "请填写真实发表年份")
        uid = work_id(p["identifier"])
        require(uid and uid not in ids, "缺失或重复的论文标识")
        ids.add(uid)


def check_diagnostics(stage, review):
    scores = review["diagnostics"]
    require(scores.keys() == DIAGNOSTICS[stage].keys(), "Skill 诊断维度不符")
    for item in scores.values():
        require(item["score"] in ("0", "1", "2", "未知"), "Skill 诊断分无效")
        if stage == "idea":
            require(item["scope"] in ("设计", "实测", "证明"), "请区分设计、实测和证明")
    # A score alone never decides the verdict. Reject internally inconsistent assessments.
    if stage == "problem":
        for name in ("impact", "knowledge", "gap", "testability", "resources"):
            state = review["checks"][name]["state"]
            score = scores[name]["score"]
            require(state == "OPEN" or (state == "SUPPORTED" and score == "2")
                    or (state == "REFUTED" and score == "0"), f"{name} 诊断与证据状态矛盾")
    else:
        for name, gate in (("match", "mechanism"), ("insight", "advantage"),
                           ("prediction", "discrimination"), ("baseline", "advantage"),
                           ("alternatives", "discrimination")):
            if scores[name]["score"] in ("0", "未知"):
                require(review["checks"][gate]["state"] != "SUPPORTED",
                        f"{name} 不成立或未明确却支持 {gate}，请核对")


def validate(step, data, inputs, previous):
    stage = inputs.get("stage", "problem")
    require(isinstance(data, dict) and data.get("skill") == SKILLS[stage], "Skill 缺失或与本轮版本不符")
    check_shape(data, schema(step, stage))
    if step == 0:
        require(set(index(data["seeds"])) == set(index(inputs["seeds"])), "种子清单不一致")
        audit_search(data)
        papers = index(data["sources"])
        require(len(papers) >= 2 and all(re.fullmatch(r"P[1-9]\d*", i) for i in papers),
                "至少两篇原始文献且编号须为 P1、P2 等")
        for field in ("url", "title"):
            require(len({key(p[field]) for p in papers.values()}) == len(papers), f"重复 {field}")
    elif step == 1:
        papers = index(previous[0]["sources"])
        ideas = index(data["ideas"])
        require(1 <= len(ideas) <= 3 and all(re.fullmatch("Q[123]", i) for i in ideas), "问题编号应为 Q1 至 Q3")
        def identity(entry):
            return key(entry["question"]), key(entry["method"]) if stage == "idea" else ""

        # Older combined verdicts cannot tell us which of the two was rejected.
        seen = {identity(entry) for entry in inputs["history"]
                if entry.get("stage") == stage and entry["verdict"] == "REJECT"}
        for item in ideas.values():
            refs = set(item["papers"])
            require(len(refs) >= 2 and refs <= papers.keys(), "至少关联两篇不同且已登记的文献")
            require(any(papers[i]["origin"].startswith("R") for i in refs), "每个问题须有独立检索的文献依据")
            if stage == "idea":
                require(item["question"] == inputs["problem"]["question"], "方案必须对应用户选定的问题")
                require(item["metric"] == inputs["problem"]["metric"], "不得更改选定问题的指标")
                require(key(item["method"]), "方法不能为空")
            require(key(item["question"]) and identity(item) not in seen, "同阶段候选重复或曾被拒绝")
            seen.add(identity(item))
            require(len(item["label"]) <= 15 and item["label"].isprintable(), "方向简称限 15 字")
    else:
        reviews = index(data["reviews"])
        candidates = index(previous[1]["ideas"])
        require(reviews.keys() == candidates.keys(), "缺失或多余的评审")
        for i, review in reviews.items():
            require(review["checks"].keys() == CRITERIA[stage].keys(), "评审维度不符")
            check_diagnostics(stage, review)
            for check in review["checks"].values():
                require(check["state"] in ("SUPPORTED", "OPEN", "REFUTED"), "未知判定")
                require(check["state"] == "OPEN" or check["refs"], "支持或否决须附证据")
                require(set(check["refs"]) <= set(candidates[i]["papers"]) | {"REVIEW"}, "评审引用无法追溯")
            require(review.get("verdict", verdict(review)) == verdict(review), "评审结论与分项证据矛盾")
        keep = {i for i, r in reviews.items() if verdict(r) == "KEEP"}
        require(data["recommend"] in (keep or {"NONE"}), "推荐结果必须符合评审结论")
        require(all(len(data[f]) <= 20 and data[f].isprintable() for f in ("reason", "risk", "action")),
                "理由、风险和改判测试各限 20 字单行")
