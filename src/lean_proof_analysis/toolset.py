"""Discovery and bounded scientific analyses inspired by proof-review projects.

External entries are documentary references, not installed plugins. No network,
Lean execution, or third-party command invocation occurs in these functions.
"""
from collections import Counter, defaultdict, deque
from copy import deepcopy
from typing import Any

# Descriptions are original summaries of the linked public project material.
# A catalog entry is not a claim of compatibility or a tested integration.
_EXTERNAL = (
    ('grh-polymath', 'GRH Polymath', 'https://terrytao.wordpress.com/2026/11/24/g-r-h-polymath/', 'community', 'Coordinate mathematical reconstruction and literature review.', 'Use as a source of research questions; not an executable tool.'),
    ('riemann-rev', 'RIEMANN-REV', 'https://nasqret.github.io/riemann-rev/', 'exposition', 'Layered proof exploration, literature concordance and edition tracking.', 'Treat the working draft as interpretation, not human-refereed mathematics.'),
    ('short-grh', 'Short GRH Lean', 'https://github.com/lsernau/grh-lean', 'corpus', 'Readable and compact versions for edition comparison; separate New and Lib.', 'Apache-2.0 upstream; requires its own Lean pin. Do not relicense the corpus.'),
    ('rubinstein', 'Rubinstein verification and exposition', 'https://www.math.uwaterloo.ca/~mrubinst/alpoge_claude_grh/', 'exposition', 'Compare a proof outline with a machine-check record.', 'Reports are external evidence; not an LPAF verification.'),
    ('rh-roadmap', 'RH Lean Roadmap', 'https://rh-lean-roadmap.github.io/rh-lean-roadmap/', 'exposition', 'Map numbered mathematical statements to Lean declarations.', 'Use as a concordance reference; independently review matches.'),
    ('rh-treemap', 'RH proof visualizer', 'https://pengowray.github.io/riemann-zeta-proof-visualizer/', 'visualization', 'Inspect module size and directory hierarchy as a treemap.', 'Identifier matches and topic labels are heuristics.'),
    ('leanblueprint', 'leanblueprint', 'https://github.com/PatrickMassot/leanblueprint', 'blueprint', 'Link mathematical exposition to Lean names and a user-authored dependency graph.', 'checkdecls checks name existence, not mathematical equivalence.'),
    ('result-graph', 'result-graph', 'https://github.com/PierreSenellart/result-graph', 'graph', 'Produce declaration neighborhoods, contracted spines and reduced graphs.', 'Apache-2.0; match the target Lean version; use its edge-direction convention explicitly.'),
    ('import-graph', 'import-graph', 'https://github.com/leanprover-community/import-graph', 'graph', 'Generate Lake module import graphs and JSON/HTML views.', 'Module imports are not theorem dependencies; builds and Graphviz may be needed.'),
    ('proofgraph', 'ProofGraph', 'https://proofgraph.org/', 'graph', 'Study declaration networks with graph and spectral methods.', 'External research project; integration and schema compatibility not tested.'),
    ('mathlib-network', 'mathlib-network', 'https://github.com/CloK-Lab/mathlib-network', 'graph', 'Compute communities, centrality and robustness on Mathlib networks.', 'MIT; published graph has its own extraction and selection conditions.'),
    ('loogle', 'Loogle', 'https://loogle.lean-lang.org/', 'retrieval', 'Search declarations by constants, subexpressions or conclusion patterns.', 'Hosted index has its own Mathlib revision; do not assume target-version matches.'),
    ('leansearch', 'LeanSearch', 'https://leansearch.net/', 'retrieval', 'Retrieve Mathlib theorems using natural-language queries.', 'Candidate retrieval only; service availability and index revision may vary.'),
    ('leandojo-v2', 'LeanDojo-v2', 'https://github.com/lean-dojo/LeanDojo-v2', 'extraction', 'Reuse tracing, tactic states, premise annotations and dataset management.', 'MIT; optional external system; toolchain compatibility and heavy dependencies must be checked.'),
    ('lean-repl', 'Lean REPL', 'https://github.com/leanprover-community/repl', 'extraction', 'Obtain tactic states and diagnostics through JSON in a prepared Lean environment.', 'Executes Lean code; use only on trusted projects with explicit authorization.'),
    ('leaninteract', 'LeanInteract', 'https://github.com/augustepoiroux/LeanInteract', 'extraction', 'Access declaration data and InfoTree via a Python interface to Lean REPL.', 'MIT; advertised version range must be checked against the target pin.'),
    ('doc-gen4', 'doc-gen4', 'https://github.com/leanprover/doc-gen4', 'documentation', 'Generate declaration documentation and source links for built projects.', 'Requires target build and matching toolchain; links are not proof judgments.'),
    ('proof-refactor', 'Proof-Refactor', 'https://github.com/pelicanhere/proof-refactor', 'refactoring', 'Discover local proof blocks and propose reusable helper declarations.', 'Agentic external workflow; may execute and modify code. Not automatically invoked by LPAF.'),
    ('holtz-criterion', 'The Riemann Hypothesis for humans', 'https://arxiv.org/abs/2612.03144', 'research', 'Study a short conditional reduction as an example of explicit unresolved obligations.', 'Six-page note, not a complete compression of the Lean proof; arithmetic bound not derived.'),
)
_NATIVE = (
    ('export', 'export_lean', 'extraction', 'Extract elaborated declarations and references from prepared Lean modules.'),
    ('graph', 'analyze_dependencies', 'graph', 'Analyze degrees, components, depth and module coupling.'),
    ('overlap', 'dependency_overlap', 'graph', 'Compare reference sets.'),
    ('bottlenecks', 'dependency_bottlenecks', 'graph', 'Compute recorded-graph dominators.'),
    ('terms', 'profile_terms', 'structure', 'Measure expression DAG sizes and constructor distribution.'),
    ('patterns', 'find_repeated_subterms', 'structure', 'Mine repeated expression subterms.'),
    ('term-compare', 'compare_term_structure', 'structure', 'Compare two recorded expression structures.'),
    ('search', 'list_declarations', 'retrieval', 'Search an existing source report.'),
    ('inspect', 'get_declaration', 'documentation', 'Retrieve captured declaration text.'),
    ('compare', 'compare_declarations', 'documentation', 'Compare captured text and reference candidates.'),
    ('slice', 'dependency_slice', 'graph', 'Explore a bounded source-candidate neighborhood.'),
    ('similar', 'find_similar', 'retrieval', 'Retrieve stored similarity candidates.'),
    ('frontier', 'dependency_frontier', 'graph', 'Explore a recorded reference graph to explicit accepted boundaries.'),
    ('edition-diff', 'compare_source_editions', 'comparison', 'Compare exact captured statements and bodies across source reports.'),
    ('edition-structure', 'compare_edition_structure', 'comparison', 'Measure two source inventories, paired captures, and cross-name correspondence candidates.'),
    ('tools', 'list_analysis_tools', 'discovery', 'Discover native operations and external resources.'),
)


