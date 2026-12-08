#!/usr/bin/env python3
"""Read-only Functions region inventory. Uses existing gcloud login, never ADC.

Only HTTPS GET and gcloud auth print-access-token are allowed. No player reads,
deployment, IAM changes, deletion, synthetic invocations, or source uploads.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import subprocess
import urllib.error
import urllib.parse
import urllib.request

PROJECT = 'homebasedb'
TARGET = 'asia-east1'
LEGACY = 'asia-southeast1'
MAX_PAGES = 100


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class Cloud:
    def __init__(self):
        self.opener = urllib.request.build_opener(NoRedirect())

    def get(self, url):
        allowed = ('https://cloudfunctions.googleapis.com/',
                   'https://monitoring.googleapis.com/',
                   'https://firestore.googleapis.com/',
                   'https://eventarc.googleapis.com/',
                   'https://cloudscheduler.googleapis.com/')
        if not url.startswith(allowed):
            raise ValueError('UNEXPECTED_READ_ENDPOINT')
        token = subprocess.run(
            ['gcloud', 'auth', 'print-access-token', '--quiet'],
            check=True, capture_output=True, text=True, timeout=60
        ).stdout.strip()
        if not token:
            raise ValueError('GCLOUD_LOGIN_REQUIRED')
        request = urllib.request.Request(url, method='GET', headers={
            'Authorization': 'Bearer ' + token,
            'X-Goog-User-Project': PROJECT,
        })
        try:
            with self.opener.open(request, timeout=45) as response:
                data = response.read(32 * 1024 * 1024 + 1)
        except urllib.error.HTTPError as error:
            raise ValueError('READ_HTTP_' + str(error.code)) from None
        if len(data) > 32 * 1024 * 1024:
            raise ValueError('READ_RESPONSE_LIMIT')
        return json.loads(data)


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                    separators=(',', ':')).encode()).hexdigest()


def collect(cloud, url, key):
    result, seen, unreachable = [], set(), set()
    for _ in range(MAX_PAGES):
        page = cloud.get(url)
        result.extend(page.get(key, []))
        unreachable.update(page.get('unreachable', []))
        token = page.get('nextPageToken')
        if not token:
            if unreachable:
                raise ValueError('UNREACHABLE_LOCATIONS')
            return result
        if token in seen:
            raise ValueError('REPEATED_PAGE_TOKEN')
        seen.add(token)
        parts = urllib.parse.urlsplit(url)
        query = dict(urllib.parse.parse_qsl(parts.query))
        query['pageToken'] = token
        url = urllib.parse.urlunsplit(parts._replace(query=urllib.parse.urlencode(query)))
    raise ValueError('QUERY_PAGE_LIMIT')


def identity(row):
    parts = row['name'].split('/')
    if len(parts) != 6 or parts[:2] != ['projects', PROJECT] or parts[2] != 'locations' or parts[4] != 'functions':
        raise ValueError('UNEXPECTED_FUNCTION_IDENTITY')
    return parts[3], parts[5]


def kind(row):
    return 'background' if row.get('eventTrigger') else 'http'


def metric_query(row, start, end):
    region, name = identity(row)
    service = row.get('serviceConfig', {}).get('service')
    if service:
        metric = 'run.googleapis.com/request_count'
        resource = 'cloud_run_revision'
        labels = {'service_name': service.rsplit('/', 1)[-1], 'location': region}
    elif row.get('environment') == 'GEN_2':
        raise ValueError('GEN2_SERVICE_ID_REQUIRED')
    else:
        metric = 'cloudfunctions.googleapis.com/function/execution_count'
        resource = 'cloud_function'
        labels = {'function_name': name, 'region': region}
    filters = [f'metric.type="{metric}"', f'resource.type="{resource}"',
               f'resource.labels.project_id="{PROJECT}"']
    for key, value in labels.items():
        if '"' in value or '\\' in value:
            raise ValueError('INVALID_RESOURCE_LABEL')
        filters.append(f'resource.labels.{key}="{value}"')
    query = {'filter': ' AND '.join(filters), 'interval.startTime': start,
             'interval.endTime': end, 'view': 'FULL', 'pageSize': 1000,
             'aggregation.alignmentPeriod': '86400s',
             'aggregation.perSeriesAligner': 'ALIGN_SUM'}
    return ('https://monitoring.googleapis.com/v3/projects/' + PROJECT +
            '/timeSeries?' + urllib.parse.urlencode(query)), metric


def traffic(cloud, row, start, end):
    url, metric = metric_query(row, start, end)
    series = collect(cloud, url, 'timeSeries')
    points = [p for item in series for p in item.get('points', [])]
    if not points:
        return {'status': 'NO_DATAPOINTS', 'metric': metric, 'requests': None,
                'provesUnused': False}
    total = 0
    for point in points:
        value = point.get('value', {})
        if 'int64Value' in value:
            total += int(value['int64Value'])
        elif 'doubleValue' in value:
            total += float(value['doubleValue'])
        else:
            raise ValueError('UNKNOWN_METRIC_VALUE')
    return {'status': 'OBSERVED', 'metric': metric, 'requests': total,
            'series': len(series), 'provesUnused': False}


def audit(cloud, out, end):
    out.mkdir(parents=True, mode=0o700, exist_ok=True)
    if any(out.iterdir()):
        raise ValueError('NEW_EMPTY_OUTPUT_REQUIRED')
    evidence, issues = {}, []

    def query(label, url, key):
        try:
            evidence[label] = {'status': 'READ', 'rows': collect(cloud, url, key)}
        except Exception as error:
            evidence[label] = {'status': 'UNAVAILABLE', 'errorType': type(error).__name__,
                               'reason': str(error) if isinstance(error, ValueError) else 'READ_FAILED'}
            issues.append(label + '_UNAVAILABLE')
        return evidence[label].get('rows', [])

    functions = {}
    # Wildcard lists cover other regions too; Gen2 takes precedence over v1 overlap.
    for version in ['v1', 'v2']:
        rows = query('functions-' + version,
                     f'https://cloudfunctions.googleapis.com/{version}/projects/{PROJECT}/locations/-/functions', 'functions')
        for row in rows:
            identity(row)
            functions[row['name']] = row
    query('databases', f'https://firestore.googleapis.com/v1/projects/{PROJECT}/databases', 'databases')
    for region in [TARGET, LEGACY]:
        query('eventarc-' + region, f'https://eventarc.googleapis.com/v1/projects/{PROJECT}/locations/{region}/triggers', 'triggers')
        query('scheduler-' + region, f'https://cloudscheduler.googleapis.com/v1/projects/{PROJECT}/locations/{region}/jobs', 'jobs')
    start = (end - dt.timedelta(days=7)).isoformat().replace('+00:00', 'Z')
    stop = end.isoformat().replace('+00:00', 'Z')
    by_key = {(identity(row)): row for row in functions.values()}
    summaries = []
    for row in sorted(functions.values(), key=lambda r: r['name']):
        region, name = identity(row)
        try:
            usage = traffic(cloud, row, start, stop)
        except Exception as error:
            usage = {'status': 'UNAVAILABLE', 'requests': None, 'provesUnused': False,
                     'reason': str(error) if isinstance(error, ValueError) else 'READ_FAILED'}
        if usage['status'] != 'OBSERVED':
            issues.append('TRAFFIC_NOT_PROVEN:' + region + '/' + name)
        peer = by_key.get((TARGET, name)) if region != TARGET else None
        summaries.append({'name': name, 'region': region, 'kind': kind(row),
                          'state': row.get('state', row.get('status')),
                          'metadataSha256': digest(row),
                          'taiwanPeerExists': peer is not None if region != TARGET else None,
                          'taiwanPeerKindMatches': kind(peer) == kind(row) if peer else None,
                          'traffic': usage,
                          'nextAction': 'KEEP_TAIWAN' if region == TARGET else
                          'REVIEW_EVENT_DEDUP_AND_CUTOVER' if kind(row) == 'background' else
                          'VERIFY_TAIWAN_PARITY_AND_OLD_CLIENTS'})
        print(json.dumps(summaries[-1], ensure_ascii=False), flush=True)
    if not functions:
        issues.append('NO_FUNCTIONS_VERIFIED')
    evidence['trafficWindow'] = {'start': start, 'end': stop}
    evidence['functionsReviewed'] = summaries
    private = out / 'inventory.private.json'
    private.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + '\n')
    summary = {'status': 'TAIWAN_CONSOLIDATION_READ_ONLY_INVENTORY',
               'project': PROJECT, 'checkedAt': stop, 'trafficWindow': evidence['trafficWindow'],
               'functionCount': len(summaries),
               'taiwanCount': sum(r['region'] == TARGET for r in summaries),
               'singaporeCount': sum(r['region'] == LEGACY for r in summaries),
               'otherRegionCount': sum(r['region'] not in [TARGET, LEGACY] for r in summaries),
               'functions': summaries, 'issues': issues,
               'evidenceSha256': hashlib.sha256(private.read_bytes()).hexdigest(),
               'deletionAuthorizedByThisReport': False, 'productionWrites': False,
               'deploymentExecuted': False, 'playerDocumentReads': 0,
               'iamChanged': False, 'output': str(out),
               'limitations': ['7-day aggregate request counts include errors, retries and non-player requests',
                               'zero or absent telemetry does not prove no old client dependencies',
                               'metadata parity does not prove source, environment, secrets or IAM parity',
                               'regional Eventarc/Scheduler listing covers Taiwan and Singapore only',
                               'existing RTDB location and data are not migrated',
                               'no synthetic function invocations or source downloads']}
    (out / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({k: v for k, v in summary.items() if k != 'functions'}, ensure_ascii=False, indent=2))
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    out = args.output.expanduser().resolve()
    if any((p / '.git').exists() for p in [out, *out.parents]):
        raise ValueError('PRIVATE_OUTPUT_OUTSIDE_GIT_REQUIRED')
    audit(Cloud(), out, dt.datetime.now(dt.timezone.utc))


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        reason = str(error) if isinstance(error, ValueError) else type(error).__name__
        raise SystemExit('唯讀盤點停止；未部署或刪除：' + reason)
