import os

import pytest

from labs.common.loader import load_target

lab = load_target(__file__)

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.join(HERE, "fixture_repo")
RULES = os.path.join(REPO, ".claude", "rules")
# You write the testing rule in the fixture repo. The reference copy lives in
# solution_config/ so that it doesn't change what the other tests see.
if os.environ.get("FDE_TARGET", "exercise") == "solution":
    TESTING_RULE_DIR = os.path.join(HERE, "solution_config")
else:
    TESTING_RULE_DIR = RULES


def rel(paths):
    return [os.path.relpath(p, REPO).replace(os.sep, "/") for p in paths]


def shipped_rules(file_path):
    return [r for r in lab.rules_for(file_path, RULES) if r != "testing.md"]


def test_parse_frontmatter_block_and_inline_lists():
    meta, body = lab.parse_frontmatter(
        '---\nname: demo\npaths:\n  - "a/**/*.py"\n  - b/*.md\nother: ["x", \'y\']\n---\n# Body\n')
    assert meta == {"name": "demo", "paths": ["a/**/*.py", "b/*.md"], "other": ["x", "y"]}
    assert body.strip() == "# Body"
    assert lab.parse_frontmatter("# No frontmatter\n") == ({}, "# No frontmatter\n")


@pytest.mark.parametrize("path,pattern,expected", [
    ("a.py", "**/*.py", True),
    ("services/billing/api/v1/invoices.py", "services/*/api/**/*.py", True),
    ("services/billing/api/invoices.py", "services/*/api/**/*.py", True),
    ("services/billing/models.py", "services/*/api/**/*.py", False),
    ("services/billing/openapi.yml", "services/*/openapi.{yaml,yml}", True),
    ("legacy/src/Main.java", "legacy/*.java", False),
    ("infra/main.tf.bak", "infra/**/*.tf", False),
])
def test_glob_match(path, pattern, expected):
    assert lab.glob_match(path, pattern) is expected


def test_rules_for_legacy_java_loads_java_and_global_rules():
    path = "legacy/src/main/java/com/atlasfreight/routing/RoutePlanner.java"
    assert shipped_rules(path) == ["java-legacy.md", "security.md"]


def test_rules_for_inline_list_and_brace_globs():
    assert shipped_rules("infra/modules/vpc/main.tf") == ["security.md", "terraform.md"]
    assert shipped_rules("services/billing/openapi.yaml") == ["api-conventions.md", "security.md"]


def test_rules_for_unmatched_file_gets_only_global_rules():
    assert shipped_rules("services/dispatch/app/scheduler.py") == ["security.md"]


def test_memory_files_for_billing_api_walk_down_the_tree():
    found = lab.resolve_memory_files(REPO, "services/billing/api/invoices.py")
    assert rel(found) == ["CLAUDE.md", "services/CLAUDE.md", "services/billing/CLAUDE.md"]
    assert all(os.path.isabs(p) for p in found)


def test_memory_files_skip_sibling_folders():
    found = rel(lab.resolve_memory_files(REPO, "services/dispatch/app/scheduler.py"))
    assert found == ["CLAUDE.md", "services/CLAUDE.md"]
    assert "services/billing/CLAUDE.md" not in found


def test_memory_files_user_level_first_and_dot_claude(tmp_path):
    home = tmp_path / "home"
    (home / ".claude").mkdir(parents=True)
    (home / ".claude" / "CLAUDE.md").write_text("# My personal preferences\n")
    repo = tmp_path / "repo"
    (repo / ".claude").mkdir(parents=True)
    (repo / ".claude" / "CLAUDE.md").write_text("# Project\n")
    (repo / "pkg").mkdir()
    (repo / "pkg" / "CLAUDE.md").write_text("# Package\n")
    found = lab.resolve_memory_files(str(repo), "pkg/mod.py", user_home=str(home))
    assert found == [str(home / ".claude" / "CLAUDE.md"), str(repo / ".claude" / "CLAUDE.md"),
                     str(repo / "pkg" / "CLAUDE.md")]


def test_resolve_imports_follows_nested_imports_and_ignores_code():
    imported = rel(lab.resolve_imports(os.path.join(REPO, "CLAUDE.md")))
    # architecture.md imports glossary.md, which imports architecture.md again.
    assert imported == ["docs/architecture.md", "docs/glossary.md"]


def test_resolve_imports_relative_to_importing_file():
    imported = rel(lab.resolve_imports(os.path.join(REPO, "legacy", "CLAUDE.md")))
    assert imported == ["docs/java-style.md"]


@pytest.mark.parametrize("task,mode", [
    ({"description": "Migrate the billing service from requests to httpx", "files": 45}, "plan"),
    ({"description": "Choose between Kafka and SQS for dispatch events", "files": 3,
      "approaches": 2, "clear_fix": True}, "plan"),
    ({"description": "Fix the NullPointerException in RoutePlanner.plan (stack trace attached)",
      "files": 1, "clear_fix": True}, "direct"),
    ({"description": "Add a date validation check to invoice_total", "files": 1,
      "clear_fix": True}, "direct"),
])
def test_choose_mode(task, mode):
    chosen, reasons = lab.choose_mode(task)
    assert chosen == mode
    assert reasons and all(isinstance(r, str) for r in reasons)


def test_your_testing_rule_targets_tests_everywhere():
    rule = os.path.join(TESTING_RULE_DIR, "testing.md")
    assert os.path.isfile(rule), "Write the testing rule at fixture_repo/.claude/rules/testing.md"
    for test_file in ["services/billing/tests/test_invoices.py",
                      "services/dispatch/app/scheduler_test.py",
                      "legacy/src/test/java/com/atlasfreight/routing/RoutePlannerTest.java"]:
        assert "testing.md" in lab.rules_for(test_file, TESTING_RULE_DIR), test_file
    for source_file in ["services/billing/api/invoices.py",
                        "legacy/src/main/java/com/atlasfreight/routing/RoutePlanner.java"]:
        assert "testing.md" not in lab.rules_for(source_file, TESTING_RULE_DIR), source_file
