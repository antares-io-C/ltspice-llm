"""
``.github/workflows/release.yml``: PyPI'a kim, ne zaman, hangi yetkiyle yayımlar.

Yüklenen bir sürüm numarası PyPI'da yeniden kullanılamaz, iş akışı ise yerelde koşulamaz; bu yüzden kuralları burada
sınanır. Kaynak:
- docs.pypi.org/trusted-publishers/using-a-publisher: ``id-token: write`` zorunlu, iş düzeyinde verilmesi "strongly
  recommended"; TestPyPI için ``repository-url: https://test.pypi.org/legacy/``.
- docs.pypi.org/trusted-publishers/security-model: dağıtımı ayrı bir iş kurmalı, yayımlama işi onu almalı; ayrı ortam.
- Yayıncı kaydı (PyPI ve TestPyPI): iş akışı ``release.yml``, ortamlar ``pypi`` ve ``testpypi``. Ad tutmazsa PyPI reddeder.
"""
import re
from pathlib import Path

import pytest
import yaml

TEXT = (Path(__file__).parent.parent / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
WORKFLOW = yaml.safe_load(TEXT)
JOBS = WORKFLOW["jobs"]
PUBLISH = "pypa/gh-action-pypi-publish"


def _publish_step(job):
    [step] = [s for s in JOBS[job]["steps"] if s.get("uses", "").startswith(PUBLISH + "@")]
    return step


def _runs(job, event, ref):
    """İşin ``if`` koşulunu verilen olayda değerlendirir (GitHub ifadesinin burada kullanılan alt kümesi)."""
    expression = JOBS[job]["if"].replace("&&", " and ").replace("github.event_name", "event").replace("github.ref", "ref")
    assert re.fullmatch(r"(?:event|ref|and|startsWith|==|'[^']*'|[(), ])+", expression), expression
    return eval(expression, {"__builtins__": {}},
                {"event": event, "ref": ref, "startsWith": lambda text, prefix: text.startswith(prefix)})


@pytest.mark.parametrize("event, ref, published_to", [
    ("push", "refs/tags/v1.9.1", {"pypi"}),
    ("workflow_dispatch", "refs/heads/main", {"testpypi"}),
    ("workflow_dispatch", "refs/tags/v1.9.1", {"testpypi"}),  # elle başlatma hiçbir zaman gerçek PyPI'a yazmaz
    ("push", "refs/heads/main", set()),
])
def test_only_a_version_tag_publishes_to_pypi(event, ref, published_to):
    publishers = {name for name, job in JOBS.items() if PUBLISH in str(job)}
    assert publishers == {"pypi", "testpypi"}
    assert {name for name in publishers if _runs(name, event, ref)} == published_to


def test_the_publishing_right_is_given_only_to_the_jobs_that_publish():
    assert WORKFLOW["permissions"] == {"contents": "read"}
    assert {name: job["permissions"] for name, job in JOBS.items() if "permissions" in job} == {
        "pypi": {"id-token": "write"}, "testpypi": {"id-token": "write"}}


@pytest.mark.parametrize("job", ["pypi", "testpypi"])
def test_publish_jobs_run_no_repository_code(job):
    """Yayımlama işi denetlenmiş paketi ``build``'den alır; depoyu çekmez, betik koşmaz."""
    assert JOBS[job]["needs"] == "build"
    assert [s.get("uses", "run").split("@")[0] for s in JOBS[job]["steps"]] == ["actions/download-artifact", PUBLISH]
    [upload] = [s for s in JOBS["build"]["steps"] if s.get("uses", "").startswith("actions/upload-artifact@")]
    assert JOBS[job]["steps"][0]["with"] == {"name": upload["with"]["name"], "path": "dist/"}


def test_publishers_match_the_registered_environments_and_endpoints():
    assert (JOBS["pypi"]["environment"]["name"], JOBS["testpypi"]["environment"]["name"]) == ("pypi", "testpypi")
    assert "with" not in _publish_step("pypi")  # varsayılan uç gerçek PyPI; skip-existing orada hatayı gizler
    assert _publish_step("testpypi")["with"]["repository-url"] == "https://test.pypi.org/legacy/"


def test_every_action_is_pinned_to_a_commit():
    """Etiket ve dal sonradan başka commit'e taşınabilir. Yayımlama işindeki eylem yetkiyi görür, kurma işindeki paketin
    içeriğini değiştirebilir: ikisinde de commit özeti istenir."""
    used = [s["uses"] for job in JOBS.values() for s in job["steps"] if "uses" in s]
    assert len(used) == 7
    assert [u for u in used if not re.fullmatch(r"[\w./-]+@[0-9a-f]{40}", u)] == []


def test_a_tag_that_does_not_match_the_package_version_stops_the_release():
    """PyPI'a yüklenen sürüm geri alınamaz: v1.9.2 etiketi 1.9.1 paketini yayımlamamalı."""
    steps = JOBS["build"]["steps"]
    [gate] = [s for s in steps if "GITHUB_REF_NAME" in s.get("run", "")]
    assert gate["if"] == "startsWith(github.ref, 'refs/tags/')"
    assert re.search(r'^test "\$\{GITHUB_REF_NAME\}" = "v\$\{version\}" \|\| \{ .*; exit 1; \}$', gate["run"], re.M)
    assert "continue-on-error" not in TEXT
