#!/usr/bin/env python3
"""Facts and checks for C4 architecture docs of Spring Boot repos. Standard library only.

  c4_docs.py scan    <repo> [--module NAME] [--full]   what the code shows, each with file:line (read-only)
  c4_docs.py check   <repo> [--docs docs/architecture]  check the written pages against the rules and the code
  c4_docs.py changed <repo> [--docs docs/architecture]  which pages are affected since the recorded commit

Passwords, tokens and keys are never printed. check exits 1 when it finds errors.
"""
import argparse
import os
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

SKIP = {".git", ".gradle", ".idea", ".vscode", ".cursor", ".claude", "build", "target", "out", "bin",
        "node_modules", "dist", ".mvn", "__pycache__", ".service-map"}
STEREOTYPES = ["RestController", "Controller", "Service", "Repository", "FeignClient", "Component",
               "ControllerAdvice", "RestControllerAdvice", "Configuration", "SpringBootApplication"]
# What a word in the code says about the outside world.
SIGNALS = [
    (r"FeignClient|RestTemplate|RestClient|WebClient|HttpClient|OkHttpClient|CloseableHttpClient|HttpExchange", "HTTP call"),
    (r"KafkaTemplate|KafkaProducer|ReactiveKafkaProducerTemplate", "Kafka send"),
    (r"KafkaListener|KafkaConsumer|ConcurrentMessageListenerContainer|KStream|StreamsBuilder", "Kafka receive"),
    (r"RabbitTemplate|AmqpTemplate", "RabbitMQ send"),
    (r"RabbitListener", "RabbitMQ receive"),
    (r"StreamBridge", "Spring Cloud Stream send"),
    (r"JmsTemplate|JmsListener", "JMS"),
    (r"SqsTemplate|SqsClient|SqsListener|AmazonSQS", "AWS SQS"),
    (r"SnsTemplate|SnsClient|AmazonSNS", "AWS SNS"),
    (r"S3Client|S3Template|AmazonS3", "AWS S3"),
    (r"JdbcTemplate|NamedParameterJdbcTemplate|JdbcClient|DSLContext|EntityManager", "SQL"),
    (r"MongoTemplate", "MongoDB"),
    (r"RedisTemplate|StringRedisTemplate|RedissonClient", "Redis"),
    (r"ElasticsearchClient|ElasticsearchOperations|RestHighLevelClient", "Elasticsearch"),
    (r"JavaMailSender", "Email"),
    (r"ManagedChannel|GrpcClient", "gRPC call"),
    (r"GrpcService", "gRPC server"),
    (r"Ignition|IgniteCache|HazelcastInstance", "Data grid"),
    (r"Scheduled", "Scheduled job"),
]
DEPS = re.compile(r"spring-boot-starter-[\w-]+|spring-kafka|spring-rabbit|spring-cloud-[\w-]+|postgresql|mysql-connector[\w-]*|"
                  r"mariadb[\w-]*|ojdbc\w*|mssql-jdbc|h2(?=[:'\"<])|flyway[\w-]*|liquibase[\w-]*|ignite-core|hazelcast[\w-]*|"
                  r"redisson[\w-]*|jedis|lettuce-core|grpc-[\w-]+|mongodb-driver[\w-]*|elasticsearch[\w-]*|"
                  r"springdoc[\w-]*|resilience4j[\w-]*|s3|sqs|sns")
SECRET_KEY = re.compile(r"pass(word|wd)?$|passphrase|secret|token|credential|private.?key|access.?key|api.?key|key.?store|trust.?store", re.I)
CONFIG_KEY = re.compile(r"(url|uri|host|hosts|topics?|queues?|exchange|bucket|servers?|address|endpoint|brokers|broker|"
                        r"destination|database|dialect|driver-class-name|application\.name|server\.port|profiles\.active)$", re.I)
DEPLOY_CONTENT = re.compile(r"^kind:\s*(\S+)", re.M)


def rel(path, root):
    return Path(path).relative_to(root).as_posix()


def read(path):
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def walk(root):
    for base, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP)
        for f in sorted(files):
            yield Path(base) / f


def line_of(text, pos):
    return text.count("\n", 0, pos) + 1


def blank(match):
    """Replace with spaces but keep line breaks, so line numbers stay right."""
    return re.sub(r"[^\n]", " ", match.group(0))


