# Публикация ok_api

После отправки нового тега вида `v1.1.0` в `needkirem/ok_api` GitHub Actions
проверяет пакет и автоматически публикует его на PyPI. Отправка тега подтверждает выпуск.
Слияние PR и ручной запуск не публикуют пакет на основном PyPI.

## Один раз на PyPI

1. Войдите как владелец проекта и откройте [Publishing для ok-api](https://pypi.org/manage/project/ok-api/settings/publishing/).
2. В разделе **Add a new publisher** выберите **GitHub Actions** и заполните все четыре поля.

   | Поле | Значение |
   | --- | --- |
   | Owner | `needkirem` |
   | Repository name | `ok_api` |
   | Workflow name | `publish.yml` |
   | Environment name | `pypi` |

3. Нажмите **Add** и проверьте, что запись появилась в списке издателей.

Укажите только имя файла без пути. Окружение `pypi` связывает
[Trusted Publisher](https://docs.pypi.org/trusted-publishers/adding-a-publisher/)
с [правилом GitHub](https://github.com/needkirem/ok_api/settings/environments),
которое допускает только теги `v*.*.*`. GitHub Actions получает краткосрочные
учётные данные через OIDC. Добавлять API-токен в GitHub Secrets не требуется.

## Проверка до релиза

Откройте [Actions → Publish](https://github.com/needkirem/ok_api/actions/workflows/publish.yml)
и нажмите **Run workflow** для `master`. По умолчанию запуск только проверяет
сборку. Wheel и исходный архив можно скачать из артефакта `distributions` в течение семи дней.

Для пробной загрузки в [TestPyPI](https://packaging.python.org/en/latest/guides/using-testpypi/)
нужна отдельная учётная запись. Если проекта ещё нет, добавьте
[издателя для нового проекта](https://test.pypi.org/manage/account/publishing/)
с именем проекта `ok_api`. Для уже существующего проекта откройте его раздел **Publishing**.
Используйте значения из таблицы, заменив окружение на `testpypi`.
Затем запустите **Run workflow** из `master` с флажком **Upload to TestPyPI after the checks pass**.
Этот шаг необязателен.

## Выпуск версии

1. Проверьте версию в `pyproject.toml` и изменения в `CHANGELOG.md`. Убедитесь,
   что эта версия ещё не опубликована на [PyPI](https://pypi.org/project/ok-api/#history).
2. Дождитесь слияния изменений в `master` и успешного CI. Проверьте коммит перед отправкой тега.
   Пример для версии `1.1.0` из корня репозитория с настроенным `origin` приведён ниже.

   ```bash
   git fetch origin master
   git log -1 --oneline origin/master
   git tag -a v1.1.0 origin/master -m "Release 1.1.0"
   git push origin refs/tags/v1.1.0
   ```

3. Проверьте результат **Publish** и оба файла на странице версии в PyPI.

[Workflow публикации](../.github/workflows/publish.yml) запускает [CI](../.github/workflows/ci.yml)
на коммите тега. Коммит должен входить в историю `master`, а тег должен совпадать
с `v` и версией из `pyproject.toml`. CI сверяет версии после установки каждого
архива и запускает тесты. Только после всех проверок отдельное задание получает
право `id-token: write` и загружает проверенные файлы без повторной сборки.

Если PyPI отклонил авторизацию, проверьте четыре поля издателя. Если файлы ещё
не загружены, повторите упавшее задание в Actions, пока доступен артефакт.
Для исправления уже опубликованного пакета выпустите новую версию с новым тегом.
