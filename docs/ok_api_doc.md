# OkApi (Основной класс API)

`OkApi(access_token, application_key, application_secret_key, *, raise_on_api_error=False)`

*Parameters:*

* access_token (str): Токен доступа
* application_key (str): Публичный ключ приложения
* application_secret_key (str): Секретный ключ приложения
* `raise_on_api_error` (bool) включает строгую проверку ответов ОК.

## Обработка ошибок

По умолчанию при HTTP 200 методы возвращают `requests.Response`, даже если ОК
сообщил об ошибке. При HTTP 4xx и 5xx клиент вызывает `ApiError` в обоих режимах.
Сетевые ошибки REST-вызовов остаются исключениями `requests`.

В строгом режиме клиент проверяет [заголовок `invocation-error`](https://apiok.ru/dev/errors)
и поле `error_code` в JSON. Непустой ответ с некорректным JSON также вызывает
`ApiError`. Успешный ответ остаётся объектом `requests.Response`.

```python
from ok_api import ApiError, OkApi

ok = OkApi(access_token, application_key, application_secret_key,
           raise_on_api_error=True)
try:
    friends = ok.friends.get().json()
except ApiError as error:
    print(error.method, error.status_code, error.code, error.message)
```

`code` содержит код ОК, если он известен. В `message` попадает имя ошибки
или краткое описание. Поле `data` содержит исходное значение `error_data`.
Оно может включать параметры запроса, поэтому не записывайте его в журнал целиком.
