"""Repeat pure LKH-3 searches with durable improvement traces and explicit budgets."""
import argparse
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def write_json(path, value):
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    os.replace(tmp, path)


def worker(args):
    begin = time.perf_counter()
    if args.cpu is not None and hasattr(os, 'sched_setaffinity'):
        os.sched_setaffinity(0, {args.cpu})
    from tsp_pk.data import load_instances
    from tsp_pk.engine import solve
    instance = load_instances(args.input)[args.instance_id - 1]
    out = Path(args.output).resolve()
    out.mkdir(parents=True, exist_ok=False)
    with (out / 'submissions.jsonl').open('w', encoding='utf-8') as f:
        def record(value):
            f.write(json.dumps(value, ensure_ascii=False, allow_nan=False) + '\n')
            f.flush()
        result = solve(instance, out / 'solver', budget=args.seconds, neural=False,
                       device='cpu', seed=args.seed, start=begin,
                       on_improvement=record)
    write_json(out / 'result.json', result)
    return 0 if not result['errors'] else 2


def coordinator(args):
    from tsp_pk.data import load_instances
    out = Path(args.output).resolve()
    out.mkdir(parents=True, exist_ok=False)
    inputs = load_instances(args.input)
    cpus = [int(x) for x in args.cpus.split(',')] if args.cpus else [None] * args.workers
    jobs = []
    for index, instance in enumerate(inputs, 1):
        n = len(instance['coordinates'])
        for seed in ([args.seed, args.seed + 1] if n >= 1000 else [args.seed]):
            jobs.append({'instance_id': index, 'nodes': n, 'seed': seed,
                         'seconds': args.seconds if n >= 1000 else args.small_seconds,
                         'name': f'n{n}_i{index}_seed{seed}', 'status': 'queued'})
    # Keep each big run on a distinct core; short runs use remaining lanes.
    jobs.sort(key=lambda j: (-j['seconds'], -j['nodes'], j['seed']))
    lanes = [[] for _ in cpus]
    loads = [0] * len(cpus)
    for job in jobs:
        k = loads.index(min(loads))
        job['cpu'] = cpus[k]
        lanes[k].append(job)
        loads[k] += job['seconds']
    metadata = {
        'created_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
        'platform': platform.platform(), 'python': sys.version,
        'base_commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
        'input': str(Path(args.input).resolve()),
        'input_sha256': hashlib.sha256(Path(args.input).read_bytes()).hexdigest(),
        'solver_sha256': hashlib.sha256((ROOT / 'bin' / ('tsp_lkh.exe' if os.name == 'nt' else 'tsp_lkh')).read_bytes()).hexdigest(),
        'method': 'pure LKH-3; existing POPMUSIC=5, 5-opt, IPT, PRECISION=1 configuration; Morton cold start',
        'objective': 'original-coordinate Euclidean length, math.hypot and math.fsum',
        'budget_scope': 'per independent run, includes worker setup; no GPU; 5s exit reserve',
        'parallelism_note': 'Distinct logical CPUs on distinct P cores when specified; shared host power/cache. Not a target-machine timing comparison.',
        'jobs': jobs,
    }
    write_json(out / 'experiment.json', metadata)
    write_json(out / 'controller.json', {'pid': os.getpid(), 'status': 'running'})
    def lane(items):
        for job in items:
            cmd = [sys.executable, str(Path(__file__).resolve()), '--worker',
                   '--input', str(Path(args.input).resolve()), '--output', str(out / job['name']),
                   '--instance-id', str(job['instance_id']), '--seed', str(job['seed']),
                   '--seconds', str(job['seconds'])]
            if job['cpu'] is not None:
                cmd += ['--cpu', str(job['cpu'])]
            env = os.environ.copy()
            env.update(OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1')
            t0 = time.perf_counter()
            with (out / (job['name'] + '.log')).open('w', encoding='utf-8') as log:
                proc = subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
                state = dict(job, status='running', pid=proc.pid,
                             started_epoch=time.time(), command=cmd)
                write_json(out / (job['name'] + '.status.json'), state)
                rc = proc.wait()
            state.update(status='complete' if rc == 0 else 'failed', returncode=rc,
                         external_wall_seconds=time.perf_counter()-t0)
            write_json(out / (job['name'] + '.status.json'), state)
            print(json.dumps({k: state[k] for k in ['name', 'status', 'external_wall_seconds']}) , flush=True)
            if rc:
                raise RuntimeError(f"{job['name']} failed; inspect its log")
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=len(lanes)) as pool:
            for future in [pool.submit(lane, items) for items in lanes]:
                future.result()
    except BaseException as exc:
        write_json(out / 'controller.json', {'pid': os.getpid(), 'status': 'failed', 'error': repr(exc)})
        raise
    write_json(out / 'controller.json', {'pid': os.getpid(), 'status': 'complete'})
    return 0


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input', required=True)
    p.add_argument('--output', required=True)
    p.add_argument('--seconds', type=float, default=1800)
    p.add_argument('--small-seconds', type=float, default=600)
    p.add_argument('--seed', type=int, default=20261211)
    p.add_argument('--workers', type=int, default=2)
    p.add_argument('--cpus', help='Optional comma-separated Linux CPU IDs; one sequential lane per CPU')
    p.add_argument('--worker', action='store_true')
    p.add_argument('--instance-id', type=int)
    p.add_argument('--cpu', type=int)
    args = p.parse_args()
    if args.seconds <= 5 or args.small_seconds <= 5 or args.workers < 1:
        p.error('budgets must exceed 5 seconds and workers must be positive')
    return worker(args) if args.worker else coordinator(args)


if __name__ == '__main__':
    raise SystemExit(main())
