from flask import Flask, render_template, jsonify, request, session
import json
from datetime import datetime, timedelta
import random
import sqlite3
import logging
from data_collector import FinanceNewsCollector
from news_processor import NewsProcessor

app = Flask(__name__)
app.secret_key = 'radar-secret-key-2024'

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Инициализация компонентов
collector = FinanceNewsCollector()
processor = NewsProcessor()

# Глобальное хранилище для черновиков
news_drafts = {}

class NewsGenerator:
    """Генератор тестовых данных для демо, когда реальные данные недоступны"""
    
    @staticmethod
    def generate_news(count=5):
        companies = ['Газпром', 'Сбербанк', 'Яндекс', 'Тинькофф', 'Роснефть', 'Лукойл', 'ВТБ', 'Альфа-Банк']
        sectors = ['нефтегазовый', 'финансовый', 'технологический', 'розничная торговля', 'энергетика']
        events = [
            "объявил о слиянии с", "опубликовал отчетность за", "получил лицензию на", 
            "запустил новый продукт", "изменил дивидендную политику", "анонсировал планы по",
            "подписал соглашение с", "расторг контракт с", "обновил guidance по"
        ]
        partners = ['Microsoft', 'Google', 'ЦБ РФ', 'Минфин', 'Apple', 'Tesla']
        
        news_list = []
        for i in range(count):
            company = random.choice(companies)
            partner = random.choice(partners)
            event = random.choice(events)
            hotness = round(random.uniform(0.3, 0.98), 2)
            
            news_item = {
                "id": i + 1,
                "headline": f"{company} {event} {partner}",
                "hotness": hotness,
                "why_now": NewsGenerator.generate_why_now(company, event),
                "entities": [company, partner, random.choice(companies), random.choice(sectors) + " сектор"],
                "sources": [
                    f"https://www.kommersant.ru/doc/{random.randint(100000, 999999)}",
                    f"https://www.vedomosti.ru/{random.randint(100000, 999999)}",
                    f"https://www.rbc.ru/{random.randint(100000, 999999)}"
                ],
                "timeline": NewsGenerator.generate_timeline(),
                "draft": NewsGenerator.generate_draft(company, event, partner),
                "dedup_group": f"cluster_{random.randint(1000, 9999)}"
            }
            news_list.append(news_item)
        
        return sorted(news_list, key=lambda x: x['hotness'], reverse=True)
    
    @staticmethod
    def generate_why_now(company, event):
        reasons = [
            f"Новость подтверждена несколькими источниками после первоначальной утечки. {company} {event} может существенно повлиять на рыночные котировки.",
            f"Событие произошло в период повышенной волатильности рынка. Реакция инвесторов на {event.lower()} превысила ожидания аналитиков.",
            f"Затронуты активы с высокой капитализацией и ликвидностью. {company} находится в фокусе внимания институциональных инвесторов.",
            f"Неожиданное развитие ситуации относительно консенсус-прогноза. Аналитики пересматривают свои оценки после {event.lower()}."
        ]
        return random.choice(reasons)
    
    @staticmethod
    def generate_timeline():
        base_time = datetime.now() - timedelta(hours=3)
        return [
            f"{(base_time).strftime('%H:%M')} - Первое сообщение в ленте новостей",
            f"{(base_time + timedelta(minutes=15)).strftime('%H:%M')} - Упоминание в социальных сетях",
            f"{(base_time + timedelta(minutes=30)).strftime('%H:%M')} - Подтверждение в официальных источниках",
            f"{(base_time + timedelta(minutes=90)).strftime('%H:%M')} - Реакция регулятора и участников рынка"
        ]
    
    @staticmethod
    def generate_draft(company, event, partner):
        return {
            "title": f"Ключевое событие: {company} {event} {partner}",
            "lead": f"Значительное развитие в компании {company} привлекло внимание рынка и может оказать влияние на смежные активы. {event.capitalize()} {partner} свидетельствует о стратегических изменениях в отрасли.",
            "bullets": [
                f"Событие затрагивает ключевые показатели {company} и может повлиять на котировки акций",
                f"Рыночная реакция превысила ожидания аналитиков, объем торгов вырос в {random.randint(2, 5)} раза",
                f"Возможны spillover-эффекты на смежные сектора и компании-партнеры"
            ],
            "quote": f"Это важный сигнал для рынка в текущих условиях - ситуация требует внимательного мониторинга. Ведущий аналитик по акциям {random.choice(['нефтегазового', 'финансового', 'технологического'])} сектора."
        }

