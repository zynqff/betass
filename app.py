from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
import json
from typing import List
import os # <-- ДОБАВЛЕНО для работы с переменными окружения

# --- 1. КОНФИГУРАЦИЯ ПРИЛОЖЕНИЯ ---
app = Flask(__name__)
# ВАЖНО: Замените этот ключ на длинную случайную строку!
app.config['SECRET_KEY'] = 'sUper_sEcrEt_kEy_fOr_pRojeCt_2024' 

# ИСПОЛЬЗУЕМ ПЕРЕМЕННУЮ ОКРУЖЕНИЯ ДЛЯ ПРОДАКШЕНА:
# Если DATABASE_URL (от хостинга) не задан, используем локальный SQLite.
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', 'sqlite:///database.db') 
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'
login_manager.login_message_category = 'error'
login_manager.login_message = 'Для доступа к этой странице необходимо войти.'


# --- 2. МОДЕЛЬ ПОЛЬЗОВАТЕЛЯ И ДАННЫХ ---
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    is_admin = db.Column(db.Boolean, default=False)
    # user_data для хранения личной информации пользователя
    user_data = db.Column(db.Text, default="Ваша личная информация")
    # read_poems для хранения списка прочитанных стихов в виде JSON-строки
    read_poems = db.Column(db.Text, default="[]") 

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
        
    def get_read_poems(self) -> List[str]:
        return json.loads(self.read_poems)

    def set_read_poems(self, poems: List[str]):
        self.read_poems = json.dumps(poems)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# --- 3. ДАННЫЕ СТИХОВ (в памяти) ---
# В продакшене лучше перенести эти данные в БД, но для простоты оставим их в памяти
# и будем имитировать их "постоянное" состояние.
_poems_data = [
    {
        "title": "Зимнее утро",
        "author": "А.С. Пушкин",
        "text": "Мороз и солнце; день чудесный!\nЕщё ты дремлешь, друг прелестный...",
        "id": 1
    },
    {
        "title": "Парус",
        "author": "М.Ю. Лермонтов",
        "text": "Белеет парус одинокий\nВ тумане моря голубом!..\nЧто ищет он в стране далекой?\nЧто кинул он в краю родном?...",
        "id": 2
    },
    {
        "title": "Выхожу один я на дорогу",
        "author": "М.Ю. Лермонтов",
        "text": "Выхожу один я на дорогу;\nСквозь туман кремнистый путь блестит...",
        "id": 3
    }
]
_poem_id_counter = len(_poems_data) + 1

def get_poem_by_title(title):
    return next((p for p in _poems_data if p['title'] == title), None)
    
def get_poem_by_id(poem_id):
    return next((p for p in _poems_data if p['id'] == poem_id), None)

# --- 4. ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ---

def create_admin_user():
    """Создает администратора, если его нет."""
    admin_username = 'admin'
    if not User.query.filter_by(username=admin_username).first():
        admin = User(username=admin_username, is_admin=True, user_data="Профиль администратора")
        # ПРИМЕР ПАРОЛЯ: 
        # В продакшене лучше использовать переменную окружения для пароля!
        admin.set_password('zynqochka') 
        db.session.add(admin)
        db.session.commit()
        print(f"Администратор '{admin_username}' создан!")

def admin_required(func):
    """Декоратор для ограничения доступа только администраторам."""
    @login_required
    def wrapper(*args, **kwargs):
        if not current_user.is_admin:
            flash("Доступ запрещен. Требуются права администратора.", 'error')
            return redirect(url_for('index'))
        return func(*args, **kwargs)
    wrapper.__name__ = func.__name__ # Исправление для Flask
    return wrapper

# --- 5. МАРШРУТЫ АУТЕНТИФИКАЦИИ ---

@app.route('/register', methods=['GET', 'POST'])
def register():
    """Страница регистрации."""
    if current_user.is_authenticated:
        return redirect(url_for('profile'))
        
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        if User.query.filter_by(username=username).first():
            flash('Пользователь с таким именем уже существует.', 'error')
        else:
            new_user = User(username=username)
            new_user.set_password(password)
            db.session.add(new_user)
            db.session.commit()
            flash('Регистрация прошла успешно! Теперь вы можете войти.', 'success')
            return redirect(url_for('login'))
            
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    """Страница входа в систему."""
    if current_user.is_authenticated:
        return redirect(url_for('profile'))
        
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password):
            login_user(user)
            flash(f'С возвращением, {user.username}!', 'success') 
            return redirect(url_for('index'))
        else:
            flash('Неправильный логин или пароль.', 'error')
            
    return render_template('login.html')

@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    """Страница профиля пользователя."""
    if request.method == 'POST':
        new_data = request.form.get('user_data')
        
        current_user.user_data = new_data
        db.session.commit()
        flash('Данные профиля обновлены!', 'success')
        return redirect(url_for('profile'))

    return render_template('profile.html', user_data=current_user.user_data)

