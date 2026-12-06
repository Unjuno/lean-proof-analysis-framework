"""Compare both short RH source editions in a prepared, pinned Git checkout.

Read-only source analysis. No Lean execution, builds, dependency installation,
or network access is initiated by this script. Prepare the checkout separately.
Only .lean files under the two src trees are selected. Source stays upstream.
"""
import argparse
import json
from pathlib import Path
import subprocess
import time

from lean_proof_analysis import analyze_project, compare_edition_structure, load_report

REPOSITORY = "lsernau/grh-lean"
REVISION = "72fead102f663d5c7a407964a13dc0cf9d977207"
EDITIONS = {"readable": "grh/src", "compact": "grh-compact/src"}


def manifest_for(checkout, revision, prefix):
    """Read a complete Git-tree manifest for a source subtree, no blob fetches."""
    raw = subprocess.check_output(["git", "-C", str(checkout), "ls-tree", "-r",
                                   "-z", revision, "--", prefix])
    result = {}
    for record in raw.split(b"\0"):
        if not record:
            continue
        header, encoded_path = record.split(b"\t", 1)
        mode, kind, sha = header.decode("ascii").split()
        path = encoded_path.decode("utf-8")
        if not path.startswith(prefix + "/") or not path.endswith(".lean"):
            continue
        if kind != "blob" or mode not in ("100644", "100755"):
            raise ValueError(f"Unsupported Lean source file type: {path}")
        result[path[len(prefix)+1:]] = sha
    if not result:
        raise ValueError(f"No .lean files in Git tree: {prefix}")
    return dict(sorted(result.items()))


def write_json(path, data):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--max-pairs", type=int, default=0,
                        help="Similarity comparison budget per edition; zero disables search")
    parser.add_argument("--limit", type=int, default=30)
    args = parser.parse_args(argv)
    checkout = args.checkout.resolve()
    revision = subprocess.check_output(["git", "-C", str(checkout), "rev-parse", "HEAD"],
                                       text=True).strip()
    if revision != REVISION:
        raise ValueError(f"Expected {REVISION}; checkout HEAD is {revision}")
    if args.max_pairs < 0:
        raise ValueError("--max-pairs must be nonnegative")
    args.out.mkdir(parents=True, exist_ok=False)
    metrics = {}
    for label, prefix in EDITIONS.items():
        manifest = manifest_for(checkout, revision, prefix)
        manifest_path = args.out / (label + "-manifest.json")
        write_json(manifest_path, manifest)
        start = time.perf_counter()
        result = analyze_project(checkout / prefix, args.out / label,
                                 repository=REPOSITORY, commit=revision,
                                 expected_blobs=manifest_path, source_prefix=prefix,
                                 entry_points=["riemannHypothesis"], max_pairs=args.max_pairs)
        metrics[label] = {
            "wall_seconds": time.perf_counter() - start,
            "files": result["summary"]["files"],
            "lines": result["summary"]["lines"],
            "declarations": result["summary"]["declarations"],
            "candidate_links": result["summary"]["candidate_declaration_links"],
            "manifest_complete": result["provenance"]["manifest_complete"],
            "source_hashes_checked": result["provenance"]["source_hashes_checked"],
        }
        print(label, json.dumps(metrics[label], ensure_ascii=False), flush=True)
        del result
    start = time.perf_counter()
    result = compare_edition_structure(
        load_report(args.out / "readable" / "analysis.json"),
        load_report(args.out / "compact" / "analysis.json"),
        limit=args.limit, group_depth=1)
    write_json(args.out / "edition-structure.json", result)
    metrics["comparison"] = {"wall_seconds": time.perf_counter() - start,
                             "name_counts": result["data"]["name_counts"]}
    write_json(args.out / "run-metrics.json", metrics)
    print("comparison", json.dumps(metrics["comparison"], ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
