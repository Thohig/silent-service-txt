"""Ändringsloggen ur småfiler (VK3, `docs/andringar/bygg.py`): i takt med filerna, och två grenar krockar inte."""
import importlib.util
import os
import subprocess
import warnings
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("andringar_bygg", ROOT / "docs" / "andringar" / "bygg.py")
bygg = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bygg)


def test_the_log_is_in_step():
    """Det byggda är precis vad filerna säger. En post som väntar på hopslagningen är som det ska på en gren; main och en pull
    request dit ska ha den inbyggd."""
    left = bygg.waiting()
    if os.environ.get("GITHUB_BASE_REF") == "main" or os.environ.get("GITHUB_REF") == "refs/heads/main":
        assert not left, "kör python3 docs/andringar/bygg.py och ta med docs/ANDRINGAR.md"
    elif left:
        warnings.warn(f"{len(left)} poster i docs/andringar/ byggs in vid hopslagningen: python3 docs/andringar/bygg.py")


def test_old_posts_are_untouched():
    """Allt som skrevs för hand före småfilerna står kvar (354 poster), utom att inga fler tillkommer där."""
    old = bygg.parts((ROOT / "docs" / "ANDRINGAR.md").read_text(encoding="utf-8"))[2]
    heads = [x for x in old.splitlines() if x.startswith("## ")]
    assert len(heads) >= 354 and heads[-1].startswith("## 2026-11-18")
    assert all(h[3:13] <= "2026-12-24" for h in heads), "nya poster är filer i docs/andringar/"


@pytest.fixture
def docs(tmp_path):
    d = tmp_path / "docs"
    (d / "andringar").mkdir(parents=True)
    (d / "ANDRINGAR.md").write_text(f"# Logg\n\n{bygg.START}\n\n{bygg.SLUT}\n\n## 2026-12-23 – gammal\n\n- x\n")
    return d


def post(docs, name, text=None):
    (docs / "andringar").mkdir(exist_ok=True)               # git tar bort tomma kataloger
    (docs / "andringar" / f"{name}.md").write_text(text or f"## {name[:10]} – {name[11:]}\n\n- rad\n")


def test_newest_first_and_again(docs):
    for n in ("2026-12-24-b", "2026-12-26-a", "2026-12-24-a"):
        post(docs, n)
    assert bygg.waiting(docs) == ["2026-12-26-a.md", "2026-12-24-a.md", "2026-12-24-b.md"]
    assert bygg.build(docs) and not bygg.build(docs) and bygg.waiting(docs) == []
    text = (docs / "ANDRINGAR.md").read_text()
    assert [x[3:] for x in text.splitlines() if x.startswith("## ")] == [
        "2026-12-26 – a", "2026-12-24 – a", "2026-12-24 – b", "2026-12-23 – gammal"]
    post(docs, "2026-12-25-c")
    assert bygg.waiting(docs) == ["2026-12-25-c.md"]            # väntar, inget fel


def test_faults_are_told(docs):
    post(docs, "2026-12-24-a")
    bygg.build(docs)
    log = docs / "ANDRINGAR.md"
    text = log.read_text()
    log.write_text(text.replace(bygg.SLUT, f"## 2026-12-24 – för hand\n\n- y\n\n{bygg.SLUT}"))
    for f in (bygg.waiting, bygg.build):                        # en post för hand kastas aldrig
        with pytest.raises(bygg.Fel, match="i en fil"):
            f(docs)
    log.write_text(text)
    post(docs, "2026-12-24-a", "## 2026-12-24 – a\n\n- ändrad\n")
    with pytest.raises(bygg.Fel, match="stämmer inte"):
        bygg.waiting(docs)
    for name, body in (("2026-12-24-Åäö", None), ("nytt", "## 2026-12-24 – x\n"), ("2026-12-24-d", "## 2026-12-25 – d\n"),
                       ("2026-12-24-e", "## 2026-12-24 – e\n\n## 2026-12-24 – f\n")):
        post(docs, name, body)
        with pytest.raises(bygg.Fel, match=name):
            bygg.posts(docs)
        (docs / "andringar" / f"{name}.md").unlink()