@app.route('/logout')
@login_required
def logout():
    """Выход из системы."""
    logout_user()
    flash('Вы успешно вышли из системы.', 'success')
    return redirect(url_for('index'))

# --- 6. МАРШРУТЫ ПРИЛОЖЕНИЯ ---

@app.route('/')
def index():
    """Главная страница со списком стихов и логикой фильтрации."""
    
    # Определяем список прочитанных стихов для текущего пользователя
    if current_user.is_authenticated:
        read_poems = current_user.get_read_poems()
    else:
        read_poems = []
        
    # Формируем итоговый список для передачи в Jinja
    poems_with_status = []
    for poem in _poems_data:
        is_read = poem['title'] in read_poems
        poems_with_status.append({
            'title': poem['title'],
            'author': poem['author'],
            'text': poem['text'],
            'id': poem['id'],
            'is_read': is_read
        })

    # Передаем весь список данных в шаблон
    return render_template('index.html', 
                           poems=poems_with_status, 
                           is_admin=current_user.is_authenticated and current_user.is_admin)

@app.route('/toggle_read', methods=['POST'])
@login_required
def toggle_read():
    """AJAX-эндпоинт для переключения статуса 'прочитано'."""
    data = request.get_json()
    poem_title = data.get('title')
    
    if not poem_title:
        return jsonify({"success": False, "message": "Не указано название стиха"}), 400
        
    read_poems = current_user.get_read_poems()
    
    if poem_title in read_poems:
        read_poems.remove(poem_title)
        is_read = False
    else:
        read_poems.append(poem_title)
        is_read = True
        
    current_user.set_read_poems(read_poems)
    db.session.commit()
    
    return jsonify({
        "success": True, 
        "is_read": is_read, 
        "title": poem_title,
        "total_read": len(read_poems)
    })

# --- 7. МАРШРУТЫ АДМИНИСТРАТОРА ---

@app.route('/add_poem', methods=['GET', 'POST'])
@admin_required
def add_poem():
    """Добавление нового стиха."""
    global _poem_id_counter
    
    if request.method == 'POST':
        title = request.form.get('title')
        author = request.form.get('author')
        text = request.form.get('text')
        
        if get_poem_by_title(title):
            flash(f"Стих с названием '{title}' уже существует.", 'error')
            return render_template('add_poem.html')

        new_poem = {
            "title": title,
            "author": author,
            "text": text,
            "id": _poem_id_counter
        }
        _poems_data.append(new_poem)
        _poem_id_counter += 1
        
        flash(f"Стих '{title}' успешно добавлен.", 'success')
        return redirect(url_for('index'))
        
    return render_template('add_poem.html')

@app.route('/edit_poem/<title>', methods=['GET', 'POST'])
@admin_required
def edit_poem(title):
    """Редактирование существующего стиха."""
    poem = get_poem_by_title(title)
    if not poem:
        flash("Стих не найден.", 'error')
        return redirect(url_for('index'))

    if request.method == 'POST':
        new_title = request.form.get('title')
        new_author = request.form.get('author')
        new_text = request.form.get('text')
        
        # Проверяем, не занято ли новое название другим стихом
        if new_title != title and get_poem_by_title(new_title):
            flash(f"Стих с названием '{new_title}' уже существует.", 'error')
            return render_template('edit_poem.html', poem=poem)

        # Обновляем стих
        poem['title'] = new_title
        poem['author'] = new_author
        poem['text'] = new_text

        flash(f"Стих '{new_title}' успешно обновлен.", 'success')
        return redirect(url_for('index'))
        
    return render_template('edit_poem.html', poem=poem)

@app.route('/delete_poem/<title>', methods=['POST'])
@admin_required
def delete_poem(title):
    """AJAX-эндпоинт для удаления стиха."""
    global _poems_data
    
    initial_len = len(_poems_data)
    # Фильтруем список, исключая стих с указанным названием
    _poems_data = [p for p in _poems_data if p['title'] != title]
    
    if len(_poems_data) < initial_len:
        # Также нужно удалить этот стих из списка прочитанных у всех пользователей
        # (ОЧЕНЬ ВАЖНЫЙ ШАГ!)
        users = User.query.all()
        for user in users:
            read_poems = user.get_read_poems()
            if title in read_poems:
                read_poems.remove(title)
                user.set_read_poems(read_poems)
        db.session.commit()

        return jsonify({"success": True, "message": f"Стих '{title}' удален."})
    else:
        return jsonify({"success": False, "message": "Стих не найден."}), 404

# --- 8. ЗАПУСК ---
if __name__ == '__main__':
    with app.app_context():
        # Создание таблиц и админа происходит только при локальном запуске
        db.create_all() 
        create_admin_user() 
        
    # Локальный запуск (gunicorn будет работать на хостинге)
    app.run(debug=True)