"""Validate extended LKH runs and compare six-decimal user-reported GPU results."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import shutil
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tsp_pk.data import load_instances


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def signed(value):
    return f'{value:+.9f}'


def analyze(args):
    source = Path(args.experiment).resolve()
    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    experiment = read(source / 'experiment.json')
    instances = load_instances(args.input)
    baseline = read(output / 'user_rtx5060_results.json')
    baselines = {r['nodes']: r for r in baseline['results']}
    runs = []
    for job in experiment['jobs']:
        folder = source / job['name']
        status_path = source / (job['name'] + '.status.json')
        if not status_path.exists():
            runs.append(dict(job, status='queued'))
            continue
        status = read(status_path)
        records = []
        path = folder / 'submissions.jsonl'
        if path.exists():
            lines = path.read_text(encoding='utf-8').splitlines()
            for k, line in enumerate(lines):
                try:
                    record = json.loads(line)
                except json.JSONDecodeError:
                    if k == len(lines)-1 and status['status'] == 'running':
                        break
                    raise
                route = record['route']
                n = job['nodes']
                assert len(route) == n+1 and route[0] == route[-1]
                assert sorted(route[:-1]) == list(range(1, n+1))
                xy = instances[job['instance_id']-1]['coordinates']
                length = math.fsum(math.dist(xy[a-1], xy[b-1]) for a,b in zip(route, route[1:]))
                assert math.isclose(length, record['length'], abs_tol=1e-11, rel_tol=1e-12)
                assert not records or length < records[-1]['length']
                records.append({'seconds': record['accepted_seconds'], 'length': length,
                                'source': record['source']})
        if not records:
            runs.append(dict(job, status=status['status']))
            continue
        summary_path = folder / 'result.json'
        summary = read(summary_path) if summary_path.exists() else {}
        elapsed = summary.get('wall_seconds', time.time()-status['started_epoch'])
        checkpoints = {}
        for t in [60, 300, 600, 1200, 1800]:
            if t <= elapsed or (status['status'] == 'complete' and t <= job['seconds']):
                eligible = [r for r in records if r['seconds'] <= t]
                if eligible:
                    checkpoints[str(t)] = eligible[-1]['length']
        base = baselines[job['nodes']]['parallel_cuda_length_6dp']
        best = records[-1]['length']
        delta = best-base
        verdict = ('shorter_than_screenshot' if delta < -0.0000005 else
                   'longer_than_screenshot' if delta > 0.0000005 else 'matches_at_screenshot_precision')
        completed = status['status'] == 'complete'
        if completed:
            assert not summary['errors'] and summary['native_launches'] == 1
            assert summary['native_edges_imported'] == 0 and summary['native_proposals_merged'] == 0
            assert math.isclose(best, summary['best_length'], abs_tol=1e-11, rel_tol=1e-12)
        row = dict(job, status=status['status'], wall_seconds=elapsed, checkpoints=checkpoints,
                   best_length=best, best_first_seen_seconds=records[-1]['seconds'],
                   screenshot_length_6dp=base, delta_vs_screenshot=delta,
                   verdict=verdict, verified_routes=len(records), trace=records)
        if '600' in checkpoints:
            row['improvement_after_600'] = checkpoints['600'] - best
        runs.append(row)
        if completed:
            evidence = output / 'evidence' / job['name']
            evidence.mkdir(parents=True, exist_ok=True)
            for src in [summary_path, folder/'submissions.jsonl', folder/'solver/best.json',
                        folder/'solver/config.json', folder/'solver/events.jsonl',
                        folder/'solver/native.log', folder/'solver/work/solver.par',
                        folder/'solver/work/native_events.jsonl']:
                if src.exists():
                    shutil.copyfile(src, evidence/src.name)
    complete = all(r['status'] == 'complete' for r in runs)
    result = {'status': 'complete' if complete else 'running', 'experiment': experiment,
              'baseline': baseline, 'runs': runs}
    (output/'analysis.json').write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    if not complete:
        print(json.dumps({'status': result['status'], 'runs': [{k:v for k,v in r.items() if k not in ['trace','checkpoints']} for r in runs]}, ensure_ascii=False))
        return
    by_size = {}
    for row in runs:
        by_size.setdefault(row['nodes'], []).append(row)
    best_by_size = [min(group, key=lambda r:r['best_length']) for n,group in sorted(by_size.items())]
    matching = sum(r['verdict']=='matches_at_screenshot_precision' for r in best_by_size)
    improved = sum(r['verdict']=='shorter_than_screenshot' for r in best_by_size)
    late = [r for r in runs if r['nodes']>=1000 and r.get('improvement_after_600',0)>1e-11]
    score_changes = sum(f"{r['best_length']:.2f}"!=f"{r['screenshot_length_6dp']:.2f}" for r in best_by_size)
    total_routes = sum(r['verified_routes'] for r in runs)
    plateau = not late and improved == 0 and matching == len(best_by_size)
    conclusion = ('因此，在这六道样例上，单纯延长当前纯LKH配置的收益已经停滞。当前更有价值的检验方向是：在相同目标机器上衡量学习模块能否更早稳定达到相同质量，并用更多未见分布验证，而不是根据这六题继续增加单次运行时间。'
                  if plateau else '本次配置是否受益于延长时间，应分别检查600秒后的变化和对截图长度的比较；两者回答不同问题。')
    interpretation = ('四次长跑均在600秒前追平截图，随后约20分钟没有进一步改善。因此没有证据表明把同一配置从10分钟延长到30分钟能够提升这些样例的最终质量。'
                      if plateau else '表中分别列出600秒、1200秒和预算结束时的最好长度，不能将一个随机种子的改进自动推广到所有实例。')
    md = ['# LKH-3 延长运行验证', '',
          '## 本次结论', '',
          f'六题中有{matching}题与用户5060截图在六位小数上相同，{improved}题找到明确短于截图显示精度区间的路线。1500点和3000点各两个种子，共四次长跑，600秒后发生进一步改善的运行数为{len(late)}。', '',
          f'将当前长度和截图长度各自四舍五入到两位小数，{score_changes}题发生变化。最终是否并列仍按教师正式评测器决定；没有其他组的结果，不能推定实际PK得分。', '',
          conclusion+'两个种子和30分钟的停止改进不能证明全局最优，也不能排除其他候选集或搜索参数找到更短路线。', '',
          '## 实验设置', '',
          '对与截图对应的教师六题输入重新进行纯LKH-3搜索。1500点和3000点每题两个随机种子，每次1800秒；其余四题每次600秒。所有搜索从Morton保底路线开始，没有使用截图中的路线、教师参考路线或神经网络。', '',
          f'实验在Linux本机CPU进行。并发搜索绑定不同P核，但共享整机功耗与缓存。采用项目已有POPMUSIC候选、每点5个候选、5-opt与IPT配置，原生进程持续运行；截止前预留5秒退出。长跑实际墙钟约1795秒，小题约595秒。搜索使用高精度整数近似，提交路线以原始坐标、欧氏距离及高精度求和独立复核。全部{total_routes}条已保存改进路线通过编号、闭环、完整排列和独立长度复算检查。', '',
          '用户截图标注“教师6题，各600秒”。截图仅提供6位小数长度及最终值首次出现时间，未提供Windows原始日志、种子和路线。因此下表比较长度，不将两机时间相除解释为加速比。', '',
          '## 最终长度', '',
          '| 节点数 | 截图并行CUDA长度 | 本次LKH最好长度 | 本次减截图 | 与截图比较 |',
          '|---:|---:|---:|---:|---|']
    labels = {'shorter_than_screenshot':'更短','longer_than_screenshot':'更长','matches_at_screenshot_precision':'6位小数一致'}
    for n, group in sorted(by_size.items()):
        best = min(group, key=lambda r:r['best_length'])
        md.append(f"| {n} | {best['screenshot_length_6dp']:.6f} | {best['best_length']:.12f} | {signed(best['delta_vs_screenshot'])} | {labels[best['verdict']]} |")
    md += ['', '“6位小数一致”按截图四舍五入区间±0.0000005判断，不代表两条路线完全相同。这里的差值不是最优性gap，教师参考长度也不是全部已证明最优。', '',
           '## 600秒之后是否还改善', '',
           '| 节点数 | 种子 | 600秒长度 | 1200秒长度 | 1800秒预算结束长度 | 600秒后缩短 | 最终值首次出现/s |',
           '|---:|---:|---:|---:|---:|---:|---:|']
    for r in sorted(runs, key=lambda r:(r['nodes'],r['seed'])):
        if r['nodes'] < 1000:
            continue
        cp = r['checkpoints']
        md.append(f"| {r['nodes']} | {r['seed']} | {cp['600']:.12f} | {cp['1200']:.12f} | {cp['1800']:.12f} | {r['improvement_after_600']:.12f} | {r['best_first_seen_seconds']:.3f} |")
    md += ['', '1800秒列表示保留5秒退出余量后的最终结果，不表示搜索执行到整1800秒。最终值出现时间逐项列于上表。', '',
           '![大规模实例60秒后的最好长度轨迹](progress.png)', '',
           '图中放大展示60秒以后的变化；纵轴以截图六位小数长度为基准，零附近的微小偏差可能只来自截图舍入。原始全程轨迹保存在analysis.json中。', '',
           '## 如何解释', '',
           interpretation+'这个结论只覆盖本次数据、种子与参数，不能作为最优性证明。', '',
           '各题相同预算下的策略选择仍需在目标Windows机器进行。尤其应在原始浮点长度和正式两位小数评分两个层面分别判断：很小的长度改善未必改变PK计分。', '',
           '## 证据', '',
           '- `analysis.json`：所有种子、检查时刻、完整改进轨迹及实验元数据。',
           '- `evidence/`：逐条独立复核过的合法路线、原生参数、日志与汇总。',
           '- `user_rtx5060_results.png`与同名JSON：用户截图及逐项转录。',
           '- `scripts/benchmark_lkh_extended.py`与`analyze_lkh_extended.py`：复现实验与分析入口。', '',
           '本次实验只回答延长纯LKH搜索是否找到更短路线，没有重新训练模型，也没有修改正式求解器配置。', '']
    (output/'report.md').write_text('\n'.join(md), encoding='utf-8')
    if args.plot:
        plot(output, runs)
    manifest = {}
    for path in sorted((output/'evidence').rglob('*')):
        if path.is_file():
            manifest[str(path.relative_to(output))] = hashlib.sha256(path.read_bytes()).hexdigest()
    (output/'evidence_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'status':'complete','output':str(output),'routes_verified':sum(r['verified_routes'] for r in runs)},ensure_ascii=False))


def plot(output, runs):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, axs = plt.subplots(1,2,figsize=(11,4.3))
    for ax,n in zip(axs,[1500,3000]):
        group = [r for r in runs if r['nodes']==n]
        ref = group[0]['screenshot_length_6dp']
        for r in group:
            trace = [x for x in r['trace'] if x['source'] != 'morton_fallback']
            ax.step([x['seconds'] for x in trace]+[r['seconds']],
                    [100*(x['length']/ref-1) for x in trace]+[100*(r['best_length']/ref-1)],
                    where='post',label=f"seed {r['seed']}")
        ax.axhline(0,color='#222222',linestyle='--',label='RTX 5060 screenshot')
        ax.axvline(600,color='#777777',linestyle=':')
        ax.set(xlim=(60,1800),title=f'TSP {n}',xlabel='Wall time per run (s)',
               ylabel='Difference vs screenshot (%)')
        # Exclude very early construction transients so small late improvements remain legible.
        late=[]
        for r in group:
            trace=[x for x in r['trace'] if x['source']!='morton_fallback']
            prior=[x for x in trace if x['seconds']<=60]
            visible=([prior[-1]] if prior else [])+[x for x in trace if x['seconds']>=60]
            late.extend(100*(x['length']/ref-1) for x in visible)
        if late:
            low=min(0,min(late));high=max(0,max(late));margin=max(.0005,(high-low)*.1)
            ax.set_ylim(low-margin,high+margin)
        ax.grid(alpha=.2);ax.legend(fontsize=8)
    fig.suptitle('Pure LKH-3 extended search: after 60 s; independent CPU cold starts')
    fig.tight_layout()
    fig.savefig(output/'progress.png',dpi=200)
    plt.close(fig)


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--experiment',required=True)
    p.add_argument('--output',required=True)
    p.add_argument('--input',required=True)
    p.add_argument('--plot',action='store_true')
    analyze(p.parse_args())
