import json
import requests
import sqlite3
import os
from datetime import datetime, timedelta
import time
import logging
from bs4 import BeautifulSoup
import hashlib
import re
import urllib3

# Включим подробное логирование
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Отключение предупреждений SSL
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

class FinanceNewsCollector:
    def __init__(self, config_path="config/sources.json", db_path="data/news.db"):
        self.config_path = config_path
        self.db_path = db_path
        self.sources_config = self._load_config()
        self.session = self._create_session()

        # Ключевые слова для фильтрации финансовых новостей
        self.finance_keywords = [
            # Русские ключевые слова
            'финанс', 'экономик', 'бизнес', 'рынок', 'акци', 'облигаци', 'инвест', 'банк',
            'курс', 'доллар', 'евро', 'рубл', 'биржа', 'трейд', 'транзакц', 'капитал',
            'дивиденд', 'прибыль', 'убыток', 'бюджет', 'налог', 'инфляц', 'ВВП', 'ВНП',
            'IPO', 'SPO', 'дивиденд', 'котировк', 'листинг', 'фондов', 'ценные бумаги',
            'трейдер', 'брокер', 'депозит', 'кредит', 'ипотек', 'страхов', 'пенсион',
            'ММВБ', 'РТС', 'СПБ', 'индекс', 'доходность', 'ликвидность', 'волатильность',

            # Английские ключевые слова
            'finance', 'econom', 'business', 'market', 'stock', 'share', 'bond', 'invest',
            'bank', 'currency', 'dollar', 'euro', 'ruble', 'exchange', 'trade', 'transaction',
            'capital', 'dividend', 'profit', 'loss', 'budget', 'tax', 'inflation', 'GDP',
            'IPO', 'SPO', 'quotation', 'listing', 'securities', 'trader', 'broker', 'deposit',
            'loan', 'mortgage', 'insurance', 'pension', 'index', 'yield', 'liquidity', 'volatility'
        ]

        self._setup_directories()
        self._setup_database()

    def _create_session(self):
        session = requests.Session()
        session.verify = False
        session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        })
        return session

    def _load_config(self):
        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except FileNotFoundError:
            logger.error(f"Конфигурационный файл {self.config_path} не найден")
            return {"html_sources": []}

    def _setup_directories(self):
        os.makedirs("data/raw", exist_ok=True)
        os.makedirs("data/processed", exist_ok=True)
        os.makedirs(os.path.dirname(self.config_path), exist_ok=True)

    def _setup_database(self):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS raw_articles (
                id TEXT PRIMARY KEY,
                source_name TEXT,
                title TEXT,
                url TEXT,
                content TEXT,
                published_at TIMESTAMP,
                collected_at TIMESTAMP,
                language TEXT,
                category TEXT,
                is_finance BOOLEAN DEFAULT 0
            )
        ''')
        conn.commit()
        conn.close()
        logger.info("База данных инициализирована")

    def _is_finance_article(self, title, content):
        """
        Проверяет, относится ли статья к финансовой тематике
        """
        text = (title + ' ' + content).lower()

        # Проверяем наличие финансовых ключевых слов
        finance_matches = sum(1 for keyword in self.finance_keywords if keyword.lower() in text)

        # Если найдено хотя бы 1 ключевое слово, считаем статью финансовой
        is_finance = finance_matches > 0

        if is_finance:
            logger.debug(f"✅ ФИНАНСОВАЯ СТАТЬЯ: '{title}' (найдено ключевых слов: {finance_matches})")
        else:
            logger.debug(f"❌ НЕ ФИНАНСОВАЯ: '{title}'")

        return is_finance

    def _generate_article_id(self, title, url):
        content = f"{title}{url}"
        return hashlib.md5(content.encode()).hexdigest()

    def _parse_relative_url(self, url, base_url):
        if url.startswith('http'):
            return url
        elif url.startswith('//'):
            return f"https:{url}"
        elif url.startswith('/'):
            base = base_url.rstrip('/')
            return base + url
        else:
            return f"{base_url}/{url}"

    def parse_html_sources(self, hours_back=24):
        articles = []

        for source in self.sources_config.get("html_sources", []):
            source_articles = []
            try:
                logger.info(f"=== ПАРСИНГ {source['name']} ===")

                response = self.session.get(source['url'], timeout=20, verify=False)
                response.raise_for_status()

                soup = BeautifulSoup(response.content, 'html.parser')
                selectors = source.get('selectors', {})

                # Поиск элементов статей
                article_selector = selectors.get('article', '')
                if article_selector:
                    article_elements = soup.select(article_selector)
                    logger.info(f"Найдено элементов: {len(article_elements)}")

                    for i, elem in enumerate(article_elements):
                        try:
                            article_data = self._extract_article_data(elem, selectors, source)
                            if article_data:
                                # ФИЛЬТРАЦИЯ: проверяем, финансовая ли это статья
                                if self._is_finance_article(article_data['title'], article_data['content']):
                                    source_articles.append(article_data)
                                    logger.info(f"✅ ФИНАНСОВАЯ СТАТЬЯ: {article_data['title'][:50]}...")
                                else:
                                    logger.debug(f"❌ Пропускаем нефинансовую: {article_data['title'][:50]}...")
                        except Exception as e:
                            continue

                articles.extend(source_articles)
                logger.info(f"ИТОГО финансовых статей из {source['name']}: {len(source_articles)}")
                time.sleep(2)  # Задержка между запросами

            except Exception as e:
                logger.error(f"Ошибка при парсинге {source['name']}: {e}")
                continue

        return articles

    def _extract_article_data(self, elem, selectors, source):
        """Извлечение данных статьи из HTML элемента"""

        # ИЗВЛЕЧЕНИЕ ЗАГОЛОВКА
        title_elem = None
        if selectors.get('title'):
            title_elem = elem.select_one(selectors.get('title', ''))

        if not title_elem:
            title_elem = elem

        title = title_elem.get_text().strip()

        if not title or len(title) < 5:
            return None

        # ИЗВЛЕЧЕНИЕ ССЫЛКИ
        link_elem = None
        if selectors.get('link'):
            link_elem = elem.select_one(selectors.get('link', ''))

        if not link_elem:
            if hasattr(elem, 'get') and elem.get('href'):
                link_elem = elem
            else:
                link_elem = elem.find('a')

        if not link_elem or not link_elem.get('href'):
            return None

        url = link_elem.get('href', '')
        url = self._parse_relative_url(url, source['url'])

        # Пропускаем не-статьи
        skip_keywords = ['facebook', 'twitter', 'instagram', 'vk.com', 'telegram', 'youtube', 'login', 'signin']
        if any(keyword in url.lower() for keyword in skip_keywords):
            return None

        # ИЗВЛЕЧЕНИЕ ВРЕМЕНИ
        time_elem = None
        time_str = ""
        if selectors.get('time'):
            time_elem = elem.select_one(selectors.get('time', ''))

        if time_elem:
            time_str = time_elem.get_text().strip()

        published_at = self._parse_time_string(time_str, source['name'])

        # ИЗВЛЕЧЕНИЕ КОНТЕНТА
        content_elem = None
        content = ""
        if selectors.get('summary'):
            content_elem = elem.select_one(selectors.get('summary', ''))

        if content_elem:
            content = content_elem.get_text().strip()

        # СОЗДАНИЕ СТАТЬИ
        article_id = self._generate_article_id(title, url)

        article_data = {
            'id': article_id,
            'source_name': source['name'],
            'title': title,
            'url': url,
            'content': content,
            'published_at': published_at,
            'collected_at': datetime.now(),
            'language': self._detect_language(title),
            'category': 'finance',
            'is_finance': True
        }

        return article_data

    def _parse_time_string(self, time_str, source_name):
        """Парсинг времени"""
        if not time_str:
            return datetime.now()

        time_str = time_str.strip()

        # Для РБК: "Политика, 22:44"
        if 'рбк' in source_name.lower():
            time_match = re.search(r'(\d{1,2}:\d{2})', time_str)
            if time_match:
                time_part = time_match.group(1)
                today = datetime.now().date()
                try:
                    return datetime.combine(today, datetime.strptime(time_part, "%H:%M").time())
                except:
                    pass

        # Для других источников
        time_match = re.search(r'(\d{1,2}:\d{2})', time_str)
        if time_match:
            time_part = time_match.group(1)
            today = datetime.now().date()
            try:
                return datetime.combine(today, datetime.strptime(time_part, "%H:%M").time())
            except:
                pass

        return datetime.now()

    def _detect_language(self, text):
        if not text:
            return 'unknown'
        cyrillic_count = sum(1 for char in text if 'а' <= char <= 'я' or 'А' <= char <= 'Я')
        latin_count = sum(1 for char in text if 'a' <= char <= 'z' or 'A' <= char <= 'Z')
        return 'ru' if cyrillic_count > latin_count else 'en'

    def save_to_database(self, articles):
        if not articles:
            logger.info("❌ Нет финансовых статей для сохранения")
            return

        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        saved_count = 0
        for article in articles:
            try:
                cursor.execute('''
                    INSERT OR IGNORE INTO raw_articles
                    (id, source_name, title, url, content, published_at, collected_at, language, category, is_finance)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    article['id'],
                    article['source_name'],
                    article['title'],
                    article['url'],
                    article['content'],
                    article['published_at'].isoformat(),
                    article['collected_at'].isoformat(),
                    article['language'],
                    article['category'],
                    article['is_finance']
                ))
                if cursor.rowcount > 0:
                    saved_count += 1
                    logger.info(f"💾 СОХРАНЕНО: {article['title'][:40]}...")
            except Exception as e:
                logger.error(f"❌ ОШИБКА СОХРАНЕНИЯ: {e}")

        conn.commit()
        conn.close()
        logger.info(f"💾 В БАЗУ СОХРАНЕНО ФИНАНСОВЫХ СТАТЕЙ: {saved_count}")

    def collect_news(self, hours_back=24):
        logger.info("🚀 НАЧИНАЕМ СБОР ФИНАНСОВЫХ НОВОСТЕЙ")

        articles = self.parse_html_sources(hours_back)

        self.save_to_database(articles)

        logger.info(f"✅ СБОР ЗАВЕРШЕН. Финансовых статей собрано: {len(articles)}")
        return articles

