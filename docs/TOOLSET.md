# Proof analysis toolset — survey and first integrations (2026-12-05)

Purpose: a composable scientific toolkit for analyzing existing formal proofs. Do not replace human mathematical interpretation or claim proof correctness. Human and AI clients use the same library. External references below are **not installed integrations**; the catalog never downloads, executes, installs, or configures third-party tools. Independently authored LPAF code is Unlicense; upstream code/data retains its own license.

## Discovery

```sh
lpaf tools --json
lpaf tools --origin external --category graph
lpaf tools --query frontier
```

Python: `list_analysis_tools(origin='external', category='retrieval')` from `lean_proof_analysis`. Catalog entries include purpose, source, status and caveats. Native command names are discoverable, but this is not an MCP tool-server or an exhaustive argument schema. Use `lpaf COMMAND --help` and API documentation for invocation parameters.

## Sources and adoption strategy

| Source | Useful method | Integration decision |
|---|---|---|
| [GRH Polymath, 24 Nov](https://terrytao.wordpress.com/2026/11/24/g-r-h-polymath/) | collaborative literature and mathematical reconstruction | use questions as evaluation tasks, not as proof certificates |
| [RIEMANN-REV](https://nasqret.github.io/riemann-rev/) | layers, source concordances, background library, dated editions | dependency frontier and edition comparison now; source-to-literature concordance next |
| [Short GRH Lean and guide](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh/GUIDE.md) | main arguments separate from background (New/Lib); readable/compact versions | pinned comparison case; do not identify directories with graph layers |
| [Rubinstein's verification and exposition](https://www.math.uwaterloo.ca/~mrubinst/alpoge_claude_grh/) | outline plus independent run records | separate source observation and check receipts |
| [RH Lean Roadmap](https://rh-lean-roadmap.github.io/rh-lean-roadmap/) and [treemap](https://pengowray.github.io/riemann-zeta-proof-visualizer/) | links between statements/source; module size visualization | add concordance and size views after scope metadata |
| [Loogle](https://loogle.lean-lang.org/) and [LeanSearch](https://leansearch.net/) | typed-pattern and natural-language retrieval | optional external search; record index versions and candidate evidence |
| [result-graph](https://github.com/PierreSenellart/result-graph) and [import-graph](https://github.com/leanprover-community/import-graph) | per-declaration neighborhoods, contracted paths, import graphs | optional graph adapters, keeping type/body vs module imports separate |
| [ProofGraph](https://proofgraph.org/post/proofgraph-launch/) and [mathlib-network](https://github.com/CloK-Lab/mathlib-network) | network science, community and spectral analyses, published graphs | compare against these tools before duplicating algorithms |
| [LeanDojo-v2](https://github.com/lean-dojo/LeanDojo-v2), [Lean REPL](https://github.com/leanprover-community/repl), [LeanInteract](https://github.com/augustepoiroux/LeanInteract) | traces, tactic states, InfoTree and programmatic access | optional adapters; exact target toolchain compatibility and trusted execution required |
| [leanblueprint](https://github.com/PatrickMassot/leanblueprint), [doc-gen4](https://github.com/leanprover/doc-gen4) | document-source linking and author-supplied dependencies | planned concordance import/export; name existence does not imply semantic agreement |
| [Proof-Refactor](https://github.com/pelicanhere/proof-refactor), [paper](https://arxiv.org/abs/2606.03743) | extract repeated proof blocks and propose helper lemmas | use as an optional comparison baseline; refactoring executes and may modify code, outside read-only default |
| [Holtz, The Riemann Hypothesis for humans (2 Dec)](https://arxiv.org/abs/2612.03144) | short conditional reduction, explicit remaining arithmetic obligation | a useful example of why summary length is not a completeness metric; the remaining bound is not derived in the note |

The catalog records the public descriptions, not a local execution, license audit or version compatibility certification of these external tools. Do not automatically import or execute their commands. The full upstream RH archive and short projects are not recompiled here.

## New native operations

### Dependency frontier (bounded, one evidence layer)

```sh
lpaf frontier work/corpus.sqlite MyProject.main --accept MyProject.known_lemma --role value --json
# Explicitly opt into lexical candidates for source-only corpora:
lpaf frontier work/source.sqlite 'src/Main.lean:4:riemannHypothesis' --evidence lexical_candidate --json
```

Python: `dependency_frontier(corpus, root, accepted=[...], role='value')`. The graph direction is consumer-to-reference. An accepted declaration is displayed but its outgoing adjacency is not expanded. A shared dependency reachable through another unblocked route remains visible. Missing targets and other evidence layers are boundaries, not known leaves. The tool also explores a baseline without accepted stops and reports the set difference only if both recorded-graph traversals reach their closure without depth/node caps. It does not find a minimal sufficient set, prove an implication, or assert that accepted declarations are true. `max_records` bounds declaration and reference scans individually; an exceeded scan cap fails with a clear error. `max_depth`, `max_nodes` and `limit` are separate traversal/output limits (counts of hops/records, dimensionless integers). The graph is loaded into memory within these bounds; this is not a full-memory guarantee. The original corpus metadata, all encountered boundary reasons and counts remain visible.

### Compare source editions

```sh
lpaf edition-diff work/original/analysis/analysis.json work/compact/analysis/analysis.json --json
python examples/riemann/compare_editions.py --out work/rh-edition-compare
```

Python: `compare_source_editions(left_report, right_report)`. Unique exact full names are paired; duplicates are marked ambiguous, and missing names mean only absent from the supplied sample. Statement and body captures are compared independently. No equivalence, semantic similarity, rename mapping or proof preservation is inferred. Unknown/truncated input is not an equality result. The function returns total per-status counts and a bounded, deterministic row list with source anchors. Each ambiguous row lists at most ten candidate identities per side and total counts. `max_declarations` bounds the inventory of each input; reports are already in memory. The RH example downloads and hash-checks only Main and Statements in the original, readable, and compact versions. Run it only when you intend to use network access. The shortened source requires Lean 4.35.0; LPAF's native exporter was tested with 4.33.1, so compatibility is not assumed. The example is source-only.

## v0.5 source-edition structure

Run the new `edition-structure` operation to measure file/directory inventories, same-name capture changes, and exact cross-name candidate groups. Both complete short source trees were analyzed in a pinned checkout. See [usage, measured data and limitations](EDITION_ANALYSIS.md). The native exporter has not been run on these short projects.

## Next integration priorities

1. Concordance: import annotations linking source declarations, theorem labels, literature citations and human explanations, with typed evidence and provenance.
2. Version comparison for elaborated terms: structural correspondence, validated renames, and dependency differences. Compare source files separately from proof terms and public theorem statements.
3. Optional tool adapters: first read existing JSON exports (no execution); test graph orientation, normalization, and provenance on pinned fixtures. Add explicit opt-in execution only for trusted toolchains and workloads.
4. Structure abstraction: anti-unification with binding context, proof-pattern alignment, and a lossless dictionary representation with reconstruction tests.
5. Scale: evaluate extraction cost on shortened RH, then independent corpora. Benchmark graph algorithms separately; don't claim compression or time savings from line counts alone.

## Technical evaluation

H: explicit cuts and edition pairing expose the differences a reader or agent needs without erasing shared paths or unresolved declarations. T: synthetic diamonds/cycles, missing targets, evidence separation, capped traversal, duplicate names, altered body/statement, and incomplete captures; the small RH entrypoint comparison is a reproducible source-only case. D: pass when known fixture counts and ambiguity match expectations and incompleteness remains visible; fail when a bounded traversal reports an exact omission count or incomplete text is asserted identical. Human reading benefit and full-corpus scalability remain uncertain. C/U: name changes, imports, hidden/implicit arguments, toolchain differences, generated code, missing edges, and multiple routes can change conclusions. No mathematical correctness judgment is performed.
