"""Автодилер. Игровые правила и сохранения для Telegram и консоли."""
import hashlib
import json
import random
import sqlite3
from pathlib import Path

START = 3_000_000
MODELS = [
    ("Daewoo Nexia", 2011, 1_550_000),
    ("Lada Granta", 2015, 2_300_000),
    ("Hyundai Accent", 2013, 3_400_000),
    ("Volkswagen Polo", 2015, 3_800_000),
    ("Toyota Corolla", 2014, 5_000_000),
    ("Kia Rio", 2019, 6_100_000),
    ("Toyota Camry", 2017, 9_200_000),
    ("BMW 530i", 2018, 14_000_000),
    ("Lexus RX 350", 2020, 23_000_000),
    ("Porsche 911", 2021, 52_000_000),
    ("Chevrolet Spark", 2013, 2_100_000),
    ("Lada Niva", 2016, 3_200_000),
    ("Volkswagen Transporter", 2014, 6_900_000),
    ("Ford Ranger", 2019, 11_500_000),
    ("Mazda MX-5", 2018, 12_800_000),
    ("Tesla Model 3", 2021, 16_500_000),
]
# Индексы моделей хранятся в сохранениях. Порядок показа задаётся отдельно.
TYPES = ["Седан"] * 8 + ["Кроссовер", "Спорткупе", "Хэтчбек", "Внедорожник",
                       "Минивэн", "Пикап", "Родстер", "Электроседан"]
UNLOCK = [0, 0, 0, 0, 2, 4, 6, 8, 10, 12, 0, 0, 2, 4, 6, 8]
CATALOG = sorted(range(len(MODELS)), key=lambda i: MODELS[i][2])
BUYERS = ["Алия", "Тимур", "Арман", "Дана", "Артём", "Айша", "Марат", "Никита"]
HOME = ("🏠 В салон", "home")
MEMES = [
    (0, "Когда продавец говорит «сел и поехал», но не уточняет, на чём."),
    (11, "Друг купил внедорожник. Теперь маршрут до дома строится через самую большую лужу."),
    (10, "Парковку заняли все, кроме тебя. И тут маленькая машина окупает себя."),
    (14, "Купил кабриолет. Прогноз погоды теперь открываешь чаще, чем сообщения."),
    (15, "Покупатель: «А можно послушать мотор?»\nДилер: «Конечно. Только будет тихо»."),
    (7, "Зашёл на рынок просто посмотреть. Теперь объясняешь, зачем гаражу третье место."),
    (9, "Продавец: «Пробег маленький».\nВторой владелец: «Потому что я на ней до гаража ездил»."),
]


def money(n):
    return f"{n:,}".replace(",", " ") + " ₸"


def rounded(n):
    return round(n / 1000) * 1000


def value(car):
    base = MODELS[car["model"]][2]
    factor = 0.25 + car["condition"] * 0.0075 - car["km"] * 0.00000045
    return rounded(base * (factor + 0.055 * car["tuning"]))


def title(car):
    name, year, _ = MODELS[car["model"]]
    return f"{name} · {year}"


def details(car):
    condition = car["condition"]
    full = condition // 10
    meter = "▰" * full + "▱" * (10 - full)
    km = f"{car['km']:,}".replace(",", " ")
    return (f"{title(car)}\n{TYPES[car['model']]}  ·  {km} км  ·  Тюнинг {car['tuning']}/2\n"
            f"{meter}  {condition}%\n\nОценка   {money(value(car))}")


def catalog(p, model):
    index = CATALOG.index(model)
    name, year, base = MODELS[model]
    available = next((c for c in p["market"] if c["model"] == model), None)
    text = (f"{name}  ·  {year}\n{TYPES[model]}  ·  Каталог {index + 1}/{len(CATALOG)}"
            f"\n\nБазовая цена   {money(base)}")
    rows = []
    if available:
        text += f"\nНа рынке сегодня   {money(available['cost'])}"
        rows.append([("Осмотреть предложение", f"view:{available['serial']}")])
    elif p["sold"] < UNLOCK[model]:
        text += f"\nПродажи для открытия   {p['sold']}/{UNLOCK[model]}"
    else:
        text += "\nМодель открыта. Сегодня предложений нет."
    rows += [[("‹ Назад", f"catalog:{CATALOG[index - 1]}"),
              ("Далее ›", f"catalog:{CATALOG[(index + 1) % len(CATALOG)]}")],
             [("Авторынок", "market"), HOME]]
    return text, rows