def strip_comments(text):
    token = re.compile(r'"""[\s\S]*?"""|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|/\*[\s\S]*?\*/|//[^\n]*')
    return token.sub(lambda m: blank(m) if m.group(0).startswith("/") else m.group(0), text)


def strip_strings(text):
    return re.sub(r'"""[\s\S]*?"""|"(?:\\.|[^"\\\n])*"', blank, text)


def mask(value):
    value = re.sub(r"(://)[^/@\s]+@", r"\1***@", value)
    return re.sub(r"\?.*$", "?…", value) if "://" in value or value.startswith("jdbc:") else value


# ---------------------------------------------------------------- config

def config_entries(path):
    """(key, value, line) from .properties and simple YAML. Lists become key[n]."""
    text = read(path)
    if path.suffix == ".properties":
        for n, raw in enumerate(text.splitlines(), 1):
            m = re.match(r"\s*([^#!=:\s][^=:\s]*)\s*[=:]\s*(.*)", raw)
            if m:
                yield m.group(1), m.group(2).strip(), n
        return
    stack = []
    for n, raw in enumerate(text.splitlines(), 1):
        if raw.startswith("---"):
            stack = []
            continue
        m = re.match(r"^(\s*)(?:- )?([\w.\-\[\]/\"']+):(?:\s+(.*))?$", raw)
        item = re.match(r"^(\s*)- (.+)$", raw)
        if m:
            indent = len(m.group(1))
            while stack and stack[-1][0] >= indent:
                stack.pop()
            stack.append((indent, m.group(2).strip("\"'")))
            value = re.sub(r"\s+#.*$", "", m.group(3) or "").strip().strip("\"'")
            if value:
                yield ".".join(k for _, k in stack), value, n
        elif item and stack:
            yield ".".join(k for _, k in stack), item.group(2).strip().strip("\"'"), n


def is_secret(key):
    return any(SECRET_KEY.search(part) for part in key.split("."))


# ---------------------------------------------------------------- code

class Cls:
    def __init__(self, name, path, line, kinds, code, plain):
        self.name, self.path, self.line, self.kinds = name, path, line, kinds
        self.code, self.plain = code, plain
        self.implements, self.signals, self.placeholders, self.uses = [], [], [], []


def annotations_before(code, pos):
    """The annotation names directly above a class declaration."""
    head = code[:pos]
    cut = max(head.rfind(";"), head.rfind("}"))
    return head[cut + 1:]


def parse_class(path):
    raw = read(path)
    code = strip_comments(raw)
    plain = strip_strings(code)
    m = re.search(r"\b(class|interface|record|object)\s+([A-Z]\w*)", plain)
    if not m:
        return None
    head = annotations_before(plain, m.start())
    kinds = [s for s in STEREOTYPES if re.search(r"@(?:[\w.]+\.)?" + s + r"\b", head)]
    decl = plain[m.start():].split("{", 1)[0]
    if re.search(r"\b(?:Jpa|Crud|PagingAndSorting|Mongo|Reactive\w*|Redis|Elasticsearch|List\w*)?Repository\s*<", decl) \
            and "Repository" not in kinds:
        kinds.append("Repository")
    if re.search(r"@(Entity|Document|RedisHash)\b", head):
        kinds.append("Entity")
    c = Cls(m.group(2), path, line_of(plain, m.start()), kinds, code, plain)
    parents = re.search(r"\b(?:implements|extends|:)\s*(.+)$", decl, re.S)
    if parents:
        plain_parents = parents.group(1)
        while re.search(r"<[^<>]*>", plain_parents):  # Repository<Order, Long> has one parent, not three
            plain_parents = re.sub(r"<[^<>]*>", " ", plain_parents)
        c.implements = re.findall(r"\b[A-Z]\w*", plain_parents)
    no_imports = re.sub(r"^\s*(import|package)\b.*$", blank, plain, flags=re.M)
    c.body = no_imports
    for pattern, label in SIGNALS:
        # "Scheduled" is an ordinary word, so it counts only as an annotation.
        prefix = "@" if label == "Scheduled job" else r"\b"
        s = re.search(prefix + r"(?:%s)\b" % pattern, no_imports)
        if s:
            c.signals.append((label, line_of(plain, s.start())))
    c.placeholders = sorted(set(re.findall(r"\$\{([\w.\-]+)", code)))
    return c


