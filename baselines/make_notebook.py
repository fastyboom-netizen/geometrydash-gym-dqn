"""Build and genuinely execute the submitted notebook from raw run logs."""
from pathlib import Path
import os,sys
import nbformat as nbf
from nbclient import NotebookClient
from jupyter_client import KernelManager

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'baselines/DQN_vs_Double_DQN.ipynb'
cells=[]
def md(text):cells.append(nbf.v4.new_markdown_cell(text))
def code(text):cells.append(nbf.v4.new_code_cell(text))

md('''# Обучение DQN и Double DQN на пиксельной среде Geometry Dash

В работе сравниваются две самостоятельно реализованные нейросетевые стратегии на начальном участке Stereo Madness до первого портала корабля. Среда и исходники первого задания находятся в этом же репозитории. Алгоритмы получают только изображения.

Ноутбук сохранён с выполненными ячейками. Графики, таблицы и анимации ниже построены по фактическим журналам обучения; для просмотра повторное обучение не требуется.''')
code('''from pathlib import Path
import sys, json, csv, base64
import numpy as np
import matplotlib.pyplot as plt
from IPython.display import display, Markdown, HTML, Image

ROOT = Path.cwd()
if ROOT.name == "baselines": ROOT = ROOT.parent
assert (ROOT / "baselines/train.py").exists()
if str(ROOT) not in sys.path: sys.path.insert(0, str(ROOT))
RESULTS_DIR = ROOT / "baselines/results"
VIDEO_DIR = ROOT / "baselines/videos"
FIGURES_DIR = ROOT / "baselines/figures"
from baselines.analyze import load_runs, comparison, plots, conclusions
from baselines.train import DEFAULTS
print("Проект:", ROOT.name)
print("Загрузка сохранённых результатов без повторного обучения")''')
md('''## Пиксельная версия среды

Используются неизменённые карта, правила движения, столкновений и награда из первого задания. Новый растровый renderer показывает куб, поверхности и точные границы опасных объектов. Это упрощённая графика без текстур, музыки и декораций исходной игры; прямые снимки браузера при обучении не используются.

Наблюдение — четыре последовательных серых изображения размером 84 × 84 пикселя, `uint8`. Четыре кадра помогают различать движение вверх и вниз, но не гарантируют полную наблюдаемость. В изображениях нет координат, скорости, времени, прогресса и текстовых подсказок. Данные движка читает только renderer; сеть не получает внутренний вектор состояния или поля `info`.

Действия: 0 — отпустить кнопку, 1 — удерживать. Одно действие повторяется на двух шагах старой среды, то есть соответствует примерно 1/30 секунды. Все графики считают **решения агента**, а не внутренние подшаги физики.

Награда сохраняется: продвижение `Δx / L`, дополнительный штраф −1 при смерти и +1 при достижении первого портала. Награды повторённых шагов суммируются. Смерть и портал — `terminated`, внешний лимит — `truncated`. Награда за законченную неудачную попытку обычно отрицательная; её рост к нулю означает дальнейшее продвижение.''')
code('''from baselines.pixel_env import PixelStereoMadness
env = PixelStereoMadness()
obs, info = env.reset(seed=0)
for t in range(40):
    # One illustrative jump to show changing input frames, not training data.
    obs, _, terminated, truncated, _ = env.step(int(t == 30))
    if terminated or truncated: break
fig, axes = plt.subplots(1, 4, figsize=(10, 3))
for i, ax in enumerate(axes):
    ax.imshow(obs[i], cmap="gray", vmin=0, vmax=255, interpolation="nearest")
    ax.set_title(f"Кадр {i+1}"); ax.axis("off")
plt.show()
print("Форма:", obs.shape, "тип:", obs.dtype, "действий:", env.action_space.n)
env.close()''')
md(r'''## Реализация алгоритмов

Обе реализации используют одинаковую свёрточную сеть, равномерный replay buffer, ε-greedy исследование, Huber loss, Adam, ограничение нормы градиента и отдельную целевую сеть. Сеть нормализует пиксели делением на 255 и возвращает две Q-оценки.

Архитектура: Conv(4→16, 8×8, stride 4), Conv(16→32, 4×4, stride 2), Conv(32→32, 3×3), полносвязный слой 256, выход 2. После свёрток и скрытого слоя используется ReLU.

**DQN** выбирает максимум по целевой сети:

$$y=r+\gamma(1-d)\max_a Q_{\theta^-}(o',a).$$

**Double DQN** выбирает действие основной сетью и оценивает его целевой:

$$a^*=\arg\max_a Q_\theta(o',a),\qquad y=r+\gamma(1-d)Q_{\theta^-}(o',a^*).$$

Здесь $d$ обозначает настоящее завершение задачи, а не внешний лимит времени. При построении целевых оценок градиенты не вычисляются. Остальная процедура одинакова. Библиотеки готовых RL-алгоритмов не используются. Табличная модель и записи прыжков из первого задания не используются для обучения, прогрева replay или подсказок агенту.''')
code('''from baselines.dqn import QNetwork
network = QNetwork()
print(network)
print("Обучаемых параметров:", sum(p.numel() for p in network.parameters()))
display(Markdown("Исходники: `baselines/dqn.py`, `baselines/double_dqn.py`, `baselines/train.py`."))''')
md('''## Протокол эксперимента

Для каждого алгоритма использованы seed 0, 1 и 2. Внутри пары совпадают начальная инициализация сети, генераторы исследования и replay, архитектура, бюджет взаимодействий и все гиперпараметры. После первого различающегося выбора действия траектории закономерно расходятся. Seed управляет обучением, а не случайностью карты: карта фиксирована.

Каждые 5000 шагов проводится одна отдельная проверочная попытка без случайных действий. На детерминированной карте повторять одну и ту же политику с другим seed среды не даёт независимых наблюдений. Средние и стандартные отклонения ниже считаются по **независимым запускам обучения**, а не повторным идентичным прохождениям.

Основное итоговое сравнение использует `final.pt` после одинакового бюджета. `best.pt` сохраняется отдельно для демонстрации лучшего наблюдавшегося поведения и не подменяет итоговую политику.

Независимая группа seed 2 выполнялась параллельно с другими запусками на том же CPU; каждый запуск использовал два потока PyTorch. Качество сравнивается по шагам среды. Измеренное время приводится справочно и не используется как доказательство превосходства по скорости: нагрузка CPU различалась.''')
code('''runs = load_runs(RESULTS_DIR)
assert len(runs) == 6, "Ожидаются 2 алгоритма × 3 seed"
configs = [r["metadata"]["config"] for r in runs]
assert all(c == configs[0] for c in configs)
assert {(r["summary"]["algorithm"], r["summary"]["seed"]) for r in runs} == {(a,s) for a in ["dqn","double_dqn"] for s in [0,1,2]}
print(json.dumps(configs[0], indent=2, ensure_ascii=False))
print("Наблюдения:", runs[0]["metadata"]["observations"])
print("Устройство:", runs[0]["metadata"]["device"])
print("PyTorch:", runs[0]["metadata"]["torch"])
print("Завершённых экспериментов:", len(runs))''')
md('''## Запуск обучения

При обычном открытии используются сохранённые результаты. Чтобы запустить все шесть экспериментов заново, установите зависимости и переключите `RUN_TRAINING` на `True`. Для независимого повторения используется другая выходная папка. Запуск может занять существенное время, особенно на CPU.''')
code('''RUN_TRAINING = False
if RUN_TRAINING:
    import subprocess
    RESULTS_DIR = ROOT / "baselines/results_repeat"
    VIDEO_DIR = RESULTS_DIR / "videos"
    FIGURES_DIR = RESULTS_DIR / "figures"
    subprocess.run([sys.executable, "-m", "baselines.train", "--steps", str(configs[0]["steps"]),
                    "--seeds", "0", "1", "2", "--output", str(RESULTS_DIR)], cwd=ROOT, check=True)
    subprocess.run([sys.executable, "-m", "baselines.record", "--results", str(RESULTS_DIR),
                    "--output", str(VIDEO_DIR)], cwd=ROOT, check=True)
    runs = load_runs(RESULTS_DIR)
else:
    print("Повторное обучение выключено; ниже показаны уже полученные результаты.")''')
