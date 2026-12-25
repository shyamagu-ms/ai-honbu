import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock


SOURCE = Path(__file__).resolve().parents[1]
STAFF = ("member-a", "member-b", "member-c")


class OrganizationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="ai-honbu-test-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        for directory in ("templates", "scripts"):
            shutil.copytree(SOURCE / directory, self.root / directory)
        shutil.copytree(SOURCE / ".github" / "skills", self.root / ".github" / "skills")
        agents = self.root / ".github" / "agents"
        agents.mkdir()
        head = SOURCE / ".github" / "agents" / "honbucho.agent.md"
        header, body = head.read_text(encoding="utf-8").split("\n---\n", 1)
        header = "\n".join(line for line in header.splitlines() if not line.startswith("model:"))
        (agents / head.name).write_text(header + "\n---\n" + body, encoding="utf-8")
        shutil.copy2(SOURCE / "AGENTS.md", self.root / "AGENTS.md")
        (self.root / "honbu").mkdir()
        (self.root / "honbu" / "mission.md").write_text(
            "# 本部ミッション\n\n- 状態: 未確定\n\n## ミッション\n", encoding="utf-8"
        )
        for relative, value in (
            (Path("honbu") / "registry.json", {"departments": {}}),
            (Path("honbu") / "policy.json", {"max_tasks_per_run": 10, "max_proxy_runs": 3, "max_members_per_department": 10}),
            (Path("model-map.json"), {"defaults": {"bucho": "auto", "additional": "auto"}, "agents": {"honbucho": "auto"}}),
        ):
            (self.root / relative).write_text(json.dumps(value, ensure_ascii=False) + "\n", encoding="utf-8")

    def run_org(self, *args, succeeds=True):
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        result = subprocess.run(
            [sys.executable, str(self.root / "scripts" / "org.py"), *args],
            cwd=self.root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=env,
            check=False,
        )
        if succeeds:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        return result

    def confirm_honbu(self, mission="社長の判断を支援する。"):
        (self.root / "honbu" / "mission.md").write_text(
            f"# 本部ミッション\n\n- 状態: 確定\n\n## ミッション\n\n{mission}\n",
            encoding="utf-8",
        )

    def create_department(self):
        return self.run_org(
            "create-department",
            "--id",
            "research",
            "--name",
            "調査部",
            "--mission",
            "本部の判断に必要な情報を調査する。",
        )

    def make_plan(self):
        (self.root / "departments" / "research" / "plan.md").write_text(
            "# 計画\n\n- 状態: 作成済み\n\n## マイルストーン\n\n"
            "### M1: 情報を集める | 状態: 進行中\n\n"
            "- [ ] T1: 情報収集 | 担当: 調査 | 完了条件: 根拠を示す | 依存: なし\n",
            encoding="utf-8",
        )

    def add_role(self, succeeds=True, role="analysis", *extra):
        return self.run_org(
            "add-role",
            "--department",
            "research",
            "--id",
            role,
            "--name",
            "分析",
            "--purpose",
            "調査結果を分析する。",
            *extra,
            succeeds=succeeds,
        )

    def staff(self):
        for role in STAFF:
            self.add_role(True, role)

    def read_json(self, relative):
        return json.loads((self.root / relative).read_text(encoding="utf-8"))

    def test_fixture_is_independent_of_operational_state(self):
        self.confirm_honbu()
        self.create_department()
        self.run_org("set-model", "honbucho", "gpt-6.1-sol")
        models = self.read_json("model-map.json")
        models["defaults"] = {"bucho": "claude-opus-5.5", "additional": "gpt-6.1-sol"}
        (self.root / "model-map.json").write_text(json.dumps(models), encoding="utf-8")
        (self.root / "honbu" / "policy.json").write_text(
            '{"max_tasks_per_run": 10, "max_proxy_runs": 0, "max_members_per_department": 1}\n',
            encoding="utf-8",
        )
        (self.root / "honbu" / ".org.lock").write_text("稼働中", encoding="utf-8")
        before = {path: path.read_bytes() for path in self.root.rglob("*") if path.is_file()}
        suite = unittest.TestSuite(OrganizationTests(name) for name in (
            "test_headquarters_mission_must_be_confirmed_and_nonempty",
            "test_department_creation_builds_only_head_and_unstarted_plan",
            "test_member_cap_requires_approval",
        ))
        result = unittest.TestResult()
        with mock.patch(f"{__name__}.SOURCE", self.root):
            suite.run(result)
        self.assertTrue(result.wasSuccessful(), result.errors + result.failures)
        self.assertEqual(before, {path: path.read_bytes() for path in self.root.rglob("*") if path.is_file()})

    def test_headquarters_mission_must_be_confirmed_and_nonempty(self):
        self.run_org("check-models")
        self.run_org("check", succeeds=False)
        result = self.run_org(
            "create-department", "--id", "research", "--name", "調査部", "--mission", "調べる。", succeeds=False
        )
        self.assertIn("状態", result.stderr)
        self.assertFalse((self.root / "departments" / "research").exists())
        self.confirm_honbu("<!-- 未記入 -->")
        self.assertIn("空", self.run_org("check", succeeds=False).stderr)
        self.confirm_honbu()
        self.run_org("check")

    def test_department_creation_builds_only_head_and_unstarted_plan(self):
        self.confirm_honbu()
        self.create_department()
        registry = self.read_json(Path("honbu") / "registry.json")
        models = self.read_json("model-map.json")
        department = registry["departments"]["research"]
        self.assertEqual(department["name"], "調査部")
        self.assertEqual(department["head"], "research-bucho")
        self.assertEqual(department["members"], {})
        expected_agents = {"honbucho", "research-bucho"}
        self.assertEqual(set(models["agents"]), expected_agents)
        for agent in expected_agents:
            profile = (self.root / ".github" / "agents" / f"{agent}.agent.md").read_text(encoding="utf-8")
            self.assertNotIn("\nmodel:", profile)
        self.assertIn("本部の判断に必要な情報を調査する。", (self.root / "departments" / "research" / "mission.md").read_text(encoding="utf-8"))
        for folder in ("daily", "tasks", "retros", "outputs"):
            self.assertTrue((self.root / "departments" / "research" / folder).is_dir())
        self.assertTrue((self.root / "departments" / "research" / "knowledge" / "manuals").is_dir())
        self.make_plan()
        self.add_role()
        member = (self.root / ".github" / "agents" / "research-buin-analysis.agent.md").read_text(encoding="utf-8")
        self.assertIn("`departments\\research\\knowledge\\index.md` で関連する知財を確認", member)
        self.assertIn("参照した知財IDごとに、役に立ったか", member)
        self.assertIn("部長に報告して停止", member)
        self.assertIn("同じタスクへの明示的な修正依頼だけ再開", member)
        self.assertIn("引き継ぎ後は書き込まず", member)
        self.assertTrue((self.root / "honbu" / "decisions" / "department-research.md").is_file())
        self.run_org("check", "--department", "research")

    def test_role_creation_requires_plan_and_writes_report(self):
        self.confirm_honbu()
        self.create_department()
        self.add_role(succeeds=False)
        self.assertFalse((self.root / ".github" / "agents" / "research-buin-analysis.agent.md").exists())
        self.make_plan()
        self.run_org("check", "--department", "research", "--require-plan")
        self.add_role()
        registry = self.read_json(Path("honbu") / "registry.json")
        models = self.read_json("model-map.json")
        self.assertEqual(registry["departments"]["research"]["members"]["analysis"]["agent"], "research-buin-analysis")
        self.assertEqual(models["agents"]["research-buin-analysis"], "auto")
        self.assertTrue((self.root / "honbu" / "requests" / "role-research-analysis.md").is_file())
        self.assertIn("事前承認は不要", (self.root / "honbu" / "requests" / "role-research-analysis.md").read_text(encoding="utf-8"))
        self.add_role(succeeds=False)
        self.add_role(True, "review-a", "--model", "claude-sonnet-5.5")
        self.assertEqual(self.read_json("model-map.json")["agents"]["research-buin-review-a"], "claude-sonnet-5.5")
        self.assertIn("- モデル: claude-sonnet-5.5", (self.root / "honbu" / "requests" / "role-research-review-a.md").read_text(encoding="utf-8"))
        self.add_role(False, "invalid", "--model", "invalid model")

    def test_member_cap_requires_approval(self):
        self.confirm_honbu()
        self.create_department()
        self.make_plan()
        for index in range(10):
            self.add_role(True, f"extra-{index}")
        self.assertIn("本部長の承認", self.add_role(False, "extra-over").stderr)
        self.assertFalse((self.root / ".github" / "agents" / "research-buin-extra-over.agent.md").exists())
        approval = self.root / "honbu" / "decisions" / "member-limit-research.md"
        approval.parent.mkdir(parents=True, exist_ok=True)
        approval.write_text("# 部員上限\n\n- 状態: 未対応\n- 上限: 11名\n", encoding="utf-8")
        self.add_role(False, "extra-over")
        approval.write_text("# 部員上限\n\n- 状態: 承認\n- 上限: 11名\n", encoding="utf-8")
        self.add_role(True, "extra-over")
        self.add_role(False, "extra-over-2")

    def test_organization_chart_requires_mission_and_handles_no_departments(self):
        self.run_org("org-chart", succeeds=False)
        chart = self.root / "honbu" / "organization.md"
        self.assertFalse(chart.exists())
        self.confirm_honbu()
        self.run_org("org-chart")
        content = chart.read_text(encoding="utf-8")
        self.assertIn("登録済みの部署はありません", content)
        self.assertIn('president["社長（人間）"] --> headquarters["本部長<br/>honbucho"]', content)
        self.assertNotIn("headquarters --> department", content)

    def test_department_creation_generates_organization_chart_and_directory(self):
        self.confirm_honbu()
        self.create_department()
        content = (self.root / "honbu" / "organization.md").read_text(encoding="utf-8")
        self.assertIn('headquarters --> department0["調査部<br/>部長: research-bucho"]', content)
        self.assertIn("../departments/research/mission.md", content)
        self.assertIn("../departments/research/knowledge/index.md", content)
        self.assertIn("部員はまだいません", content)
        self.assertIn("| `research-bucho` | `auto` |", content)
        self.assertIn("honbu\\model-guide.md", content)
        self.assertIn("他部の計画・知財を直接更新しない", content)

    def test_chart_tracks_multiple_departments_and_additional_roles(self):
        self.confirm_honbu()
        self.create_department()
        self.run_org("create-department", "--id", "engineering", "--name", "開発部", "--mission", "実装を担当する。")
        self.make_plan()
        self.add_role()
        chart = self.root / "honbu" / "organization.md"
        content = chart.read_text(encoding="utf-8")
        self.assertIn('headquarters --> department0["開発部<br/>部長: engineering-bucho"]', content)
        self.assertIn('headquarters --> department1["調査部<br/>部長: research-bucho"]', content)
        self.assertIn("research-buin-analysis", content)
        self.assertIn("調査結果を分析する。", content)
        self.assertIn("| `research-buin-analysis` | `auto` |", content)
        self.assertIn("engineering-bucho", content)
        before = chart.read_bytes()
        self.run_org("org-chart")
        self.assertEqual(chart.read_bytes(), before)
        self.add_role(succeeds=False)
        self.assertEqual(chart.read_bytes(), before)

    def test_chart_escapes_names_and_does_not_change_on_invalid_config(self):
        self.confirm_honbu()
        self.run_org(
            "create-department", "--id", "quality", "--name", '品質 | "調査" <部>', "--mission", "品質を調べる。"
        )
        chart = self.root / "honbu" / "organization.md"
        content = chart.read_text(encoding="utf-8")
        self.assertIn('品質 | &quot;調査&quot; &lt;部&gt;', content)
        self.assertIn('品質 &#124; &quot;調査&quot; &lt;部&gt;', content)
        before = chart.read_bytes()
        models = self.read_json("model-map.json")
        models["agents"]["quality-bucho"] = "gpt-6.1-sol"
        (self.root / "model-map.json").write_text(json.dumps(models), encoding="utf-8")
        self.run_org("org-chart", succeeds=False)
        self.assertEqual(chart.read_bytes(), before)

    def test_mission_and_plan_gates_cannot_be_bypassed_by_status_alone(self):
        self.confirm_honbu()
        self.create_department()
        self.make_plan()
        mission_path = self.root / "departments" / "research" / "mission.md"
        mission = mission_path.read_text(encoding="utf-8")
        mission_path.write_text("# 部のミッション\n- 状態: 確定\n\n## ミッション\n<!-- 空 -->\n", encoding="utf-8")
        self.run_org("check", "--department", "research", succeeds=False)
        self.add_role(succeeds=False)
        mission_path.write_text(mission, encoding="utf-8")
        plan = self.root / "departments" / "research" / "plan.md"
        plan.write_text("# 計画\n- 状態: 作成済み\n\n## マイルストーン\n### M1: 調査\n", encoding="utf-8")
        self.run_org("check", "--department", "research", "--require-plan", succeeds=False)
        self.confirm_honbu("<!-- 空 -->")
        self.run_org("check", "--department", "research", succeeds=False)

    def test_department_head_can_complete_milestone_and_proceed_without_human_approval(self):
        self.confirm_honbu()
        self.create_department()
        self.make_plan()
        plan = self.root / "departments" / "research" / "plan.md"
        content = plan.read_text(encoding="utf-8").replace("[ ] T1", "[x] T1")
        plan.write_text(content, encoding="utf-8")
        result = self.run_org("check", "--department", "research", "--require-plan", succeeds=False)
        self.assertIn("部長が完了条件を確認", result.stderr)
        content = content.replace("状態: 進行中", "状態: 完了")
        content += "\n### M2: 資料を作る | 状態: 未着手\n\n- [ ] T2: 資料作成 | 担当: ドキュメント\n"
        plan.write_text(content, encoding="utf-8")
        self.run_org("check", "--department", "research", "--require-plan")
        self.add_role()

    def test_unresolved_decision_blocks_only_dependent_tasks(self):
        self.confirm_honbu()
        self.create_department()
        self.make_plan()
        self.staff()
        plan = self.root / "departments" / "research" / "plan.md"
        content = plan.read_text(encoding="utf-8").replace("[ ] T1", "[x] T1").replace("状態: 進行中", "状態: 確認待ち")
        content += (
            "- [ ] T2: 追加調査 | 依存: なし\n\n"
            "### M2: 資料作成 | 状態: 未着手\n\n"
            "- [ ] T3: 資料作成 | 依存: T1\n"
            "- [ ] T4: 資料整理 | 依存: なし\n"
            "- [ ] T7: 資料検査 | 依存: T3\n\n"
            "### M3: 資料公開 | 状態: 未着手\n\n"
            "- [ ] T5: 資料公開 | 依存: T4\n"
            "- [ ] T8: 検査結果の公開 | 依存: T7\n\n"
            "### M4: 独立した作業 | 状態: 未着手\n\n"
            "- [ ] T6: 別件の調査 | 依存: なし\n\n"
            "## 判断待ち・変更履歴\n\n- 判断事項: 部門間の担当調整 | 判断者: 本部長 | 影響範囲: M1\n"
        )
        plan.write_text(content, encoding="utf-8")
        self.run_org("check", "--department", "research", "--require-plan")
        for task in ("T2", "T3", "T7", "T8"):
            with self.subTest(task=task):
                result = self.run_org("check", "--department", "research", "--task", task, succeeds=False)
                self.assertIn("未解決の判断", result.stderr)
        for task in ("T4", "T6"):
            self.run_org("check", "--department", "research", "--task", task)
        result = self.run_org("check", "--department", "research", "--task", "T5", succeeds=False)
        self.assertIn("依存タスクが未完了です: T4", result.stderr)
        plan.write_text(content.replace("[ ] T4", "[x] T4"), encoding="utf-8")
        self.run_org("check", "--department", "research", "--task", "T5")
        self.add_role()
        content = content.replace("状態: 確認待ち", "状態: 完了").replace("[ ] T2", "[x] T2")
        content += "- 解決結果: 本部長が担当を裁定した。\n"
        plan.write_text(content, encoding="utf-8")
        self.run_org("check", "--department", "research", "--task", "T3")
        result = self.run_org("check", "--department", "research", "--task", "T5", succeeds=False)
        self.assertIn("依存タスクが未完了です: T4", result.stderr)

    def test_task_check_requires_known_dependencies(self):
        self.confirm_honbu()
        self.create_department()
        self.make_plan()
        self.staff()
        plan = self.root / "departments" / "research" / "plan.md"
        content = plan.read_text(encoding="utf-8")
        for dependency, message in (("", "依存欄"), (" | 依存: T99", "依存先が計画にありません")):
            with self.subTest(dependency=dependency):
                plan.write_text(
                    content.replace("状態: 進行中", "状態: 確認待ち")
                    + f"\n### M2: 別件 | 状態: 未着手\n\n- [ ] T2: 資料作成{dependency}\n",
                    encoding="utf-8",
                )
                self.run_org("check", "--department", "research", "--require-plan")
                result = self.run_org("check", "--department", "research", "--task", "T2", succeeds=False)
                self.assertIn(message, result.stderr)

    def test_completed_and_legacy_accepted_statuses_require_all_tasks_done(self):
        self.confirm_honbu()
        self.create_department()
        self.make_plan()
        plan = self.root / "departments" / "research" / "plan.md"
        original = plan.read_text(encoding="utf-8")
        for state in ("完了", "承認済み"):
            with self.subTest(state=state):
                content = original.replace("状態: 進行中", f"状態: {state}")
                plan.write_text(content, encoding="utf-8")
                self.assertIn("未完了", self.run_org("check", "--department", "research", "--require-plan", succeeds=False).stderr)
                plan.write_text(content.replace("[ ] T1", "[X] T1"), encoding="utf-8")
                self.run_org("check", "--department", "research", "--require-plan")

    def test_reopening_resets_completed_tasks_and_preserves_dependency_gates(self):
        self.confirm_honbu()
        self.create_department()
        plan = self.root / "departments" / "research" / "plan.md"
        completed = (
            "# 計画\n\n- 状態: 作成済み\n\n## マイルストーン\n\n"
            "### M1: 調査 | 状態: 完了\n\n- [x] T1: 調査 | 依存: なし\n\n"
            "### M2: 資料 | 状態: 完了\n\n"
            "- [x] T2: 作成 | 依存: T1\n- [x] T3: 検査 | 依存: T2\n"
        )
        plan.write_text(completed, encoding="utf-8")
        self.assertIn("完了済み", self.run_org("check", "--department", "research", "--task", "T1", succeeds=False).stderr)
        unchecked = completed.replace("[x]", "[ ]")
        plan.write_text(unchecked, encoding="utf-8")
        self.assertIn("未完了タスク", self.run_org("check", "--department", "research", "--task", "T1", succeeds=False).stderr)
        reopened = unchecked.replace("状態: 完了", "状態: 進行中")
        plan.write_text(reopened, encoding="utf-8")
        self.run_org("check", "--department", "research", "--task", "T1")
        for task, dependency in (("T2", "T1"), ("T3", "T2")):
            with self.subTest(task=task):
                result = self.run_org("check", "--department", "research", "--task", task, succeeds=False)
                self.assertIn(f"依存タスクが未完了です: {dependency}", result.stderr)

    def test_generated_head_accepts_work_within_one_milestone(self):
        self.confirm_honbu()
        self.create_department()
        profile = (self.root / ".github" / "agents" / "research-bucho.agent.md").read_text(encoding="utf-8")
        self.assertIn("ラン内のタスクの受入は自分で判断", profile)
        self.assertIn("担当は1マイルストーンに限る", profile)
        self.assertIn("計画準備だけの依頼では実行しない", profile)
        self.assertIn("次のマイルストーンは実行しない", profile)
        self.assertIn("`dept-run` に従い", profile)
        self.assertIn("`process-improve`", profile)
        self.assertIn("`AGENTS.md` に従う", profile)
        self.assertNotIn("人間", profile)

    def test_generated_head_delegates_production_and_cannot_silently_substitute(self):
        self.confirm_honbu()
        self.create_department()
        profile = (self.root / ".github" / "agents" / "research-bucho.agent.md").read_text(encoding="utf-8")
        for rule in (
            "制作・修正は部員に委任し、代行しない",
            "閲覧・検査で問題を見つけたら担当部員に返す",
            "`buin-create` で増員するか、`escalate` で本部長に相談する",
        ):
            with self.subTest(rule=rule):
                self.assertIn(rule, profile)

    def test_model_changes_sync_profiles_and_preserve_crlf(self):
        profile = self.root / ".github" / "agents" / "honbucho.agent.md"
        original = profile.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
        profile.write_bytes(original)
        self.run_org("set-model", "honbucho", "gpt-6.1-sol")
        expected = original.replace(b"\r\n---\r\n", b'\r\nmodel: "gpt-6.1-sol"\r\n---\r\n', 1)
        self.assertEqual(profile.read_bytes(), expected)
        self.assertEqual(self.read_json("model-map.json")["agents"]["honbucho"], "gpt-6.1-sol")
        model_path = self.root / "model-map.json"
        models = self.read_json("model-map.json")
        models["agents"]["honbucho"] = "claude-sonnet-5"
        model_path.write_text(json.dumps(models, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        self.run_org("check-models", succeeds=False)
        self.run_org("sync-models")
        self.run_org("check-models")
        self.assertEqual(
            profile.read_bytes(), original.replace(b"\r\n---\r\n", b'\r\nmodel: "claude-sonnet-5"\r\n---\r\n', 1)
        )
        self.run_org("set-model", "honbucho", "auto")
        self.assertEqual(profile.read_bytes(), original)
        self.run_org("set-model", "unknown", "auto", succeeds=False)
        self.run_org("set-model", "honbucho", "invalid model", succeeds=False)

    def test_created_agents_use_defaults_or_explicit_models(self):
        self.confirm_honbu()
        model_path = self.root / "model-map.json"
        models = self.read_json("model-map.json")
        models["defaults"]["bucho"] = "claude-opus-5.5"
        models["defaults"]["additional"] = "gpt-6.1-sol"
        models["defaults"]["research"] = "claude-haiku-4.5"
        model_path.write_text(json.dumps(models, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        self.create_department()
        self.run_org("create-department", "--id", "engineering", "--name", "開発部", "--mission", "作る。", "--model", "mai-code-2")
        self.make_plan()
        self.add_role()
        models = self.read_json("model-map.json")
        self.assertEqual(models["agents"]["research-bucho"], "claude-opus-5.5")
        self.assertEqual(models["agents"]["engineering-bucho"], "mai-code-2")
        self.assertEqual(models["agents"]["research-buin-analysis"], "gpt-6.1-sol")
        self.run_org("set-model", "research-buin-analysis", "gpt-6-luna")
        self.assertIn("| `research-buin-analysis` | `gpt-6-luna` |", (self.root / "honbu" / "organization.md").read_text(encoding="utf-8"))
        self.run_org("check-models")

    def test_collision_never_overwrites_existing_file_or_changes_registry(self):
        self.confirm_honbu()
        existing = self.root / ".github" / "agents" / "research-bucho.agent.md"
        existing.write_text("既存の内容", encoding="utf-8")
        old_registry = (self.root / "honbu" / "registry.json").read_bytes()
        old_models = (self.root / "model-map.json").read_bytes()
        self.run_org(
            "create-department", "--id", "research", "--name", "調査部", "--mission", "調べる。", succeeds=False
        )
        self.assertEqual(existing.read_text(encoding="utf-8"), "既存の内容")
        self.assertEqual((self.root / "honbu" / "registry.json").read_bytes(), old_registry)
        self.assertEqual((self.root / "model-map.json").read_bytes(), old_models)
        self.assertFalse((self.root / "departments" / "research").exists())

    def test_partial_update_is_rolled_back(self):
        path = self.root / "scripts" / "org.py"
        spec = importlib.util.spec_from_file_location("test_org_impl", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        created = self.root / "departments" / "research" / "new.md"
        first = self.root / "honbu" / "policy.json"
        second = self.root / "model-map.json"
        first_before, second_before = first.read_bytes(), second.read_bytes()
        original_replace = module.replace_bytes

        def fail_second(target, content):
            if target == second:
                raise OSError("simulated failure")
            original_replace(target, content)

        with mock.patch.object(module, "replace_bytes", side_effect=fail_second):
            with self.assertRaisesRegex(module.OrgError, "変更を取り消しました"):
                module.apply_changes(
                    {
                        created: (None, b"new file"),
                        first: (first_before, b"new policy"),
                        second: (second_before, b"new model map"),
                    }
                )
        self.assertFalse(created.exists())
        self.assertFalse(created.parent.exists())
        self.assertEqual(first.read_bytes(), first_before)
        self.assertEqual(second.read_bytes(), second_before)

    def test_invalid_ids_models_policy_and_locks_fail_without_fallback(self):
        self.confirm_honbu()
        for invalid in ("../outside", "con", "Upper", "two--hyphens"):
            with self.subTest(invalid=invalid):
                self.run_org(
                    "create-department", "--id", invalid, "--name", "部", "--mission", "目的", succeeds=False
                )
        lock = self.root / "honbu" / ".org.lock"
        lock.write_text("別の処理", encoding="utf-8")
        self.run_org(
            "create-department", "--id", "research", "--name", "調査部", "--mission", "調べる。", succeeds=False
        )
        self.assertEqual(lock.read_text(encoding="utf-8"), "別の処理")
        lock.unlink()
        self.create_department()
        (self.root / "honbu" / "policy.json").write_text('{"max_tasks_per_run": 0}\n', encoding="utf-8")
        self.assertIn("正の整数", self.run_org("check", "--department", "research", succeeds=False).stderr)
        (self.root / "honbu" / "policy.json").write_text('{"max_tasks_per_run": 10, "max_proxy_runs": -1}\n', encoding="utf-8")
        self.assertIn("max_proxy_runs", self.run_org("check", succeeds=False).stderr)

    def test_name_and_purpose_are_quoted_in_agent_frontmatter(self):
        self.confirm_honbu()
        self.run_org(
            "create-department", "--id", "quality", "--name", '品質: "調査"部', "--mission", "品質を調べる。"
        )
        profile = (self.root / ".github" / "agents" / "quality-bucho.agent.md").read_text(encoding="utf-8")
        description = next(line.removeprefix("description: ") for line in profile.splitlines() if line.startswith("description: "))
        self.assertIn('品質: "調査"部', json.loads(description))
        self.run_org("check-models")

    def test_external_department_creation_and_restrictions(self):
        self.confirm_honbu()
        self.run_org(
            "create-department",
            "--id",
            "rust-apps",
            "--name",
            "Rustアプリ開発部",
            "--mission",
            "既存リポジトリでWindowsアプリを開発する。",
            "--external-path",
            r"C:\Dev\rust-sample-dev",
            "--project-id",
            "4b16d973-9390-4bdc-aab9-ea299e60a6f6",
        )
        self.run_org(
            "create-department",
            "--id",
            "isolated-apps",
            "--name",
            "隔離検証部",
            "--mission",
            "worktreeで外部リポジトリを検証する。",
            "--external-path",
            r"C:\Dev\isolated-repo",
            "--workspace-type",
            "worktree",
            "--model",
            "gpt-6.1-sol",
        )
        registry = self.read_json(Path("honbu") / "registry.json")
        rust_dept = registry["departments"]["rust-apps"]
        self.assertEqual(rust_dept["members"], {})
        self.assertEqual(
            rust_dept["external"],
            {
                "path": r"C:\Dev\rust-sample-dev",
                "workspace_type": "branch",
                "project_id": "4b16d973-9390-4bdc-aab9-ea299e60a6f6",
            },
        )
        self.assertEqual(registry["departments"]["isolated-apps"]["external"]["workspace_type"], "worktree")
        self.assertNotIn("project_id", registry["departments"]["isolated-apps"]["external"])

        profile = (self.root / ".github" / "agents" / "rust-apps-bucho.agent.md").read_text(encoding="utf-8")
        self.assertIn(r"C:\Dev\rust-sample-dev", profile)
        self.assertIn("workspace_type: `branch`", profile)
        self.assertIn("answer_session_input", profile)
        self.assertIn("`escalate`", profile)
        self.assertIn("`process-improve`", profile)

        chart = (self.root / "honbu" / "organization.md").read_text(encoding="utf-8")
        self.assertIn("Rustアプリ開発部（外部組織）", chart)
        self.assertIn(r"C:\Dev\rust-sample-dev", chart)
        self.assertIn("4b16d973-9390-4bdc-aab9-ea299e60a6f6", chart)
        self.assertIn("worktree", chart)

        decision = (self.root / "honbu" / "decisions" / "department-rust-apps.md").read_text(encoding="utf-8")
        self.assertIn("- 種別: 外部組織", decision)
        self.assertIn(r"- 外部パス: C:\Dev\rust-sample-dev", decision)

        (self.root / "departments" / "rust-apps" / "plan.md").write_text(
            "# 計画\n\n- 状態: 作成済み\n\n## マイルストーン\n\n"
            "### M1: 試作 | 状態: 進行中\n\n"
            "- [ ] T1: 外部実行 | 担当: 外部オーケストレーター | 完了条件: ビルド成功 | 依存: なし\n",
            encoding="utf-8",
        )
        self.run_org("check", "--department", "rust-apps", "--require-plan")
        self.run_org("check", "--department", "rust-apps", "--task", "T1")
        self.run_org("set-model", "rust-apps-bucho", "claude-sonnet-5.5")
        self.run_org("check-models")

        denied = self.run_org(
            "add-role",
            "--department",
            "rust-apps",
            "--id",
            "dev",
            "--name",
            "開発",
            "--purpose",
            "実装する。",
            succeeds=False,
        )
        self.assertIn("外部組織部門", denied.stderr)
        self.assertFalse((self.root / ".github" / "agents" / "rust-apps-buin-dev.agent.md").exists())

    def test_external_department_validation_errors(self):
        self.confirm_honbu()
        self.run_org(
            "create-department",
            "--id",
            "bad-rel",
            "--name",
            "相対パス部",
            "--mission",
            "失敗する。",
            "--external-path",
            r"relative\path",
            succeeds=False,
        )
        self.run_org(
            "create-department",
            "--id",
            "bad-ws",
            "--name",
            "引数不足部",
            "--mission",
            "失敗する。",
            "--workspace-type",
            "worktree",
            succeeds=False,
        )
        self.run_org(
            "create-department",
            "--id",
            "rust-apps",
            "--name",
            "Rustアプリ開発部",
            "--mission",
            "開発する。",
            "--external-path",
            r"C:\Dev\rust-sample-dev",
        )
        registry_path = self.root / "honbu" / "registry.json"
        original = registry_path.read_text(encoding="utf-8")

        for mutated, expected_msg in (
            ({"path": r"C:\Dev\rust-sample-dev", "workspace_type": "invalid"}, "branch, worktree"),
            ({"path": r"C:\Dev\rust-sample-dev", "workspace_type": "branch", "unknown": "x"}, "不明な項目"),
        ):
            with self.subTest(mutated=mutated):
                data = json.loads(original)
                data["departments"]["rust-apps"]["external"] = mutated
                registry_path.write_text(json.dumps(data, ensure_ascii=False) + "\n", encoding="utf-8")
                res = self.run_org("check", succeeds=False)
                self.assertIn(expected_msg, res.stderr)

        data = json.loads(original)
        data["departments"]["rust-apps"]["members"]["dev"] = {
            "name": "開発",
            "purpose": "実装",
            "agent": "rust-apps-buin-dev",
        }
        registry_path.write_text(json.dumps(data, ensure_ascii=False) + "\n", encoding="utf-8")
        res = self.run_org("check", succeeds=False)
        self.assertIn("部員を持てません", res.stderr)

    @unittest.skipUnless(os.environ.get("AI_HONBU_LIVE_SMOKE") == "1", "Copilot CLIを使う任意の起動確認")
    def test_copilot_loads_generated_department_agents(self):
        executable = shutil.which("copilot")
        self.assertIsNotNone(executable, "Copilot CLIが見つかりません。")
        self.confirm_honbu()
        self.create_department()
        self.make_plan()
        self.add_role(True, "research")
        for agent, role in (("research-bucho", "部長"), ("research-buin-research", "分析")):
            with self.subTest(agent=agent):
                result = subprocess.run(
                    [
                        executable,
                        "--trust-folder",
                        "--agent",
                        agent,
                        "--model",
                        "auto",
                        "--available-tools",
                        "view",
                        "--no-ask-user",
                        "--silent",
                        "-p",
                        "ファイルを変更せず、あなたの所属する部と役割だけを一文で答えてください。",
                    ],
                    cwd=self.root,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    timeout=180,
                    check=False,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertNotIn("Custom agent", result.stderr)
                self.assertIn("調査", result.stdout)
                self.assertIn(role, result.stdout)

    @unittest.skipUnless(os.environ.get("AI_HONBU_LIVE_SMOKE") == "1", "Copilot CLIを使う任意の委任確認")
    def test_copilot_delegates_to_generated_member(self):
        executable = shutil.which("copilot")
        self.assertIsNotNone(executable, "Copilot CLIが見つかりません。")
        self.confirm_honbu()
        member_model = os.environ.get("AI_HONBU_TEST_MODEL", "auto")
        self.create_department()
        self.make_plan()
        self.add_role(True, "research", "--model", member_model)
        self.staff()
        result = subprocess.run(
            [
                executable,
                "--trust-folder",
                "--agent",
                "research-bucho",
                "--model",
                "auto",
                "--no-ask-user",
                "--allow-tool",
                "shell(python)",
                "--deny-tool",
                "write",
                "--output-format",
                "json",
                "-p",
                "読み取り専用の診断です。必要な確認後、research-buin-researchを"
                "サブエージェントとして1回呼び、所属と役割だけを報告させてください。"
                "モデルはモデルマップに従い、可能なら呼び出し時に明示してください。"
                "ファイルの変更や外部サービスへのアクセスは行わないでください。",
            ],
            cwd=self.root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=180,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        events = [json.loads(line) for line in result.stdout.splitlines() if line.startswith("{")]
        starts = [
            event["data"] for event in events
            if event.get("type") == "subagent.started"
            and event.get("data", {}).get("agentName") == "research-buin-research"
        ]
        self.assertEqual(len(starts), 1, result.stdout[-16000:] + result.stderr)
        self.assertEqual(starts[0]["agentType"], "research-buin-research")
        if member_model == "auto":
            self.assertEqual(starts[0]["modelSelectionSource"], "session_inheritance")
        else:
            self.assertEqual(starts[0]["model"], member_model)
        completed = [
            event for event in events
            if event.get("type") == "subagent.completed"
            and event.get("data", {}).get("toolCallId") == starts[0]["toolCallId"]
        ]
        self.assertEqual(len(completed), 1, result.stdout[-16000:] + result.stderr)


class SkillFormatTests(unittest.TestCase):
    def test_shared_guidance_uses_president_and_preserves_permission_boundary(self):
        paths = [
            SOURCE / "AGENTS.md",
            SOURCE / "README.md",
            SOURCE / "honbu" / "mission.md",
            SOURCE / ".github" / "agents" / "honbucho.agent.md",
            SOURCE / "templates" / "agents" / "bucho.agent.md.tmpl",
            SOURCE / "templates" / "agents" / "external-bucho.agent.md.tmpl",
            *(SOURCE / ".github" / "skills").glob("*/SKILL.md"),
        ]
        for path in paths:
            with self.subTest(path=path.relative_to(SOURCE)):
                text = path.read_text(encoding="utf-8").replace("社長（人間）", "社長")
                self.assertNotIn("人間", text)
        common = (SOURCE / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("社長の許可・判断が必要な場合に限り社長に確認する", common)
        self.assertIn("次のランは社長の継続指示を受けてから始める", common)
        self.assertIn("本部長を通じて社長の承認を得てから本部長が反映する", common)
        run = (SOURCE / ".github" / "skills" / "dept-run" / "SKILL.md").read_text(encoding="utf-8")
        self.assertNotIn("承認を待たずに次のランへ進む", run)
        self.assertIn("依頼されたマイルストーンだけを実行", run)
        plan = (SOURCE / ".github" / "skills" / "dept-plan" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("自部の `departments\\<部ID>\\knowledge\\index.md`", plan)
        retro = (SOURCE / ".github" / "skills" / "buin-retro" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("参照された知財IDごとに", retro)
        self.assertIn("協働が有効なら本部長に提案", common)
        self.assertIn("判断・新規作業を伴わない事実照会は部長間で直接行い、自部に記録する", common)
        self.assertIn("他部への作業依頼・優先順位の調整は本部長を通す", common)
        self.assertIn("他部の部員への直接指示や、他部の計画・知財の直接更新はしない", common)
        self.assertIn("ラン記録に実行者と逸脱・是正を残す", common)

    def test_session_lifecycle_covers_resume_handoff_and_member_fallback(self):
        skills = SOURCE / ".github" / "skills"
        cases = {
            "honbu-dispatch": (
                "マイルストーンごとに部長の子セッションを新規作成",
                "保存・検査・停止の報告後に実行用を起動",
                "未完了の同じマイルストーンは同じ部長へ再開",
                "完了後の再オープンや次のマイルストーンは",
                "全部員の完了・停止と引き継ぎ保存を確認",
                "部長を新規起動する",
                "セッションの新設・交代では回数を戻さない",
                "安全に引き継げなければ社長に相談",
            ),
            "dept-run": (
                "別マイルストーンには進まない",
                "委任した全部員の完了・停止と成果保存",
                "同じ目的・完了条件の差し戻しは再オープン可",
                "間接依存を含む",
                "「再オープン: タスクID・理由」",
                "目的・範囲の追加は新しいマイルストーン",
                "再オープンも次のマイルストーンも新しい部長へ引き継ぐ",
                "直接依頼は継続合意も記録して社長に直接報告",
                "旧担当として共有ファイルを更新しない",
            ),
            "buin-dispatch": (
                "タスクごとに新規サブエージェント",
                "「子セッションの共通設定」でタスクごとに新規起動",
                "同じタスクの修正だけは担当へ返してよい",
                "別タスク・別マイルストーンでは再利用しない",
            ),
            "buin-create": ("同スキルの子セッション経路でタスクごとに新規起動",),
        }
        for skill, rules in cases.items():
            text = (skills / skill / "SKILL.md").read_text(encoding="utf-8")
            for rule in rules:
                with self.subTest(skill=skill, rule=rule):
                    self.assertIn(rule, text)

    def test_child_sessions_use_messages_without_idle_notifications(self):
        dispatch = (SOURCE / ".github" / "skills" / "honbu-dispatch" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("coordinate_with_creator: true", dispatch)
        self.assertIn("報告・相談はメッセージで受け", dispatch)
        self.assertNotIn("notify_on_idle", dispatch)

    def test_launch_and_stop_exceptions_are_bounded(self):
        skills = SOURCE / ".github" / "skills"
        cases = {
            "dept-plan": (
                "検査結果と参照先を依頼元へ報告して停止",
                "一括で依頼されたときは停止せず",
                "計画した新しい役割を `buin-create` で作る",
            ),
            "dept-run": (
                "一括で依頼されたときは止まらず続ける",
                "当該タスクがその指摘対応だけを目的とする場合",
                "独立した検証などの完了条件は省略しない",
            ),
            "honbu-dispatch": (
                "部長は常に `create_session` で子セッションとして起動",
                "指定の部員が `task` の呼び出し先にない場合だけ",
            ),
            "buin-dispatch": (
                "指定の部員が `task` の呼び出し先にない場合だけ",
                "子セッションで代用せず止め",
            ),
            "buin-create": (
                "計画準備で作ったときはここで終える",
                "サブエージェントとして呼べない間は、同スキルの子セッション経路",
            ),
        }
        for skill, rules in cases.items():
            text = (skills / skill / "SKILL.md").read_text(encoding="utf-8")
            for rule in rules:
                with self.subTest(skill=skill, rule=rule):
                    self.assertIn(rule, text)

    def test_review_and_acceptance_protect_existing_files(self):
        skills = SOURCE / ".github" / "skills"
        dispatch = (skills / "buin-dispatch" / "SKILL.md").read_text(encoding="utf-8")
        run = (skills / "dept-run" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("レビューは対象ファイルを変更せず、書き込む試験は一時コピーで", dispatch)
        self.assertIn("着手前の状態・作業後の差分", dispatch)
        self.assertIn("作業前後の差分と対象ファイルに想定外の変更・空ファイルがないか確認", run)

    def test_overview_uses_current_roles_and_has_readme_reference(self):
        path = SOURCE / "docs" / "images" / "ai-honbu-overview.svg"
        diagram = ET.parse(path).getroot()
        text = "".join(diagram.itertext())
        self.assertIn("社長（人間）", text)
        self.assertIn("制作は部員へ", text)
        namespace = "{http://www.w3.org/2000/svg}"
        head = diagram.find(f"{namespace}g[@id='department-head']")
        self.assertIsNotNone(head)
        self.assertIn("部員増員可能（本部長へ事後報告）", "".join(head.itertext()))
        members = diagram.find(f"{namespace}g[@id='member-cards']")
        self.assertIsNotNone(members)
        cards = members.findall(f"{namespace}g")
        self.assertEqual(len(cards), 5)
        self.assertEqual(cards[-1].attrib["id"], "additional-member")
        self.assertIn("＋追加人員", "".join(cards[-1].itertext()))
        self.assertIsNotNone(diagram.find(f"{namespace}path[@id='additional-member-flow']"))
        self.assertNotIn("マイルストーンで人間確認", text)
        self.assertIn("各部長に直接", text)
        self.assertIn("確認・相談も", text)
        self.assertNotIn("普段の仕事は", text)
        direct_flow = diagram.find("{http://www.w3.org/2000/svg}path[@id='president-to-departments']")
        self.assertIsNotNone(direct_flow)
        self.assertEqual(direct_flow.attrib["class"], "flow")
        readme = (SOURCE / "README.md").read_text(encoding="utf-8")
        self.assertIn("docs/images/ai-honbu-overview.svg", readme)
        self.assertIn("](docs/images/ai-honbu-overview.png)", readme)
        image = (SOURCE / "docs" / "images" / "ai-honbu-overview.png").read_bytes()
        self.assertEqual(image[:8], b"\x89PNG\r\n\x1a\n")
        self.assertGreater(int.from_bytes(image[16:20], "big"), 0)
        self.assertGreater(int.from_bytes(image[20:24], "big"), 0)

    def test_all_project_skills_have_matching_metadata(self):
        skills = SOURCE / ".github" / "skills"
        directories = [path for path in skills.iterdir() if path.is_dir()]
        self.assertEqual(len(directories), 13)
        for directory in directories:
            with self.subTest(skill=directory.name):
                content = (directory / "SKILL.md").read_text(encoding="utf-8")
                self.assertTrue(content.startswith("---\n"))
                self.assertIn(f"\nname: {directory.name}\n", content)
                self.assertIn("\ndescription: ", content)

    def test_org_script_uses_portable_filesystem_paths(self):
        script = (SOURCE / "scripts" / "org.py").read_text(encoding="utf-8")
        for forbidden in (
            r'r"agents\\',
            r'r"department\\',
            r'r"knowledge\\',
            '"agents\\\\',
            '"department\\\\',
            '"knowledge\\\\',
        ):
            self.assertNotIn(forbidden, script)


if __name__ == "__main__":
    unittest.main()
