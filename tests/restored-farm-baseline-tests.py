import importlib.util,sys,unittest
from pathlib import Path
sys.dont_write_bytecode=True
root=Path(__file__).resolve().parents[1];spec=importlib.util.spec_from_file_location('audit',root/'scripts/audit-restored-farm-baseline.py');M=importlib.util.module_from_spec(spec);spec.loader.exec_module(M)
class Fake:
    def __init__(self):self.rows=[{'document':{'name':M.RESOURCE+'/documents/groups/group/users/account','fields':{'farm':{'mapValue':{'fields':{'coins':{'integerValue':'42'}}}}}}}];self.counts={};self.calls=0
    def request(self,method,url,body=None):
        self.calls+=1
        if method=='GET':return {'name':'projects/'+M.PROJECT+'/databases/(default)','locationId':'asia-east1','type':'FIRESTORE_NATIVE'}
        if url.endswith(':runQuery'):return self.rows
        c=body['structuredAggregationQuery']['structuredQuery']['from'][0]['collectionId'];return [{'result':{'aggregateFields':{'total':{'integerValue':str(self.counts.get(c,0))}}}}]
class Tests(unittest.TestCase):
    def test_valid_legacy_and_no_new_records(self):
        r=M.collect(Fake());self.assertEqual(r['status'],'BASELINE_CHECKS_PASSED');self.assertEqual(r['farmScopesChecked'],1);self.assertEqual(r['productionDocumentReads'],0)
    def test_invalid_balances_and_equipment(self):
        e,g=M.inspect_farm({'coins':-1,'refinementStones':True,'mace':0,'equippedWeapon':'mace'});self.assertIn('INVALID_COINS',e);self.assertIn('INVALID_STONES',e);self.assertIn('INVALID_MELEE_EQUIPMENT',e)
    def test_actual_weapon_count_and_bow_rules(self):
        self.assertEqual(M.inspect_farm({'coins':0,'huntingbow':1,'equippedBow':'huntingbow'}),([],[]))
        self.assertIn('INVALID_WEAPON_COUNTS',M.inspect_farm({'coins':0,'ironhammer':1.5})[0])
    def test_v2_not_marked_fully_audited(self):
        self.assertIn('V2_INSTANCE_AUDIT_REQUIRED',M.inspect_farm({'coins':0,'weaponSchemaVersion':2})[1])
    def test_existing_history_requires_extended_audit(self):
        c=Fake();c.counts['ops_refinement_transactions']=1;r=M.collect(c);self.assertEqual(r['status'],'REVIEW_REQUIRED')
    def test_cap_is_not_silent_pass(self):
        c=Fake();c.rows=c.rows*501;r=M.collect(c);self.assertIn('USER_QUERY_CAP_REACHED',r['gaps'])
    def test_no_farms_not_pass_and_no_raw_identifiers_in_report(self):
        c=Fake();c.rows=[];self.assertEqual(M.collect(c)['status'],'REVIEW_REQUIRED');self.assertNotIn('groups/group/users/account',str(M.collect(Fake())))
    def test_shapes_diagnostic_masks_ids_and_values(self):
        r=M.diagnose_shapes(Fake());self.assertEqual(r['status'],'DIAGNOSTIC_ONLY');self.assertFalse(r['releaseApproval'])
        self.assertEqual(r['diagnostics']['relativePathShapes'],{'groups/*/users/*':1});self.assertEqual(r['diagnostics']['knownFarmFieldPresence'],{'coins':1})
        self.assertNotIn('groups/group/users/account',str(r));self.assertNotIn('42',str(r))
    def test_namespace_alias_is_diagnosed_not_silently_declared_pass(self):
        c=Fake();c.rows[0]['document']['name']=c.rows[0]['document']['name'].replace(M.PROJECT,'300594870235')
        r=M.diagnose_shapes(c);self.assertEqual(r['diagnostics']['documentNamespaceKinds'],{'RESTORE_PROJECT_NUMBER':1});self.assertEqual(r['status'],'DIAGNOSTIC_ONLY')
    def test_absent_projection_is_visible_and_only_one_query(self):
        c=Fake();c.rows[0]['document']['fields']={};r=M.diagnose_shapes(c)
        self.assertEqual(c.calls,1);self.assertEqual(r['diagnostics']['projectedFarmRepresentation'],{'absent':1})
    def test_resource_names_are_distinct_from_http_request_urls(self):
        self.assertEqual(M.document_parts(M.RESOURCE+'/documents/groups/g/users/a'),['groups','g','users','a'])
        with self.assertRaises(ValueError):M.document_parts(M.BASE+'/documents/groups/g/users/a')
    def test_production_namespace_response_is_rejected(self):
        c=Fake();c.rows[0]['document']['name']=c.rows[0]['document']['name'].replace(M.PROJECT,'homebasedb')
        with self.assertRaises(ValueError):M.collect(c)
    def test_numeric_restore_namespace_audits_real_farm(self):
        c=Fake();c.rows[0]['document']['name']=c.rows[0]['document']['name'].replace(M.PROJECT,'300594870235')
        r=M.collect(c);self.assertEqual(r['farmScopesChecked'],1);self.assertEqual(r['status'],'BASELINE_CHECKS_PASSED')
    def test_route_rejects_production_writes_and_unrelated_endpoints(self):
        c=object.__new__(M.Client)
        for method,url in [('GET','https://firestore.googleapis.com/v1/projects/homebasedb/databases/(default)'),('PATCH',M.BASE),('POST',M.BASE+'/documents:commit'),('GET','https://example.com')]:
            with self.assertRaises(ValueError):c.request(method,url)
if __name__=='__main__':unittest.main()
