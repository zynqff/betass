# db_setup.py
from app import app, db, create_admin_user

# Создание контекста приложения
with app.app_context():
    print("--- Запуск инициализации базы данных (db_setup.py)... ---")
    try:
        # Создание всех таблиц
        db.create_all() 
        
        # Создание администратора 'admin'
        create_admin_user() 
        
        # Фиксация изменений
        db.session.commit()
        print("--- Инициализация успешно завершена. ---")
    except Exception as e:
        print(f"ОШИБКА ИНИЦИАЛИЗАЦИИ БД: {e}")