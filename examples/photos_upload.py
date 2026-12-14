"""Добавить фото в личный альбом или опубликовать медиатопик в группе."""

from os import environ

from ok_api import OkApi, Upload


def main(group_id=None):
    with OkApi(
        environ['OK_ACCESS_TOKEN'],
        environ['OK_APPLICATION_KEY'],
        environ['OK_APPLICATION_SECRET_KEY'],
        raise_on_api_error=True,
    ) as ok:
        result = Upload(ok).photo(['img_1.jpg', 'img_2.jpg'], group_id=group_id)
        photos = result['photos']

        if group_id:
            # Для медиатопика нужны токены загрузки до вызова photosV2.commit.
            items = [{'id': photo['token']} for photo in photos.values()]
            topic = ok.mediatopic.post(
                type='GROUP_THEME',
                gid=group_id,
                attachment={'media': [{'type': 'photo', 'list': items}]},
            )
            print(topic.json())
            return

        for photo_id, photo in photos.items():
            response = ok.photosV2.commit(photo_id=photo_id, token=photo['token'])
            results = response.json()['photos']
            if not results or any(item['status'] != 'SUCCESS' for item in results):
                raise RuntimeError('ОК не подтвердил добавление фотографии в альбом')
            print('Фотография добавлена', results[0]['assigned_photo_id'])


if __name__ == '__main__':
    main()