def paths_in(args):
    named = re.search(r"\b(?:value|path)\s*=\s*(\{[^}]*\}|\"[^\"]*\"|[\w.]+)", args)
    if named:
        source = named.group(1)
    elif re.match(r"\s*(\{|\")", args):
        source = re.match(r"\s*(\{[^}]*\}|(?:\"[^\"]*\"\s*,?\s*)+)", args)
        source = source.group(1) if source else args
    elif re.match(r"\s*[\w.]+\s*$", args):
        source = args
    else:
        return [""]
    found = re.findall(r'"([^"]*)"', source)
    return found or ["<" + source.strip(" {}") + ">"]


MAPPING = re.compile(r"@(Get|Post|Put|Delete|Patch|Request)Mapping\b\s*(?:\(((?:[^()\"]|\"[^\"]*\"|\([^()]*\))*)\))?")


def endpoints(c):
    decl = re.search(r"\b(class|interface)\s+" + c.name, c.code)
    start = decl.start() if decl else 0
    base = [""]
    out = []
    feign = re.search(r'@FeignClient\s*\([^)]*\bpath\s*=\s*"([^"]*)"', c.code[:start])
    if feign:
        base = [feign.group(1)]
    for m in MAPPING.finditer(c.code):
        args = m.group(2) or ""
        if m.start() < start:
            base = paths_in(args)
            continue
        verb = m.group(1).upper()
        if verb == "REQUEST":
            verb = "/".join(re.findall(r"RequestMethod\.(\w+)", args)) or "ANY"
        for b in base:
            for p in paths_in(args):
                full = "/" + "/".join(x.strip("/") for x in (b, p) if x.strip("/"))
                out.append((verb, full, line_of(c.code, m.start())))
    return out


def load(root, module=None):
    root = Path(root).resolve()
    files = list(walk(root))
    builds = [f for f in files if f.name in ("pom.xml", "build.gradle", "build.gradle.kts")]
    modules = []
    for b in builds:
        if (b.parent / "src" / "main").is_dir():
            modules.append((b.parent, b))
    if module:
        chosen = [m for m in modules if m[0].name == module or rel(m[0], root) == module]
        if not chosen:
            sys.exit("No module %r. Found: %s" % (module, ", ".join(rel(m[0], root) for m in modules) or "none"))
        modules = chosen
    return root, files, modules


def module_classes(folder, all_folders):
    nested = [o for o in all_folders if o != folder and folder in o.parents]
    classes = []
    for f in walk(folder / "src" / "main"):
        if f.suffix in (".java", ".kt") and not any(n in f.parents for n in nested):
            c = parse_class(f)
            if c:
                classes.append(c)
    link_uses(classes)
    return classes


def notable(c):
    return bool(set(c.kinds) - {"Entity"}) or bool(c.signals)


def link_uses(classes):
    names = {c.name: c for c in classes if notable(c) and "SpringBootApplication" not in c.kinds}
    by_parent = defaultdict(list)
    for c in names.values():
        for p in c.implements:
            by_parent[p].append(c.name)
    for c in classes:
        if not notable(c):
            continue
        words = set(re.findall(r"\b[A-Z]\w*\b", c.body))
        uses = {w for w in words if w in names}
        for w in words:
            if w not in names and w not in c.implements:
                uses.update(by_parent.get(w, []))
        c.uses = sorted(uses - {c.name})


def in_house(classes, own_packages, root):
    """Imports that share the company prefix but are not in this repo."""
    company = {".".join(p.split(".")[:2]) for p in own_packages}
    found = defaultdict(list)
    for c in classes:
        for m in re.finditer(r"^\s*import\s+(?:static\s+)?([a-z][\w]*(?:\.[a-z_][\w]*)+)\.[A-Z*]", c.plain, re.M):
            package = m.group(1)
            if ".".join(package.split(".")[:2]) in company and package not in own_packages:
                found[package].append("%s:%d" % (rel(c.path, root), line_of(c.plain, m.start(1))))
    return ["%s: %d imports, first at %s" % (p, len(w), w[0]) for p, w in sorted(found.items())]


