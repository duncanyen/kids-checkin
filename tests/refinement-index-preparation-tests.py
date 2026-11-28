import copy, importlib.util, sys, unittest
from pathlib import Path
sys.dont_write_bytecode=True
root=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('indexes',root/'scripts/prepare-refinement-indexes.py');M=importlib.util.module_from_spec(spec);spec.loader.exec_module(M)
class Fake:
    def __init__(self):
        self.calls=[];self.field={'indexConfig':{'indexes':[{'queryScope':'COLLECTION','state':'READY','fields':[{'fieldPath':'openedAt','order':'ASCENDING'}]},{'queryScope':'COLLECTION','state':'READY','fields':[{'fieldPath':'openedAt','order':'DESCENDING'}]},{'queryScope':'COLLECTION','state':'READY','fields':[{'fieldPath':'openedAt','arrayConfig':'CONTAINS'}]}]},'ttlConfig':{'state':'ACTIVE'}};self.rows={s['collectionGroup']:[] for s in M.SPECS}
    def request(self,method,path,data=None):
        self.calls.append((method,path,data))
        if path==M.FIELD:return copy.deepcopy(self.field)
        group=path.split('/')[0];return {'indexes':copy.deepcopy(self.rows[group])}
class Tests(unittest.TestCase):
    def test_inspection_is_get_only(self):
        api=Fake();r=M.inspect(api);self.assertEqual(len(api.calls),3);self.assertTrue(all(x[0]=='GET' for x in api.calls));self.assertEqual(len(M.changes(r)),3)
    def test_patch_preserves_all_existing_indexes_and_excludes_ttl(self):
        r=M.inspect(Fake());c=M.changes(r)[-1];self.assertEqual(c['method'],'PATCH');self.assertEqual(c['body']['indexConfig']['indexes'][:-1],r['field']['existing']);self.assertEqual(c['body']['indexConfig']['indexes'][-1],M.ADDITION);self.assertNotIn('ttlConfig',c['body'])
    def test_ready_indexes_are_not_recreated(self):
        api=Fake()
        for s in M.SPECS:api.rows[s['collectionGroup']]=[{**{k:v for k,v in s.items() if k!='collectionGroup'},'state':'READY'}]
        api.field['indexConfig']['indexes'].append({**M.ADDITION,'state':'READY'})
        r=M.inspect(api);self.assertEqual(M.changes(r),[]);self.assertTrue(M.ready(r))
    def test_creating_index_is_waited_not_recreated(self):
        api=Fake();s=M.SPECS[0];api.rows[s['collectionGroup']]=[{**{k:v for k,v in s.items() if k!='collectionGroup'},'state':'CREATING'}]
        r=M.inspect(api);self.assertEqual(len(M.changes(r)),2);self.assertFalse(M.ready(r))
    def test_stale_or_tampered_plan_is_rejected(self):
        r=M.inspect(Fake());plan=M.build_plan(r);M.verify_plan(plan,r)
        changed=copy.deepcopy(plan);changed['project']='other'
        with self.assertRaises(ValueError):M.verify_plan(changed,r)
        r['field']['existing'].append(M.ADDITION)
        with self.assertRaises(ValueError):M.verify_plan(plan,r)
    def test_unknown_existing_options_stop_instead_of_dropping(self):
        api=Fake();api.field['indexConfig']['indexes'][0]['newOption']=True
        with self.assertRaises(ValueError):M.inspect(api)
    def test_incomplete_list_stops(self):
        class Incomplete(Fake):
            def request(self,*args):return {'indexes':[],'nextPageToken':'next'}
        with self.assertRaises(ValueError):M.inspect(Incomplete())
    def test_request_boundary_blocks_deletes_other_projects_and_player_docs(self):
        api=object.__new__(M.API)
        for method,path in [('DELETE',M.FIELD),('POST','users/indexes'),('GET','../documents/users'),('PATCH','boxes/fields/other?updateMask=indexConfig')]:
            with self.assertRaises(ValueError):api.request(method,path)
if __name__=='__main__':unittest.main()
