"""Audit completed logs, replayed checkpoints and executed notebook outputs."""
from pathlib import Path
import csv,hashlib,json

BASE=Path(__file__).resolve().parent

def main():
    configs=[];runs=[];expected_evaluations=list(range(0,100001,5000))
    for algorithm in ['dqn','double_dqn']:
        for seed in range(3):
            path=BASE/'results'/f'{algorithm}_seed{seed}'
            summary=json.loads((path/'summary.json').read_text())
            metadata=json.loads((path/'config.json').read_text())
            configs.append(metadata['config'])
            assert summary['steps']==100000
            assert summary['updates']==24501
            with (path/'evaluations.csv').open() as f:evaluations=list(csv.DictReader(f))
            assert [int(r['step']) for r in evaluations]==expected_evaluations
            with (path/'episodes.csv').open() as f:episodes=list(csv.DictReader(f))
            assert len(episodes)==summary['episodes']
            assert all(int(r['step'])<=100000 for r in episodes)
            replay=json.loads((BASE/'videos'/f'{algorithm}_seed{seed}_final.json').read_text())
            assert abs(replay['episode_return']-summary['final']['episode_return'])<1e-9
            assert abs(replay['progress']-summary['final']['progress'])<1e-9
            assert replay['checkpoint_training_step']==100000
            assert len(replay['actions'])==summary['final']['length']
            runs.append(dict(algorithm=algorithm,seed=seed,steps=summary['steps'],
                updates=summary['updates'],episodes=len(episodes),
                checkpoint_reproduced=True,sha256=hashlib.sha256((path/'final.pt').read_bytes()).hexdigest()))
    assert all(config==configs[0] for config in configs)
    notebook=json.loads((BASE/'DQN_vs_Double_DQN.ipynb').read_text(encoding='utf-8'))
    code=[c for c in notebook['cells'] if c['cell_type']=='code']
    assert all(c['execution_count'] is not None for c in code)
    assert not any(o['output_type']=='error' for c in code for o in c['outputs'])
    mime=[k for c in code for o in c['outputs'] for k in o.get('data',{})]
    assert mime.count('image/png')>=3
    assert mime.count('image/gif')>=6
    result=dict(runs=runs,total_training_steps=sum(r['steps'] for r in runs),
                matched_configurations=True,notebook_code_cells=len(code),
                all_cells_executed_without_errors=True,embedded_png=mime.count('image/png'),
                embedded_gif=mime.count('image/gif'))
    (BASE/'results/validation.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k!='runs'},indent=2))

if __name__=='__main__':main()
