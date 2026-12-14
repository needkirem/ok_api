"""Загрузить видео и отдельным вызовом опубликовать его."""

from os import environ

from ok_api import OkApi, Upload


def main():
    with OkApi(
        environ['OK_ACCESS_TOKEN'],
        environ['OK_APPLICATION_KEY'],
        environ['OK_APPLICATION_SECRET_KEY'],
        raise_on_api_error=True,
    ) as ok:
        result = Upload(ok).video(video='video.mp4', file_name='video.mp4')
        ok.video.update(vid=result['video_id'], title='VideoTitle')
        print('Видео опубликовано', result['video_id'])


if __name__ == '__main__':
    main()
