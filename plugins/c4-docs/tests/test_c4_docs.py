"""c4-docs: the facts it finds, that secrets stay out, that wrong pages are caught, and that the plugin installs."""
import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

sys.dont_write_bytecode = True
PLUGIN = Path(__file__).resolve().parent.parent
SKILL = PLUGIN / "skills/c4-docs"
S = "scripts/c4_docs.py"
TEMPLATES = (SKILL / "references/templates.md").read_text()

SHOP = {
    "orders/build.gradle": "implementation 'org.springframework.kafka:spring-kafka'",
    "orders/src/main/java/OrderApplication.java": "@SpringBootApplication\nclass OrderApplication {}\n",
    "orders/src/main/java/OrderController.java": '''@RestController
@RequestMapping("/orders")
class OrderController {
    OrderEvents events;
    @GetMapping("/{id}") Order get() { return null; }
}
''',
    "orders/src/main/java/OrderEvents.java": "@Component\nclass OrderEvents { KafkaTemplate<String, Object> kafka; }\n",
    "orders/src/main/java/Order.java": '@Entity\n@Table(name = "orders")\nclass Order {}\n',
    "payments/build.gradle": "",
    "payments/src/main/java/OrderClient.java": '''@FeignClient(name = "orders", url = "${orders.url}", path = "/orders")
interface OrderClient {
    @GetMapping("/{orderId}") Order find();
}
''',
    "payments/src/main/java/Listener.java": '@Component\nclass Listener { @KafkaListener(topics = "x") void on() {} }\n',
}


def run(cmd, **env):
    r = subprocess.run([str(c) for c in cmd], env={**os.environ, **env}, capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def py(script, *args):
    return run([sys.executable, SKILL / script, *args])


def put(root, files):
    for name, text in files.items():
        p = Path(root) / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)


def git(repo, *a):
    return subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *a],
                          check=True, capture_output=True, text=True).stdout.strip()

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
    head = git(tmp_path, "rev-parse", "--short", "HEAD")
    put(tmp_path / "docs/architecture", {
        "context.md": CONTEXT, "containers.md": CONTAINERS,
        "README.md": f"[a](context.md) [b](containers.md)\n\nChecked against commit: {head}\n"})
    return tmp_path


def test_scan_finds_the_facts(tmp_path):
    put(tmp_path, SHOP)
    code, out = py(S, "scan", tmp_path)
    assert code == 0, out
    for fact in ("GET /orders/{id} → OrderController (orders/src/main/java/OrderController.java:5)", "OrderEvents: Kafka send",
                 "→ OrderEvents", "Listener: Kafka receive", "calls: GET /orders/{orderId}", "Order → orders",
                 "`payments`: no @SpringBootApplication"):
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
    spec = importlib.util.spec_from_file_location("c4_docs", SKILL / S)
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


def test_the_plugin_is_valid():
    m = json.loads((PLUGIN / ".cursor-plugin/plugin.json").read_text())
    assert m["name"] == "c4-docs" and re.fullmatch(r"\d+\.\d+\.\d+", m["version"])
    front = re.match(r"---\nname: c4-docs\ndescription: (.*)\n---\n", (SKILL / "SKILL.md").read_text())
    assert front and len(front.group(1)) <= 1024 and ": " not in front.group(1)


def test_it_installs_as_a_copy_and_leaves_the_rest(tmp_path):
    home = tmp_path / "home with space"
    put(home, {"plugins/local/mine/x": "x"})
    dest = home / "plugins/local/c4-docs"
    code, out = run([PLUGIN / "install.sh"], CURSOR_HOME=str(home))
    assert code == 0 and (dest / ".cursor-plugin/plugin.json").exists(), out
    assert run([sys.executable, dest / "skills/c4-docs" / S, "--help"])[0] == 0
    code, out = run([PLUGIN / "install.sh", "--uninstall"], CURSOR_HOME=str(home))
    assert code == 0 and not dest.exists() and (home / "plugins/local/mine/x").exists()