def main():
    collector = FinanceNewsCollector()
    articles = collector.collect_news(hours_back=24)

    print(f"\n{'='*60}")
    print(f"📊 ИТОГИ СБОРА ФИНАНСОВЫХ НОВОСТЕЙ")
    print(f"{'='*60}")
    print(f"Собрано финансовых статей в этом запуске: {len(articles)}")

    # Проверяем базу данных
    conn = sqlite3.connect("data/news.db")
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM raw_articles WHERE is_finance = 1")
    total_finance_in_db = cursor.fetchone()[0]

    cursor.execute("SELECT source_name, COUNT(*) FROM raw_articles WHERE is_finance = 1 GROUP BY source_name")
    sources_stats = cursor.fetchall()
    conn.close()

    print(f"Всего финансовых статей в базе данных: {total_finance_in_db}")
    print("\n📈 Статистика по источникам:")
    for source, count in sources_stats:
        print(f"  {source}: {count} статей")

    if articles:
        print(f"\n📰 ПОСЛЕДНИЕ ФИНАНСОВЫЕ СТАТЬИ:")
        for i, article in enumerate(articles[:5], 1):
            print(f"\n{i}. [{article['source_name']}]")
            print(f"   📝 {article['title']}")
            print(f"   ⏰ {article['published_at'].strftime('%Y-%m-%d %H:%M')}")
            print(f"   🔗 {article['url']}")
            if article['content']:
                print(f"   📄 {article['content'][:100]}...")
    else:
        print("\n❌ В этом запуске не собрано финансовых статей")

if __name__ == "__main__":
    main()