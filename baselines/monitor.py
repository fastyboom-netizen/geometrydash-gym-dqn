"""Local live monitor: reads actual CSV logs, never simulated progress."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import csv,json,argparse

BASE=Path(__file__).resolve().parent
HTML='''<!doctype html><html lang="ru"><meta charset="utf-8"><title>Обучение DQN и Double DQN</title>
<style>body{font:16px Arial;max-width:1100px;margin:32px auto;padding:0 20px;background:#f5f7fb;color:#17233a}h1{font-size:28px}table{width:100%;border-collapse:collapse;background:white}th,td{text-align:left;padding:13px;border-bottom:1px solid #e4e9f1}canvas{width:100%;background:white;margin-top:24px;border-radius:10px}progress{width:140px}small{color:#5d6b80}#total{font-size:20px;margin:24px 0}</style>
<h1>Обучение DQN и Double DQN</h1><p>Данные текущих запусков. Обновление каждые 5 секунд.</p>
<div id="total"></div><table><thead><tr><th>Алгоритм</th><th>Seed</th><th>Шаги</th><th>Награда проверки</th><th>Пройдено участка</th><th>Состояние</th></tr></thead><tbody id="runs"></tbody></table>
<canvas id="plot" width="1100" height="420"></canvas><p><small>Проверочные попытки без случайных действий. Награда за целый эпизод по вертикали, шаги обучения по горизонтали. Синяя линия — DQN, оранжевая — Double DQN; разные линии соответствуют seed. Проценты относятся к участку до первого портала.</small></p>
<script>
async function update(){const runs=await(await fetch('/api/status',{cache:'no-store'})).json();
document.querySelector('#runs').innerHTML=runs.map(r=>`<tr><td>${r.algorithm==='dqn'?'DQN':'Double DQN'}</td><td>${r.seed}</td><td>${r.step.toLocaleString('ru-RU')} / 100 000<br><progress max="100000" value="${r.step}"></progress></td><td>${r.latest?r.latest.episode_return.toFixed(3):'—'}</td><td>${r.latest?(100*r.latest.progress).toFixed(1)+'%':'—'}</td><td>${r.completed?'Завершено':r.step?'Обучается':'Ожидает'}</td></tr>`).join('');
document.querySelector('#total').textContent=`Выполнено ${runs.reduce((a,r)=>a+r.step,0).toLocaleString('ru-RU')} из 600 000 шагов`;
const c=document.querySelector('#plot').getContext('2d');c.clearRect(0,0,1100,420);c.font='14px Arial';
for(let y=-1;y<=2;y+=.5){let py=370-(y+1)*110;c.strokeStyle='#e3e8f0';c.beginPath();c.moveTo(65,py);c.lineTo(1070,py);c.stroke();c.fillStyle='#46536a';c.fillText(y.toFixed(1),15,py+5)}
for(let x=0;x<=100000;x+=20000){c.fillText(x.toLocaleString('ru-RU'),65+x/100000*970,405)}
for(const r of runs){c.strokeStyle=r.algorithm==='dqn'?'#2878b5':'#df7c22';c.globalAlpha=.6+r.seed*.15;c.beginPath();r.evaluations.forEach((v,i)=>{const x=65+v.step/100000*970,y=370-(v.episode_return+1)*110;i?c.lineTo(x,y):c.moveTo(x,y)});c.stroke()}c.globalAlpha=1;
}update();setInterval(update,5000);
</script></html>'''

def status():
    result=[]
    for seed in range(3):
        for algorithm in ['dqn','double_dqn']:
            path=BASE/'results'/f'{algorithm}_seed{seed}'
            evaluations=[];step=0
            try:
                with (path/'evaluations.csv').open() as f:
                    for row in csv.DictReader(f):
                        evaluations.append({k:float(row[k]) for k in ['step','episode_return','progress']})
                step=int(evaluations[-1]['step']) if evaluations else 0
                with (path/'episodes.csv').open() as f:
                    for row in csv.DictReader(f):step=max(step,int(row['step']))
            except (OSError,ValueError,KeyError):pass
            result.append(dict(algorithm=algorithm,seed=seed,step=step,
                latest=evaluations[-1] if evaluations else None,evaluations=evaluations,
                completed=(path/'summary.json').exists()))
    return result

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path=='/api/status':body=json.dumps(status()).encode();kind='application/json'
        elif self.path=='/':body=HTML.encode();kind='text/html; charset=utf-8'
        else:self.send_error(404);return
        self.send_response(200);self.send_header('Content-Type',kind)
        self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(body)
    def log_message(self,*args):pass

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--port',type=int,default=8770);args=parser.parse_args()
    print(f'Live training: http://127.0.0.1:{args.port}',flush=True)
    ThreadingHTTPServer(('127.0.0.1',args.port),Handler).serve_forever()