def get_real_news_from_db(hours=24):
    """Получение реальных новостей из базы данных"""
    try:
        conn = sqlite3.connect('data/news.db')
        cursor = conn.cursor()
        
        since_time = datetime.now() - timedelta(hours=hours)
        
        cursor.execute('''
            SELECT id, source_name, title, url, content, published_at, collected_at 
            FROM raw_articles 
            WHERE published_at >= ? AND is_finance = 1
            ORDER BY published_at DESC
            LIMIT 50
        ''', (since_time.isoformat(),))
        
        articles = []
        for row in cursor.fetchall():
            articles.append({
                'id': row[0],
                'source_name': row[1],
                'title': row[2],
                'url': row[3],
                'content': row[4],
                'published_at': datetime.fromisoformat(row[5]),
                'collected_at': datetime.fromisoformat(row[6])
            })
        
        conn.close()
        return articles
    except Exception as e:
        logger.error(f"Ошибка при получении новостей из базы: {e}")
        return []

def convert_to_radar_format(raw_articles):
    """Конвертация сырых статей в формат RADAR"""
    processed_news = []
    
    for i, article in enumerate(raw_articles):
        # Создаем ID для RADAR
        radar_id = i + 1
        
        # Оценка "горячести" на основе различных факторов
        hotness = calculate_hotness_score(article)
        
        # Конвертация в формат RADAR
        radar_article = {
            "id": radar_id,
            "headline": article['title'],
            "hotness": hotness,
            "why_now": generate_why_now(article),
            "entities": extract_entities(article),
            "sources": [article['url']],
            "timeline": generate_timeline(article),
            "draft": generate_draft(article),
            "dedup_group": f"real_{article['id']}"
        }
        processed_news.append(radar_article)
    
    return sorted(processed_news, key=lambda x: x['hotness'], reverse=True)

def calculate_hotness_score(article):
    """Расчет оценки горячести на основе различных факторов"""
    score = 0.5  # Базовая оценка
    
    # Фактор источника
    source_weights = {
        'РБК': 0.9,
        'Reuters': 0.95,
        'Коммерсант': 0.85,
        'Интерфакс': 0.8,
        'Банки.ру': 0.75,
        'Финам': 0.7
    }
    
    for source, weight in source_weights.items():
        if source in article['source_name']:
            score += (weight - 0.5) * 0.3
            break
    
    # Фактор свежести
    if article['published_at']:
        hours_ago = (datetime.now() - article['published_at']).total_seconds() / 3600
        if hours_ago < 1:
            score += 0.3
        elif hours_ago < 6:
            score += 0.2
        elif hours_ago < 24:
            score += 0.1
    
    # Фактор содержания ключевых слов
    important_keywords = ['акци', 'облигац', 'дивиденд', 'IPO', 'слияни', 'поглощен', 'курс', 'доллар', 'евро']
    content = (article['title'] + ' ' + (article['content'] or '')).lower()
    keyword_matches = sum(1 for keyword in important_keywords if keyword in content)
    score += min(keyword_matches * 0.1, 0.3)
    
    return min(max(score, 0.1), 0.99)  # Ограничиваем диапазон

def generate_why_now(article):
    """Генерация объяснения 'почему сейчас важно'"""
    reasons = [
        f"Новость от {article['source_name']} привлекла внимание рынка в последние часы.",
        f"Событие широко обсуждается в финансовых кругах после публикации {article['source_name']}.",
        f"Развитие ситуации требует внимания инвесторов согласно данным {article['source_name']}.",
        f"Публикация в {article['source_name']} вызвала активную реакцию участников рынка."
    ]
    return random.choice(reasons)

def extract_entities(article):
    """Извлечение сущностей из статьи"""
    # Простая реализация - в реальности можно использовать NER
    common_entities = ['Россия', 'Москва', 'ЦБ РФ', 'Минфин', 'США', 'Евросоюз']
    entities = [article['source_name']]
    
    # Добавляем 1-2 случайные сущности для демо
    entities.extend(random.sample(common_entities, min(2, len(common_entities))))
    return entities

def generate_timeline(article):
    """Генерация таймлайна события"""
    if article['published_at']:
        pub_time = article['published_at'].strftime('%H:%M')
        return [
            f"{pub_time} - Публикация в {article['source_name']}",
            f"{(article['published_at'] + timedelta(minutes=15)).strftime('%H:%M')} - Первые реакции в соцсетях",
            f"{(article['published_at'] + timedelta(minutes=45)).strftime('%H:%M')} - Обсуждение в профессиональных чатах"
        ]
    else:
        return [
            "Последние несколько часов - Активное обсуждение в медиа",
            "Сейчас - Пик информационной волны"
        ]

