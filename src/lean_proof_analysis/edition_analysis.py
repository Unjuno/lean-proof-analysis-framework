"""Source-edition inventory and exact-capture correspondence.

This is a structural/source measurement, not an equivalence or rename checker.
No Lean execution, network, or all-pairs search occurs in this analyzer.
"""
from collections import Counter, defaultdict
from copy import deepcopy
import hashlib
import json
from pathlib import PurePosixPath

from .reading import _Index, _completeness
from .toolset import _bound


def _index(report, cap):
    if (not isinstance(report, dict) or not isinstance(report.get("declarations"), list)
            or len(report["declarations"]) > cap):
        raise ValueError("Missing declaration inventory or max_declarations exceeded")
    # This operation does not use reference edges. Avoid copying and validating
    # hundreds of thousands of irrelevant edges. All declaration and file
    # validations of the source-reading index still apply.
    return _Index(dict(report, candidate_links=[]))


def _complete(d, field):
    return _completeness(d, field) == "complete_capture"


def _bucket(path, depth):
    parts = PurePosixPath(path).parts[:-1]
    return "/".join(parts[:depth]) if parts else "(root)"


def _measure(index, depth):
    file_available = isinstance(index.report["provenance"].get("files"), list)
    by_group = defaultdict(lambda: {"files": [], "declarations": []})
    for row in index.files.values():
        by_group[_bucket(row["path"], depth)]["files"].append(row)
    for row in index.records:
        by_group[_bucket(row["path"], depth)]["declarations"].append(row)

    def counts(files, ds):
        row = {"files": len(files) if file_available else None,
               "declarations": len(ds), "kinds": dict(sorted(Counter(d["kind"] for d in ds).items()))}
        for field in ("lines", "bytes"):
            vals = [f.get(field) for f in files]
            valid = file_available and all(type(v) is int and v >= 0 for v in vals)
            row["source_" + field] = sum(vals) if valid else None
        for field in ("statement", "body"):
            complete = [d for d in ds if _complete(d, field)]
            row[field] = {"captured_characters": sum(len(d[field]) for d in ds),
                          "complete_fields": len(complete), "fields": len(ds)}
        return row

    return (counts(list(index.files.values()), index.records),
            {k: counts(v["files"], v["declarations"]) for k, v in by_group.items()},
            file_available)


def _delta(a, b):
    return b - a if a is not None and b is not None else None


def _sha(row):
    val = row.get("sha256")
    if isinstance(val, str) and len(val) == 64 and all(c in "0123456789abcdefABCDEF" for c in val):
        return val.lower()
    return None


def _file_comparison(a, b, available):
    if not available:
        return None
    c = Counter()
    for p in set(a.files) | set(b.files):
        if p not in a.files:
            c["right_only_in_sample"] += 1
        elif p not in b.files:
            c["left_only_in_sample"] += 1
        else:
            x, y = _sha(a.files[p]), _sha(b.files[p])
            c["hash_unknown" if x is None or y is None else
              "same_sha256" if x == y else "changed_sha256"] += 1
    return dict(sorted(c.items()))