def deploy_files(files, root):
    out = []
    for f in files:
        r = rel(f, root)
        name = f.name.lower()
        if name.startswith("dockerfile") or name.endswith(".dockerfile"):
            out.append((r, "Docker image"))
        elif re.match(r"(docker-)?compose.*\.ya?ml$", name):
            out.append((r, "Docker Compose"))
        elif name in ("chart.yaml", "kustomization.yaml", "skaffold.yaml", "jenkinsfile", "procfile", ".gitlab-ci.yml",
                      "serverless.yml", "manifest.yml", "app.yaml", "bitbucket-pipelines.yml", "azure-pipelines.yml"):
            out.append((r, f.name))
        elif f.suffix == ".tf":
            out.append((r, "Terraform"))
        elif ".github/workflows/" in r and f.suffix in (".yml", ".yaml"):
            out.append((r, "GitHub workflow"))
        elif f.suffix in (".yml", ".yaml") and "/src/" not in "/" + r:
            text = read(f)
            kinds = DEPLOY_CONTENT.findall(text)
            if kinds and "apiVersion:" in text:
                out.append((r, "Kubernetes: " + ", ".join(sorted(set(kinds)))))
    return out


def show(title, rows, full, limit=40):
    if not rows:
        return
    print("\n### " + title)
    for r in rows if full else rows[:limit]:
        print("- " + r)
    if not full and len(rows) > limit:
        print("- … and %d more (add --full)" % (len(rows) - limit))


def scan(args):
    root, files, modules = load(args.repo, args.module)
    commit = git(root, "rev-parse", "--short", "HEAD")
    print("# Scan of %s" % root.name)
    print("Commit: %s" % (commit or "not a git repo"))
    if not modules:
        print("\nNo Gradle or Maven module with src/main found. Read the repo by hand; this script knows Java and Kotlin only.")
    folders = [m[0] for m in modules]
    own_packages = {m.group(1) for f in files if f.suffix in (".java", ".kt")
                    for m in [re.search(r"^\s*package\s+([\w.]+)", read(f), re.M)] if m}
    for folder, build in modules:
        classes = module_classes(folder, folders)
        app = next((c for c in classes if "SpringBootApplication" in c.kinds), None)
        where = lambda c, n=None: "%s:%d" % (rel(c.path, root), n or c.line)
        name = rel(folder, root)
        print("\n## Module `%s`: %s" % (folder.name if name == "." else name,
              "runs on its own (%s)" % where(app) if app else "no @SpringBootApplication: probably a library, not a container"))
        deps = sorted(set(m.group(0) for m in DEPS.finditer(strip_comments(read(build))))
                      - {"spring-boot-starter-test", "spring-cloud-dependencies"})
        if deps:
            print("Build: %s. Libraries of interest: %s" % (rel(build, root), ", ".join(deps)))

        config, hidden, values = [], 0, {}
        # The base file first, so its value wins over a developer's profile.
        for f in sorted(walk(folder / "src" / "main"), key=lambda f: ("-" in f.stem, str(f))):
            if f.suffix in (".yml", ".yaml", ".properties") and re.match(r"(application|bootstrap)", f.name):
                for key, value, n in config_entries(f):
                    if is_secret(key):
                        hidden += 1
                        continue
                    values.setdefault(key, mask(value))
                    if CONFIG_KEY.search(key) or "://" in value:
                        config.append("%s = %s (%s:%d)" % (key, mask(value), rel(f, root), n))

        show("HTTP endpoints", ["%s %s → %s (%s)" % (v, p, c.name, where(c, n))
             for c in classes if {"RestController", "Controller"} & set(c.kinds) for v, p, n in endpoints(c)], args.full, 60)
        outside = []
        for c in classes:
            if not c.signals:
                continue
            note = ""
            if c.placeholders:
                note = "; config: " + ", ".join(
                    "%s%s" % (p, "" if is_secret(p) else " = " + values[p] if p in values else " (no value found)")
                    for p in c.placeholders)
            if "FeignClient" in c.kinds:
                targets = ["%s %s" % (v, p) for v, p, _ in endpoints(c)]
                note += "; calls: " + ", ".join(targets) if targets else ""
            outside.append("%s: %s%s" % (c.name, ", ".join("%s (%s)" % (s, where(c, n)) for s, n in c.signals), note))
        show("Talks to the outside", outside, args.full, 60)
        show("In-house libraries (a client library here usually means another system)",
             in_house(classes, own_packages, root), args.full)
        show("Spring classes and what they use", ["%s [%s] (%s)%s" % (
            c.name, ", ".join(k for k in c.kinds if k != "Entity") or "plain class", where(c),
            " → " + ", ".join(c.uses) if c.uses else "")
            for c in classes if notable(c) and "SpringBootApplication" not in c.kinds], args.full, 80)
        tables = []
        for c in classes:
            if "Entity" in c.kinds:
                t = re.search(r'@(?:Table|Document)\s*\([^)]*?(?:name|collection|value)?\s*=?\s*"([^"]+)"', c.code)
                tables.append("%s%s (%s)" % (c.name, " → " + t.group(1) if t else "", where(c)))
        show("Entities", tables, args.full)
        show("Config that points somewhere", config, args.full, 60)
        if hidden:
            print("\n%d secret-looking config values were left out on purpose. Do not go and read them." % hidden)
        packages = defaultdict(int)
        for c in classes:
            packages[rel(c.path.parent, root).split("src/main/")[-1]] += 1
        show("Packages (classes)", ["%s (%d)" % (p, n) for p, n in sorted(packages.items())], args.full)
    print("\n## Whole repo")
    show("Deployment files", ["%s: %s" % d for d in deploy_files(files, root)], args.full)
    docs = [rel(f, root) for f in files if f.suffix in (".md", ".adoc", ".puml", ".dsl")
            and re.search(r"readme|architect|design|adr|c4|overview|\.puml|\.dsl", rel(f, root), re.I)]
    show("Existing docs worth reading", docs, args.full, 25)
    show("API descriptions", [rel(f, root) for f in files if re.search(r"(openapi|swagger|asyncapi).*\.(ya?ml|json)$", f.name, re.I)
                              or f.suffix in (".proto", ".avsc")], args.full)
    print("\nNot visible to this scan: people and front ends that call the API, systems behind in-house client libraries,"
          "\naddresses set at runtime, and anything another repo owns. Read or ask.")