def generate_draft(article):
    """Генерация черновика поста"""
    return {
        "title": article['title'],
        "lead": f"Важное событие в финансовой сфере привлекло внимание аналитиков и инвесторов. {article['source_name']} сообщает о развитии ситуации.",
        "bullets": [
            article['content'][:100] + "..." if article['content'] else "Информация требует дополнительного изучения",
            "Эксперты ожидают реакции рынка в ближайшие часы",
            "Рекомендуется мониторить развитие ситуации"
        ],
        "quote": "Это событие может оказать существенное влияние на рыночную конъюнктуру - финансовый аналитик"
    }

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/news')
def get_news():
    hours = request.args.get('hours', 24, type=int)
    
    try:
        # Пытаемся получить реальные новости
        raw_articles = get_real_news_from_db(hours)
        
        if raw_articles:
            # Конвертируем в формат RADAR
            processed_news = convert_to_radar_format(raw_articles)
            logger.info(f"Загружено {len(processed_news)} реальных новостей из базы")
        else:
            # Если реальных новостей нет, используем демо-данные
            processed_news = NewsGenerator.generate_news(5)
            logger.info("Используются демо-данные")
        
        return jsonify({"news": processed_news[:5]})  # Возвращаем топ-5
        
    except Exception as e:
        logger.error(f"Ошибка при получении новостей: {e}")
        # В случае ошибки возвращаем демо-данные
        demo_news = NewsGenerator.generate_news(5)
        return jsonify({"news": demo_news})

@app.route('/api/refresh', methods=['POST'])
def refresh_news():
    try:
        logger.info("Запуск сбора новостей...")
        
        # Запускаем сбор новостей
        new_articles = collector.collect_news(hours_back=24)
        logger.info(f"Собрано {len(new_articles)} новых статей")
        
        # Получаем все актуальные новости из базы
        raw_articles = get_real_news_from_db(24)
        
        if raw_articles:
            processed_news = convert_to_radar_format(raw_articles)
            message = f"Обновлено! Обработано {len(processed_news)} событий из реальных новостей"
        else:
            processed_news = NewsGenerator.generate_news(5)
            message = "Используются демо-данные (реальные новости не найдены)"
        
        return jsonify({
            "status": "success", 
            "message": message,
            "news": processed_news[:5]
        })
        
    except Exception as e:
        logger.error(f"Ошибка при обновлении новостей: {e}")
        return jsonify({
            "status": "error", 
            "message": f"Ошибка: {str(e)}",
            "news": NewsGenerator.generate_news(5)
        })

@app.route('/news/<int:news_id>')
def news_detail(news_id):
    try:
        # Пытаемся найти реальную новость
        raw_articles = get_real_news_from_db(24)
        if raw_articles and news_id <= len(raw_articles):
            news_item = convert_to_radar_format([raw_articles[news_id-1]])[0]
        else:
            # Или используем демо-данные
            all_demo_news = NewsGenerator.generate_news(10)
            news_item = next((item for item in all_demo_news if item["id"] == news_id), None)
        
        if news_item:
            # Используем сохраненный черновик если есть
            if news_id in news_drafts:
                news_item['draft'] = news_drafts[news_id]
            return render_template('news_detail.html', news=news_item)
        
        return "Событие не найдено", 404
        
    except Exception as e:
        logger.error(f"Ошибка при загрузке деталей новости: {e}")
        return "Ошибка загрузки", 500

@app.route('/api/save-draft/<int:news_id>', methods=['POST'])
def save_draft(news_id):
    try:
        draft_data = request.json
        news_drafts[news_id] = draft_data
        
        return jsonify({
            "status": "success",
            "message": "Черновик успешно сохранен!",
            "news_id": news_id
        })
    except Exception as e:
        return jsonify({
            "status": "error",
            "message": f"Ошибка при сохранении: {str(e)}"
        }), 500

@app.route('/api/get-draft/<int:news_id>')
def get_draft(news_id):
    if news_id in news_drafts:
        return jsonify(news_drafts[news_id])
    else:
        # Генерируем базовый черновик
        raw_articles = get_real_news_from_db(24)
        if raw_articles and news_id <= len(raw_articles):
            news_item = convert_to_radar_format([raw_articles[news_id-1]])[0]
            return jsonify(news_item['draft'])
        return jsonify({"error": "Черновик не найден"}), 404

if __name__ == '__main__':
    app.run(debug=True, port=5000, host='127.0.0.1')