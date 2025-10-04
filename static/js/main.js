// main.js - Основные функции для RADAR системы

console.log("RADAR System initialized successfully!");

// Глобальные переменные
window.currentNewsData = [];

// Функции для главной страницы
function initializeMainPage() {
    const refreshBtn = document.getElementById('refresh-btn');
    if (refreshBtn) {
        loadNews();
        refreshBtn.addEventListener('click', refreshNews);
    }
}

// Загрузка новостей
async function loadNews() {
    showLoading(true);
    
    try {
        const response = await fetch('/api/news?hours=24');
        const data = await response.json();
        
        window.currentNewsData = data.news;
        displayNews(data.news);
        updateLastUpdated();
        
    } catch (error) {
        console.error('Error loading news:', error);
        showError('Ошибка загрузки новостей');
    } finally {
        showLoading(false);
    }
}

// Отображение новостей
function displayNews(newsArray) {
    const container = document.getElementById('news-container');
    
    if (!newsArray || newsArray.length === 0) {
        container.innerHTML = '<div class="no-news">🚫 Нет значимых новостей за выбранный период</div>';
        return;
    }
    
    container.innerHTML = newsArray.map(news => `
        <div class="news-card">
            <div class="hotness-indicator">
                <div class="hotness-bar">
                    <div class="hotness-fill" style="width: ${news.hotness * 100}%"></div>
                </div>
                <div class="hotness-score">${news.hotness.toFixed(2)}</div>
            </div>
            <h2>${news.headline}</h2>
            <p class="why-now">${news.why_now}</p>
            <div class="news-actions">
                <a href="/news/${news.id}" class="btn btn-secondary">Подробнее →</a>
            </div>
        </div>
    `).join('');
}

// Показать/скрыть загрузку
function showLoading(show) {
    const loading = document.getElementById('loading');
    const container = document.getElementById('news-container');
    
    if (!loading || !container) return;
    
    if (show) {
        loading.classList.remove('hidden');
        container.classList.add('hidden');
    } else {
        loading.classList.add('hidden');
        container.classList.remove('hidden');
    }
}

// Обновить время последнего обновления
function updateLastUpdated() {
    const now = new Date();
    const timeString = now.toLocaleTimeString('ru-RU');
    const element = document.getElementById('last-update-time');
    if (element) {
        element.textContent = timeString;
    }
}

// Обновить новости
async function refreshNews() {
    const btn = document.getElementById('refresh-btn');
    if (!btn) return;
    
    const originalText = btn.textContent;
    
    btn.disabled = true;
    btn.textContent = '🔍 Сканируем...';
    
    try {
        const response = await fetch('/api/refresh', { method: 'POST' });
        const result = await response.json();
        
        if (result.status === 'success') {
            await loadNews();
            showNotification(result.message, 'success');
        } else {
            throw new Error(result.message);
        }
    } catch (error) {
        console.error('Error refreshing news:', error);
        showError('Ошибка обновления данных');
    } finally {
        btn.disabled = false;
        btn.textContent = originalText;
    }
}

// Показать уведомление
function showNotification(message, type = 'info') {
    // Создаем уведомление только если его еще нет
    if (document.querySelector('.notification')) return;
    
    const notification = document.createElement('div');
    notification.className = `notification notification-${type}`;
    notification.innerHTML = `
        <span class="notification-text">${message}</span>
    `;
    
    document.body.appendChild(notification);
    
    setTimeout(() => {
        if (notification.parentNode) {
            notification.parentNode.removeChild(notification);
        }
    }, 3000);
}

// Показать ошибку
function showError(message) {
    showNotification(message, 'error');
}

// Инициализация при загрузке страницы
document.addEventListener('DOMContentLoaded', function() {
    console.log('DOM loaded, initializing RADAR...');
    
    // Добавляем CSS анимации если их нет
    addDynamicStyles();
    
    // Инициализируем соответствующую страницу
    if (document.getElementById('refresh-btn')) {
        initializeMainPage();
    }
});

// Динамические стили для анимаций
function addDynamicStyles() {
    if (document.getElementById('radar-dynamic-styles')) return;
    
    const styles = `
        @keyframes slideInRight {
            from {
                transform: translateX(100%);
                opacity: 0;
            }
            to {
                transform: translateX(0);
                opacity: 1;
            }
        }
        
        .hidden {
            display: none !important;
        }
        
        .notification {
            position: fixed;
            top: 20px;
            right: 20px;
            padding: 1rem 1.5rem;
            border-radius: 10px;
            color: white;
            font-weight: 600;
            z-index: 10001;
            animation: slideInRight 0.3s ease;
        }
        
        .notification-success {
            background: linear-gradient(135deg, #2ed573, #1dd1a1);
        }
        
        .notification-error {
            background: linear-gradient(135deg, #ff4757, #ff3742);
        }
        
        .notification-info {
            background: linear-gradient(135deg, #00f3ff, #4834d4);
        }
        
        .no-news {
            text-align: center;
            padding: 3rem;
            color: var(--text-secondary);
            font-size: 1.2rem;
            grid-column: 1 / -1;
        }
    `;
    
    const styleSheet = document.createElement('style');
    styleSheet.id = 'radar-dynamic-styles';
    styleSheet.textContent = styles;
    document.head.appendChild(styleSheet);
}