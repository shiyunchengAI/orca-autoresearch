"""离线检验。所有 Orca 进程、论文和结果都是测试替身。"""

import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import run
from protocol import CRITERIA, DIAGNOSTICS, SKILLS, validate


def sample(stage="problem"):
    details = ({"impact": "扫描浪费存储带宽", "knowledge": "区分计算与传输瓶颈", "gap": "混合负载缺少对照", "access": "公开查询轨迹"}
               if stage == "problem" else
               {"method": "先过滤再读取", "cause": "无效行过多", "insight": "命中信息可提前获得",
                "prediction": "固定缓存时收益随无效行比例升高", "boundary": "全量命中时失效", "delta": "省去无效加载", "headroom": "少读一半再扣索引开销",
                "resources": "单机离线回放", "threshold": "维持召回率且节省一成 IO", "control": "禁用过滤并重复回放"})
    checks = {k: {"state": "SUPPORTED", "basis": "模拟证据", "refs": ["P1"]} for k in CRITERIA[stage]}
    diagnostic = {k: {"score": "2", "basis": "模拟理由 " + k} for k in DIAGNOSTICS[stage]}
    analysis = {"diagnostics": diagnostic, "branches": {"support": "加样本", "fail": "回查模型", "uncertain": "查方差"}}
    if stage == "idea":
        analysis.update(potential="可小试", evidence="仅有设计", readiness="未就绪")
        for item in diagnostic.values():
            item["scope"] = "设计"
    return [
        {"skill": SKILLS[stage], "seeds": [{"id": "S1", "finding": "第 2 页有基线"}],
         "queries": [{"id": "R1", "route": "conference", "target": "VLDB", "entry": "https://vldb.org/test",
                      "date": "2025-01-01", "query": "test 2024", "status": "hit", "note": "测试命中"},
                     {"id": "R2", "route": "journal", "target": "VLDBJ", "entry": "https://link.springer.com/test",
                      "date": "2025-01-01", "query": "test 2023", "status": "hit", "note": "测试期刊"}],
         "uncovered": "未覆盖流数据", "sources": [
             {"id": f"P{i}", "title": f"Test {i}", "claim": "test", "limit": "partial",
              "origin": f"R{i}", "venue": "fixture", "year": "2023", "identifier": f"10.0000/test{i}",
              "location": "§2", "url": f"https://example.org/{i}"} for i in (1, 2)]},
        {"skill": SKILLS[stage], "ideas": [{**details, "id": "Q1", "label": "索引", "question": "是否节省 IO？", "papers": ["P1", "P2"],
                    "verification": "测试论据", "hypothesis": "减少 IO", "confounder": "热缓存",
                    "baseline": "scan", "metric": "IO", "falsifier": "未减少", "plan": "固定缓存"}]},
        {"skill": SKILLS[stage], "reviews": [{**analysis, "id": "Q1", "checks": checks, "next_test": "更换数据回放", "query": "test 2026",
                      "location": "§3", "url": "https://example.org/3", "objection": "小样本",
                      "rationale": "可补证"}], "recommend": "Q1", "reason": "可验证", "risk": "偏差",
         "action": "先查最优计划上界"}]


