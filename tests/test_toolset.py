import unittest
from lean_proof_analysis.toolset import list_analysis_tools, dependency_frontier, compare_source_editions

class Fixture:
    metadata={'selection_complete':True}
    def __init__(self):
        self.records=[dict(id=n,name=n,evidence='lean_elaborated',kind='theorem') for n in ('root','a','b','shared','leaf')]
        self.edges=[dict(zip(('from','to','role','evidence'),(a,b,'value','lean_elaborated'))) for a,b in [('root','a'),('root','b'),('a','shared'),('b','shared'),('shared','leaf'),('a','external'),('leaf','root')]]
    def iter_declarations(self,include_expressions=False): return iter(self.records)
    def iter_references(self,role='all'): return (r for r in self.edges if role in ('all',r['role']))

class ToolsetTest(unittest.TestCase):
    def test_catalog_filters(self):
        all_tools=list_analysis_tools()['data']['tools']
        self.assertEqual(len({r['id'] for r in all_tools}),len(all_tools))
        self.assertTrue(all(r['status']=='reference_only_not_integrated' for r in list_analysis_tools(origin='external')['data']['tools']))
        self.assertEqual(list_analysis_tools(origin='native',query='frontier')['data']['total'],1)
        self.assertFalse(list_analysis_tools()['data']['external_execution'])
    def test_diamond_stop_not_remove_shared(self):
        r=dependency_frontier(Fixture(),'root',accepted=['a'])['data']
        self.assertEqual(r['visited_nodes'],5)
        self.assertEqual(r['observed_difference_count'],0)
        self.assertEqual(r['reached_accepted_ids'],['a'])
    def test_both_branches_stop(self):
        r=dependency_frontier(Fixture(),'root',accepted=['a','b'])['data']
        self.assertEqual(r['visited_nodes'],3)
        self.assertEqual(r['omitted_by_accepted_boundary_ids'],['leaf','shared'])
        self.assertEqual(r['baseline_boundary_counts'],{'outside_selection':1})
    def test_limits_are_not_exact(self):
        r=dependency_frontier(Fixture(),'root',max_depth=1)['data']
        self.assertIsNone(r['observed_difference_count'])
        self.assertTrue(r['traversal_bound_reached'])
        with self.assertRaises(ValueError): dependency_frontier(Fixture(),'root',max_records=1)
    def test_evidence_must_match(self):
        with self.assertRaises(ValueError): dependency_frontier(Fixture(),'root',evidence='lexical_candidate')
        with self.assertRaises(ValueError): dependency_frontier(Fixture(),'root',accepted=['missing'])
    def test_source_editions(self):
        def record(name,line,body='by trivial',statement=': True',complete=True):
            return dict(id=f'F.lean:{line}:{name}',name=name,kind='theorem',path='F.lean',line=line,end_line=line,source_url='https://example.org/F',statement=statement,body=body,text_truncated={'statement':not complete,'body':not complete})
        def report(ds): return dict(schema='lean-atlas-v0.2',mode='source-only-unelaborated',not_proof_check=True,provenance={},declarations=ds,candidate_links=[])
        left=report([record('A',1),record('B',2),record('C',3),record('D',4),record('D',5),record('U',6,complete=False)])
        right=report([record('A',1),record('B',2,'by exact True.intro'),record('D',3),record('E',4),record('U',5)])
        r=compare_source_editions(left,right)['data']; rows={x['name']:x for x in r['rows']}
        self.assertEqual(rows['A']['status'],'same_captured_text'); self.assertTrue(rows['B']['statement_equal']);self.assertFalse(rows['B']['body_equal'])
        self.assertEqual(rows['C']['status'],'left_only_in_sample');self.assertEqual(rows['D']['status'],'ambiguous');self.assertEqual(rows['E']['status'],'right_only_in_sample');self.assertIsNone(rows['U']['body_equal'])
        self.assertTrue(compare_source_editions(left,right,limit=1)['data']['output_truncated'])

if __name__=='__main__': unittest.main()
