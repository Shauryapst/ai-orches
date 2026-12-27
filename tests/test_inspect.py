"""/intellij-inspect, with a stand-in for IntelliJ: which files are inspected, and that "not run" is never a pass."""
import pytest
from conftest import git, put, py

A, B = "src/main/java/shop/A.java", "src/main/java/shop/B.java"
PROBLEM = '<problem><file>file://$PROJECT_DIR$/{}</file><line>{}</line><problem_class id="{}" severity="{}">x</problem_class><description>Say &lt;code&gt;why&lt;/code&gt;</description></problem>'
REPORT = "<problems>" + "".join(PROBLEM.format(*p) for p in [
    (A, 1, "OldOne", "WARNING"), (A, 2, "NewOne", "ERROR"), (B, 1, "OtherFile", "WARNING"),
    ("src/main/java/shop/New.java", 1, "InNewFile", "WEAK WARNING")]) + "</problems>"


@pytest.fixture
def shop(tmp_path):
    repo = tmp_path / "my shop"
    put(repo, {A: "class A {\n}\n", B: "class B {}\n", ".idea/inspectionProfiles/Project_Default.xml": "<x/>",
               ".idea/inspectionProfiles/profiles_settings.xml": "<x/>"})
    git(repo, "init", "-q")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "x")
    put(tmp_path, {"report.xml": REPORT, "bin/ps": "#!/bin/sh\ncat \"$FAKE_PS\"\ncase \"$*\" in *command=*) cat \"$FAKE_PS.args\";; esac\n", "ps.txt": "/bin/zsh\n",
                   "ps.txt.args": "/bin/zsh -c grep com.intellij.idea.Main /Applications/IntelliJ IDEA.app/Contents/MacOS/idea\n",
                   "inspect.sh": '#!/bin/sh\nprintf "%s\\n" "$@" > "$FAKE_ARGS"\n[ -n "$FAKE_EMPTY" ] || { cp "$FAKE_REPORT" "$3/R.xml"; echo "<i/>" > "$3/.descriptions.xml"; }\nexit ${FAKE_EXIT:-0}\n'})
    for f in ("bin/ps", "inspect.sh"):
        (tmp_path / f).chmod(0o755)

    def go(*args, **env):
        import os
        base = dict(PATH=f"{tmp_path}/bin:{os.environ['PATH']}", FAKE_PS=str(tmp_path / "ps.txt"),
                    FAKE_ARGS=str(tmp_path / "args.txt"), FAKE_REPORT=str(tmp_path / "report.xml"))
        return py("_shared/scripts/idea_inspect.py", repo, *args, "--idea", tmp_path / "inspect.sh", **{**base, **env})
    go.repo, go.tmp = repo, tmp_path
    return go


def test_uncommitted_separates_new_from_old_and_sees_untracked_files(shop):
    put(shop.repo, {A: "class A {\n int x;\n}\n", "src/main/java/shop/New.java": "class New {}\n"})
    code, out = shop()
    new, old = out.split("Older, in the same files")
    assert code == 1 and "NewOne" in new and "InNewFile" in new and "Say why" in new
    assert "OldOne" in old and "OtherFile" not in out


def test_selected_files_only(shop):
    code, out = shop(B)
    assert code == 1 and "OtherFile" in out and "NewOne" not in out
    args = (shop.tmp / "args.txt").read_text().splitlines()
    assert args[args.index("-d") + 1].endswith("src/main/java/shop")


def test_selected_folder(shop):
    code, out = shop("src/main")
    assert code == 1 and "OtherFile" in out and "NewOne" in out


def test_clean_file(shop):
    (shop.tmp / "report.xml").write_text("<problems/>")
    code, out = shop(A)
    assert code == 0 and "No problems found" in out


@pytest.mark.parametrize("env,why", [({"FAKE_EXIT": "3"}, "code 3"), ({"FAKE_EMPTY": "1"}, "no report")])
def test_a_failed_run_is_not_a_pass(shop, env, why):
    code, out = shop(A, **env)
    assert code == 2 and "not run" in out and why in out


@pytest.mark.parametrize("ps", ["/Applications/IntelliJ IDEA.app/Contents/MacOS/idea\n", "/usr/bin/java -x com.intellij.idea.Main\n", "/opt/idea/bin/idea\n"])
def test_open_ide_stops_it(shop, ps):
    (shop.tmp / "ps.txt").write_text("/bin/zsh\n" + ps)
    code, out = shop(A)
    assert code == 2 and "IntelliJ is open" in out and not (shop.tmp / "args.txt").exists()


def test_other_reasons_not_to_run(shop):
    code, out = shop()
    assert code == 2 and "nothing is uncommitted" in out
    code, out = shop("Nope.java")
    assert code == 2 and "no such file" in out
    (shop.repo / ".idea/inspectionProfiles/Project_Default.xml").unlink()
    code, out = shop(A)
    assert code == 2 and "no inspection profile" in out


def test_outside_git_is_not_run(shop):
    import shutil
    shutil.rmtree(shop.repo / ".git")
    code, out = shop()
    assert code == 2 and "not run" in out
    assert shop(B)[0] == 1          # chosen files need no git


def test_staged_and_deleted_files(shop):
    put(shop.repo, {A: "class A {\n int x;\n}\n"})
    git(shop.repo, "add", ".")
    (shop.repo / B).unlink()
    code, out = shop()
    assert code == 1 and "NewOne" in out and "OtherFile" not in out


def test_list_says_open_or_closed_and_the_changed_lines(shop):
    put(shop.repo, {A: "class A {\n int x;\n int y;\n}\n// end\n", "src/main/java/shop/New.java": "class New {}\n"})
    code, out = shop("--list")
    assert code == 0 and "IntelliJ: closed" in out and f"project: {shop.repo.resolve()}" in out
    assert f"- {A} · changed lines: 2-3, 5\n" in out and "New.java · changed lines: all, new file" in out and B not in out
    (shop.tmp / "ps.txt").write_text("/Applications/IntelliJ IDEA.app/Contents/MacOS/idea\n")
    code, out = shop("--list")
    assert code == 0 and "IntelliJ: open" in out and not (shop.tmp / "args.txt").exists()


def test_list_opens_folders_and_needs_no_intellij_or_profile(shop):
    (shop.repo / ".idea/inspectionProfiles/Project_Default.xml").unlink()
    code, out = shop("src", "--list")
    assert code == 0 and f"- {A}\n" in out and f"- {B}\n" in out and "changed lines" not in out
    code, out = shop("--list", "Nope.java")
    assert code == 2 and "no such file" in out
