"""Command line interface, safe output handling and a built-in synthetic demo."""
import argparse
import csv
import json
import os
from pathlib import Path
import tempfile

from .core import METRICS, SnapshotError, compare, read_snapshot
from .report import render

DEMO_OLD = [("A",10,14),("B",20,24),("C",30,34),("D",100,112)]
DEMO_NEW = [("A",12,12),("B",20,22),("C",32,30),("E",50,50)]


def check_destinations(destinations, inputs=(), force=False):
    paths = [Path(p) for p in destinations]
    sources = [Path(p) for p in inputs]
    if len({p.resolve() for p in paths}) != len(paths):
        raise SnapshotError("Output files must be different paths.")
    for p in paths:
        for source in sources:
            if p.resolve() == source.resolve() or (p.exists() and source.exists() and p.samefile(source)):
                raise SnapshotError("An output would overwrite an input snapshot.")
        if p.exists() and not force:
            raise SnapshotError("Output already exists; choose another path or use --force.")
        if p.exists() and not p.is_file():
            raise SnapshotError("Output destination is not a regular file.")
    for index, p in enumerate(paths):
        for other in paths[index+1:]:
            if p.exists() and other.exists() and p.samefile(other):
                raise SnapshotError("Output paths alias the same file.")
    return paths


def atomic_text(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="",
                                         dir=path.parent, delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(text)
        os.replace(temporary, path)
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


def main(argv=None):
    parser = argparse.ArgumentParser(description="Explain a score change using matched evaluation cases.")
    sub = parser.add_subparsers(dest="command", required=True)
    audit = sub.add_parser("compare", help="Compare two local UTF-8 CSV snapshots.")
    audit.add_argument("old")
    audit.add_argument("new")
    audit.add_argument("--id", default="case_id", dest="id_column")
    audit.add_argument("--target", default="actual", dest="target_column")
    audit.add_argument("--prediction", default="prediction", dest="prediction_column")
    audit.add_argument("--metric", choices=METRICS, default="mae")
    audit.add_argument("--max-rows", type=int, default=1_000_000)
    audit.add_argument("--include-ids", action="store_true")
    audit.add_argument("--evidence-limit", type=int, default=20)
    audit.add_argument("--output", default="scoredelta-report.html")
    audit.add_argument("--json", dest="json_output")
    audit.add_argument("--fail-on-confounding", action="store_true",
                       help="Exit 1 if labels or population membership changed.")
    audit.add_argument("--force", action="store_true")
    demo = sub.add_parser("demo", help="Write synthetic snapshots and an explained comparison.")
    demo.add_argument("--directory", default="scoredelta-demo")
    demo.add_argument("--force", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.command == "demo":
            directory = Path(args.directory)
            paths = check_destinations([directory/n for n in ["old.csv","new.csv","report.html","report.json"]], force=args.force)
            # Generate through the same CSV reader and comparison code as user inputs.
            import io
            for path, data in zip(paths, [DEMO_OLD, DEMO_NEW]):
                stream = io.StringIO(newline="")
                writer = csv.writer(stream)
                writer.writerow(["case_id","actual","prediction"])
                writer.writerows(data)
                atomic_text(path, stream.getvalue())
            old, new = read_snapshot(paths[0]), read_snapshot(paths[1])
            result = compare(old, new)
            result["demo"] = "Synthetic examples with known changes; no customer or benchmark evidence."
            atomic_text(paths[2], render(result))
            atomic_text(paths[3], json.dumps(result, indent=2, allow_nan=False)+"\n")
        else:
            destinations = [args.output]+([args.json_output] if args.json_output else [])
            paths = check_destinations(destinations, [args.old,args.new], args.force)
            options = {key: getattr(args,key) for key in ["id_column","target_column","prediction_column","max_rows"]}
            old, new = read_snapshot(args.old, **options), read_snapshot(args.new, **options)
            result = compare(old, new, metric=args.metric, include_ids=args.include_ids,
                             evidence_limit=args.evidence_limit)
            atomic_text(paths[0], render(result))
            if args.json_output:
                atomic_text(paths[1], json.dumps(result, indent=2, allow_nan=False)+"\n")
        print(f"{result['metric'].upper()}: {result['scores']['old_full']:.6g} -> {result['scores']['new_full']:.6g}")
        print(f"Shared IDs: {result['counts']['shared']}; component sum: {result['reconciled_delta']:+.6g}")
        if args.command == "compare" and args.fail_on_confounding:
            c = result["counts"]
            return int(bool(c["removed"] or c["added"] or c["revised_labels_on_shared"]))
        return 0
    except (SnapshotError, OSError, UnicodeError, csv.Error) as error:
        parser.exit(2, f"ScoreDelta error: {error}\n")


if __name__ == "__main__":
    raise SystemExit(main())