class Flow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.papers = self.root / "文献 目录"
        self.papers.mkdir()
        self.pdf = self.papers / "数据.pdf"
        self.pdf.write_bytes(b"fixture")
        (self.papers / "论文副本.pdf").write_bytes(b"fixture")
        self.prior = self.root / "第一轮.md"
        self.prior.write_text("history", encoding="utf-8")
        self.starts = []
        self.done = True
        self.unknown = False
        self.wrong = False
        mocks = [patch.object(run, "HOME", self.root / "data"),
                 patch.object(run, "PAPERS", self.papers),
                 patch.object(run.platform, "system", return_value="Darwin"),
                 patch.object(run, "git", side_effect=lambda *args: "" if args[0] == "status" else run.BRANCH),
                 patch.object(run.subprocess, "run", side_effect=self.fake)]
        for m in mocks:
            m.start()
            self.addCleanup(m.stop)

    def fake(self, argv, **kwargs):
        self.assertEqual(argv[-3:], ["--environment", "local", "--json"])
        self.assertNotIn("--on", argv)
        cmd = argv[2]
        n = len(self.starts)
        if cmd == "current":
            result = {"worktree": {"hostId": "local", "path": str(run.ROOT), "id": "root"}}
        elif cmd == "installed":
            result = {"agents": [{"id": r} for r in run.ROLES]}
        elif cmd == "run-current":
            result = {"runId": None}
        elif cmd == "run-create":
            result = {"runId": "run-1"}
        elif cmd == "worker-start":
            self.assertEqual(argv[argv.index("--worktree") + 1], "new-child")
            role = argv[argv.index("--agent") + 1]
            self.assertEqual(role, run.ROLES[n % 3])
            if n:
                self.assertEqual(json.loads(argv[argv.index("--deps") + 1]), [f"T{n}"])
            spec = Path(argv[argv.index("--spec-file") + 1]).read_text(encoding="utf-8")
            self.assertIn(role + ".json", spec)
            stage = run.current()["stage"]
            self.assertIn(run.skill_text(stage), spec)
            self.assertNotIn(run.skill_text("idea" if stage == "problem" else "problem"), spec)
            self.assertIn(SKILLS[stage]["sha256"], spec)
            self.starts.append(role)
            if self.unknown:
                raise subprocess.TimeoutExpired(argv, 180)
            result = {"taskId": f"T{n+1}", "dispatchId": f"D{n+1}", "agent": role,
                      "runId": "run-1", "state": "ready"}
        elif cmd == "worker-show":
            result = {"dispatchId": f"D{n}", "taskId": f"T{n}", "runId": "run-1",
                      "workspace": "root" if self.wrong else f"W{n}",
                      "state": "succeeded" if self.done else "ready"}
        elif cmd == "task-list":
            result = {"tasks": [{"id": f"T{n}", "status": "completed" if self.done else "dispatched"}]}
        else:
            self.fail(cmd)
        return subprocess.CompletedProcess(argv, 0, json.dumps({"ok": True, "result": result}), "")

    def call(self, *args):
        with patch.object(sys, "argv", ["run.py", *args]), redirect_stdout(io.StringIO()):
            run.main()

    def choose(self, *args):
        with patch("builtins.input", return_value="YES"), patch.object(sys.stdin, "isatty", return_value=True):
            self.call("choose", *args)

    def submit(self, step, data=None):
        d = run.folder(run.current())
        run.write(d / (run.ROLES[step] + ".json"), data or sample(run.current()["stage"])[step])
        self.call("next")

    def test_pilot_decision_and_proposal(self):
        self.call("start", "--prior", str(self.prior))
        first = run.folder(run.current())
        inputs = run.read(first / "inputs.json")
        self.assertEqual(inputs["prior"][0]["path"], str(self.prior))
        self.assertEqual(len(inputs["seeds"]), 1)
        for i in range(3):
            self.submit(i)
        self.call("next")
        self.assertEqual(self.starts, list(run.ROLES))
        self.assertEqual(run.current()["phase"], "decision")
        self.assertIn("先查最优计划上界", run.summary(run.current()))
        self.assertLessEqual(len(run.summary(run.current())), 150)
        report = (first / "report.md").read_text(encoding="utf-8")
        for evidence in ("D3", "Q1", "小样本", "https://example.org/2", "数据.pdf"):
            self.assertIn(evidence, report)
        with patch.object(sys.stdin, "isatty", return_value=False), self.assertRaises(ValueError):
            self.call("choose", "expand")
        with self.assertRaises(ValueError):
            self.choose("select", "Q1")
        self.choose("focus", "Q1")
        self.assertEqual(len(self.starts), 3)
        self.call("next")
        for i in range(3):
            self.submit(i)
        self.choose("select", "Q1")
        state = run.current()
        self.assertEqual(state["phase"], "closed")
        proposal = run.read(run.folder(state) / "proposal.json")
        self.assertEqual(proposal["problem"]["stage"], "problem")
        self.assertEqual(proposal["idea"]["stage"], "idea")
        self.assertEqual(proposal["status"], "proposed_for_pilot")
        self.assertEqual(proposal["problem_evidence"], sample()[0])
        for stage in ("problem", "idea"):
            self.assertEqual(proposal[stage]["skill"], SKILLS[stage])
            self.assertEqual(set(proposal[stage]["diagnostics"]), set(DIAGNOSTICS[stage]))
        self.assertIn(SKILLS["problem"]["name"], report)
        self.assertIn("科研意义", report)
        self.assertIn("未就绪", (run.folder(state) / "report.md").read_text(encoding="utf-8"))
        self.assertEqual(self.pdf.read_bytes(), b"fixture")
        self.assertEqual(run.read(first / "decision.json")["choice"], "focus")
        self.assertEqual(len(set(j["workspace"] for j in state["jobs"])), 6)

    def test_missing_or_changed_skill_stops_before_run(self):
        with patch.object(run, "SKILL_DIR", self.root):
            with self.assertRaisesRegex(ValueError, "Skill"):
                self.call("start")
            for stage, expected in SKILLS.items():
                path = self.root / expected["name"] / "SKILL.md"
                path.parent.mkdir()
                path.write_text("wrong version")
                with self.assertRaisesRegex(ValueError, "Skill"):
                    run.skill_text(stage)
        self.assertFalse(run.current())
        self.assertFalse(self.starts)

    def test_each_handoff_matches_stage_and_skill(self):
        self.call("start")
        for i in range(3):
            data = sample()[i]
            for bad in (None, dict(SKILLS["problem"], sha256="deadbeef"), SKILLS["idea"]):
                data["skill"] = bad
                with self.assertRaisesRegex(ValueError, "Skill"):
                    self.submit(i, data)
                self.assertEqual(len(self.starts), i + 1)
            self.submit(i)

    def test_skill_diagnostics_required_and_noncompensating(self):
        for stage in ("problem", "idea"):
            a, b, c = sample(stage)
            row = c["reviews"][0]
            diag = row["diagnostics"]
            self.assertEqual(len(diag), 7 if stage == "problem" else 10)
            first = next(iter(diag))
            one = diag.pop(first)
            with self.assertRaises(ValueError):
                validate(2, c, {"stage": stage}, [a, b])
            diag[first] = one
            for bad in ("3", "0"):
                one["score"] = bad
                with self.assertRaises(ValueError):
                    validate(2, c, {"stage": stage}, [a, b])
            one["score"] = "2"
            del row["branches"]["uncertain"]
            with self.assertRaises(ValueError):
                validate(2, c, {"stage": stage}, [a, b])

    def test_scientific_gap_distinct_from_real_world_impact(self):
        self.call("start")
        self.submit(0)
        self.submit(1)
        review = sample()[2]
        row = review["reviews"][0]
        row["checks"]["knowledge"].update(state="OPEN", refs=[])
        row["diagnostics"]["knowledge"]["score"] = "未知"
        row["diagnostics"]["fit"]["score"] = "未知"
        review["recommend"] = "NONE"
        self.submit(2, review)
        self.assertEqual(run.current()["history"][-1]["verdict"], "REVISE")
        self.choose("focus", "Q1")
        self.assertEqual(run.current()["stage"], "problem")

    def test_idea_cannot_move_goalposts_or_bypass_design_review(self):
        self.call("start")
        for step in range(3):
            self.submit(step)
        self.choose("focus", "Q1")
        self.call("next")
        self.submit(0)
        _, ideas, review = sample("idea")
        ideas["ideas"][0]["metric"] = "吞吐量"
        with self.assertRaisesRegex(ValueError, "指标"):
            self.submit(1, ideas)
        self.submit(1)
        row = review["reviews"][0]
        row["diagnostics"]["alternatives"]["score"] = "未知"
        with self.assertRaisesRegex(ValueError, "discrimination"):
            self.submit(2, review)
        row["checks"]["discrimination"].update(state="OPEN", refs=[])
        review["recommend"] = "NONE"
        self.submit(2, review)
        with self.assertRaisesRegex(ValueError, "分别通过"):
            self.choose("select", "Q1")
        self.assertEqual(run.current()["problem"]["verdict"], "KEEP")

    def test_personal_unknowns_do_not_disprove_problem(self):
        papers, ideas, review = sample()
        row = review["reviews"][0]
        row["diagnostics"]["fit"]["score"] = "未知"
        row["diagnostics"]["durability"]["score"] = "1"
        validate(2, review, {"stage": "problem"}, [papers, ideas])
        self.assertEqual(run.verdict(row), "KEEP")

    def test_timeout_never_resubmits(self):
        self.unknown = True
        with self.assertRaises(subprocess.TimeoutExpired):
            self.call("start")
        self.call("next")
        with self.assertRaises(ValueError):
            self.call("start")
        self.assertEqual(len(self.starts), 1)
        self.assertEqual(run.current()["phase"], "pending")

    def test_no_pdfs_required(self):
        self.call("start", "--no-seeds")
        d = run.folder(run.current())
        self.assertEqual(run.read(d / "inputs.json")["seeds"], [])
        evidence = sample()[0]
        evidence["seeds"] = []
        self.submit(0, evidence)
        self.submit(1)
        self.submit(2)
        report = (d / "report.md").read_text(encoding="utf-8")
        self.assertIn("发现途径 R1", report)
        self.assertIn("VLDBJ", report)
        self.choose("expand")
        self.assertEqual(run.read(run.folder(run.current()) / "inputs.json")["seeds"], [])

    def test_independent_search_and_provenance(self):
        seeds = {"seeds": [{"id": "S1"}]}
        for changes in ({"status": "blocked"}, {"target": "ICDE"}, {"entry": "https://www.vldb.org/other"}):
            evidence = sample()[0]
            evidence["queries"][1].update(changes)
            if "status" in changes:
                evidence["sources"][1]["origin"] = "S1"
            with self.subTest(changes=changes), self.assertRaisesRegex(ValueError, "独立检索"):
                validate(0, evidence, seeds, [])
        evidence = sample()[0]
        evidence["queries"][1]["status"] = "empty"
        evidence["sources"][1]["origin"] = "S1"
        validate(0, evidence, seeds, [])
        evidence["sources"][1]["origin"] = "R99"
        with self.assertRaisesRegex(ValueError, "未登记"):
            validate(0, evidence, seeds, [])
        evidence["sources"][1].update(origin="S1", identifier="https://doi.org/10.0000/TEST1")
        with self.assertRaisesRegex(ValueError, "重复"):
            validate(0, evidence, seeds, [])

    def test_unrelated_search_cannot_support_seed_only_hypothesis(self):
        evidence, ideas, _ = sample()
        evidence["queries"][1]["status"] = "empty"
        evidence["sources"][1]["origin"] = "S1"
        evidence["sources"].append(dict(evidence["sources"][1], id="P3", origin="citation",
                                       identifier="10.0000/test3", title="Test 3", url="https://example.org/3"))
        validate(0, evidence, {"seeds": evidence["seeds"]}, [])
        ideas["ideas"][0]["papers"] = ["P2", "P3"]
        with self.assertRaisesRegex(ValueError, "独立检索"):
            validate(1, ideas, {"history": []}, [evidence])

    def test_restore_receipt_after_interrupted_write(self):
        with patch.object(run, "bind", side_effect=OSError("interrupt")), self.assertRaises(OSError):
            self.call("start")
        self.call("recover")
        self.assertEqual(run.current()["jobs"][0]["dispatchId"], "D1")
        self.assertEqual(self.starts, ["antigravity"])

    def test_failed_validation_preserves_phase(self):
        self.call("start")
        data = sample()[0]
        data["sources"][1]["title"] = data["sources"][0]["title"]
        with self.assertRaisesRegex(ValueError, "重复"):
            self.submit(0, data)
        self.assertEqual(run.current()["phase"], "waiting")
        self.assertEqual(len(self.starts), 1)
        self.submit(0)
        self.assertEqual(len(self.starts), 2)

    def test_no_worker_on_linux(self):
        with patch.object(run.platform, "system", return_value="Linux"):
            self.call("plan")
            with self.assertRaisesRegex(ValueError, "Mac"):
                self.call("start")
            run.subprocess.run.assert_not_called()

    def test_wrong_workspace_unsettled_and_changed_evidence(self):
        self.call("start")
        self.done = False
        with self.assertRaisesRegex(ValueError, "未验收"):
            self.submit(0)
        self.done, self.wrong = True, True
        with self.assertRaisesRegex(ValueError, "独立工作树"):
            self.call("next")
        self.wrong = False
        self.call("next")
        (run.folder(run.current()) / "antigravity.json").write_text("{}")
        with self.assertRaisesRegex(ValueError, "已验收文件"):
            self.submit(1)
        self.assertEqual(self.starts, ["antigravity", "codex"])

    def test_reject_remembered(self):
        self.call("start")
        self.submit(0)
        self.submit(1)
        review = sample()[2]
        review["reviews"][0]["checks"]["gap"]["state"] = "REFUTED"
        review["reviews"][0]["diagnostics"]["gap"]["score"] = "0"
        review["recommend"] = "NONE"
        self.submit(2, review)
        with self.assertRaises(ValueError):
            self.choose("focus", "Q1")
        self.choose("expand")
        self.call("next")
        evidence = sample()[0]
        evidence["seeds"] = []
        self.submit(0, evidence)
        with self.assertRaisesRegex(ValueError, "曾被拒绝"):
            self.submit(1)
        self.assertEqual(len(self.starts), 5)

    def test_open_problem_stays_in_problem_review(self):
        self.call("start")
        self.submit(0)
        self.submit(1)
        review = sample()[2]
        review["reviews"][0]["checks"]["testability"].update(state="OPEN", refs=[])
        with self.assertRaisesRegex(ValueError, "推荐"):
            self.submit(2, review)
        review["recommend"] = "NONE"
        self.submit(2, review)
        self.assertEqual(run.current()["history"][-1]["verdict"], "REVISE")
        self.choose("focus", "Q1")
        self.assertEqual(run.current()["stage"], "problem")

    def test_rejected_method_does_not_reject_problem(self):
        self.call("start")
        for i in range(3):
            self.submit(i)
        self.choose("focus", "Q1")
        self.call("next")
        self.submit(0)
        self.submit(1)
        review = sample("idea")[2]
        review["reviews"][0]["checks"]["headroom"]["state"] = "REFUTED"
        review["recommend"] = "NONE"
        self.submit(2, review)
        with self.assertRaisesRegex(ValueError, "分别通过"):
            self.choose("select", "Q1")
        self.choose("focus", "Q1")
        self.call("next")
        self.submit(0)
        with self.assertRaisesRegex(ValueError, "曾被拒绝"):
            self.submit(1)
        replacement = sample("idea")[1]
        replacement["ideas"][0]["method"] = "批量合并相邻读取"
        self.submit(1, replacement)
        self.submit(2)
        self.assertEqual([r["verdict"] for r in run.current()["history"]], ["KEEP", "REJECT", "KEEP"])
        self.choose("select", "Q1")
        self.assertEqual(run.current()["phase"], "closed")

    def test_open_venues_and_invalid_evidence(self):
        papers, ideas, review = sample()
        papers["queries"][0].update(target="ACL", entry="https://aclanthology.org/events/acl-2025/")
        validate(0, papers, {"seeds": papers["seeds"]}, [])
        check = review["reviews"][0]["checks"]["impact"]
        for bad in ([], ["P999"]):
            check["refs"] = bad
            with self.assertRaises(ValueError):
                validate(2, review, {}, [papers, ideas])
        check["refs"] = ["P1"]
        check["state"] = "OPEN"
        review["reviews"][0]["verdict"] = "KEEP"
        with self.assertRaisesRegex(ValueError, "矛盾"):
            validate(2, review, {}, [papers, ideas])

    def test_unknown_evidence_and_missing_review(self):
        a, b, c = sample()
        b["ideas"][0]["papers"] = ["P1", "P99"]
        with self.assertRaisesRegex(ValueError, "文献"):
            validate(1, b, {"history": []}, [a])
        c["reviews"][0]["id"] = "Q2"
        with self.assertRaisesRegex(ValueError, "评审"):
            validate(2, c, {}, [a, b])


if __name__ == "__main__":
    unittest.main()
