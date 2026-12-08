"""Splits a job's frames into lots for the render machines; prints `lots=<json>` for GitHub Actions."""
import json
import sys

job = json.load(open(sys.argv[1], encoding='utf-8'))
n = min(int(job.get('lots', 20)), 20)
spec = str(job.get('images', 'all'))
images = list(range(1, int(job['nb_images']) + 1)) if spec == 'all' else [int(v) for v in spec.split(',')]
print('lots=' + json.dumps([','.join(map(str, images[k::n])) for k in range(n) if images[k::n]]))
