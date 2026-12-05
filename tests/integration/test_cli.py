"""Command-line entry points used by the Makefile."""
import json

from voiceguard.__main__ import main, prepare_app
from voiceguard.api.app import create_app


def test_init_db_is_idempotent(settings, monkeypatch, capsys):
    monkeypatch.setenv("VOICEGUARD_DATABASE_URL", settings.database_url)
    assert main(["init-db"]) == 0 and "12 default policies" in capsys.readouterr().out
    assert main(["init-db"]) == 0 and "0 default policies" in capsys.readouterr().out


def test_demo_start_up_preloads_samples_once(settings):
    app = create_app(settings)
    assert prepare_app(app, load_samples=True) == 36
    with app.state.db.session() as session:
        from voiceguard.analytics.aggregation import overview
        assert overview(session)["total_conversations"] == 36
    assert prepare_app(app, load_samples=False) == 0  # plain `make run` does not add data


def test_adversarial_command_writes_report_and_exits_zero(settings, monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("VOICEGUARD_DATABASE_URL", settings.database_url)
    out = tmp_path / "adv.json"
    assert main(["adversarial", "--output", str(out)]) == 0
    report = json.loads(out.read_text())
    assert report["unexpected_failures"] == 0 and "precision=" in capsys.readouterr().out


def test_benchmark_command(settings, monkeypatch, tmp_path, capsys):
    import voiceguard.benchmarks.benchmark_runner as runner
    monkeypatch.setattr(runner, "STANDARD_SUITE", [{"name": "tiny", "size": 50, "concurrency": 2, "mode": "engine"}])
    out = tmp_path / "b.json"
    assert main(["benchmark", "--output", str(out)]) == 0
    assert json.loads(out.read_text())[0]["results"]["processed"] == 50 and "tiny" in capsys.readouterr().out


def test_reports_command_exports_six_files(settings, monkeypatch, tmp_path):
    monkeypatch.setenv("VOICEGUARD_DATABASE_URL", settings.database_url)
    main(["init-db"])
    assert main(["reports", "--output-dir", str(tmp_path / "r")]) == 0
    assert len(list((tmp_path / "r").iterdir())) == 6
