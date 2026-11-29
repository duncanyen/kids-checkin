import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('review', Path(__file__).parents[1] / 'scripts/review-statistics-hosting-readonly.py')
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)

class Fake:
    def __init__(self, *, disabled=False, files_fail=False):
        self.requests = 0
        self.urls = []
        self.disabled = disabled
        self.files_fail = files_fail
    def get(self, url):
        self.requests += 1
        self.urls.append(url)
        if 'cloudfunctions.googleapis.com/' in url:
            return {'http': 404}
        if 'serviceusage.googleapis.com/' in url:
            return {'http': 200, 'data': {'state': 'ENABLED'}}
        if 'firestore.googleapis.com/' in url:
            return {'http': 200, 'data': {'indexes': []}}
        if '/releases?' in url:
            return {'http': 200, 'data': {'releases': [{'name': 'sites/homebasedb/releases/one',
                 'type': 'SITE_DISABLE' if self.disabled else 'DEPLOY', 'releaseUser': {'email': 'not-saved@example.test'},
                 'version': {'name': 'sites/homebasedb/versions/abc123'}}]}}
        if '/files?' in url:
            return {'http': 403} if self.files_fail else {'http': 200, 'data': {'files': [{'path': '/index.html', 'hash': 'sha256'}]}}
        return {'http': 200, 'data': {}}

class Tests(unittest.TestCase):
    def test_metadata_only_no_release_approval(self):
        reader = Fake()
        report = review.collect(reader)
        self.assertFalse(report['productionWrites'])
        self.assertFalse(report['releaseApproval'])
        self.assertEqual(report['playerDocumentReads'], 0)
        self.assertEqual(report['authUserReads'], 0)
        self.assertEqual(len(report['functions']), 8)
        self.assertTrue(report['hostingFilesComplete'])
        self.assertNotIn('releaseUser', str(report))
        self.assertTrue(all('/documents' not in x and ':publish' not in x for x in reader.urls))
        self.assertTrue(all('pageSize=100' not in x for x in reader.urls if 'firestore.googleapis.com/' in x))
    def test_disabled_site_does_not_treat_old_version_as_current(self):
        reader = Fake(disabled=True)
        report = review.collect(reader)
        self.assertNotIn('hostingLiveVersionName', report)
        self.assertFalse(any('/files?' in x for x in reader.urls))
    def test_files_failure_remains_unverified(self):
        report = review.collect(Fake(files_fail=True))
        self.assertFalse(report['hostingFilesComplete'])
        self.assertIn('HOSTING_FILES_UNAVAILABLE', report['gaps'])
    def test_token_never_sent_to_other_hosts_or_redirects(self):
        reader = review.Reader('fake-secret')
        for url in ('https://example.test', 'http://firestore.googleapis.com', 'https://firestore.googleapis.com.evil.test'):
            with self.assertRaises(ValueError):
                reader.get(url)
        self.assertEqual(reader.requests, 0)
        self.assertIsNone(review.NoRedirect().redirect_request(None, None, None, None, None, None))

if __name__ == '__main__':
    unittest.main()
