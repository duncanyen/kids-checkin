#!/usr/bin/env python3
"""Read local immutable evidence only; never access GCP or resubmit a deployment."""
import argparse,hashlib,json,re
from pathlib import Path
OLD_TOOL_SHA='0c50c0ec5a3f1da30487e4a9e1d26057e30d4cdd658832a2389b5558bc20eab7'
HELPER_SHA='8ae159aab1ef8f94c6f2420db58e43a82e800289e0a15af575cea6bfa3a33702'
class Stop(ValueError):pass
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def review(previous,home=None):
 root=previous.expanduser().resolve();home=Path.home() if home is None else home
 if not root.is_dir() or sha(root/'release.py')!=OLD_TOOL_SHA:raise Stop('原發布工具或目錄不符，停止；需保留證據另行檢查')
 if (home/'.nexus-playtime-08be327-attempt.json').exists():raise Stop('已有正式發布嘗試紀錄，不可重送；僅做原作業後檢')
 out=root/'result'
 if not out.is_dir():raise Stop('原準備目錄不符，停止')
 entries={p.name for p in out.iterdir()}
 unexpected=entries-{'metadata-helper.py','__pycache__'}
 if unexpected:raise Stop('原目錄存在計畫或其他階段證據，不可自動續行；預期外檔案：'+', '.join(sorted(unexpected)[:20]))
 if 'metadata-helper.py' not in entries:raise Stop('缺少原唯讀輔助工具，停止')
 ignored=[]
 if '__pycache__' in entries:
  cache=out/'__pycache__'
  if cache.is_symlink() or not cache.is_dir():raise Stop('Python 快取目錄不符，停止')
  cached=list(cache.iterdir())
  if len(cached)>16:raise Stop('Python 快取項目超出預期，停止')
  for item in cached:
   if item.is_symlink() or not item.is_file() or not re.fullmatch(r'metadata-helper\.cpython-3[0-9]{1,2}(?:\.opt-[12])?\.pyc',item.name):raise Stop('Python 快取內有預期外檔案，停止：'+item.name)
   ignored.append('__pycache__/'+item.name)

 if sha(out/'metadata-helper.py')!=HELPER_SHA:raise Stop('原唯讀輔助工具不符，停止')
 return {'status':'PLAYTIME_PREPARE_FAILED_BEFORE_SUBMISSION','previousDirectory':str(root),'oldToolSha256':OLD_TOOL_SHA,'ignoredPythonCaches':sorted(ignored),'preparedPlanFound':False,'submissionMarkerFound':False,'safeForFreshPreparation':True,'cloudReads':0,'cloudWrites':False,'resubmitted':False}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--previous-dir',type=Path,required=True);args=p.parse_args();print(json.dumps(review(args.previous_dir),ensure_ascii=False,indent=2))
if __name__=='__main__':
 try:main()
 except (ValueError,OSError) as e:raise SystemExit('停止：'+(str(e) if isinstance(e,ValueError) else type(e).__name__))
