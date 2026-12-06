"""Opt-in network example: compare only two source files in three pinned editions.

Downloads plain text to a new local directory, verifies the Git blob hashes,
and invokes the installed LPAF source analyzer (no Lean build or execution).
The source files remain subject to their upstream licenses.
"""
import argparse
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen
from lean_proof_analysis import analyze_project, compare_source_editions

EDITIONS = {
    'original': ('leanprover-community/riemann-hypothesis','aa01316131472849f8e3b5b3e49f04d0a06c983f','',{'src/Main.lean':'9037948e51139b69597efae477e20150395ffbc7','src/Statements.lean':'f96f4326954c6289f6c335da71078d0b7f98d950'}),
    'readable': ('lsernau/grh-lean','72fead102f663d5c7a407964a13dc0cf9d977207','grh',{'src/Main.lean':'1adf4187a938510363cdb0dde0a6d628ff39c600','src/Statements.lean':'1cd1bce93344065936b2b392b23306254e0785ef'}),
    'compact': ('lsernau/grh-lean','72fead102f663d5c7a407964a13dc0cf9d977207','grh-compact',{'src/Main.lean':'a5d8389131c985a0b54ce5b0e778ee5c8126a997','src/Statements.lean':'1cd1bce93344065936b2b392b23306254e0785ef'}),
}

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True,help='New output directory (not overwritten)')
    args=parser.parse_args(argv)
    args.out.mkdir(parents=True,exist_ok=False)
    reports={}
    for label,(repo,rev,prefix,manifest) in EDITIONS.items():
        root=args.out/label/'source'
        for rel,sha in manifest.items():
            remote='/'.join(filter(None,(prefix,rel)))
            url=f'https://raw.githubusercontent.com/{repo}/{rev}/{remote}'
            with urlopen(url,timeout=30) as response: raw=response.read(1_000_001)
            if len(raw)>1_000_000 or hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()!=sha:
                raise ValueError(f'Unexpected source bytes: {url}')
            path=root/rel;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)
        manifest_path=args.out/label/'expected_blobs.json'
        manifest_path.write_text(json.dumps(manifest,sort_keys=True,indent=2)+'\n',encoding='utf-8')
        reports[label]=analyze_project(root,args.out/label/'analysis',repository=repo,commit=rev,source_prefix=prefix,expected_blobs=manifest_path)
    for left,right in [('original','readable'),('original','compact'),('readable','compact')]:
        result=compare_source_editions(reports[left],reports[right]);out=args.out/f'{left}-vs-{right}.json';out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print(left,right,result['data']['counts'])

if __name__=='__main__': main()