# ---------------------------------------------------------------- check

SHAPES = r"""\[\("(?P<a>[^"]*)"\)\]|\(\["(?P<b>[^"]*)"\]\)|\[\["(?P<c>[^"]*)"\]\]|\["(?P<d>[^"]*)"\]"""
NODE = re.compile(r"^(?P<id>\w+)(?:%s)(?::::(?P<cls>\w+))?$" % SHAPES)
EDGE = re.compile(r"^(\w+)\s*(?:-->|-\.->)\s*(?:\|\"([^\"]*)\"\|)?\s*(\w+)$")
SUBGRAPH = re.compile(r'^subgraph\s+(\w+)\["([^"]+)"\]$')
TYPES = ["Person", "Software System", "External System", "Container", "Database", "Topic", "Queue", "Component"]
ALLOWED = {
    "context": {"Person", "Software System", "External System"},
    "containers": {"Person", "External System", "Container", "Database", "Topic", "Queue"},
    "components": {"Person", "External System", "Container", "Database", "Topic", "Queue", "Component"},
    "deployment": {"Person", "External System", "Container", "Database", "Topic", "Queue"},
}
LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")


def git(root, *cmd):
    try:
        r = subprocess.run(["git", "-C", str(root), *cmd], capture_output=True, text=True)
    except OSError:
        return ""
    return r.stdout.strip() if r.returncode == 0 else ""


def page_kind(name):
    for k in ALLOWED:
        if name == k + ".md" or (k == "components" and name.startswith("components-")):
            return k
    return "flows" if name == "flows.md" else None


class Report:
    def __init__(self):
        self.errors, self.warnings = [], []

    def error(self, where, text):
        self.errors.append("%s: %s" % (where, text))

    def warn(self, where, text):
        self.warnings.append("%s: %s" % (where, text))


def split_label(label):
    parts = [p.strip() for p in re.split(r"<br\s*/?>", label)]
    kind = tech = ""
    if len(parts) > 1:
        m = re.match(r"^\[([^:\]]+)(?::\s*([^\]]+))?\]$", parts[1])
        if m:
            kind, tech = m.group(1).strip(), (m.group(2) or "").strip()
    return parts[0], kind, tech, " ".join(parts[2:])


