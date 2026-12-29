"""/c4-docs: the facts it finds in the sample shop, that secrets stay out, and that wrong pages are caught."""
import re
import shutil

import pytest
from conftest import ROOT, SKILLS, git, put, py

S = "c4-docs/scripts/c4_docs.py"
SHOP = ROOT / "examples/shop"
TEMPLATES = (SKILLS / "c4-docs/references/templates.md").read_text()

CONTEXT = '''# Context

```mermaid
flowchart TB
    shop["Shop<br/>[Software System]<br/>Takes orders"]:::system
    bank["Bank<br/>[External System]<br/>Knows payments"]:::external
    shop -->|"Asks for payment status"| bank
    classDef system fill:#1168bd
    classDef external fill:#6b6b6b
```

| Element | Type | Evidence |
| --- | --- | --- |
| Shop | Software System | told by the team |
| Bank | External System | [Gateway](../../src/main/java/Gateway.java#L2) |
'''
CONTAINERS = '''# Containers

```mermaid
flowchart TB
    orders["orders<br/>[Container: Spring Boot]<br/>Takes orders"]:::container
    bank["Bank<br/>[External System]<br/>Knows payments"]:::external
    orders -->|"Asks for payment status<br/>[HTTPS]"| bank
    classDef container fill:#2a6fb0
    classDef external fill:#6b6b6b
```

| Element | Type | Evidence |
| --- | --- | --- |
| orders | Container | unconfirmed |
| Bank | External System | [Gateway](../../src/main/java/Gateway.java#L2) |
'''


@pytest.fixture
def repo(tmp_path):
    put(tmp_path, {
        "build.gradle": "",
        "src/main/java/Gateway.java": "@Component\nclass Gateway { RestClient http; }\n",
        "src/main/resources/application.yml": "bank:\n  url: https://user:hunter22@bank.example/x?key=abc\n  api-key: s3cr3t-value\n",
    })
    git(tmp_path, "init", "-q")
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-qm", "x")
    import subprocess
    head = subprocess.run(["git", "-C", str(tmp_path), "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    put(tmp_path / "docs/architecture", {
        "context.md": CONTEXT, "containers.md": CONTAINERS,
        "README.md": f"[a](context.md) [b](containers.md)\n\nChecked against commit: {head}\n"})
    return tmp_path


def test_scan_finds_the_shop(tmp_path):
    shutil.copytree(SHOP, tmp_path / "shop", ignore=shutil.ignore_patterns("build", ".gradle"))
    code, out = py(S, "scan", tmp_path / "shop")
    assert code == 0, out
    for fact in ("GET /orders/{id} → OrderController", "OrderEvents: Kafka send", "OrderCreatedListener: Kafka receive",
                 "calls: GET /orders/{orderId}", "SalesReport: SQL", "Order → orders", "`shop-common`: no @SpringBootApplication"):
        assert fact in out, fact


def test_scan_never_prints_secrets(repo):
    code, out = py(S, "scan", repo)
    assert code == 0 and "bank.example" in out
    assert not re.search("hunter22|s3cr3t|key=abc", out)


def test_good_pages_pass(repo):
    code, out = py(S, "check", repo)
    assert code == 0 and "0 errors, 0 warnings" in out, out


@pytest.mark.parametrize("page, old, new, says", [
    ("context.md", '|"Asks for payment status"|', "", "arrow has no label"),
    ("context.md", "Bank<br/>", "The Bank<br/>", "missing from"),
    ("context.md", "Gateway.java#L2", "Nope.java#L2", "link goes nowhere"),
    ("context.md", "#L2", "#L99", "has no line 99"),
    ("context.md", "told by the team", "of course", "no evidence"),
    ("containers.md", "orders -->", "ordres -->", "not defined"),
    ("containers.md", "[Container: Spring Boot]", "[Thing]", "needs a second line"),
    ("containers.md", "# Containers", "# Containers {{x}}", "unfinished"),
    ("containers.md", "# Containers", "password=hunter2222", "secret"),
])
def test_wrong_pages_are_caught(repo, page, old, new, says):
    p = repo / "docs/architecture" / page
    assert old in p.read_text()
    p.write_text(p.read_text().replace(old, new, 1))
    code, out = py(S, "check", repo)
    assert code == 1 and says in out, out


def test_changed_names_the_pages(repo):
    put(repo, {"src/main/java/Gateway.java": "@Component\nclass Gateway { WebClient http; }\n",
               "src/main/java/Mailer.java": "@Component\nclass Mailer { JavaMailSender mail; }\n",
               "notes.txt": "x"})
    code, out = py(S, "changed", repo)
    assert code == 0 and "2 files that can change" in out and "used as evidence in containers.md, context.md" in out and "Email" in out, out


def test_the_templates_follow_their_own_form():
    import importlib.util
    spec = importlib.util.spec_from_file_location("c4_docs", SKILLS / S)
    c4 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(c4)
    rep, kinds = c4.Report(), ["context", "containers", "components", "flows", "deployment"]
    blocks = re.findall(r"```mermaid\n(.*?)```", TEMPLATES, re.S)
    assert len(blocks) == len(kinds)
    for kind, block in zip(kinds, blocks):
        lines = block.splitlines()
        if kind == "flows":
            c4.check_sequence(lines, 1, kind, rep)
        else:
            c4.check_flowchart(lines, 1, kind, kind, rep)
    assert not rep.errors and not rep.warnings
