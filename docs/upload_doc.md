# Upload

*class **Upload**(ok_api)*

Модуль упрощенной загрузки файлов

*Parameters:*

* ok_api (OkApi): Объект OkApi

Загрузка всегда проверяет ошибки ОК при получении адреса и при передаче файла,
даже если у клиента выключен `raise_on_api_error`. При ошибке API или сети
метод вызывает `UploadPhotoError` или `UploadVideoError`. Поле `cause` содержит
исходное исключение `ApiError` или `requests.RequestException`. Сетевое исключение
может содержать подписанный URL. Для журнала используйте сообщение самой ошибки загрузки.

---

### Методы

_**photo**(photos, album='', group_id='', **kwargs)_

*Загрузка изображений*

*Parameters:*

* photos (str, file-object or list): Путь к изображению(ям) или file-like объект(ы)
* album (str, optional): Id альбома, в который добавляется фото
* group_id (str, optional): Id группы, в которую добавляется фото
* **kwargs: Дополнительные именованые аргументы (https://apiok.ru/dev/methods/rest/photosV2/photosV2.getUploadUrl)

*Returns:*

* JSON: Ответ сервера в виде JSON объекта

*Notes:*

* Данный метод может загружать множество изображений за раз
* Для размещения изображения на странице пользователя необходимо дополнительно вызвать метод photosV2.commit

---

_**video**(video, file_name, **kwargs)_

*Загрузка видео*

*Parameters:*

* video (str or file-object): Путь к видео или file-like объект
* file_name (str): Название загружаемого файла
* **kwargs: Дополнительные именованые аргументы (https://apiok.ru/dev/methods/rest/video/video.getUploadUrl)

*Returns:*

* dict: Словарь с ключами upload_status и video_id

*Notes:*

* Метод отправляет один файл на адрес из `video.getUploadUrl`. Если размер неизвестен, передаётся `file_size=0`.
* Метод возвращает результат после полной передачи файла с HTTP 200. Ответ 201 означает загрузку части файла.
* Для публикации отдельно вызовите [video.update](https://apiok.ru/dev/methods/rest/video/video.update), как в [примере](../examples/video_upload.py). Успешный ответ этого метода может быть пустым.
