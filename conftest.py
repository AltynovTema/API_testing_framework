# Конфигурация pytest-фреймворка.
import os
import pytest
import requests
from dotenv import load_dotenv

# Загружаем переменные из .env в окружение в самом начале
load_dotenv()
USERNAME = os.getenv("SUPER_ADMIN_USERNAME")
PASSWORD = os.getenv("SUPER_ADMIN_PASSWORD")

# Импортируем нужные модули
from clients.api_manager import ApiManager
from utils.data_generator import DataGenerator
from entities.user import User
from entities.roles import Roles
from models.base_models import TestUser

from utils.logger import setup_logger

# Глобальная настройка логгера при загрузке conftest.py
setup_logger("custom_requester.custom_requester") # настраиваем логгер для всех API-клиентов
logger = setup_logger("conftest") # логгер для conftest (review_factory)

# Экземпляр генератора данных (общий для всех тестов)
data_generator = DataGenerator()

# Pytest Fixtures
@pytest.fixture(scope="session")
def user_session():
    """Создаёт пользователей и гарантированно удаляет их даже при падении assert'ов в тесте."""
    user_pool = []

    def _create_user_session():
        session = requests.Session()
        user_session = ApiManager(session)
        user_pool.append(user_session)
        return user_session

    yield _create_user_session

    for user in user_pool:
        user.close_session()

@pytest.fixture(scope="session")
def super_admin(user_session):
    """
    Возвращает авторизованного User с ролью SUPER_ADMIN.
    scope="session" — одна сессия на весь прогон.
    """
    new_session = user_session()

    super_admin_obj = User(
        email = USERNAME,
        password = PASSWORD,
        roles = [Roles.SUPER_ADMIN.value],
        api = new_session
    )

    # Авторизуем супер-админа по его кредам (email, password) и сохраняем токен внутри его сессии
    super_admin_obj.api.auth_api.authenticate(super_admin_obj.creds)
    return super_admin_obj

@pytest.fixture(scope="function")
def unauthenticated_api(user_session):
    """
    Создаёт чистый ApiManager без авторизации для публичных эндпоинтов.
    Сессия автоматически закроется в teardown фикстуры user_session.
    """
    return user_session()

@pytest.fixture(scope="function")
def random_user_data() -> dict:
    """
    Генерирует уникальные данные пользователя для каждого теста.
    scope="function" — данные пересоздаются для каждого тестового метода.
    """
    random_password = data_generator.generate_password()
    return {
        "email": data_generator.generate_email(),
        "fullName": data_generator.generate_full_name(),
        "password": random_password,
        "passwordRepeat": random_password,
        "roles": [Roles.USER.value],
    }

@pytest.fixture(scope="function")
def random_user_data_with_service_fields(random_user_data):
    """
    Возвращает данные пользователя с добавленными служебными полями
    (verified=True, banned=False).
    """
    updated_data = random_user_data.copy()
    updated_data.update({
        "verified": True,
        "banned": False
    })
    return updated_data

@pytest.fixture(scope="function")
def user_factory(user_session, super_admin):
    """
    Фабрика: создает и авторизует пользователя с любой ролью.
    Генерирует уникальные данные при каждом вызове.
    """

    def _create(role: str = Roles.USER.value):
        new_session = user_session()

        # Генерируем уникальные данные
        random_password = data_generator.generate_password()
        user_data = {
            "email": data_generator.generate_email(),
            "fullName": data_generator.generate_full_name(),
            "password": random_password,
            "passwordRepeat": random_password,
            "roles": [role],
            "verified": True,
            "banned": False
        }

        # Создаем объект User
        user_obj = User(
            email=user_data['email'],
            password=user_data['password'],
            roles=[role],
            api=new_session
        )

        # Отправляем запрос через супер-админа
        response = super_admin.api.user_api.create_user(user_data)
        user_obj.id = response.json()['id']

        # Авторизуем юзера
        user_obj.api.auth_api.authenticate(user_obj.creds)
        return user_obj

    return _create

@pytest.fixture(scope="function")
def common_user(user_factory):
    """Возвращает авторизованного юзера с ролью USER."""
    return user_factory(role=Roles.USER.value)

@pytest.fixture(scope="function")
def admin_user(user_factory, super_admin):
    """
    Создает юзера, патчит его до ADMIN
    и перелогинивается, чтобы получить актуальный токен.
    """
    # 1. Создаем обычного юзера (через нашу фабрику)
    admin_obj = user_factory(role=Roles.USER.value)

    # 2. Патчим его роль через супер-админа
    super_admin.api.user_api.update_user(
        admin_obj.id,
        {"roles": [Roles.ADMIN.value]}
    )

    # 3. Перелогиниваемся, чтобы JWT-токен обновился и содержал роль ADMIN
    admin_obj.api.auth_api.authenticate(admin_obj.creds)

    return admin_obj