md('''## Суммарная награда в зависимости от шагов обучения

Точки показывают награды **всех завершённых обучающих эпизодов**, включая случайные действия. Линии сглажены окном 50 эпизодов и усреднены по seed. Неоконченная на границе бюджета попытка не записывается как законченная. Исходные данные находятся в `episodes.csv` каждого запуска.''')
code('''paths = plots(runs, FIGURES_DIR)
display(Image(filename=str(paths[0])))''')
md('''## Проверка без случайных действий

Здесь оценивается текущая жадная политика. Тонкие линии — отдельные seed, основные линии — среднее; полоса обозначает ± одно стандартное отклонение между тремя запусками, а не доверительный интервал. Все проценты относятся только к первому участку с кубом.''')
code('''display(Image(filename=str(paths[1])))
rows = comparison(runs)
table = "| Алгоритм | Итоговая награда, среднее ± std | Прогресс, %, среднее ± std | Успехов из 3 | Средняя проверочная награда по ходу обучения |\\n|---|---:|---:|---:|---:|\\n"
for row in rows:
    table += f"| {row['algorithm']} | {row['final_return_mean']:.3f} ± {row['final_return_std']:.3f} | {row['final_progress_mean']:.1f} ± {row['final_progress_std']:.1f} | {row['final_successes']} | {row['mean_eval_return_auc']:.3f} |\\n"
display(Markdown(table))
display(Markdown("Последний столбец — интеграл проверочной награды по шагам, делённый на бюджет (нормированная AUC). Чем выше, тем лучше эффективность в пределах выделенного бюджета."))
print("Сумма длительностей шести запусков, мин (часть выполнялась параллельно):", round(sum(r["summary"]["seconds"] for r in runs)/60, 1))''')
code('''random_reference = json.loads((RESULTS_DIR / "random_baseline.json").read_text())
display(Markdown(f"Для ориентира: случайная стратегия в 20 отдельных попытках получила среднюю награду **{random_reference['return_mean']:.3f}** и прошла в среднем **{100*random_reference['progress_mean']:.1f}%** участка. Это отдельная проверка случайных последовательностей действий, не дополнительное обучение и не 20 независимых карт."))''')
md('''## Примеры поведения обученных агентов

Ниже — заново выполненные эпизоды сохранённых нейросетей, а не имитация прогресса. Для каждого эпизода показаны четыре кадра через равные интервалы и ссылка на полную анимацию. GIF также встроены в вывод и воспроизводятся в Jupyter; просмотр GitHub показывает полосы кадров. Для каждого алгоритма показаны итоговые политики нескольких seed. Отдельно приведены лучшие сохранённые политики с указанием шага, на котором они были получены. Подписи алгоритма, seed и процента добавлены поверх записи после выбора действия; в наблюдения сети этот текст не входит.''')
code('''video_dir = VIDEO_DIR
for file in sorted(video_dir.glob("*.gif")):
    metadata = json.loads(file.with_suffix(".json").read_text(encoding="utf-8"))
    label = "Итоговая политика" if metadata["checkpoint"] == "final.pt" else "Лучший сохранённый checkpoint"
    display(Markdown(f"**{metadata['algorithm']}, seed {metadata['seed']} — {label}.** Шаг обучения: {metadata['checkpoint_training_step']}; награда {metadata['episode_return']:.3f}; пройдено {metadata['progress']:.1%}."))
    display(Image(filename=str(file.with_suffix(".png"))))
    # No text/plain fallback: GitHub ignores GIF MIME, but shows the PNG strip.
    display({"image/gif": base64.b64encode(file.read_bytes()).decode("ascii")}, raw=True)
    display(Markdown(f"[Открыть полную анимацию]({file.relative_to(ROOT / 'baselines').as_posix()})"))''')