def list_analysis_tools(*, category=None, origin='all', query=''):
    """Return a deterministic, machine-readable catalogue, with no execution."""
    if origin not in ('all', 'native', 'external') or not isinstance(query, str) or (category is not None and not isinstance(category, str)):
        raise ValueError('Invalid catalog filter')
    rows = []
    for key, api, cat, desc in _NATIVE:
        rows.append(dict(id=key, name=api, category=cat, description=desc, origin='native', status='implemented', cli='lpaf '+key, api=api))
    for key, name, url, cat, desc, caution in _EXTERNAL:
        rows.append(dict(id=key, name=name, url=url, category=cat, description=desc, origin='external', status='reference_only_not_integrated', caution=caution, reviewed_date='2026-12-05'))
    needle = query.casefold()
    rows = [r for r in rows if (origin=='all' or r['origin']==origin) and (category is None or r['category']==category) and any(needle in str(v).casefold() for v in r.values())]
    return {'schema':'lpaf-analysis-v0.1','operation':'list_analysis_tools','not_proof_check':True,'data':{'tools':rows,'total':len(rows),'filters':{'category':category,'origin':origin,'query':query},'external_execution':False}}


def _bound(name, n, minimum, maximum):
    if type(n) is not int or not minimum <= n <= maximum:
        raise ValueError(f'{name} must be an integer in [{minimum}, {maximum}]')


