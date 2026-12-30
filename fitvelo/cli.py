import argparse
import json
from dataclasses import asdict
from pathlib import Path

from fitvelo.metrics import RideSettings, analyze_ride
from fitvelo.parser import parse_fit


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="fit-velo")
    commands = parser.add_subparsers(dest="command", required=True)
    analyze = commands.add_parser("analyze", help="Analyse un fichier FIT")
    analyze.add_argument("fit_file", type=Path)
    analyze.add_argument("--ftp", type=float, default=200.0, help="FTP en watts")
    analyze.add_argument("--weight", type=float, default=75.0, help="Poids total en kg")
    analyze.add_argument("--resting-hr", type=float, default=60.0, help="FC de repos")
    analyze.add_argument("--max-hr", type=float, default=190.0, help="FC maximale")
    analyze.add_argument("--efficiency", type=float, default=0.24, help="Rendement métabolique")
    analyze.add_argument("--csv", type=Path, help="Chemin du CSV de données régularisées")
    analyze.add_argument("--json", type=Path, dest="json_path", help="Chemin du rapport JSON")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    settings = RideSettings(
        ftp_w=args.ftp,
        weight_kg=args.weight,
        resting_hr_bpm=args.resting_hr,
        max_hr_bpm=args.max_hr,
        metabolic_efficiency=args.efficiency,
    )

    try:
        samples = parse_fit(args.fit_file)
        analysis = analyze_ride(samples, settings)
    except (OSError, ValueError) as error:
        parser.error(str(error))

    if args.csv:
        analysis.regular.to_csv(args.csv, index=False)

    report = {"settings": asdict(settings), "metrics": analysis.metrics}
    serialized = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)
    if args.json_path:
        args.json_path.write_text(serialized + "\n", encoding="utf-8")
    print(serialized)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
