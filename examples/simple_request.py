"""Получить список друзей текущего пользователя."""

from os import environ

from ok_api import OkApi


def main():
    with OkApi(
        environ['OK_ACCESS_TOKEN'],
        environ['OK_APPLICATION_KEY'],
        environ['OK_APPLICATION_SECRET_KEY'],
        raise_on_api_error=True,
    ) as ok:
        print(ok.friends.get(sort_type='PRESENT').json())


if __name__ == '__main__':
    main()
