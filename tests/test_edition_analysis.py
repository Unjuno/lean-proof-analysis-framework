"""Tests for measured source inventories and non-semantic correspondence."""
import json
from copy import deepcopy
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from lean_proof_analysis.edition_analysis import compare_edition_structure
from lean_proof_analysis.cli import main


def row(name, line, statement=": True", body="by trivial", kind="theorem",
        path="src/New/Proof.lean", complete=True):
    return dict(id=f"{path}:{line}:{name}", name=name, kind=kind, path=path,
                line=line, end_line=line, source_url=f"https://example.org/{path}#L{line}",
                statement=statement, body=body,
                text_truncated={"statement": not complete, "body": not complete})


def report(ds, files=()):
    return dict(schema="lean-atlas-v0.2", mode="source-only-unelaborated",
                not_proof_check=True, declarations=ds, candidate_links=[],
                provenance={"files": list(files), "manifest_complete": True,
                            "repository": "example/source", "commit": "a"*40})


def file(path, lines, size, sha="a"*64):
    return dict(path=path, lines=lines, bytes=size, sha256=sha)


class EditionAnalysisTest(unittest.TestCase):
    def test_inventory_and_paired_lengths(self):
        p="src/New/Proof.lean"
        left=report([row("A",1,body="by exact True.intro"), row("B",2), row("D",3), row("D",4)],
                    [file(p,10,100),file("src/Lib/Extra.lean",5,50)])
        right=report([row("A",1,body="by trivial"),row("B",2,kind="lemma"),row("E",3)],
                     [file(p,6,60,"b"*64),file("src/Other.lean",2,20)])
        r=compare_edition_structure(left,right)["data"]
        self.assertEqual(r["right_minus_left"],{"files":0,"declarations":-1,"source_lines":-7,"source_bytes":-70})
        self.assertEqual(r["name_counts"],{"ambiguous_names":1,"right_only_unique_names":1,"shared_unique_names":2})
        self.assertEqual(r["same_name_field_counts"]["kind_changed"],1)
        self.assertEqual(r["same_name_field_counts"]["statement_equal"],2)
        self.assertEqual(r["same_name_field_counts"]["body_changed"],1)
        self.assertEqual(r["same_name_character_counts"]["body_shorter"],1)
        self.assertEqual(r["largest_same_name_body_reductions"][0]["name"],"A")
        self.assertEqual(r["file_comparison_by_relative_path"],{"changed_sha256":1,"left_only_in_sample":1,"right_only_in_sample":1})
        self.assertEqual(r["directory_groups"][0]["directory"],"src/Lib")

    def test_cross_name_exact_groups_and_ambiguity(self):
        left=report([row("A",1,": Nat","42","def"),row("B",2,": P","by exact h"),
                     row("C",3,": P","by exact h"),row("D",4,": Q","by exact h"),
                     row("E",5,": P","by exact h",complete=False)])
        right=report([row("X",1,": Nat","42","def"),row("Y",2,": P","by exact h"),
                      row("Z",3,": Q","by simp"),row("T",4,": Q","by exact h","lemma")])
        d=compare_edition_structure(left,right)["data"]
        full=d["cross_name_full_capture_candidates"]
        self.assertEqual(full["groups_total"],2)
        self.assertEqual(full["one_to_one_candidate_groups"],1)
        self.assertEqual(full["ambiguous_groups"],1)
        self.assertEqual(full["left_members_matched"],3)
        sig=d["cross_name_statement_candidates"]
        self.assertEqual(sig["groups_total"],2)
        self.assertEqual(sig["one_to_one_candidate_groups"],0)
        self.assertEqual(sig["left_members_matched"],3)
        self.assertEqual(sig["right_members_matched"],3)
        self.assertFalse(compare_edition_structure(left,right)["coverage"]["renames_inferred"])
        capped=compare_edition_structure(left,right,limit=1)["data"]
        self.assertTrue(capped["cross_name_full_capture_candidates"]["groups_truncated"])
        self.assertEqual(capped["cross_name_full_capture_candidates"]["groups_total"],2)

    def test_unknown_capture_and_file_metadata_not_equal(self):
        a=report([row("A",1,complete=False)], [file("src/New/Proof.lean",1,2)])
        b=report([row("A",1)], [dict(path="src/New/Proof.lean")])
        r=compare_edition_structure(a,b)["data"]
        self.assertEqual(r["same_name_field_counts"]["body_unknown"],1)
        self.assertNotIn("body_equal",r["same_name_field_counts"])
        self.assertIsNone(r["right_inventory"]["source_bytes"])
        self.assertEqual(r["file_comparison_by_relative_path"],{"hash_unknown":1})
        b["provenance"].pop("files")
        r=compare_edition_structure(a,b)["data"]
        self.assertIsNone(r["file_comparison_by_relative_path"])
        self.assertIsNone(r["right_inventory"]["files"])

    def test_literals_not_normalized_or_mapped_as_rename(self):
        a=report([row("A",1,": String",'"a b"',"def")])
        b=report([row("B",1,": String",'"a  b"',"def")])
        r=compare_edition_structure(a,b)["data"]
        self.assertEqual(r["cross_name_full_capture_candidates"]["groups_total"],0)
        self.assertEqual(r["cross_name_statement_candidates"]["groups_total"],0)

    def test_caps_and_input_not_mutated(self):
        a=report([row("A",1),row("B",2)])
        before=deepcopy(a)
        for kwargs in ({"max_declarations":1},{"limit":0},{"group_depth":False}):
            with self.assertRaises(ValueError):
                compare_edition_structure(a,a,**kwargs)
        compare_edition_structure(a,a)
        self.assertEqual(a,before)

    def test_cli_parity(self):
        with TemporaryDirectory() as d:
            a,b=report([row("A",1)]),report([row("B",1)])
            l,r=Path(d)/"l.json",Path(d)/"r.json"
            l.write_text(json.dumps(a),encoding="utf-8")
            r.write_text(json.dumps(b),encoding="utf-8")
            out=StringIO()
            with redirect_stdout(out):
                code=main(["edition-structure",str(l),str(r),"--limit","1","--json"])
            self.assertEqual(code,0)
            self.assertEqual(json.loads(out.getvalue()),compare_edition_structure(a,b,limit=1))


if __name__=="__main__":
    unittest.main()
