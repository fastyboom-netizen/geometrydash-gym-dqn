"""Read raw experiment logs and produce reproducible comparisons."""
from pathlib import Path
import csv,json
import numpy as np
if __name__=='__main__':
    import matplotlib
    matplotlib.use('Agg')
import matplotlib.pyplot as plt

BASE=Path(__file__).resolve().parent
LABELS={'dqn':'DQN','double_dqn':'Double DQN'}
COLORS={'dqn':'#2878b5','double_dqn':'#df7c22'}

def read_csv(path):
    with path.open(encoding='utf-8') as file:return list(csv.DictReader(file))

def load_runs(results=None):
    results=Path(results or BASE/'results');runs=[]
    for path in sorted(results.glob('*/summary.json')):
        summary=json.loads(path.read_text(encoding='utf-8'))
        config=json.loads((path.parent/'config.json').read_text(encoding='utf-8'))
        runs.append(dict(summary=summary,metadata=config,path=path.parent,
                         episodes=read_csv(path.parent/'episodes.csv'),
                         evaluations=read_csv(path.parent/'evaluations.csv')))
    if not runs:raise FileNotFoundError('Run python -m baselines.train first')
    return runs

def comparison(runs):
    rows=[]
    for algorithm,label in LABELS.items():
        selected=[r for r in runs if r['summary']['algorithm']==algorithm]
        if not selected:continue
        returns=np.array([r['summary']['final']['episode_return'] for r in selected])
        progress=np.array([100*r['summary']['final']['progress'] for r in selected])
        auc=[]
        for r in selected:
            x=np.array([float(v['step']) for v in r['evaluations']])
            y=np.array([float(v['episode_return']) for v in r['evaluations']])
            integrate=np.trapezoid if hasattr(np,'trapezoid') else np.trapz
            auc.append(float(integrate(y,x)/(x[-1]-x[0])))
        rows.append(dict(algorithm=label,runs=len(selected),steps_per_run=selected[0]['summary']['steps'],
            final_return_mean=float(returns.mean()),final_return_std=float(returns.std(ddof=1)) if len(returns)>1 else 0,
            final_progress_mean=float(progress.mean()),final_progress_std=float(progress.std(ddof=1)) if len(progress)>1 else 0,
            final_successes=sum(r['summary']['final']['is_success'] for r in selected),
            mean_eval_return_auc=float(np.mean(auc)),
            best_checkpoint_progress_max=100*max(float(v['progress']) for r in selected for v in r['evaluations']),
            total_training_seconds=sum(r['summary']['seconds'] for r in selected)))
    return rows

def plots(runs,output=None):
    output=Path(output or BASE/'figures');output.mkdir(parents=True,exist_ok=True)
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10})
    fig,ax=plt.subplots(figsize=(11,4.7),layout='constrained')
    for algorithm,label in LABELS.items():
        selected=[r for r in runs if r['summary']['algorithm']==algorithm]
        if not selected:continue
        max_step=min(r['summary']['steps'] for r in selected)
        grid=np.linspace(0,max_step,101);curves=[]
        for r in selected:
            x=np.array([float(v['step']) for v in r['episodes']])
            y=np.array([float(v['episode_return']) for v in r['episodes']])
            ax.scatter(x,y,color=COLORS[algorithm],s=2,alpha=.045,rasterized=True)
            window=min(50,len(y))
            smooth=np.convolve(y,np.ones(window)/window,mode='valid')
            curves.append(np.interp(grid,x[window-1:],smooth))
        ax.plot(grid,np.mean(curves,axis=0),label=label+' · среднее скользящих средних',color=COLORS[algorithm],lw=2)
    ax.set(xlabel='Шаги взаимодействия агента со средой',ylabel='Суммарная награда за эпизод',
           title='Обучающие попытки · точки — завершённые эпизоды, окно сглаживания 50')
    ax.grid(alpha=.2);ax.legend();fig.savefig(output/'training_returns.png',dpi=150);plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(12,4.5),layout='constrained')
    for algorithm,label in LABELS.items():
        selected=[r for r in runs if r['summary']['algorithm']==algorithm]
        if not selected:continue
        x=np.array([float(v['step']) for v in selected[0]['evaluations']])
        for axis,key,scale in [(axes[0],'episode_return',1),(axes[1],'progress',100)]:
            y=np.array([[float(v[key])*scale for v in r['evaluations']] for r in selected])
            for yi in y:axis.plot(x,yi,color=COLORS[algorithm],alpha=.2,lw=.6)
            mean=y.mean(0);std=y.std(0,ddof=1) if len(y)>1 else np.zeros_like(mean)
            axis.plot(x,mean,label=label,color=COLORS[algorithm],lw=2)
            axis.fill_between(x,mean-std,mean+std,color=COLORS[algorithm],alpha=.12)
    axes[0].set_ylabel('Суммарная награда за эпизод');axes[1].set_ylabel('Пройденная доля участка, %')
    for axis in axes:
        axis.set_xlabel('Шаги обучения');axis.grid(alpha=.2);axis.legend()
    fig.suptitle('Проверочные попытки без исследования · среднее ± стандартное отклонение между seed')
    fig.savefig(output/'evaluation_comparison.png',dpi=150);plt.close(fig)
    return [output/'training_returns.png',output/'evaluation_comparison.png']

def conclusions(rows):
    if len(rows)!=2:return 'Для сравнения нужны завершённые запуски обоих алгоритмов.'
    dqn,ddqn=rows;delta=ddqn['final_return_mean']-dqn['final_return_mean']
    if abs(delta)<.01:
        finding='Средняя итоговая награда практически совпала: заметного преимущества Double DQN в этих запусках не обнаружено.'
    elif delta>0:
        finding=f'Double DQN получил более высокую среднюю итоговую награду: разница {delta:.3f}. Это наблюдение для данного бюджета и трёх seed.'
    else:
        finding=f'DQN получил более высокую среднюю итоговую награду: разница {-delta:.3f}. В этих условиях модификация не дала улучшения по итоговой награде.'
    auc_delta=ddqn['mean_eval_return_auc']-dqn['mean_eval_return_auc']
    if abs(auc_delta)<.01:
        learning=' Усреднённая по ходу обучения проверочная награда также практически совпала.'
    else:
        ahead='Double DQN' if auc_delta>0 else 'DQN'
        learning=f' По нормированной площади под кривой проверочной награды выше оказался {ahead}; разница {abs(auc_delta):.3f}. Этот показатель учитывает весь ход обучения, а не только последнюю проверку.'
    spread=f" Стандартное отклонение итоговой награды между seed: {dqn['final_return_std']:.3f} у DQN и {ddqn['final_return_std']:.3f} у Double DQN."
    return (finding+learning+spread+' Double DQN меняет только способ расчёта целевой оценки: действие выбирает основная сеть, '
        'а оценивает целевая. Это уменьшает один источник завышения Q-оценок, но само по себе не решает '
        'задачу исследования и не гарантирует более быстрого обучения на каждой карте. '
        'В работе не измерялась истинная ошибка завышения Q, поэтому объяснение механизма не является её экспериментальным доказательством. '
        'Карта детерминирована; разброс связан с инициализацией сети, исследованием и выборками replay. '
        'Три seed дают только ограниченное сравнение, без вывода о статистической значимости или переносе на новые уровни.')

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--results',type=Path,default=BASE/'results')
    parser.add_argument('--figures',type=Path,default=BASE/'figures')
    args=parser.parse_args()
    runs=load_runs(args.results);rows=comparison(runs);plots(runs,args.figures)
    (args.results/'comparison.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(rows,ensure_ascii=False,indent=2));print(conclusions(rows))
