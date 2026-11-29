#!/usr/bin/env python3
"""Collect B2/B3 metadata only; no deployment, document reads, IAM or claims changes."""
import argparse
import datetime
import json
import os
from pathlib import Path
import re
import subprocess
import urllib.error
import urllib.parse
import urllib.request

PROJECT = 'homebasedb'
NUMBER = '476832900272'
CANDIDATE = '363621ced38e9ca704b16ee61ff2213866766510'
OBSERVERS = ['gameOpsRefinement' + x for x in (
    'Receipt', 'DailyStone', 'GiftStone', 'ChestStone', 'Economy',
    'Battle', 'State', 'FarmSnapshot')]
HOST = 'https://firebasehosting.googleapis.com/v1beta1/'

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None

class Reader:
    def __init__(self, token):
        self.token = token
        self.opener = urllib.request.build_opener(NoRedirect())
        self.requests = 0

    def get(self, url):
        parsed = urllib.parse.urlsplit(url)
        if parsed.scheme != 'https' or parsed.hostname not in {
            'firebasehosting.googleapis.com', 'cloudfunctions.googleapis.com',
            'firestore.googleapis.com', 'serviceusage.googleapis.com'}:
            raise ValueError('不允許的metadata主機')
        self.requests += 1
        request = urllib.request.Request(url, method='GET', headers={
            'Authorization': 'Bearer ' + self.token,
            'X-Goog-User-Project': PROJECT,
        })
        try:
            with self.opener.open(request, timeout=45) as response:
                return {'http': response.status, 'data': json.load(response)}
        except urllib.error.HTTPError as error:
            # Do not persist raw headers/body, tokens, signed URLs or email addresses.
            try:
                status = json.load(error).get('error', {}).get('status', 'HTTP_ERROR')
            except (ValueError, AttributeError):
                status = 'HTTP_ERROR'
            return {'http': error.code, 'status': re.sub(r'[^A-Z_]', '', str(status))[:80]}
        except (OSError, ValueError):
            return {'http': None, 'status': 'NETWORK_OR_JSON_ERROR'}

def scoped_indexes(key, rows):
    """Some list responses contain other collection groups; never retain that noise."""
    if key == 'boxes.openedAt':
        return rows
    prefix = 'projects/' + PROJECT + '/databases/(default)/collectionGroups/' + key + '/indexes/'
    return [row for row in rows if str(row.get('name', '')).startswith(prefix)]

def compact(report):
    """Summarize an existing private report locally, with zero network requests."""
    if report.get('project') != PROJECT or report.get('mode') != 'B2_B3_METADATA_ONLY':
        raise ValueError('報告專案／類型不符')
    keys = ('mode', 'project', 'collectedAtTaipei', 'productionWrites', 'playerDocumentReads',
            'deploymentExecuted', 'functions', 'services', 'hostingSite', 'hostingLiveVersionName',
            'hostingFilesComplete', 'gaps', 'metadataRequests', 'status')
    result = {k: report.get(k) for k in keys}
    result['indexes'] = {key: {**row, 'indexes': scoped_indexes(key, row.get('indexes', []))}
                         for key, row in report.get('indexes', {}).items()}
    result['sourceMissingKeys'] = [k for k in ('functions', 'services', 'indexes') if k not in report]
    result['additionalCloudQueries'] = 0
    # Old collectors did not add a gap on site GET failure; retain that fact explicitly.
    if report.get('hostingSite', {}).get('http') != 200:
        result['siteIdentityVerified'] = False
    return result