def _exact_groups(a, b, left_only, right_only, *, statement_only, limit):
    def eligible(index, names):
        groups = defaultdict(list)
        for name in names:
            d = index.by_name[name][0]
            if not _complete(d, "statement") or not d["statement"].strip():
                continue
            if statement_only:
                if d["kind"] not in ("theorem", "lemma"):
                    continue
                key = ("theorem-or-lemma", d["statement"])
            else:
                if not _complete(d, "body") or not d["body"].strip():
                    continue
                key = (d["kind"], d["statement"], d["body"])
            groups[key].append(d)
        return groups

    left, right = eligible(a, left_only), eligible(b, right_only)
    common = sorted(left.keys() & right.keys(),
                    key=lambda k: (left[k][0]["name"], right[k][0]["name"], k))
    rows = []
    one_to_one = 0
    left_matched = right_matched = 0
    for k in common:
        ls, rs = left[k], right[k]
        unique = len(ls) == len(rs) == 1
        one_to_one += int(unique)
        left_matched += len(ls)
        right_matched += len(rs)
        if len(rows) < limit:
            rows.append({"capture_sha256": hashlib.sha256(
                json.dumps(k, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest(),
                "left": [a.brief(d) for d in ls[:10]], "right": [b.brief(d) for d in rs[:10]],
                "left_count": len(ls), "right_count": len(rs),
                "members_truncated": len(ls) > 10 or len(rs) > 10,
                "one_to_one_candidate": unique})
    return {"policy": ("exact nonempty captured statement, theorem/lemma only" if statement_only else
                       "exact kind, nonempty captured statement and nonempty captured body"),
            "left_eligible": sum(map(len, left.values())), "right_eligible": sum(map(len, right.values())),
            "groups_total": len(common), "one_to_one_candidate_groups": one_to_one,
            "ambiguous_groups": len(common) - one_to_one,
            "left_members_matched": left_matched, "right_members_matched": right_matched,
            "groups": rows, "groups_truncated": len(common) > limit,
            "interpretation": "Candidate correspondence only; not evidence of a rename, theorem equivalence or unchanged context."}


def compare_edition_structure(left, right, *, limit=50, max_declarations=100000, group_depth=2):
    """Measure two source inventories and exact cross-name capture groups.

    The matching population is unique exact names for the same-name comparison,
    and unique names absent on the other side for candidate correspondence.
    Duplicated names are reported separately. Text equality is exact equality
    of the saved captures; no normalization or Lean elaboration is applied.
    """
    _bound("limit", limit, 1, 1000)
    _bound("max_declarations", max_declarations, 1, 1000000)
    _bound("group_depth", group_depth, 1, 20)
    a, b = _index(left, max_declarations), _index(right, max_declarations)
    ma, ga, fa = _measure(a, group_depth)
    mb, gb, fb = _measure(b, group_depth)
    changes = {}
    for field in ("files", "declarations", "source_lines", "source_bytes"):
        changes[field] = _delta(ma[field], mb[field])
    groups = []
    for g in sorted(ga.keys() | gb.keys()):
        x, y = ga.get(g), gb.get(g)
        groups.append({"directory": g, "left": x, "right": y,
                       "source_line_delta": _delta(x["source_lines"] if x else (0 if fa else None),
                                                   y["source_lines"] if y else (0 if fb else None)),
                       "declaration_delta": (y["declarations"] if y else 0) - (x["declarations"] if x else 0)})
    groups.sort(key=lambda g: (g["source_line_delta"] is None, g["source_line_delta"] or 0, g["directory"]))

    names = Counter()
    same = Counter()
    sizes = Counter()
    left_only, right_only = [], []
    reductions = []
    for name in sorted(a.by_name.keys() | b.by_name.keys()):
        aa, bb = a.by_name.get(name, []), b.by_name.get(name, [])
        if len(aa) > 1 or len(bb) > 1:
            names["ambiguous_names"] += 1
        elif not aa:
            names["right_only_unique_names"] += 1
            right_only.append(name)
        elif not bb:
            names["left_only_unique_names"] += 1
            left_only.append(name)
        else:
            names["shared_unique_names"] += 1
            x, y = aa[0], bb[0]
            same["kind_equal" if x["kind"] == y["kind"] else "kind_changed"] += 1
            for field in ("statement", "body"):
                if not (_complete(x, field) and _complete(y, field)):
                    same[field + "_unknown"] += 1
                    continue
                same[field + ("_equal" if x[field] == y[field] else "_changed")] += 1
                d = len(y[field]) - len(x[field])
                sizes[field + "_compared_pairs"] += 1
                sizes[field + "_left_characters"] += len(x[field])
                sizes[field + "_right_characters"] += len(y[field])
                sizes[field + ("_shorter" if d < 0 else "_longer" if d > 0 else "_same_length")] += 1
                if field == "body" and d < 0:
                    reductions.append((d, name, x, y))
    reductions.sort(key=lambda x: (x[0], x[1]))
    data = {"left_inventory": ma, "right_inventory": mb, "right_minus_left": changes,
            "file_comparison_by_relative_path": _file_comparison(a, b, fa and fb),
            "directory_groups": groups[:limit], "directory_groups_total": len(groups),
            "directory_groups_truncated": len(groups) > limit,
            "name_counts": dict(sorted(names.items())), "same_name_field_counts": dict(sorted(same.items())),
            "same_name_character_counts": dict(sorted(sizes.items())),
            "largest_same_name_body_reductions": [
                {"name": n, "left": a.brief(x), "right": b.brief(y),
                 "left_characters": len(x["body"]), "right_characters": len(y["body"]),
                 "character_delta": d} for d, n, x, y in reductions[:limit]],
            "body_reduction_rows_total": len(reductions), "body_reduction_rows_truncated": len(reductions) > limit,
            "cross_name_full_capture_candidates": _exact_groups(a, b, left_only, right_only, statement_only=False, limit=limit),
            "cross_name_statement_candidates": _exact_groups(a, b, left_only, right_only, statement_only=True, limit=limit),
            "limits": {"limit": limit, "group_depth": group_depth, "max_declarations": max_declarations}}
    return {"schema": "lpaf-analysis-v0.1", "operation": "compare_edition_structure",
            "not_proof_check": True, "provenance": {"left": deepcopy(left["provenance"]), "right": deepcopy(right["provenance"])},
            "coverage": {"scope": "captured-source-inventories", "semantic_equivalence_checked": False,
                         "renames_inferred": False, "edges_used": False,
                         "left_file_inventory_available": fa, "right_file_inventory_available": fb,
                         "notes": ["Source lines include comments and blank lines. Character counts are Unicode code points in captured fields, not tokens.",
                                   "Source boundaries, names and kinds are heuristic. Omitted or altered declarations in a sample do not establish deletion or preservation of a theorem.",
                                   "Cross-name groups use exact string keys, not a similarity threshold, and two candidate populations can overlap."]},
            "data": data}
