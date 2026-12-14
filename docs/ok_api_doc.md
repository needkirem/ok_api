# REST-клиент OkApi

## Выбор сессии

| Режим | Создание клиента |
|---|---|
| Токен и секрет приложения | `OkApi(token, key, secret)` |
| Токен и готовый ключ сессии | `OkApi(token, key, session_secret_key=session_secret)` |
| Без сессии пользователя | `OkApi(None, key, secret)` |

`key` — публичный ключ приложения. Выберите один источник ключа подписи.
Готовый `session_secret_key` требует токен и исключает передачу `application_secret_key`.
Для [вызовов без сессии](https://apiok.ru/dev/methods/) явно передайте `access_token=None`.
Пустая строка вместо токена вызовет `ValueError`. Клиент не переключает режим по имени метода.

## Параметры запроса

Передавайте параметры по имени. Методы доступны динамически, например
`ok.users.getInfo(uids=[1, 2], fields=["name", "pic128x128"])`.
Списки и кортежи преобразуются в строку через запятую для `users.getInfo` (`uids`, `fields`),
`photosV2.getUploadUrl` (`sizes`) и `video.update` (`tags`).
Для `mediatopic.post` (`attachment`) и `photosV2.commit` (`photos`) структуры кодируются в JSON.
Уже подготовленные строки передаются без повторной сериализации.

Значение `None` пропускается, а `False`, `0` и `""` сохраняются.
Для остальных коллекций клиент вызывает `TypeError` до отправки запроса.
Передайте строку по правилам соответствующего метода. Параметрами подписи и авторизации
управляет клиент. Позиционные аргументы REST-вызова пока игнорируются с `DeprecationWarning`.

## Соединения и таймауты

```python
from ok_api import OkApi

with OkApi(None, key, secret, timeout=90, upload_timeout=300) as ok:
    events = ok.events.updates(timeout=60).json()
```

Для [events.updates](https://apiok.ru/dev/methods/rest/events/events.updates) требуется настроенная подписка.
В этом примере ОК ожидает события до 60 секунд. HTTP-клиент использует таймаут 90 секунд.
По умолчанию `timeout=30` для REST и `upload_timeout=300` для передачи файлов.

Вызов `close()` и выход из `with` закрывают созданную клиентом HTTP-сессию.
Если вы передали `session=...`, закройте её самостоятельно. Эта сессия используется
для REST и серверов загрузки. Учитывайте это при настройке общих заголовков.

По умолчанию `retry_reads=False`. Если передать `retry_reads=True`, клиент один раз
повторит `friends.get`, `users.getInfo` или `users.getCurrentUser` при таймауте или
ошибке соединения. Другие вызовы, включая публикацию и загрузку, клиент не повторяет.

## Обработка ошибок

По умолчанию при HTTP 200 методы возвращают `requests.Response`, даже если ОК
сообщил об ошибке. При HTTP 4xx и 5xx клиент вызывает `ApiError` в обоих режимах.
Сетевые ошибки REST-вызовов остаются исключениями `requests`.

В строгом режиме клиент проверяет [заголовок `invocation-error`](https://apiok.ru/dev/errors)
и поле `error_code` в JSON. Непустой ответ с некорректным JSON также вызывает
`ApiError`. Успешный ответ остаётся объектом `requests.Response`.

```python
from ok_api import ApiError, OkApi

ok = OkApi(access_token, application_key, application_secret_key, raise_on_api_error=True)
try:
    friends = ok.friends.get().json()
except ApiError as error:
    print(error.method, error.status_code, error.code, error.message)
```

`code` содержит код ОК, если он известен. В `message` попадает имя ошибки
или краткое описание. Поле `data` содержит исходное значение `error_data`.
Оно может включать параметры запроса, поэтому не записывайте его в журнал целиком.