def collect(reader):
    report = {'schema': 1, 'mode': 'B2_B3_METADATA_ONLY', 'project': PROJECT,
              'candidate': CANDIDATE, 'productionWrites': False,
              'playerDocumentReads': 0, 'authUserReads': 0,
              'deploymentExecuted': False, 'releaseApproval': False,
              'collectedAtTaipei': datetime.datetime.now(
                  datetime.timezone(datetime.timedelta(hours=8))).isoformat(),
              'functions': [], 'services': {}, 'indexes': {}, 'gaps': []}
    for name in OBSERVERS:
        result = reader.get('https://cloudfunctions.googleapis.com/v2/projects/'
                            + PROJECT + '/locations/asia-east1/functions/' + name)
        row = {'function': name, 'http': result.get('http')}
        if result.get('http') == 200:
            data = result['data']
            row.update({k: data.get(k) for k in ('name', 'state', 'updateTime', 'eventTrigger')})
            # Service-account principals/URI are not needed in the shareable summary.
            if isinstance(row.get('eventTrigger'), dict):
                row['eventTrigger'] = {k: row['eventTrigger'].get(k) for k in
                                       ('eventType', 'eventFilters', 'retryPolicy', 'triggerRegion')}
            row['serviceConfig'] = {k: data.get('serviceConfig', {}).get(k) for k in
                                    ('maxInstanceCount', 'availableMemory', 'timeoutSeconds')}
        elif result.get('http') == 404:
            row['status'] = 'NOT_DEPLOYED_IN_TAIWAN'
        else:
            report['gaps'].append('FUNCTION_METADATA_UNAVAILABLE:' + name)
        report['functions'].append(row)
    for service in ('eventarc.googleapis.com', 'pubsub.googleapis.com', 'run.googleapis.com'):
        result = reader.get('https://serviceusage.googleapis.com/v1/projects/' + NUMBER + '/services/' + service)
        report['services'][service] = {'http': result.get('http'), 'state': result.get('data', {}).get('state')}
        if result.get('data', {}).get('state') != 'ENABLED':
            report['gaps'].append('SERVICE_STATE_UNCONFIRMED:' + service)
    base = 'https://firestore.googleapis.com/v1/projects/' + PROJECT + '/databases/(default)/collectionGroups/'
    for key, suffix in (
        ('ops_refinement_records', 'ops_refinement_records/indexes'),
        ('ops_refinement_farm_snapshots', 'ops_refinement_farm_snapshots/indexes'),
        ('boxes.openedAt', 'boxes/fields/openedAt'),
    ):
        result = reader.get(base + suffix)  # pageSize omitted: API only supports 0 here.
        data = result.get('data', {})
        report['indexes'][key] = {'http': result.get('http'),
                                  'indexes': scoped_indexes(key, data.get('indexes', data.get('indexConfig', {}).get('indexes', []))),
                                  'nextPageTokenPresent': bool(data.get('nextPageToken'))}
        if result.get('http') != 200 or data.get('nextPageToken'):
            report['gaps'].append('INDEX_METADATA_INCOMPLETE:' + key)
    # Site identity uses the project-qualified resource (Firebase CLI getSite does too).
    # The legacy sites/{site}/releases and versions resources below remain valid.
    site = reader.get(HOST + 'projects/' + PROJECT + '/sites/' + PROJECT)
    report['hostingSite'] = {'http': site.get('http'), **{
        k: site.get('data', {}).get(k) for k in ('name', 'defaultUrl', 'type')}}
    if site.get('http') != 200:
        report['gaps'].append('HOSTING_SITE_IDENTITY_UNCONFIRMED')
    releases = reader.get(HOST + 'sites/' + PROJECT + '/releases?pageSize=10')
    report['hostingReleasesHttp'] = releases.get('http')
    rows = releases.get('data', {}).get('releases', [])
    report['hostingReleases'] = [{k: row.get(k) for k in ('name', 'type', 'releaseTime', 'message')}
                                 | {'version': {k: row.get('version', {}).get(k) for k in ('name', 'status')}}
                                 for row in rows]
    if releases.get('http') != 200 or not rows:
        report['gaps'].append('HOSTING_LIVE_RELEASE_UNCONFIRMED')
    else:
        # API lists releases newest first, including SITE_DISABLE; never assume older VERSION is live.
        latest = rows[0]
        version = latest.get('version', {}).get('name', '')
        if latest.get('type') != 'DEPLOY' or not re.fullmatch(r'sites/homebasedb/versions/[A-Za-z0-9_-]+', version):
            report['gaps'].append('HOSTING_LATEST_RELEASE_NEEDS_MANUAL_REVIEW')
        else:
            report['hostingLiveVersionName'] = version
            detail = reader.get(HOST + version)
            report['hostingVersion'] = {'http': detail.get('http'), **{
                k: detail.get('data', {}).get(k) for k in ('name', 'status', 'fileCount', 'versionBytes', 'config')}}
            files, cursor = [], None
            for _ in range(10):
                suffix = '?pageSize=1000' + ('&pageToken=' + urllib.parse.quote(cursor, safe='') if cursor else '')
                result = reader.get(HOST + version + '/files' + suffix)
                if result.get('http') != 200:
                    report['gaps'].append('HOSTING_FILES_UNAVAILABLE')
                    break
                data = result['data']
                files.extend({k: row.get(k) for k in ('path', 'hash', 'status')} for row in data.get('files', []))
                cursor = data.get('nextPageToken')
                if not cursor:
                    break
            else:
                report['gaps'].append('HOSTING_FILE_PAGINATION_LIMIT')
            report['hostingFiles'] = files
            report['hostingFilesComplete'] = result.get('http') == 200 and not cursor
            # Metadata is not a downloaded rollback archive or permission verification.
            report['gaps'].append('HOSTING_ROLLBACK_ARTIFACT_AND_OPERATOR_CLAIMS_NOT_VERIFIED')
    report['metadataRequests'] = reader.requests
    report['status'] = 'METADATA_COLLECTED_REVIEW_REQUIRED'
    return report

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--output')
    mode.add_argument('--input-report', help='只摘要已存在的本機報告，不取得Token或查詢雲端')
    args = parser.parse_args()
    if args.input_report:
        report = json.loads(Path(args.input_report).expanduser().read_text())
        print(json.dumps(compact(report), ensure_ascii=False, indent=2))
        return
    out = Path(args.output).expanduser()
    out.mkdir(mode=0o700, parents=True, exist_ok=True)
    if any(out.iterdir()):
        raise ValueError('輸出目錄需為空，不覆蓋既有證據')
    out.chmod(0o700)
    auth = subprocess.run(['gcloud', 'auth', 'print-access-token', '--quiet'],
                          capture_output=True, text=True, timeout=45, check=True)
    token = auth.stdout.strip()
    if not token:
        raise ValueError('未取得既有登入；未開始盤點')
    report = collect(Reader(token))
    with os.fdopen(os.open(out / 'metadata.json', os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'w') as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2)
    print(json.dumps({k: report[k] for k in ('mode', 'productionWrites', 'playerDocumentReads',
                                           'deploymentExecuted', 'status', 'gaps', 'metadataRequests')}, ensure_ascii=False, indent=2))
    print('私人metadata報告：' + str(out / 'metadata.json'))

if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        raise SystemExit('唯讀盤點停止：' + type(error).__name__ + '；未執行部署／寫入')