def _brief(d):
    return {k: deepcopy(d.get(k)) for k in ('id','name','kind','module','source_url','source_location','evidence')}


def dependency_frontier(corpus, root, *, accepted=(), role='all', evidence='lean_elaborated', max_depth=20, max_nodes=1000, max_records=2_000_000, limit=1000):
    """Explore one evidence layer; accepted nodes are explicit stops, not proven premises.

    Scan limits fail closed rather than imply a complete scan. Traversal limits
    are separately reported. This is graph reachability, not a minimal cut,
    mathematical implication or a claim that the accepted set suffices.
    """
    if role not in ('all','type','value') or evidence not in ('lean_elaborated','lexical_candidate'):
        raise ValueError('Invalid role or evidence')
    if not isinstance(root,str) or not root or not isinstance(accepted,(tuple,list,set,frozenset)) or any(not isinstance(x,str) or not x for x in accepted):
        raise ValueError('Root and accepted selectors must be nonempty strings')
    for name,n,lo,hi in [('max_depth',max_depth,0,10000),('max_nodes',max_nodes,1,100000),('max_records',max_records,1,10000000),('limit',limit,1,100000)]:
        _bound(name,n,lo,hi)
    nodes = {}
    for d in corpus.iter_declarations(include_expressions=False):
        if len(nodes)>=max_records: raise ValueError('Declaration scan exceeds max_records; use a narrower corpus')
        if d['id'] in nodes: raise ValueError('Duplicate declaration ID')
        nodes[d['id']]=d
    by_name=defaultdict(list)
    for d in nodes.values(): by_name[d['name']].append(d['id'])
    def resolve(s):
        ids=[s] if s in nodes else by_name.get(s,[])
        if len(ids)!=1: raise ValueError(f'Selector not uniquely resolved in selected corpus: {s}')
        if nodes[ids[0]].get('evidence')!=evidence: raise ValueError(f'Selector does not belong to requested evidence layer: {s}')
        return ids[0]
    rid=resolve(root)
    stops={resolve(x) for x in accepted}
    adjacency=defaultdict(set)
    scan=0
    for r in corpus.iter_references(role=role):
        scan+=1
        if scan>max_records: raise ValueError('Reference scan exceeds max_records; use a narrower corpus')
        if r['evidence']!=evidence: continue
        if r['from'] in nodes and nodes[r['from']].get('evidence')==evidence:
            adjacency[r['from']].add(r['to'])
    def traverse(stop_set):
        seen={rid:0}; via={rid:None}; q=deque([rid]); boundary=set(); visited_edges=set()
        while q:
            u=q.popleft()
            if u in stop_set: continue
            for v in sorted(adjacency[u]):
                visited_edges.add((u,v))
                if v not in nodes: boundary.add((u,v,'outside_selection')); continue
                if nodes[v].get('evidence')!=evidence: boundary.add((u,v,'other_evidence')); continue
                if v in seen: continue
                if seen[u]>=max_depth: boundary.add((u,v,'depth_limit')); continue
                if len(seen)>=max_nodes: boundary.add((u,v,'node_limit')); continue
                seen[v]=seen[u]+1;via[v]=u;q.append(v)
        # An omitted neighbor may have been reached by a different path later.
        boundary={x for x in boundary if x[1] not in seen}
        reached_stops=stop_set.intersection(seen)
        bounded=any(reason in ('depth_limit','node_limit') for _,_,reason in boundary)
        return seen,via,boundary,visited_edges,reached_stops,bounded
    baseline=traverse(set()); reduced=traverse(stops)
    seen,via,boundary,edges,reached,bounded=reduced
    omitted=set(baseline[0])-set(seen)
    # Exact difference of the recorded reachability sets is available only if
    # both traversals reached their observed closure without traversal bounds.
    exact=not baseline[5] and not bounded
    counts=Counter(reason for _,_,reason in boundary)
    result={'root':_brief(nodes[rid]),'evidence':evidence,'role':role,
            'nodes':[{'declaration':_brief(nodes[i]),'depth':seen[i],'via':via[i],'accepted_stop':i in reached} for i in sorted(seen,key=lambda i:(seen[i],i))[:limit]],
            'visited_nodes':len(seen),'nodes_output_truncated':len(seen)>limit,
            'baseline_visited_nodes':len(baseline[0]),'observed_difference_count':len(omitted) if exact else None,
            'observed_difference_exact_within_recorded_graph':exact,
            'omitted_by_accepted_boundary_ids':sorted(omitted)[:limit] if exact else [],
            'omitted_ids_truncated':exact and len(omitted)>limit,
            'reached_accepted_ids':sorted(reached)[:limit],'unreached_accepted_ids':sorted(stops-reached)[:limit],
            'reached_accepted_count':len(reached),'unreached_accepted_count':len(stops-reached),
            'accepted_output_truncated':len(reached)>limit or len(stops-reached)>limit,
            'boundary_counts':dict(sorted(counts.items())),
            'boundary':[{'from':u,'to':v,'reason':reason} for u,v,reason in sorted(boundary)[:limit]],
            'boundary_total':len(boundary),'boundary_truncated':len(boundary)>limit,
            'visited_edges':len(edges),'baseline_boundary_counts':dict(Counter(reason for _,_,reason in baseline[2])),
            'traversal_bound_reached':bounded,'baseline_bound_reached':baseline[5],
            'limits':{'max_depth':max_depth,'max_nodes':max_nodes,'max_records':max_records,'output_limit':limit}}
    return {'schema':'lpaf-analysis-v0.1','operation':'dependency_frontier','not_proof_check':True,
            'provenance':deepcopy(corpus.metadata),'coverage':{'scope':'recorded-graph-only','reference_records_scanned':scan,'selection_complete':corpus.metadata.get('selection_complete'),'semantic_completeness_established':False,'edge_direction':'consumer-to-reference'},'data':result}


