# Karaoke Web Platform

Локальный веб-проект по ТЗ: FastAPI, SQLite, Jinja2, оффлайн-статические CSS/JS, хранение медиа в папке `media/`.

## Запуск

```bash
pip install -r requirements.txt
python main.py --init
python main.py
```

Сайт открывается по адресу:

```text
http://127.0.0.1:8000
```

## Первый администратор

```bash
python main.py --create-admin
```

После входа администратор сможет открыть `/admin`, добавлять треки, артистов, жанры и управлять пользователями.

## Контент

- Аудио: `media/audio/`
- LRC-тексты: `media/lyrics/`
- Обложки: `media/covers/`
- Аватары: `media/avatars/`
- Записи голоса: `media/recordings/`