def check_flowchart(lines, start, page, kind, rep):
    """Returns {name: type} of the elements in the diagram."""
    nodes, groups, edges, used, defined, elements = {}, {}, [], set(), set(), {}
    depth = 0
    for i, raw in enumerate(lines[1:], start + 1):
        line, at = raw.strip(), "%s:%d" % (page, i)
        if not line or line.startswith("%%") or line.startswith("direction "):
            continue
        if line.startswith("classDef "):
            defined.add(line.split()[1])
            continue
        if line.startswith(("style ", "linkStyle ")):
            continue
        if line == "end":
            depth -= 1
            continue
        m = SUBGRAPH.match(line)
        if m:
            depth += 1
            groups[m.group(1)] = m.group(2)
            continue
        m = NODE.match(line)
        if m:
            label = next(v for k, v in m.groupdict().items() if k in "abcd" and v is not None)
            if m.group("id") in nodes:
                rep.error(at, "id `%s` is defined twice" % m.group("id"))
            if m.group("id").lower() in ("end", "subgraph", "graph", "class", "style", "click"):
                rep.error(at, "`%s` is a Mermaid keyword; use another id" % m.group("id"))
            name, typ, tech, desc = split_label(label)
            nodes[m.group("id")] = name
            if typ not in TYPES:
                rep.error(at, "`%s` needs a second line [Type: technology] with one of: %s" % (name, ", ".join(TYPES)))
            else:
                if kind in ALLOWED and typ not in ALLOWED[kind]:
                    rep.error(at, "`%s` is a %s, which does not belong on the %s page" % (name, typ, kind))
                if typ in ("Container", "Component", "Database") and not tech:
                    rep.error(at, "`%s` has no technology: write [%s: …]" % (name, typ))
                elements[name] = typ
            if not desc and kind != "deployment":
                rep.warn(at, "`%s` has no short description" % name)
            if m.group("cls"):
                used.add(m.group("cls"))
            else:
                rep.warn(at, "`%s` has no colour class (:::container and so on)" % name)
            continue
        m = EDGE.match(line)
        if m:
            edges.append((at, m.group(1), m.group(3)))
            if not (m.group(2) or "").strip():
                rep.error(at, 'the arrow has no label; write a -->|"does what<br/>[how]"| b')
            elif re.fullmatch(r"(uses|calls|sends|reads|connects( to)?)", m.group(2).strip(), re.I):
                rep.warn(at, "`%s` says too little; say what for" % m.group(2))
            continue
        rep.error(at, "not in the template's form, so it may not render: %s" % line[:90])
    if depth:
        rep.error("%s:%d" % (page, start), "subgraph and end do not match")
    touched = set()
    for at, a, b in edges:
        for x in (a, b):
            touched.add(x)
            if x not in nodes and x not in groups:
                rep.error(at, "`%s` is not defined in this diagram" % x)
    for x in set(nodes) - touched:
        rep.warn("%s:%d" % (page, start), "`%s` has no arrow" % nodes[x])
    for x in used - defined:
        rep.error("%s:%d" % (page, start), "class `%s` is used without a classDef line" % x)
    if len(nodes) > 15:
        rep.warn("%s:%d" % (page, start), "%d boxes; over 15 is hard to read. Group or split" % len(nodes))
    return elements


def check_sequence(lines, start, page, rep):
    people, blocks = {}, 0
    for i, raw in enumerate(lines[1:], start + 1):
        line, at = raw.strip(), "%s:%d" % (page, i)
        m = re.match(r"^(?:participant|actor)\s+(\w+)(?:\s+as\s+(.+))?$", line)
        if m:
            people[m.group(1)] = (m.group(2) or m.group(1)).strip()
            continue
        if re.match(r"^(alt|opt|loop|par|critical|break|rect)\b", line):
            blocks += 1
        elif line == "end":
            blocks -= 1
        m = re.match(r"^(\w+)\s*(?:-->>|->>|--\)|-\)|--x|-x|-->|->)\s*[+-]?(\w+)\s*(?::\s*(.*))?$", line)
        if m:
            for x in m.group(1, 2):
                if x not in people:
                    rep.error(at, "`%s` is not declared as a participant" % x)
            if not m.group(3):
                rep.error(at, "the message has no text")
            elif ";" in m.group(3) or "#" in m.group(3):
                rep.error(at, "`;` and `#` break Mermaid messages; remove them")
    if blocks:
        rep.error("%s:%d" % (page, start), "alt/opt/loop blocks and end do not match")
    return set(people.values())


def table_rows(text):
    rows = {}
    for n, line in enumerate(text.splitlines(), 1):
        if line.startswith("|") and not re.match(r"^\|[\s:|-]+\|$", line):
            cells = [c.strip() for c in re.split(r"(?<!\\)\|", line.strip())[1:-1]]
            if cells:
                rows.setdefault(re.sub(r"[`*]", "", cells[0]), []).append((n, cells))
    return rows