# ====================        ФИКСТУРЫ ДЛЯ 'MOVIS'          ====================

@pytest.fixture(scope="session")
def genre_factory(super_admin: User):
    """
    Фабрика жанров.
    Принимает готовый payload или переопределение имени (name="..."),
    создаёт жанр и гарантированно удаляет все созданные жанры после сессии.
    """
    created_ids = []

    def _create(payload: dict | None = None, **overrides) -> dict:
        # generate_genre_name возвращает dict {"name": "..."} если не передан payload
        genre_data = payload.copy() if payload else data_generator.generate_genre_name()
        genre_data.update(overrides)

        genre = super_admin.api.genres_api.create_genre(genre_data).json()
        # Проверяет что сервер вернул ID
        assert "id" in genre, f"В ответе нет id: {genre}"
        created_ids.append(genre["id"])
        return genre

    yield _create

    for genre_id in created_ids:
        super_admin.api.genres_api.delete_genre(genre_id, expected_status=(200, 204, 404))

@pytest.fixture(scope="function")
def movie_payload(genre_factory) -> dict:
    """Готовит валидный payload для создания фильма, но НЕ создаёт его."""
    movie_data = data_generator.generate_movie_data()
    movie_data["genreId"] = genre_factory()["id"]
    return movie_data

@pytest.fixture(scope="function")
def movie_factory(super_admin: User, genre_factory):
    """
    Фабрика фильмов.
    Принимает готовый payload и/или любые переопределения полей (name="...", published=True).
    """
    created_ids = []

    def _create(payload: dict | None = None, **overrides) -> dict:
        data = payload.copy() if payload else data_generator.generate_movie_data()
        if not data.get("genreId"):
            data["genreId"] = genre_factory()["id"]
        data.update(overrides)

        movie = super_admin.api.movies_api.create_movie(data).json()
        created_ids.append(movie["id"])
        return movie

    yield _create

    for movie_id in created_ids:
        super_admin.api.movies_api.delete_movie(movie_id, expected_status=(200, 204, 404))

@pytest.fixture(scope="function")
def review_factory(super_admin: User):
    """
    Фабрика отзывов.
    Принимает movie_id и опциональный payload, создаёт отзыв к фильму
    и гарантированно удаляет все созданные отзывы после функции.
    """
    created_reviews = []

    def _create(movie_id: int, payload: dict | None = None) -> dict:
        review_data = {"rating": 5, "text": data_generator.fake.sentence(nb_words=6)}
        if payload:
            review_data.update(payload)

        # send_request уже валидирует статус через expected_status — ассерт избыточен
        response = super_admin.api.movies_api.create_review(movie_id, review_data)
        body = response.json()
        review = body[0] if isinstance(body, list) else body
        created_reviews.append((movie_id, review["userId"]))
        return review

    yield _create

    for movie_id, user_id in created_reviews:
        try:
            super_admin.api.movies_api.delete_review(movie_id, user_id)
        except Exception as e:
            logger.warning(
                f"Не удалось удалить отзыв user={user_id} у фильма {movie_id}: {e}"
            )


@pytest.fixture(scope="session")
def movies_batch_factory(super_admin: User, genre_factory):
    """
    Фабрика пачки фильмов на сессию.
    Если передан словарь params (рамки фильтров) — генерирует фильмы строго внутри этих рамок.
    """
    created_ids = []

    def _create(count: int = 11, params: dict | None = None) -> list[dict]:
        movies = []
        genre_id = (params or {}).get("genreId") or genre_factory()["id"]

        for _ in range(count):
            if params is not None:
                data = data_generator.generate_movie_data_for_filters(params)
            else:
                data = data_generator.generate_movie_data()

            data["genreId"] = genre_id
            movie = super_admin.api.movies_api.create_movie(data).json()
            created_ids.append(movie["id"])
            movies.append(movie)
        return movies

    yield _create

    for movie_id in created_ids:
        super_admin.api.movies_api.delete_movie(movie_id, expected_status=(200, 204, 404))

@pytest.fixture(scope="session")
def movie_filter_params(movies_batch_factory, genre_factory) -> dict:
    """
    Фикстура параметров для тестов фильтрации:
    генерирует валидные фильтры и заказывает у фабрики 11 фильмов под эти рамки.
    """
    params = data_generator.generate_movie_filter_params()
    params["genreId"] = genre_factory()["id"]
    # params["published"] = True  # <-- Фиксируем True, чтобы созданные фильмы всегда находились

    movies_batch_factory(count=11, params=params)
    return params