md('''## Выводы и ограничения''')
code('''display(Markdown(conclusions(rows)))
successes = sum(row["final_successes"] for row in rows)
if successes == 0:
    display(Markdown("Ни одна итоговая политика не прошла весь участок в выделенном бюджете. Это ограниченный по вычислениям эксперимент: сравнивается достигнутое качество, а не заявляется решение уровня. Возможные дальнейшие эксперименты — больший бюджет и отдельный подбор гиперпараметров на других seed."))
else:
    display(Markdown(f"Успешных итоговых политик: {successes} из 6. Это результаты на одной фиксированной карте; способность обобщать на другие уровни не проверялась."))
display(Markdown("Упрощённое изображение отличается от исходной графики Geometry Dash, поэтому результаты нельзя напрямую переносить на управление коммерческой игрой по её экранным кадрам."))''')
md('''## Источники и воспроизводимость

- [Готовая игровая реализация первого задания](https://github.com/brokemutt/gdweb), закреплённый коммит указан в `provenance.json`.
- [DQN — Mnih et al., 2015](https://www.nature.com/articles/nature14236).
- [Double DQN — van Hasselt et al., 2016](https://arxiv.org/abs/1509.06461).
- [CleanRL DQN: описание replay buffer и target network](https://docs.cleanrl.dev/rl-algorithms/dqn/).
- [Учебный пример DQN в PyTorch](https://docs.pytorch.org/tutorials/intermediate/reinforcement_q_learning.html).

Replay buffer и цикл оптимизации написаны в этом проекте. Stable-Baselines3, RLlib и готовые RL-алгоритмы не подключаются. Для повторения нужны Python 3.10+, Node.js 18+ и зависимости `baselines/requirements.txt`. Полные команды находятся в `baselines/README.md`. Сохранены конфигурации, версии, журналы эпизодов, проверки и веса сетей.''')

nb=nbf.v4.new_notebook(cells=cells,metadata={'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'},'language_info':{'name':'python'}})
nbf.write(nb,OUT)
manager=KernelManager(kernel_name='python3')
manager.kernel_spec.argv=[sys.executable,'-m','ipykernel_launcher','-f','{connection_file}']
client=NotebookClient(nb,timeout=240,km=manager,resources={'metadata':{'path':str(ROOT)}})
try:client.execute()
finally:
    nbf.write(nb,OUT)
    if manager.has_kernel:manager.shutdown_kernel(now=True)
assert all(c.execution_count is not None and not any(o.output_type=='error' for o in c.outputs) for c in nb.cells if c.cell_type=='code')
print('Executed notebook saved:',OUT)
