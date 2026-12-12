"""Publish measured checkpoints and chart for the bundled game."""
from pathlib import Path
import json
import shutil
ROOT=Path(__file__).resolve().parent

def main():
    results=ROOT/'results';dest=ROOT/'web/learning';dest.mkdir(parents=True,exist_ok=True)
    stages=json.loads((results/'stages.json').read_text())
    metrics=json.loads((results/'metrics.json').read_text())
    final=json.loads((results/'final_replay.json').read_text())
    final['episode']=metrics[-1]['episode']
    if not any(s['episode']==final['episode'] for s in stages):stages.append(final)
    (dest/'stages.json').write_text(json.dumps(stages),encoding='utf-8')
    for name in ['metrics.json','summary.json']:
        shutil.copyfile(results/name,dest/name)
    # A dependency-free, interactive plot also works when rerunning the experiment.
    html='''<!doctype html><html lang="ru"><meta charset="utf-8"><title>ДЗ 1 · Прогресс Q-learning</title>
<style>body{font:18px Arial;background:#f6f8fc;color:#172136;max-width:1100px;margin:45px auto;padding:0 20px}canvas{background:white;width:100%;border:1px solid #d4dbe7}p{line-height:1.5}h1{font-size:30px}#point{min-height:25px;color:#2356a3}</style>
<h1>Q-learning · Первое задание</h1>
<p>Тонкая линия — результат текущей политики на проверочной попытке без случайных действий. Синяя линия — лучший достигнутый результат. 100% означает первый участок с кубом, до портала.</p>
<canvas id="plot" width="1100" height="500"></canvas><p id="point">Наведите указатель на график, чтобы посмотреть результат.</p>
<p id="summary"></p><p>Это один запуск Q-learning с seed 42 на фиксированной карте. Проценты и эпизоды сохранены из реального обучения. Рост результатов не гарантирован на каждой попытке.</p>
<script>
Promise.all([fetch('learning/metrics.json').then(r=>r.json()),fetch('learning/summary.json').then(r=>r.json())]).then(([data,s])=>{
 const c=document.querySelector('canvas'),ctx=c.getContext('2d'),left=75,right=25,top=25,bottom=60,W=c.width-left-right,H=c.height-top-bottom,max=data.at(-1).episode;
 ctx.font='16px Arial';ctx.strokeStyle='#e0e5ed';ctx.fillStyle='#445065';
 for(let v=0;v<=100;v+=20){const y=top+H*(1-v/100);ctx.beginPath();ctx.moveTo(left,y);ctx.lineTo(left+W,y);ctx.stroke();ctx.fillText(v+'%',18,y+5);}
 for(let i=0;i<=6;i++){const x=left+W*i/6;ctx.fillText(Math.round(max*i/6).toLocaleString('ru-RU'),x-20,c.height-30);}
 const draw=(color,best)=>{ctx.beginPath();ctx.strokeStyle=color;ctx.lineWidth=best?3:1;let record=0;data.forEach((d,i)=>{record=Math.max(record,d.greedy_progress);const x=left+W*d.episode/max,y=top+H*(1-(best?record:d.greedy_progress));i?ctx.lineTo(x,y):ctx.moveTo(x,y);});ctx.stroke();};draw('#9ba9c2',false);draw('#2462cb',true);
 ctx.fillText('Эпизоды обучения',480,c.height-5);
 c.onmousemove=e=>{const r=c.getBoundingClientRect(),x=(e.clientX-r.left)*c.width/r.width,episode=Math.max(0,Math.min(max,(x-left)/W*max));const d=data.reduce((a,b)=>Math.abs(a.episode-episode)<Math.abs(b.episode-episode)?a:b);document.querySelector('#point').textContent=`Эпизод ${d.episode}: ${(d.greedy_progress*100).toFixed(1)}% участка`;};
 document.querySelector('#summary').textContent=`Итог: ${s.episodes.toLocaleString('ru-RU')} попыток, ${s.total_steps.toLocaleString('ru-RU')} взаимодействий со средой, ${(s.greedy_progress*100).toFixed(1)}% участка.`;
});</script></html>'''
    (ROOT/'web/progress.html').write_text(html,encoding='utf-8')
    print('Published stages and measured progress')

if __name__=='__main__':main()