def refresh(p):
    rng = random.Random(f"{p['seed']}-{p['day']}")
    unlocked = [i for i in CATALOG if UNLOCK[i] <= p["sold"]]
    # Доступная машина, одна из новых моделей и представитель старшего класса.
    latest = max(UNLOCK[i] for i in unlocked)
    premium = rng.choice([i for i in unlocked if UNLOCK[i] == latest and i not in (0, 10, 11)])
    special = rng.choice([i for i in unlocked if i >= 10 and i != premium])
    remaining = [i for i in unlocked if i not in (0, special, premium)]
    choices = [0, special, rng.choice(remaining), premium]
    p["market"] = []
    for i, model in enumerate(choices):
        car = dict(model=model, condition=rng.randint(42, 89), km=rng.randint(5, 28) * 10000,
                   tuning=0, serial=p["day"] * 10 + i, offer=None)
        car["cost"] = rounded(value(car) * rng.uniform(0.76, 0.94))
        p["market"].append(car)


def new_player(uid):
    p = dict(seed=hashlib.sha256(str(uid).encode()).hexdigest()[:16], day=1,
             cash=START, sold=0, slots=2, garage=[], profit=0, market=[], revision=0)
    refresh(p)
    return p


def capital(p):
    return p["cash"] + sum(value(c) for c in p["garage"]) + (p["slots"] - 2) * 400_000


def price_repair(car):
    gain = min(20, 100 - car["condition"])
    return rounded(MODELS[car["model"]][2] * gain * 0.0045)


def price_tune(car):
    return rounded(MODELS[car["model"]][2] * 0.04)


def buyer(p, car):
    rng = random.Random(f"{p['seed']}:{car['serial']}:{p['day']}:{car['condition']}:{car['tuning']}")
    amount = rounded(value(car) * rng.uniform(0.91, 1.08))
    return dict(name=rng.choice(BUYERS), price=amount, limit=rounded(amount * rng.uniform(1, 1.13)),
                asked=False, left=False)