def check_link(target, page_path, root, at, rep):
    if re.match(r"[a-z]+:", target) or target.startswith("#"):
        return
    path, _, anchor = target.partition("#")
    full = (page_path.parent / path.replace("%20", " ")).resolve()
    if not full.exists():
        rep.error(at, "link goes nowhere: %s" % target)
        return
    m = re.match(r"L(\d+)", anchor)
    if m and full.is_file() and int(m.group(1)) > len(read(full).splitlines()):
        rep.error(at, "%s has no line %s" % (path, m.group(1)))


def check(args):
    root, _, modules = load(args.repo)
    docs = root / args.docs
    if not docs.is_dir():
        sys.exit("No folder %s" % docs)
    pages = {p.name: p for p in sorted(docs.glob("*.md"))}
    rep, elements = Report(), {}
    participants = {}
    for must in ("README.md", "context.md", "containers.md"):
        if must not in pages:
            rep.error(must, "page is missing")
    for name, path in pages.items():
        kind, text = page_kind(name), read(path)
        lines = text.splitlines()
        elements[name] = {}
        prose = re.sub(r"^```[\s\S]*?^```", blank, text, flags=re.M)
        for n, line in enumerate(prose.splitlines(), 1):
            for target in LINK.findall(line):
                check_link(target, path, root, "%s:%d" % (name, n), rep)
        for n, line in enumerate(lines, 1):
            if re.search(r"\{\{[^}]*\}\}|\bTODO\b|\bTBD\b", line):
                rep.error("%s:%d" % (name, n), "unfinished text: %s" % line.strip()[:80])
            if re.search(r"://[^/\s:@]+:[^/\s@]+@|\b(password|passwd|secret|token)\s*[=:]\s*[^\s|,`]{6,}|AKIA[0-9A-Z]{16}", line, re.I):
                rep.error("%s:%d" % (name, n), "looks like a secret; remove it")
            elif re.search(r"\b\d{1,3}(\.\d{1,3}){3}\b", line):
                rep.warn("%s:%d" % (name, n), "contains an IP address; name the system instead")
        fence, found = None, 0
        for n, line in enumerate(lines, 1):
            if fence is None and re.match(r"^\s*```mermaid\s*$", line):
                fence = n
            elif fence is not None and re.match(r"^\s*```\s*$", line):
                block = lines[fence:n - 1]
                first = next((x.strip() for x in block if x.strip()), "")
                found += 1
                if first.startswith("flowchart "):
                    elements[name].update(check_flowchart(block, fence + 1, name, kind, rep))
                elif first == "sequenceDiagram":
                    participants[name] = participants.get(name, set()) | check_sequence(block, fence + 1, name, rep)
                else:
                    rep.error("%s:%d" % (name, fence), "diagram starts with `%s`; use flowchart or sequenceDiagram" % first[:40])
                fence = None
        if fence is not None:
            rep.error("%s:%d" % (name, fence), "the mermaid block is never closed")
        if kind and not found:
            rep.error(name, "has no diagram")
        rows = table_rows(prose)
        for el in elements[name]:
            if kind == "deployment":
                continue
            if el not in rows:
                rep.error(name, "`%s` is in the diagram but has no row in the table" % el)
            elif not any(LINK.search(c[-1]) or re.search(r"told by|unconfirmed", c[-1], re.I) for _, c in rows[el]):
                rep.error("%s:%d" % (name, rows[el][0][0]),
                          "`%s` has no evidence: link a file, or write `told by <who>` or `unconfirmed`" % el)

    names = lambda page, *types: {n for n, t in elements.get(page, {}).items() if t in types}
    outer = ("Person", "External System")
    inner = ("Container", "Database", "Topic", "Queue")
    if "context.md" in pages and "containers.md" in pages:
        for n in names("containers.md", *outer) - names("context.md", *outer):
            rep.error("containers.md", "`%s` is missing from context.md, or is named differently there" % n)
        for n in names("context.md", *outer) - names("containers.md", *outer):
            rep.error("context.md", "`%s` is missing from containers.md, or is named differently there" % n)
        known = names("containers.md", *inner, *outer)
        for page in pages:
            if page_kind(page) in ("components", "deployment"):
                for n in names(page, *inner, *outer) - known:
                    rep.error(page, "`%s` is not on containers.md under that name" % n)
        everything = {n for page in elements.values() for n in page}
        for page, who in participants.items():
            for n in who - everything:
                rep.error(page, "participant `%s` is not an element on any other page" % n)
    readme = read(pages["README.md"]) if "README.md" in pages else ""
    for p in pages:
        if p != "README.md" and "(%s)" % p not in readme and "(./%s)" % p not in readme:
            rep.warn("README.md", "does not link %s" % p)
    if git(root, "rev-parse", "HEAD") and not COMMIT.search(readme):
        rep.error("README.md", "has no line `Checked against commit: <short hash>`")

    text = "\n".join(read(p) for n, p in pages.items() if page_kind(n) == "components")
    if text:
        folders = [m[0] for m in modules]
        for folder in folders:
            classes = module_classes(folder, folders)
            if not any("SpringBootApplication" in c.kinds for c in classes):
                continue
            if len([m for m in modules]) > 1 and folder.name not in text:
                continue
            missing = [c.name for c in classes if not re.search(r"\b%s\b" % c.name, text)
                       and (set(c.kinds) & {"RestController", "Controller", "Repository", "FeignClient"}
                            or c.signals and "Configuration" not in c.kinds)]
            if missing:
                rep.warn("components (%s)" % folder.name, "not mentioned: %s. Name each one in a table row, or say why not"
                         % ", ".join(missing))
    for e in rep.errors:
        print("ERROR   " + e)
    for w in rep.warnings:
        print("WARNING " + w)
    print("%d pages, %d errors, %d warnings" % (len(pages), len(rep.errors), len(rep.warnings)))
    return 1 if rep.errors else 0


