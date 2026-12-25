#!/usr/bin/env python3
"""AI本部の部門・役割・モデル設定を管理する。"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
import tempfile
import uuid
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from string import Template


if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parents[1]
MODEL_PATH = ROOT / "model-map.json"
REGISTRY_PATH = ROOT / "honbu" / "registry.json"
ORGANIZATION_PATH = ROOT / "honbu" / "organization.md"
POLICY_PATH = ROOT / "honbu" / "policy.json"
AGENTS_DIR = ROOT / ".github" / "agents"
DEFAULT_KEYS = {"bucho", "additional"}
DEFAULT_MAX_MEMBERS = 10
EXTERNAL_WORKSPACE_TYPES = {"branch", "worktree"}
EXTERNAL_KEYS = {"path", "workspace_type", "project_id"}
SLUG_PATTERN = re.compile(r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$")
MODEL_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,127}$")
RESERVED_NAMES = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}


class OrgError(Exception):
    pass


def fail(message: str) -> None:
    raise OrgError(message)


def slug(value: str, label: str) -> str:
    if not isinstance(value, str) or len(value) > 40 or not SLUG_PATTERN.fullmatch(value):
        fail(f"{label}は英小文字で始まる40文字以内の英小文字・数字・ハイフンにしてください: {value}")
    if value in RESERVED_NAMES:
        fail(f"{label}にWindowsの予約名は使えません: {value}")
    return value


def single_line(value: str, label: str, limit: int = 1000) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        fail(f"{label}は1文字以上{limit}文字以内で指定してください。")
    if any(ord(char) < 32 or ord(char) == 127 for char in value):
        fail(f"{label}に改行や制御文字は使えません。")
    return value.strip()


def model_id(value: str, label: str) -> str:
    if not isinstance(value, str) or not MODEL_PATTERN.fullmatch(value):
        fail(f"{label}のモデルIDが不正です: {value!r}")
    return value


def external_path_value(value: str, label: str) -> str:
    cleaned = single_line(value, label, 1000)
    if not (Path(cleaned).is_absolute() or bool(re.match(r"^[A-Za-z]:[\\/]", cleaned))):
        fail(f"{label}は絶対パスで指定してください: {cleaned}")
    return cleaned


def external_workspace_type(value: str, label: str) -> str:
    if not isinstance(value, str) or value not in EXTERNAL_WORKSPACE_TYPES:
        allowed = ", ".join(sorted(EXTERNAL_WORKSPACE_TYPES))
        fail(f"{label}は {allowed} のいずれかを指定してください: {value!r}")
    return value


def validate_external(raw: object, department_id: str) -> dict | None:
    if raw is None:
        return None
    if not isinstance(raw, dict):
        fail(f"{department_id} の external 設定が不正です。")
    extra = sorted(set(raw) - EXTERNAL_KEYS)
    if extra:
        fail(f"{department_id} の external に不明な項目があります: {', '.join(extra)}")
    path = external_path_value(raw.get("path"), f"{department_id} の external.path")
    workspace_type = external_workspace_type(
        raw.get("workspace_type", "branch"), f"{department_id} の external.workspace_type"
    )
    result = {"path": path, "workspace_type": workspace_type}
    if "project_id" in raw and raw["project_id"] is not None:
        result["project_id"] = single_line(raw["project_id"], f"{department_id} の external.project_id", 120)
    return result


def json_bytes(value: object) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def read_json(path: Path) -> tuple[dict, bytes]:
    try:
        raw = path.read_bytes()
        value = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        fail(f"{path.relative_to(ROOT)} を読めません: {exc}")
    if not isinstance(value, dict):
        fail(f"{path.relative_to(ROOT)} はJSONオブジェクトにしてください。")
    return value, raw


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        fail(f"{path.relative_to(ROOT)} を読めません: {exc}")


def status_and_section(path: Path, expected_status: str, section: str) -> str:
    text = read_text(path)
    statuses = re.findall(r"(?m)^-[ \t]+状態:[ \t]*(.*?)[ \t]*$", text)
    if len(statuses) != 1 or statuses[0] != expected_status:
        fail(f"{path.relative_to(ROOT)} の状態が「{expected_status}」ではありません。")
    pattern = rf"(?ms)^##[ \t]+{re.escape(section)}[ \t]*\r?\n(.*?)(?=^##[ \t]+|\Z)"
    sections = re.findall(pattern, text)
    if len(sections) != 1:
        fail(f"{path.relative_to(ROOT)} に「## {section}」を1つ記入してください。")
    content = re.sub(r"<!--.*?-->", "", sections[0], flags=re.DOTALL).strip()
    if not content:
        fail(f"{path.relative_to(ROOT)} の「{section}」が空です。")
    return content


def require_honbu_mission() -> None:
    status_and_section(ROOT / "honbu" / "mission.md", "確定", "ミッション")


def require_policy() -> dict:
    policy, _ = read_json(POLICY_PATH)
    limit = policy.get("max_tasks_per_run")
    if type(limit) is not int or limit < 1:
        fail("honbu\\policy.json の max_tasks_per_run は正の整数にしてください。")
    proxy = policy.get("max_proxy_runs", 0)
    if type(proxy) is not int or proxy < 0:
        fail("honbu\\policy.json の max_proxy_runs は0以上の整数にしてください。")
    maximum = policy.get("max_members_per_department", DEFAULT_MAX_MEMBERS)
    if type(maximum) is not int or maximum < 1:
        fail("honbu\\policy.json の max_members_per_department は正の整数にしてください。")
    return {"max_members": maximum}


def require_department(department_id: str, registry: dict, require_plan: bool, task_id: str | None = None) -> None:
    slug(department_id, "部ID")
    if department_id not in registry["departments"]:
        fail(f"台帳に部がありません: {department_id}")
    department_dir = ROOT / "departments" / department_id
    status_and_section(department_dir / "mission.md", "確定", "ミッション")
    require_policy()
    if require_plan or task_id is not None:
        plan = status_and_section(department_dir / "plan.md", "作成済み", "マイルストーン")
        milestones = re.findall(r"(?ms)^###[ \t]+([^\n]+)\n(.*?)(?=^###[ \t]+|\Z)", plan)
        if not milestones:
            fail(f"departments\\{department_id}\\plan.md にマイルストーンとタスクを記入してください。")
        parsed = []
        for heading, content in milestones:
            state = re.search(r"(?:^|\|)[ \t]*状態:[ \t]*(未着手|進行中|確認待ち|完了|承認済み)[ \t]*(?:\||$)", heading)
            tasks = re.findall(r"(?m)^-[ \t]+\[([ xX])\][ \t]+(\S[^\n]*)", content)
            if not state or not tasks:
                fail(f"マイルストーンの状態とタスクを記入してください: {heading}")
            completed = state.group(1) in {"完了", "承認済み"}
            if all(mark.lower() == "x" for mark, _ in tasks) and not completed and state.group(1) != "確認待ち":
                fail(f"部長が完了条件を確認し、マイルストーンを「完了」にしてください: {heading}")
            if completed and any(mark == " " for mark, _ in tasks):
                fail(f"未完了タスクのあるマイルストーンは完了扱いにできません: {heading}")
            parsed.append((heading, state.group(1), tasks))
        if task_id is not None:
            require_runnable_task(parsed, task_id)


TASK_ID = r"[A-Za-z0-9][A-Za-z0-9_-]*"


def require_runnable_task(milestones: list[tuple[str, str, list[tuple[str, str]]]], task_id: str) -> None:
    tasks: dict[str, tuple[int, str, str]] = {}
    for index, (heading, _, lines) in enumerate(milestones):
        for mark, text in lines:
            match = re.match(rf"({TASK_ID}):", text)
            if not match:
                fail(f"タスクに「T1:」のようなIDを付けてください: {heading}")
            key = match.group(1)
            if key in tasks:
                fail(f"タスクIDが重複しています: {key}")
            tasks[key] = (index, mark, text)

    def dependencies(key: str) -> list[str]:
        fields = re.findall(r"\|[ \t]*依存:[ \t]*([^|]*)", tasks[key][2])
        if len(fields) == 1 and fields[0].strip() == "なし":
            return []
        if len(fields) != 1 or not re.fullmatch(rf"{TASK_ID}(?:[ \t]*,[ \t]*{TASK_ID})*", fields[0].strip()):
            fail(f"{key} の依存欄に「なし」またはカンマ区切りのタスクIDを記入してください。")
        ids = [part.strip() for part in fields[0].split(",")]
        for dependency in ids:
            if dependency == key:
                fail(f"{key} は自分自身に依存できません。")
            if dependency not in tasks:
                fail(f"{key} の依存先が計画にありません: {dependency}")
        return ids

    if task_id not in tasks:
        fail(f"タスクが計画にありません: {task_id}")
    index, mark, _ = tasks[task_id]
    if milestones[index][1] == "確認待ち":
        fail(f"未解決の判断があるため {task_id} は実行できません: {milestones[index][0]}")
    if mark != " ":
        fail(f"タスクは完了済みです: {task_id}")

    if any(state == "確認待ち" for _, state, _ in milestones):
        pending = [task_id]
        visited: set[str] = set()
        while pending:
            current = pending.pop()
            if current in visited:
                continue
            visited.add(current)
            heading, state, _ = milestones[tasks[current][0]]
            if state == "確認待ち":
                fail(f"{task_id} は未解決の判断があるマイルストーンに依存しています: {heading}")
            pending.extend(dependencies(current))

    for dependency in dependencies(task_id):
        if tasks[dependency][1] == " ":
            fail(f"{task_id} の依存タスクが未完了です: {dependency}")


def profile_parts(path: Path) -> tuple[bytes, str, str, bool, int, int]:
    try:
        raw = path.read_bytes()
        text = raw.decode("utf-8")
    except (OSError, UnicodeError) as exc:
        fail(f"{path.relative_to(ROOT)} を読めません: {exc}")
    frontmatter = re.match(r"\A---\r?\n(.*?)\r?\n---(?:\r?\n|\Z)", text, flags=re.DOTALL)
    if not frontmatter:
        fail(f"{path.relative_to(ROOT)} のフロントマターが不正です。")
    header = frontmatter.group(1)
    lines = re.findall(r"(?m)^model:[ \t]*([^\r\n]*?)[ \t]*\r?$", header)
    if len(lines) > 1:
        fail(f"{path.relative_to(ROOT)} の model が重複しています。")
    declared = bool(lines)
    if declared:
        raw_model = lines[0]
        if raw_model.startswith('"'):
            try:
                current_model = json.loads(raw_model)
            except json.JSONDecodeError as exc:
                fail(f"{path.relative_to(ROOT)} の model が不正です: {exc}")
        else:
            current_model = raw_model
    else:
        current_model = "auto"
    model_id(current_model, str(path.relative_to(ROOT)))
    return raw, text, current_model, declared, frontmatter.start(1), frontmatter.end(1)


def with_model(path: Path, new_model: str) -> tuple[bytes, bytes]:
    raw, text, _, declared, start, end = profile_parts(path)
    header = text[start:end]
    if new_model == "auto" and declared:
        line = re.search(r"(?m)^model:[ \t]*[^\r\n]*(?:\r?\n|\Z)", header)
        if line is None:
            fail(f"{path.relative_to(ROOT)} の model 行を更新できません。")
        line_start = line.start()
        if line.end() == len(header) and line_start:
            line_start -= 2 if header[line_start - 2:line_start] == "\r\n" else 1
        header = header[:line_start] + header[line.end():]
    elif new_model != "auto":
        replacement = "model: " + json.dumps(new_model, ensure_ascii=False)
        if declared:
            header = re.sub(r"(?m)^model:[ \t]*[^\r\n]*", lambda _: replacement, header)
        else:
            newline = "\r\n" if "\r\n" in text else "\n"
            header += newline + replacement
    return raw, (text[:start] + header + text[end:]).encode("utf-8")


def agent_path(agent: str) -> Path:
    return AGENTS_DIR / f"{agent}.agent.md"


def load_config(check_profiles: bool = True) -> tuple[dict, bytes, dict, bytes, set[str]]:
    registry, registry_raw = read_json(REGISTRY_PATH)
    models, models_raw = read_json(MODEL_PATH)
    departments = registry.get("departments")
    defaults = models.get("defaults")
    agents = models.get("agents")
    if not isinstance(departments, dict) or not isinstance(defaults, dict) or not isinstance(agents, dict):
        fail("台帳またはモデルマップの形式が不正です。")
    if not DEFAULT_KEYS.issubset(defaults):
        fail(f"model-map.json の defaults には次の項目が必要です: {', '.join(sorted(DEFAULT_KEYS))}")
    for key, value in defaults.items():
        model_id(value, f"defaults.{key}")

    expected = {"honbucho"}
    for department_id, department in departments.items():
        slug(department_id, "部ID")
        if not isinstance(department, dict):
            fail(f"部の台帳が不正です: {department_id}")
        single_line(department.get("name"), f"{department_id} の部名", 120)
        head = f"{department_id}-bucho"
        if department.get("head") != head or head in expected:
            fail(f"部長IDが不正または重複しています: {head}")
        expected.add(head)
        members = department.get("members")
        if not isinstance(members, dict):
            fail(f"{department_id} の部員の台帳が不正です。")
        external = validate_external(department.get("external"), department_id)
        if external is not None and members:
            fail(f"外部組織部門 {department_id} はAI本部側に部員を持てません。")
        for role_id, member in members.items():
            slug(role_id, "役割ID")
            if not isinstance(member, dict):
                fail(f"部員の台帳が不正です: {department_id}/{role_id}")
            single_line(member.get("name"), f"{role_id} の役割名", 120)
            single_line(member.get("purpose"), f"{role_id} の役割説明")
            agent = f"{department_id}-buin-{role_id}"
            if member.get("agent") != agent or agent in expected:
                fail(f"部員IDが不正または重複しています: {agent}")
            expected.add(agent)

    if set(agents) != expected:
        missing = sorted(expected - set(agents))
        extra = sorted(set(agents) - expected)
        fail(f"モデルマップと台帳が一致しません。未登録: {missing}、余分: {extra}")
    for agent in sorted(expected):
        mapped = model_id(agents[agent], f"agents.{agent}")
        path = agent_path(agent)
        _, _, current, declared, _, _ = profile_parts(path)
        if check_profiles and (current != mapped or (mapped == "auto" and declared)):
            fail(f"{agent} のモデルが一覧と異なります。python scripts\\org.py sync-models を実行してください。")
    return registry, registry_raw, models, models_raw, expected


@contextmanager
def locked():
    path = ROOT / "honbu" / ".org.lock"
    token = f"{os.getpid()} {uuid.uuid4()}\n"
    try:
        with path.open("x", encoding="utf-8", newline="\n") as file:
            file.write(token)
    except FileExistsError:
        fail("別の組織設定更新が進行中です。honbu\\.org.lock を確認してください。")
    try:
        yield
    finally:
        try:
            if path.read_text(encoding="utf-8") == token:
                path.unlink()
            else:
                print("警告: ロックの内容が変わったため削除しませんでした。", file=sys.stderr)
        except OSError as exc:
            print(f"警告: ロックを解除できません: {exc}", file=sys.stderr)


def make_parents(path: Path, created: list[Path]) -> None:
    missing = []
    current = path
    while not current.exists():
        missing.append(current)
        current = current.parent
    for directory in reversed(missing):
        directory.mkdir()
        created.append(directory)


def replace_bytes(path: Path, content: bytes) -> None:
    handle, temporary = tempfile.mkstemp(prefix=".org-", suffix=".tmp", dir=path.parent)
    temporary_path = Path(temporary)
    try:
        with os.fdopen(handle, "wb") as file:
            file.write(content)
        if path.exists():
            os.chmod(temporary_path, path.stat().st_mode)
        os.replace(temporary_path, path)
    finally:
        temporary_path.unlink(missing_ok=True)


def apply_changes(changes: dict[Path, tuple[bytes | None, bytes]]) -> None:
    for path, (before, _) in changes.items():
        if not path.resolve().is_relative_to(ROOT.resolve()) or path.is_symlink():
            fail(f"安全でない保存先です: {path}")
        if before is None:
            if path.exists():
                fail(f"既存ファイルを上書きしません: {path.relative_to(ROOT)}")
        elif not path.is_file() or path.read_bytes() != before:
            fail(f"更新中にファイルが変更されました: {path.relative_to(ROOT)}")

    applied: list[tuple[Path, bytes | None, bytes]] = []
    created_dirs: list[Path] = []
    try:
        for path, (before, after) in changes.items():
            make_parents(path.parent, created_dirs)
            if before is None:
                with path.open("xb") as file:
                    applied.append((path, before, after))
                    file.write(after)
            else:
                if path.read_bytes() != before:
                    fail(f"更新中にファイルが変更されました: {path.relative_to(ROOT)}")
                replace_bytes(path, after)
                applied.append((path, before, after))
    except (OSError, OrgError) as exc:
        problems = []
        for path, before, after in reversed(applied):
            try:
                if not path.is_file() or path.read_bytes() != after:
                    problems.append(str(path.relative_to(ROOT)))
                elif before is None:
                    path.unlink()
                else:
                    replace_bytes(path, before)
            except OSError:
                problems.append(str(path.relative_to(ROOT)))
        for directory in reversed(created_dirs):
            try:
                directory.rmdir()
            except OSError as cleanup_error:
                problems.append(f"{directory.relative_to(ROOT)} ({cleanup_error})")
        if problems:
            fail(f"更新に失敗しました: {exc}。次のファイルを確認してください: {', '.join(problems)}")
        fail(f"更新に失敗したため、変更を取り消しました: {exc}")


def template(relative: str | Path, **values: str) -> str:
    path = ROOT / "templates" / relative
    try:
        return Template(read_text(path)).substitute(values)
    except (KeyError, ValueError) as exc:
        fail(f"テンプレートが不正です: {path.relative_to(ROOT)}: {exc}")


def yaml_string(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def bucho_profile(department_id: str, name: str, model: str) -> str:
    agent = f"{department_id}-bucho"
    return template(
        Path("agents", "bucho.agent.md.tmpl"),
        agent_yaml=yaml_string(agent),
        description_yaml=yaml_string(f"{name}の部長。計画、部員への委任、知財を管理する。"),
        model_line="" if model == "auto" else "\nmodel: " + yaml_string(model),
        department_id=department_id,
        department_name=name,
    )


def external_bucho_profile(
    department_id: str,
    name: str,
    model: str,
    external_path: str,
    workspace_type: str,
    project_id: str | None = None,
) -> str:
    agent = f"{department_id}-bucho"
    project_id_line = f"\n- 登録済み project_id: `{project_id}`" if project_id else ""
    return template(
        Path("agents", "external-bucho.agent.md.tmpl"),
        agent_yaml=yaml_string(agent),
        description_yaml=yaml_string(f"{name}（外部組織）の部長。計画、外部リポジトリ子セッションへの委任、知財を管理する。"),
        model_line="" if model == "auto" else "\nmodel: " + yaml_string(model),
        department_id=department_id,
        department_name=name,
        external_path=external_path,
        workspace_type=workspace_type,
        project_id_line=project_id_line,
    )


def buin_profile(department_id: str, department_name: str, role_id: str, role_name: str, purpose: str, model: str) -> str:
    agent = f"{department_id}-buin-{role_id}"
    return template(
        Path("agents", "buin.agent.md.tmpl"),
        agent_yaml=yaml_string(agent),
        description_yaml=yaml_string(f"{department_name}の{role_name}部員。{purpose}"),
        model_line="" if model == "auto" else "\nmodel: " + yaml_string(model),
        department_id=department_id,
        department_name=department_name,
        role_name=role_name,
        duty=purpose,
    )


def organization_markdown(registry: dict, agent_models: dict) -> str:
    def cell(value: str) -> str:
        return html.escape(value, quote=True).replace("|", "&#124;").replace("`", "&#96;").replace("[", "&#91;").replace("]", "&#93;")

    departments = sorted(registry["departments"].items())
    lines = [
        "# 本部の組織図",
        "",
        "正本は `honbu\\registry.json`。このファイルは台帳から生成するため、直接編集しない。",
        "部署・役割の追加やモデル変更時に自動更新する。再生成: `python scripts\\org.py org-chart`。",
        "部署の担当範囲は各部のミッション、再利用できる知見は各部の知財索引で確認する。",
        "モデルの正本は `model-map.json`、選び方の目安は `honbu\\model-guide.md`。",
        "",
        "```mermaid",
        "flowchart TD",
        '    president["社長（人間）"] --> headquarters["本部長<br/>honbucho"]',
    ]
    for index, (_, department) in enumerate(departments):
        node = f"department{index}"
        external = department.get("external")
        if external:
            lines.append(
                f'    headquarters --> {node}["{html.escape(department["name"], quote=True)}（外部組織）<br/>部長: {department["head"]}"]'
            )
            lines.append(
                f'    {node} --> {node}external["外部対象 ({html.escape(external["workspace_type"], quote=True)})<br/>{html.escape(external["path"], quote=True)}"]'
            )
        else:
            lines.append(f'    headquarters --> {node}["{html.escape(department["name"], quote=True)}<br/>部長: {department["head"]}"]')
            for member_index, (_, member) in enumerate(sorted(department["members"].items())):
                lines.append(f'    {node} --> {node}member{member_index}["{html.escape(member["name"], quote=True)}<br/>{member["agent"]}"]')
    lines += ["```", "", f'本部長のモデル: `{agent_models.get("honbucho", "auto")}`', "", "## 部署一覧", ""]
    if not departments:
        lines += ["登録済みの部署はありません。", ""]
    else:
        lines += [
            "| 部署 | 部ID | 部長 | 部長のモデル | ミッション | 知財索引 |",
            "|---|---|---|---|---|---|",
        ]
        for department_id, department in departments:
            prefix = f"../departments/{department_id}"
            lines.append(
                f'| {cell(department["name"])} | `{department_id}` | `{department["head"]}` '
                f'| `{agent_models.get(department["head"], "auto")}` '
                f"| [担当範囲]({prefix}/mission.md) | [知財]({prefix}/knowledge/index.md) |"
            )
        for department_id, department in departments:
            lines += [
                "",
                f'## {cell(department["name"])}の部員',
                "",
            ]
            external = department.get("external")
            if external:
                details = [
                    f'外部組織部門です（対象パス: `{cell(external["path"])}`、workspace_type: `{external["workspace_type"]}`'
                ]
                if external.get("project_id"):
                    details.append(f'、project_id: `{cell(external["project_id"])}`')
                details.append("）。実作業とモデル設定は外部対象内のエージェント・スキルで自律運用します。")
                lines.append("".join(details))
                continue
            members = sorted(department["members"].items())
            if not members:
                lines.append("部員はまだいません。部長が役割を考えて増員する。")
                continue
            lines += [
                "| 役割 | エージェントID | モデル | 担当すること |",
                "|---|---|---|---|",
            ]
            for _, member in members:
                lines.append(
                    f'| {cell(member["name"])} | `{member["agent"]}` | `{agent_models.get(member["agent"], "auto")}` '
                    f'| {cell(member["purpose"])} |'
                )
        lines.append("")
    lines += [
        "## 部門間で協働するとき",
        "",
        "- 計画時に他部署の担当範囲と既存知財を確認し、協働が有効か検討する。協働のためだけに分業を増やさない。",
        "- 協働が必要なら、依頼内容・成果物・依存関係・受入条件・候補部署を本部長に提案する。",
        "- 本部長が担当部長間の分担と順序を調整する。各部長は自部の部員に委任し、他部の計画・知財を直接更新しない。",
        "- 成果と知財は保存先・参照IDとともに受け渡す。登録があっても、担当セッションの稼働や空きを保証するものではない。",
        "",
    ]
    return "\n".join(lines)


def organization_changes(registry: dict, agent_models: dict) -> dict[Path, tuple[bytes | None, bytes]]:
    before = ORGANIZATION_PATH.read_bytes() if ORGANIZATION_PATH.exists() else None
    after = organization_markdown(registry, agent_models).encode("utf-8")
    return {} if before == after else {ORGANIZATION_PATH: (before, after)}


def org_chart(_: argparse.Namespace) -> None:
    with locked():
        registry, _, models, _, _ = load_config()
        require_honbu_mission()
        apply_changes(organization_changes(registry, models["agents"]))
    print("本部の組織図を更新しました: honbu\\organization.md")


def create_department(args: argparse.Namespace) -> None:
    department_id = slug(args.id, "部ID")
    name = single_line(args.name, "部名", 120)
    mission = single_line(args.mission, "部のミッション")
    external = None
    if args.external_path is not None:
        ext_path = external_path_value(args.external_path, "外部パス")
        ext_workspace = external_workspace_type(args.workspace_type or "branch", "workspace_type")
        external = {"path": ext_path, "workspace_type": ext_workspace}
        if args.project_id is not None:
            external["project_id"] = single_line(args.project_id, "project_id", 120)
    elif args.workspace_type is not None or args.project_id is not None:
        fail("--workspace-type と --project-id は --external-path と一緒に指定してください。")
    with locked():
        registry, registry_raw, models, models_raw, expected = load_config()
        require_honbu_mission()
        department_dir = ROOT / "departments" / department_id
        if department_id in registry["departments"] or department_dir.exists():
            fail(f"既存の部やフォルダーは上書きしません: {department_id}")

        head = f"{department_id}-bucho"
        if head in expected:
            fail(f"生成するエージェントIDが既存のIDと重複します: {head}")
        model = model_id(args.model, head) if args.model else models["defaults"]["bucho"]
        changes: dict[Path, tuple[bytes | None, bytes]] = {}
        if external is not None:
            profile_text = external_bucho_profile(
                department_id,
                name,
                model,
                external["path"],
                external["workspace_type"],
                external.get("project_id"),
            )
            dept_entry = {"name": name, "head": head, "members": {}, "external": external}
        else:
            profile_text = bucho_profile(department_id, name, model)
            dept_entry = {"name": name, "head": head, "members": {}}
        changes[agent_path(head)] = (None, profile_text.encode("utf-8"))
        models["agents"][head] = model

        registry["departments"][department_id] = dept_entry
        changes[department_dir / "mission.md"] = (None, template(Path("department", "mission.md.tmpl"), department_name=name, mission=mission).encode("utf-8"))
        changes[department_dir / "plan.md"] = (None, template(Path("department", "plan.md.tmpl"), department_name=name).encode("utf-8"))
        changes[department_dir / "knowledge" / "index.md"] = (None, template(Path("department", "knowledge-index.md.tmpl"), department_name=name).encode("utf-8"))
        for relative in ("daily", "tasks", "retros", "outputs", Path("knowledge", "manuals"), Path("knowledge", "knowhow")):
            changes[department_dir / relative / ".gitkeep"] = (None, b"")
        date = datetime.now().astimezone().isoformat(timespec="seconds")
        decision = f"# {name}の設置\n\n- 日時: {date}\n- 部ID: {department_id}\n- ミッション: {mission}\n- 部長: {head}\n- 部長のモデル: {model}\n"
        if external is not None:
            decision += f"- 種別: 外部組織\n- 外部パス: {external['path']}\n- workspace_type: {external['workspace_type']}\n"
            if external.get("project_id"):
                decision += f"- project_id: {external['project_id']}\n"
        changes[ROOT / "honbu" / "decisions" / f"department-{department_id}.md"] = (None, decision.encode("utf-8"))
        changes[MODEL_PATH] = (models_raw, json_bytes(models))
        changes[REGISTRY_PATH] = (registry_raw, json_bytes(registry))
        changes.update(organization_changes(registry, models["agents"]))
        apply_changes(changes)
    if external is not None:
        print(
            f"{name}（外部組織）を作成しました。部長: {head}（モデル: {model}）、"
            f"対象: {external['path']}（{external['workspace_type']}）。計画は未作成です。"
        )
    else:
        print(f"{name}を作成しました。部長: {head}（モデル: {model}）。部員はまだいません。計画は未作成です。")


def approved_member_limit(department_id: str) -> int | None:
    path = ROOT / "honbu" / "decisions" / f"member-limit-{department_id}.md"
    if not path.is_file():
        return None
    text = read_text(path)
    statuses = re.findall(r"(?m)^-[ \t]+状態:[ \t]*(.*?)[ \t]*$", text)
    limits = re.findall(r"(?m)^-[ \t]+上限:[ \t]*(\d+)[ \t]*名?[ \t]*$", text)
    if statuses != ["承認"] or len(limits) != 1:
        return None
    return int(limits[0])


def add_role(args: argparse.Namespace) -> None:
    department_id = slug(args.department, "部ID")
    role_id = slug(args.id, "役割ID")
    role_name = single_line(args.name, "役割名", 120)
    purpose = single_line(args.purpose, "役割説明")
    with locked():
        registry, registry_raw, models, models_raw, expected = load_config()
        require_honbu_mission()
        require_department(department_id, registry, require_plan=True)
        department = registry["departments"][department_id]
        if department.get("external") is not None:
            fail(f"外部組織部門 {department_id} にはAI本部側の部員を追加できません。外部リポジトリ内のエージェント・スキルに委任してください。")
        agent = f"{department_id}-buin-{role_id}"
        if role_id in department["members"] or agent in expected:
            fail(f"既存の役割またはエージェントは上書きしません: {agent}")
        limit = require_policy()["max_members"]
        if len(department["members"]) >= limit:
            approved = approved_member_limit(department_id)
            if approved is None or len(department["members"]) >= approved:
                fail(
                    f"部員は1部あたり{limit}名までです。超える場合は `escalate` で本部長の承認を得て、"
                    f"本部長が honbu\\decisions\\member-limit-{department_id}.md に承認と上限を記録してください。"
                )
        model = model_id(args.model, agent) if args.model else models["defaults"]["additional"]
        profile = buin_profile(department_id, department["name"], role_id, role_name, purpose, model)
        department["members"][role_id] = {"name": role_name, "purpose": purpose, "agent": agent}
        models["agents"][agent] = model
        date = datetime.now().astimezone().isoformat(timespec="seconds")
        report = (
            f"# {department['name']}の役割追加報告\n\n"
            f"- 状態: 未確認\n- 日時: {date}\n- 部員: {agent}\n- 役割: {role_name}\n"
            f"- 内容: {purpose}\n- モデル: {model}\n- 扱い: 事後報告。事前承認は不要。\n"
        )
        changes = {
            agent_path(agent): (None, profile.encode("utf-8")),
            ROOT / "honbu" / "requests" / f"role-{department_id}-{role_id}.md": (None, report.encode("utf-8")),
            MODEL_PATH: (models_raw, json_bytes(models)),
            REGISTRY_PATH: (registry_raw, json_bytes(registry)),
        }
        changes.update(organization_changes(registry, models["agents"]))
        apply_changes(changes)
    print(f"部員を作成し、本部への事後報告を残しました: {agent}（モデル: {model}）")


def sync_models(args: argparse.Namespace) -> None:
    with locked():
        registry, _, models, models_raw, expected = load_config(check_profiles=False)
        if args.command == "set-model":
            if args.agent not in expected:
                fail(f"台帳にないエージェントです: {args.agent}")
            models["agents"][args.agent] = model_id(args.model, args.agent)
        changes: dict[Path, tuple[bytes | None, bytes]] = {}
        for agent in sorted(expected):
            path = agent_path(agent)
            before, after = with_model(path, models["agents"][agent])
            if before != after:
                changes[path] = (before, after)
        if args.command == "set-model":
            after = json_bytes(models)
            if after != models_raw:
                changes[MODEL_PATH] = (models_raw, after)
        if ORGANIZATION_PATH.exists():
            changes.update(organization_changes(registry, models["agents"]))
        apply_changes(changes)
    print(f"モデル設定を同期しました（変更ファイル: {len(changes)}）。対象セッションを開き直してください。")


def check(args: argparse.Namespace) -> None:
    registry, _, _, _, _ = load_config()
    require_honbu_mission()
    require_policy()
    if args.department:
        require_department(args.department, registry, args.require_plan, args.task)
    elif args.require_plan or args.task is not None:
        fail("--require-plan と --task には --department が必要です。")
    if args.task is not None:
        print(f"タスクを実行できます: {args.task}")
    else:
        print("ミッション" + ("と計画" if args.require_plan else "") + "を確認しました。")


def main() -> None:
    parser = argparse.ArgumentParser(description="AI本部の部門・役割・モデル設定を管理します。")
    commands = parser.add_subparsers(dest="command", required=True)

    check_parser = commands.add_parser("check", help="ミッションと必要に応じて計画を確認する")
    check_parser.add_argument("--department", help="部ID")
    check_parser.add_argument("--require-plan", action="store_true", help="部の計画の形式と状態を確認する")
    check_parser.add_argument("--task", metavar="タスクID", help="計画を確認し、指定タスクの実行可否を判定する")
    check_parser.set_defaults(action=check)

    create_parser = commands.add_parser("create-department", help="部長だけの部を作る（部員は部長が増やす）")
    create_parser.add_argument("--id", required=True)
    create_parser.add_argument("--name", required=True)
    create_parser.add_argument("--mission", required=True)
    create_parser.add_argument("--model", help="部長のモデルID（省略時は defaults.bucho）")
    create_parser.add_argument("--external-path", help="外部組織部門として取り込む既存フォルダー・リポジトリの絶対パス")
    create_parser.add_argument("--workspace-type", choices=sorted(EXTERNAL_WORKSPACE_TYPES), help="外部組織部門の既定 workspace_type（既定: branch）")
    create_parser.add_argument("--project-id", help="外部組織部門の App 登録済み project_id（任意）")
    create_parser.set_defaults(action=create_department)

    role_parser = commands.add_parser("add-role", help="部員の役割を追加する")
    role_parser.add_argument("--department", required=True)
    role_parser.add_argument("--id", required=True)
    role_parser.add_argument("--name", required=True)
    role_parser.add_argument("--purpose", required=True)
    role_parser.add_argument("--model", help="部員のモデルID（省略時は defaults.additional）")
    role_parser.set_defaults(action=add_role)

    commands.add_parser("sync-models", help="モデルマップをエージェント定義に反映する").set_defaults(action=sync_models)
    set_parser = commands.add_parser("set-model", help="エージェントのモデルを変更・同期する")
    set_parser.add_argument("agent")
    set_parser.add_argument("model")
    set_parser.set_defaults(action=sync_models)

    def check_models(_: argparse.Namespace) -> None:
        _, _, _, _, expected = load_config()
        print(f"モデル設定は一致しています（{len(expected)}エージェント）。")

    commands.add_parser("check-models", help="モデルマップと定義の一致を確認する").set_defaults(action=check_models)
    commands.add_parser("org-chart", help="台帳から組織図と部署・部員の案内を更新する").set_defaults(action=org_chart)
    args = parser.parse_args()
    try:
        args.action(args)
    except (OrgError, OSError) as exc:
        print(f"エラー: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
