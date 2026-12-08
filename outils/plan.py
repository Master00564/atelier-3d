"""Splits a job's frames into lots for the render machines; prints `lots=<json>` for GitHub Actions.
`images`: 'all', or frames and ranges: '1,40,80' or '100-160' or '1-95,120'."""
import json
import sys

job = json.load(open(sys.argv[1], encoding='utf-8'))
n = min(int(job.get('lots', 20)), 20)
spec = str(job.get('images', 'all'))
if spec == 'all':
    images = list(range(1, int(job['nb_images']) + 1))
else:
    images = [i for part in spec.split(',') for a, _, b in [part.partition('-')] for i in range(int(a), int(b or a) + 1)]
print('lots=' + json.dumps([','.join(map(str, images[k::n])) for k in range(n) if images[k::n]]))