# ---------------------------------------------------------------- changed

COMMIT = re.compile(r"Checked against commit:\W*([0-9a-f]{7,40})")


def changed(args):
    root = Path(args.repo).resolve()
    docs = root / args.docs
    m = COMMIT.search(read(docs / "README.md"))
    if not m:
        sys.exit("README.md has no `Checked against commit:` line. Treat every page as out of date.")
    base = m.group(1)
    if not git(root, "cat-file", "-t", base):
        sys.exit("Commit %s is not in this clone (shallow or rebased). Treat every page as out of date." % base)
    # Compared with the working tree, so uncommitted work counts; new untracked files are added.
    top = Path(git(root, "rev-parse", "--show-toplevel"))
    listed = git(root, "diff", "--name-status", "--no-renames", base).splitlines()
    state = {}
    for row in listed:
        s, _, p = row.partition("\t")
        state[(top / p).resolve()] = s
    for p in git(root, "ls-files", "--others", "--exclude-standard").splitlines():
        state[(root / p).resolve()] = "A"
    linked = defaultdict(set)
    for page in docs.glob("*.md"):
        for target in LINK.findall(read(page)):
            if not re.match(r"[a-z]+:|#", target):
                linked[(page.parent / target.split("#")[0]).resolve()].add(page.name)
    rows, quiet = [], 0
    for path, s in sorted(state.items()):
        if docs in path.parents or root not in path.parents or SKIP & set(path.relative_to(root).parts):
            continue
        r = rel(path, root)
        word = {"A": "new", "D": "deleted"}.get(s, "changed")
        why = "used as evidence in " + ", ".join(sorted(linked[path])) if path in linked else ""
        if not why and "/src/test/" not in "/" + r:
            c = parse_class(path) if path.suffix in (".java", ".kt") and path.exists() else None
            if c and notable(c):
                why = "not in the docs yet; has " + ", ".join(c.kinds + [x for x, _ in c.signals])
            elif re.match(r"(application|bootstrap).*\.(ya?ml|properties)$", path.name) \
                    or path.name in ("pom.xml", "build.gradle", "build.gradle.kts", "settings.gradle", "settings.gradle.kts"):
                why = "configuration or build: look for new systems"
            elif path.exists() and deploy_files([path], root):
                why = "deployment"
        if why:
            rows.append("- %s %s: %s" % (word, r, why))
        else:
            quiet += 1
    print("Since %s: %d files that can change the architecture docs, %d others." % (base, len(rows), quiet))
    print("\n".join(rows))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan")
    s.add_argument("repo")
    s.add_argument("--module")
    s.add_argument("--full", action="store_true")
    for name in ("check", "changed"):
        s = sub.add_parser(name)
        s.add_argument("repo")
        s.add_argument("--docs", default="docs/architecture")
    args = p.parse_args()
    if not Path(args.repo).is_dir():
        sys.exit("No folder %s" % args.repo)
    sys.exit({"scan": scan, "check": check, "changed": changed}[args.cmd](args) or 0)


if __name__ == "__main__":
    main()
