# ok_api

Python-клиент для [REST API Одноклассников](https://apiok.ru/dev/methods/rest/).
Имя метода в Python совпадает с именем в справочнике ОК. Клиент подписывает запросы,
возвращает `requests.Response` и поддерживает загрузку фото и видео.

## Установка

Для ветки 1.1 нужен Python 3.8 или новее. Для нового проекта используйте поддерживаемую версию Python.

```bash
python -m pip install ok_api
```

Для установки из клонированного репозитория выполните `python -m pip install .`.

## Первый запрос

Задайте переменные окружения из [инструкции по настройке доступа](https://github.com/needkirem/ok_api/blob/master/docs/doc.md).
Для [friends.get](https://apiok.ru/dev/methods/rest/friends/friends.get) приложению нужно право `VALUABLE_ACCESS`.

```python
from os import environ
from ok_api import OkApi

with OkApi(
    environ['OK_ACCESS_TOKEN'],
    environ['OK_APPLICATION_KEY'],
    environ['OK_APPLICATION_SECRET_KEY'],
    raise_on_api_error=True,
) as ok:
    print(ok.friends.get().json())
```

При `raise_on_api_error=True` клиент вызывает `ApiError`, даже если ОК вернул ошибку с HTTP 200.
По умолчанию такой ответ можно разобрать самостоятельно через `response.json()`.

- [Авторизация, параметры и таймауты](https://github.com/needkirem/ok_api/blob/master/docs/ok_api_doc.md)
- [Загрузка фотографий и видео](https://github.com/needkirem/ok_api/blob/master/docs/upload_doc.md)
- [Примеры](https://github.com/needkirem/ok_api/tree/master/examples)
- [Изменения в 1.1.0](https://github.com/needkirem/ok_api/blob/master/CHANGELOG.md)

## Разработка

В отдельном виртуальном окружении из корня проекта выполните команды ниже.
Тесты подменяют сеть и используют вымышленные ключи.

```bash
python -m pip install -e '.[dev]'
python -m unittest discover -v
python -m ruff check .
python -m build
python -m twine check --strict dist/*
```

[Как выпустить версию через GitHub Actions](https://github.com/needkirem/ok_api/blob/master/docs/publishing.md)