def compare_source_editions(left, right, *, limit=100, max_declarations=100000):
    """Compare two source reports by unique exact full name; retain ambiguity.

    Exact captured statement and body text are compared independently. Unknown
    legacy captures cannot establish equality. No rename or equivalence inference.
    """
    from .reading import _Index, _completeness
    _bound('limit',limit,1,100000)
    _bound('max_declarations',max_declarations,1,1000000)
    if any(not isinstance(r,dict) or not isinstance(r.get('declarations'),list) or len(r['declarations'])>max_declarations for r in (left,right)):
        raise ValueError('Missing declaration list or max_declarations exceeded')
    a,b=_Index(left),_Index(right)
    rows=[]; summary=Counter()
    for name in sorted(set(a.by_name)|set(b.by_name)):
        aa,bb=a.by_name.get(name,[]),b.by_name.get(name,[])
        row={'name':name,'left':[a.brief(d) for d in aa[:10]],'right':[b.brief(d) for d in bb[:10]],'left_count':len(aa),'right_count':len(bb)}
        if len(aa)>1 or len(bb)>1: status='ambiguous'
        elif not aa: status='right_only_in_sample'
        elif not bb: status='left_only_in_sample'
        else:
            x,y=aa[0],bb[0]
            for field in ('statement','body'):
                complete=all(_completeness(d,field)=='complete_capture' for d in (x,y))
                row[field+'_equal']=x[field]==y[field] if complete else None
                row[field+'_characters']=[len(x[field]),len(y[field])]
            row['kind_equal']=x['kind']==y['kind']
            if row['statement_equal'] is None or row['body_equal'] is None: status='incomplete_capture'
            elif row['statement_equal'] and row['body_equal'] and row['kind_equal']: status='same_captured_text'
            else: status='changed_captured_text'
        row['status']=status;summary[status]+=1
        if len(rows)<limit: rows.append(row)
    return {'schema':'lpaf-analysis-v0.1','operation':'compare_source_editions','not_proof_check':True,
            'provenance':{'left':deepcopy(left['provenance']),'right':deepcopy(right['provenance'])},
            'coverage':{'scope':'two-captured-source-samples','semantic_equivalence_checked':False,'renames_inferred':False},
            'data':{'rows':rows,'counts':dict(sorted(summary.items())),'names_total':sum(summary.values()),'output_truncated':sum(summary.values())>limit,'limit':limit,'match_policy':'unique-exact-full-name','interpretation':'Text identity or difference only; imports, definitions, notation and toolchain can change meaning.'}}