def git(cwd, *a, check=True):
    return subprocess.run(["git", "-c", "user.name=x", "-c", "user.email=x@x", *a], cwd=cwd, check=check, capture_output=True, text=True)


def two_branches(repo, one, two) -> int:
    """Två grenar från samma commit, sedan slås den andra ihop med den första: felkoden."""
    git(repo, "init", "-q", "-b", "bygg")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "grund")
    for name, change in (("ett", one), ("tva", two)):
        git(repo, "checkout", "-qb", name, "bygg")
        change()
        git(repo, "add", ".")
        git(repo, "commit", "-qm", name)
    git(repo, "checkout", "-q", "ett")
    return git(repo, "merge", "--no-edit", "tva", check=False).returncode


def test_two_branches_do_not_collide(docs):
    """Var sin fil: ingen krock. Att skriva överst i loggen, som förut: krock."""
    def by_hand(what):
        log = docs / "ANDRINGAR.md"
        log.write_text(log.read_text().replace("## 2026-12-23", f"## 2026-12-24 – {what}\n\n- x\n\n## 2026-12-23", 1))
    assert two_branches(docs.parent, lambda: post(docs, "2026-12-24-ett"), lambda: post(docs, "2026-12-24-tva")) == 0
    bygg.build(docs)
    text = (docs / "ANDRINGAR.md").read_text()
    assert "2026-12-24 – ett" in text and "2026-12-24 – tva" in text and bygg.waiting(docs) == []
    git(docs.parent, "checkout", "-q", ".")
    assert two_branches_again(docs.parent, by_hand) != 0


def two_branches_again(repo, by_hand) -> int:
    for name in ("tre", "fyra"):
        git(repo, "checkout", "-qb", name, "bygg")
        by_hand(name)
        git(repo, "commit", "-qam", name)
    return git(repo, "merge", "--no-edit", "tre", check=False).returncode


def test_both_built_anyway(docs):
    """Har båda byggt loggen, mot reglerna: git säger till (ingen rad försvinner tyst), och ena sidan ombyggd ger rätt logg."""
    def with_post(name):
        return lambda: (post(docs, name), bygg.build(docs))
    assert two_branches(docs.parent, with_post("2026-12-24-ett"), with_post("2026-12-25-tva")) != 0
    with pytest.raises(bygg.Fel):
        bygg.waiting(docs)
    git(docs.parent, "checkout", "--ours", "docs/ANDRINGAR.md")
    bygg.build(docs)
    assert bygg.waiting(docs) == []
    text = (docs / "ANDRINGAR.md").read_text()
    assert text.count("2026-12-24 – ett") == text.count("2026-12-25 – tva") == 1


def test_the_log_is_never_merged_line_by_line():
    """`merge=union` tappade tyst rader som två handskrivna poster hade gemensamma."""
    out = git(ROOT, "check-attr", "merge", "--", "docs/ANDRINGAR.md").stdout
    assert out.strip().endswith("unspecified")


def test_a_built_post_can_get_a_new_heading(docs):
    post(docs, "2026-12-24-a")
    post(docs, "2026-12-24-b")
    bygg.build(docs)
    post(docs, "2026-12-24-a", "## 2026-12-24 – rättad\n\n- rad\n")
    with pytest.raises(bygg.Fel, match="stämmer inte"):
        bygg.waiting(docs)
    assert bygg.build(docs) and bygg.waiting(docs) == []
    text = (docs / "ANDRINGAR.md").read_text()
    assert "– rättad" in text and "2026-12-24 – a" not in text
    (docs / "andringar" / "2026-12-24-a.md").unlink()           # en borttagen fil: posten kastas inte tyst
    with pytest.raises(bygg.Fel, match="2026-12-24-a.md"):
        bygg.build(docs)
