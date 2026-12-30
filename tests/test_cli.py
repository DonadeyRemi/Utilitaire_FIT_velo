import json

from fitvelo import cli


def test_cli_writes_csv_and_json(monkeypatch, tmp_path, constant_ride, capsys):
    monkeypatch.setattr(cli, "parse_fit", lambda source: constant_ride)
    csv_path = tmp_path / "ride.csv"
    json_path = tmp_path / "ride.json"

    result = cli.main(
        [
            "analyze",
            "ride.fit",
            "--ftp",
            "200",
            "--csv",
            str(csv_path),
            "--json",
            str(json_path),
        ]
    )

    assert result == 0
    assert csv_path.exists()
    report = json.loads(json_path.read_text(encoding="utf-8"))
    assert report["metrics"]["distance_km"] == 1.2
    assert report["settings"]["ftp_w"] == 200
    assert json.loads(capsys.readouterr().out)["metrics"]["tss"] > 0
