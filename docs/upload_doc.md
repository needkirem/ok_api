# Загрузка файлов

Создайте `upload = Upload(ok)` внутри блока `with OkApi(...) as ok`.
Оба метода используют настройки HTTP-клиента. Они всегда проверяют ошибки ОК при получении
адреса и передаче файла, даже при `raise_on_api_error=False`.

## Фотографии

`upload.photo(photos, album='', group_id='', *, content_type=None, **kwargs)`

Принимает путь, открытый бинарный поток или непустой список таких объектов.
Файлы по пути открывает и закрывает библиотека. Потоки вызывающего кода остаются открытыми.
Чтение начинается с текущей позиции. Для безымянного потока по умолчанию используется
`image/jpeg`. Если передаёте PNG из памяти, укажите тип явно.

```python
from io import BytesIO
from ok_api import Upload

upload = Upload(ok)
result = upload.photo(BytesIO(png_bytes), content_type='image/png')
for photo_id, photo in result['photos'].items():
    response = ok.photosV2.commit(photo_id=photo_id, token=photo['token'])
    statuses = response.json()['photos']
    if not statuses or any(item['status'] != 'SUCCESS' for item in statuses):
        raise RuntimeError('ОК не подтвердил добавление фотографии')
```

- `album` соответствует `aid`, а `group_id` — `gid`. Для группового альбома укажите оба.
- `count` определяется по числу файлов. Явное значение должно совпасть с ним.
  Дополнительные параметры, включая `sizes`, передаются в [photosV2.getUploadUrl](https://apiok.ru/dev/methods/rest/photosV2/photosV2.getUploadUrl).
- При `placeholders=True` клиент подставляет идентификаторы текущей партии в адрес загрузки.
  В ответе должен быть токен каждой отправленной фотографии.
- Для альбома после загрузки вызовите `photosV2.commit`. Для группового медиатопика
  передайте токены напрямую в [mediatopic.post](https://apiok.ru/dev/methods/rest/mediatopic/mediatopic.post).
  Оба сценария есть в [примере](../examples/photos_upload.py) и [описании ОК](https://apiok.ru/dev/examples/photo_upload).

## Видео

`upload.video(video, file_name, **kwargs)` принимает путь или один открытый бинарный поток.
Клиент определяет размер оставшихся данных. Если размер неизвестен, передаёт `file_size=0`.
По завершении возвращает словарь с `upload_status` и `video_id`. Код 201 означает передачу части файла
и не считается завершением. Для публикации отдельно вызовите [video.update](https://apiok.ru/dev/methods/rest/video/video.update),
как в [примере](../examples/video_upload.py). Ответ этого метода может быть пустым.

## Ошибки

При ошибках API или сети методы вызывают `UploadPhotoError` или `UploadVideoError`.
Поле `cause` содержит исходное исключение, если оно есть. Оно может содержать подписанный URL.
Для журнала используйте сообщение самой ошибки загрузки. Неверное число файлов вызывает
`ValueError`, а недоступный путь — соответствующее исключение файловой системы до обращения к API.
