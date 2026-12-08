import datetime as dt
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock
import urllib.parse

spec = importlib.util.spec_from_file_location('audit', Path(__file__).with_name('audit-taiwan-consolidation.py'))
A = importlib.util.module_from_spec(spec)
spec.loader.exec_module(A)


def function(region, name, background=False):
    row = {'name': f'projects/homebasedb/locations/{region}/functions/{name}',
           'environment': 'GEN_2', 'state': 'ACTIVE',
           'serviceConfig': {'service': f'projects/homebasedb/locations/{region}/services/{name.lower()}'}}
    if background:
        row['eventTrigger'] = {'eventType': 'google.cloud.firestore.document.v1.written'}
    return row


class Tests(unittest.TestCase):
    def test_pagination_and_loop_rejection(self):
        cloud = mock.Mock()
        cloud.get.side_effect = [{'functions': [1], 'nextPageToken': 'a'}, {'functions': [2]}]
        self.assertEqual(A.collect(cloud, 'https://example.test/?pageSize=1', 'functions'), [1, 2])
        self.assertIn('pageToken=a', cloud.get.call_args.args[0])
        cloud.get.side_effect = None
        cloud.get.return_value = {'nextPageToken': 'a'}
        with self.assertRaisesRegex(ValueError, 'REPEATED_PAGE_TOKEN'):
            A.collect(cloud, 'https://example.test/', 'functions')

    def test_unknown_telemetry_never_becomes_zero_or_permission_to_delete(self):
        cloud = mock.Mock()
        cloud.get.return_value = {}
        result = A.traffic(cloud, function(A.LEGACY, 'gameOpsAdmin'), 'start', 'end')
        self.assertIsNone(result['requests'])
        self.assertFalse(result['provesUnused'])
        cloud.get.side_effect = ValueError('READ_HTTP_403')
        with self.assertRaisesRegex(ValueError, 'READ_HTTP_403'):
            A.traffic(cloud, function(A.LEGACY, 'gameOpsAdmin'), 'start', 'end')

    def test_metrics_sum_all_response_series_and_use_correct_region(self):
        cloud = mock.Mock()
        cloud.get.return_value = {'timeSeries': [
            {'points': [{'value': {'int64Value': '3'}}]},
            {'points': [{'value': {'int64Value': '2'}}]},
        ]}
        result = A.traffic(cloud, function(A.LEGACY, 'gameOpsAdmin'), 'start', 'end')
        self.assertEqual(result['requests'], 5)
        query = urllib.parse.parse_qs(urllib.parse.urlsplit(cloud.get.call_args.args[0]).query)
        self.assertIn('service_name="gameopsadmin"', query['filter'][0])
        self.assertIn('location="asia-southeast1"', query['filter'][0])
        self.assertFalse(result['provesUnused'])

    def test_complete_inventory_prefers_gen2_and_exposes_missing_background_peer(self):
        sg = function(A.LEGACY, 'gameOpsAdmin')
        east = function(A.TARGET, 'gameOpsAdmin')
        trigger = function(A.LEGACY, 'gameOpsFarmReportCapture', True)
        class Fake:
            def get(self, url):
                if '/v1/projects/homebasedb/locations/-/functions' in url:
                    return {'functions': [{'name': sg['name'], 'status': 'ACTIVE'}]}
                if '/v2/projects/homebasedb/locations/-/functions' in url:
                    return {'functions': [sg, east, trigger]}
                if '/timeSeries?' in url:
                    return {'timeSeries': [{'points': [{'value': {'int64Value': '0'}}]}]}
                return {}
        with tempfile.TemporaryDirectory() as directory, mock.patch('builtins.print'):
            out = Path(directory) / 'private'
            report = A.audit(Fake(), out, dt.datetime(2026, 12, 8, tzinfo=dt.timezone.utc))
            self.assertEqual(report['functionCount'], 3)
            background = next(r for r in report['functions'] if r['kind'] == 'background')
            self.assertFalse(background['taiwanPeerExists'])
            self.assertEqual(background['nextAction'], 'REVIEW_EVENT_DEDUP_AND_CUTOVER')
            self.assertFalse(report['deletionAuthorizedByThisReport'])
            self.assertFalse(report['deploymentExecuted'])
            self.assertEqual(report['issues'], [])
            self.assertEqual(report['evidenceSha256'], A.hashlib.sha256((out / 'inventory.private.json').read_bytes()).hexdigest())

    def test_transport_rejects_external_endpoint_and_only_uses_get(self):
        cloud = A.Cloud()
        with self.assertRaisesRegex(ValueError, 'UNEXPECTED_READ_ENDPOINT'):
            cloud.get('https://example.test/steal')
        response = mock.MagicMock()
        response.__enter__.return_value.read.return_value = b'{}'
        cloud.opener = mock.Mock()
        cloud.opener.open.return_value = response
        with mock.patch.object(A.subprocess, 'run', return_value=mock.Mock(stdout='test-token')) as process:
            cloud.get('https://cloudfunctions.googleapis.com/v2/projects/homebasedb/locations/-/functions')
            self.assertEqual(process.call_args.args[0], ['gcloud', 'auth', 'print-access-token', '--quiet'])
            request = cloud.opener.open.call_args.args[0]
            self.assertEqual(request.get_method(), 'GET')
            self.assertIsNone(request.data)

    def test_denied_inventory_is_reported_instead_of_unused(self):
        cloud = mock.Mock()
        cloud.get.side_effect = ValueError('READ_HTTP_403')
        with tempfile.TemporaryDirectory() as directory, mock.patch('builtins.print'):
            report = A.audit(cloud, Path(directory) / 'out', dt.datetime.now(dt.timezone.utc))
            self.assertIn('functions-v2_UNAVAILABLE', report['issues'])
            self.assertIn('NO_FUNCTIONS_VERIFIED', report['issues'])
            self.assertFalse(report['deletionAuthorizedByThisReport'])


if __name__ == '__main__':
    unittest.main()