def home(p, note=""):
    text = (f"Автосалон  ·  День {p['day']}\n\n"
            f"Баланс   {money(p['cash'])}\nКапитал   {money(capital(p))}\n"
            f"Прибыль   {money(p['profit'])}\n\n"
            f"Гараж   {len(p['garage'])}/{p['slots']}  ·  Продано   {p['sold']}")
    if p["sold"] < 12:
        next_level = 2 * (p["sold"] // 2 + 1)
        names = ", ".join(MODELS[i][0] for i in CATALOG if UNLOCK[i] == next_level)
        text += f"\nСледующая цель   {p['sold']}/{next_level}\n{names}"
    if not p["garage"] and not p["sold"]:
        text += "\n\nЗагляни на авторынок. Оставь часть денег на первый ремонт."
    rows = [[("🚘 Авторынок", "market"), ("🔑 Гараж", "garage")],
            [("Каталог", "catalog"), ("🏆 Топ-10", "top")],
            [("🚗 Викторина", "quiz"), ("😄 Автомемы", "fun")],
            [("Следующий день", "day"), ("Как играть", "help")]]
    return ((note + "\n\n") if note else "") + text, rows


def market(p):
    text = f"Авторынок  ·  День {p['day']}\nБаланс   {money(p['cash'])}"
    rows = []
    for i, car in enumerate(p["market"], 1):
        name = MODELS[car["model"]][0]
        text += f"\n\n{i}. {name}  ·  {car['condition']}%\n{money(car['cost'])}  ·  {TYPES[car['model']]}"
        rows.append([(f"{i}. {name}", f"view:{car['serial']}")])
    if not rows:
        text += "\n\nВсе машины проданы. Начни следующий день."
    return text, rows + [[("Следующий день", "day"), HOME]]


def garage(p):
    text = (f"Гараж  ·  {len(p['garage'])} из {p['slots']} мест\n"
            f"Баланс   {money(p['cash'])}")
    rows = []
    for i, car in enumerate(p["garage"], 1):
        name = MODELS[car["model"]][0]
        rows.append([(f"{i}. {name}  ·  {car['condition']}%", f"car:{car['serial']}")])
    if not rows:
        text += "\n\nЗдесь пока пусто. Купи первую машину на авторынке."
    if p["slots"] < 6:
        rows.append([("Добавить место · 400 000 ₸", "expand")])
    return text, rows + [[("🚘 Авторынок", "market"), HOME]]


def browse(cars, car, action):
    if len(cars) < 2:
        return []
    index = cars.index(car)
    prev_car = cars[index - 1]
    next_car = cars[(index + 1) % len(cars)]
    return [[("‹ Назад", f"{action}:{prev_car['serial']}"),
             ("Далее ›", f"{action}:{next_car['serial']}")]]


def workshop(p, car, note=""):
    text = details(car) + f"\nВложено — {money(car['cost'])}\nБаланс — {money(p['cash'])}"
    rows = []
    num = car["serial"]
    if car["condition"] < 100:
        gain = min(20, 100 - car["condition"])
        rows.append([(f"🛠 Ремонт +{gain}% · {money(price_repair(car))}", f"repair:{num}")])
    if car["tuning"] < 2:
        rows.append([(f"⚙ Тюнинг · {money(price_tune(car))}", f"tune:{num}")])
    rows.append([("🤝 Найти покупателя", f"offer:{num}")])
    rows += browse(p["garage"], car, "car")
    rows.append([("🔑 Гараж", "garage"), HOME])
    return ((note + "\n\n") if note else "") + text, rows


def negotiate(p, car):
    offer = car["offer"]
    num = car["serial"]
    if offer["left"]:
        return ("Покупатель отказался. На следующий день появится новый.",
                [[("Следующий день", "day"), ("К машине", f"car:{num}")]])
    amount = offer["price"]
    text = (f"🤝 {offer['name']} хочет купить {title(car)}\n\nПредложение — {money(amount)}\n"
            f"Вложено — {money(car['cost'])}\nРезультат сделки — {money(amount - car['cost'])}")
    rows = [[("Продать за " + money(amount), f"sell:{num}")]]
    if not offer["asked"]:
        text += "\n\nМожно поторговаться один раз. Если запросишь слишком много, покупатель уйдёт."
        rows.append([("Попросить +5%", f"ask5:{num}"), ("Попросить +10%", f"ask10:{num}")])
    return text, rows + [[("К машине", f"car:{num}"), HOME]]


def act(p, action):
    cmd, _, key = action.partition(":")
    if cmd == "catalog":
        model = int(key) if key.isdigit() and len(key) <= 2 else CATALOG[0]
        return catalog(p, model if model in CATALOG else CATALOG[0])
    if cmd == "help":
        return ("📖 Как играть\n\n1. Купи машину дешевле оценки.\n2. Ремонт и тюнинг повышают её цену. "
                "После улучшения предложение меняется.\n3. Найди покупателя. Сравни предложение с расходами "
                "и реши, стоит ли торговаться.\n4. Новый день бесплатно обновляет рынок и покупателей. "
                "Машины остаются в гараже.\n\nКапитал — деньги, оценка машин и стоимость дополнительных мест. "
                "Каждые две продажи открывают более дорогой класс вплоть до Porsche. Все суммы игровые."
                "\n\nВикторина — угадай пять машин по фото. Автомемы — шуточные карточки.", [[HOME]])
    if cmd == "market":
        return market(p)
    if cmd == "garage":
        return garage(p)
    if cmd == "day":
        p["day"] += 1
        for car in p["garage"]:
            car["offer"] = None
        refresh(p)
        return home(p, "📅 Рынок обновился. В гараже ждут новые покупатели.")
    if cmd == "expand":
        if p["slots"] >= 6 or p["cash"] < 400_000:
            return home(p, "Расширение сейчас недоступно.")
        if not p["garage"] and p["cash"] < 2_000_000:
            return home(p, "Сначала купи машину, чтобы после расширения осталось с чем работать.")
        p["slots"] += 1
        p["cash"] -= 400_000
        return home(p, "Гараж расширен на одно место.")
    pool = p["market"] if cmd in ("view", "buy") else p["garage"]
    car = next((c for c in pool if str(c["serial"]) == key), None)
    if not car:
        return home(p)
    num = car["serial"]
    if cmd == "view":
        text = (details(car) + f"\nПродавец   {money(car['cost'])}\n"
                f"Ниже оценки на   {money(value(car) - car['cost'])}\n"
                f"Первый ремонт   {money(price_repair(car))}\n\nБаланс   {money(p['cash'])}")
        rows = [[("Купить за " + money(car["cost"]), f"buy:{num}")]]
        if p["cash"] < car["cost"]:
            text += f"\nНе хватает   {money(car['cost'] - p['cash'])}"
            rows = []
        elif len(p["garage"]) >= p["slots"]:
            text += "\nГараж заполнен."
            rows = [[("Открыть гараж", "garage")]]
        rows += browse(p["market"], car, "view")
        return text, rows + [[("Все объявления", "market"), HOME]]
    if cmd == "buy":
        if len(p["garage"]) >= p["slots"]:
            return home(p, "Гараж заполнен. Продай машину или купи ещё одно место.")
        if p["cash"] < car["cost"]:
            return home(p, "Не хватает денег на покупку.")
        p["cash"] -= car["cost"]
        pool.remove(car)
        p["garage"].append(car)
        return workshop(p, car, "🔑 Машина в гараже!")
    if cmd in ("repair", "tune"):
        if (cmd == "repair" and car["condition"] >= 100) or (cmd == "tune" and car["tuning"] >= 2):
            return workshop(p, car)
        cost = price_repair(car) if cmd == "repair" else price_tune(car)
        if cost > p["cash"]:
            return workshop(p, car, "Не хватает денег. Можно продать машину как есть.")
        p["cash"] -= cost
        car["cost"] += cost
        if cmd == "repair":
            car["condition"] = min(100, car["condition"] + 20)
        else:
            car["tuning"] += 1
        car["offer"] = None
        return workshop(p, car, "Готово! Оценка обновлена.")
    if cmd == "offer":
        if not car["offer"]:
            car["offer"] = buyer(p, car)
        return negotiate(p, car)
    offer = car["offer"]
    if offer and not offer["left"]:
        if cmd in ("ask5", "ask10") and not offer["asked"]:
            offer["asked"] = True
            asked = rounded(offer["price"] * (1.05 if cmd == "ask5" else 1.10))
            if asked > offer["limit"]:
                offer["left"] = True
            else:
                offer["price"] = asked
            return negotiate(p, car)
        if cmd == "sell":
            gain = offer["price"] - car["cost"]
            p["cash"] += offer["price"]
            p["profit"] += gain
            p["sold"] += 1
            pool.remove(car)
            return home(p, f"✅ Сделка закрыта · {title(car)}\nПродажа — {money(offer['price'])}\nИтог — {money(gain)}")
    return workshop(p, car)


def new_quiz():
    questions = []
    for model in random.sample(range(len(MODELS)), 5):
        other_models = [index for index in range(len(MODELS)) if index != model]
        options = [model] + random.sample(other_models, 3)
        random.shuffle(options)
        questions.append({"model": model, "options": options, "answer": None})
    return {"questions": questions, "step": 0, "score": 0}


def quiz_screen(p, command, choice, show_photo):
    if command == "quiz" or "quiz" not in p:
        p["quiz"] = new_quiz()

    quiz = p["quiz"]
    questions = quiz["questions"]
    question = questions[quiz["step"]]
    if command == "quiz_next" and question["answer"] is not None and quiz["step"] + 1 < len(questions):
        quiz["step"] += 1
        question = questions[quiz["step"]]
    elif command == "quiz_answer" and question["answer"] is None:
        answer = next((model for model in question["options"] if str(model) == choice), None)
        if answer is not None:
            question["answer"] = answer
            quiz["score"] += int(answer == question["model"])

    model = question["model"]
    name, year, _ = MODELS[model]
    step = quiz["step"] + 1
    header = f"🚗 Викторина · {step}/{len(questions)}"
    if question["answer"] is None:
        prompt = "Какая машина на фото?"
        if not show_photo:
            brand = name.split()[0]
            prompt = f"Угадай модель. Марка — {brand}, тип — {TYPES[model].lower()}, год — {year}."
        rows = [[(MODELS[index][0], f"quiz_answer:{index}")] for index in question["options"]]
        return f"{header}\n\n{prompt}", rows + [[HOME]], str(model)

    result = "✅ Верно!" if question["answer"] == model else "❌ Неверно."
    text = f"{header}\n\n{result} Это {name}.\nПо каталогу — {TYPES[model].lower()}, {year} год."
    if step == len(questions):
        text += f"\n\nИтоговый счёт: {quiz['score']}/{len(questions)}"
        rows = [[("Играть ещё", "quiz"), HOME]]
    else:
        rows = [[("Следующий вопрос", "quiz_next"), HOME]]
    return text, rows, str(model)


def fun_screen(p):
    choices = [index for index in range(len(MEMES)) if index != p.get("last_meme")]
    index = random.choice(choices)
    p["last_meme"] = index
    model, caption = MEMES[index]
    return f"😄 Автомемы\n\n{caption}", [[("Ещё мем", "fun"), HOME]], str(model)


class Dealer:
    def __init__(self, path=None):
        self.db = sqlite3.connect(path or Path(__file__).with_name("dealer.sqlite"))
        self.db.execute("""CREATE TABLE IF NOT EXISTS dealers (
            id INTEGER PRIMARY KEY, uid TEXT UNIQUE, state TEXT, capital INTEGER)""")

    def handle(self, uid, command):
        text, rows, _ = self.screen(uid, command, show_photo=False)
        return text, rows

    def screen(self, uid, command, *, show_photo=True):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            row = self.db.execute("SELECT id,state FROM dealers WHERE uid=?", (str(uid),)).fetchone()
            if row:
                number, saved = row
                p = json.loads(saved)
            else:
                p = new_player(uid)
                number = self.db.execute("INSERT INTO dealers(uid,capital) VALUES(?,?)", (str(uid), START)).lastrowid
            if "|" in command:
                revision, command = command.split("|", 1)
                if revision != str(p["revision"]):
                    command = "stale"
            cmd, _, key = command.partition(":")
            image = "salon"
            if cmd == "catalog":
                image = key if key in {str(i) for i in CATALOG} else str(CATALOG[0])
            elif cmd in ("view", "buy", "repair", "tune", "car", "offer", "ask5", "ask10", "sell"):
                target = next((c for c in p["market"] + p["garage"] if str(c["serial"]) == key), None)
                if target:
                    image = str(target["model"])
            if command == "top":
                leaders = self.db.execute("SELECT id,capital FROM dealers ORDER BY capital DESC,id LIMIT 10")
                text = "🏆 Топ дилеров по капиталу\n\n" + "\n".join(
                    f"{i}. Дилер №{n} · {money(amount)}" for i, (n, amount) in enumerate(leaders, 1))
                rows = [[HOME]]
            elif command == "stale":
                text, rows = home(p, "Эта кнопка устарела. Вот текущий баланс.")
            elif cmd in ("quiz", "quiz_answer", "quiz_next"):
                text, rows, image = quiz_screen(p, cmd, key, show_photo)
            elif cmd == "fun":
                text, rows, image = fun_screen(p)
            else:
                text, rows = act(p, command)
            p["revision"] += 1
            self.db.execute("UPDATE dealers SET state=?,capital=? WHERE id=?", (json.dumps(p), capital(p), number))
            buttons = [[(label, f"{p['revision']}|{action}") for label, action in row] for row in rows]
            return f"{text}\n\nДилер №{number}", buttons, image
