import pytest
from requests import exceptions
from datetime import datetime

class TestsAuthPositive:
    @pytest.mark.smoke
    def test_register_user(self, unauthenticated_api, random_user_data):
        """Регистрация нового пользователя"""

        # Act: создаём юзера с полным payload
        response = unauthenticated_api.auth_api.register_user(random_user_data).json()

        # Assert: проверка ответа сервера на поля (соответствие структуре ответа)
        expected_keys = ('id', 'email', 'fullName', 'roles', 'verified', 'createdAt', 'banned')
        for key in expected_keys:
            assert key in response, f"В ответе отсутствует ключ '{key}'"

        # Assert: проверка типов данных и значений, сгенерированных сервером
        assert isinstance(response['id'], str) and not isinstance(response['id'], bool), "ID должен быть строкой"
        assert response['id'].strip() != "", "ID не должен быть пустым"
        assert isinstance(response['createdAt'], str) and not isinstance(response['createdAt'],
                                                                         bool), "createdAt должен быть строкой"
        assert response['createdAt'].strip() != "", "createdAt не должен быть пустым"
        try:
            datetime.fromisoformat(
                response['createdAt'].replace("Z", "+00:00"))  # Добавлен replace для совместимости с Python < 3.11
        except ValueError:
            pytest.fail(f"Некорректный формат даты: {response['createdAt']}")

        # Assert: проверка полученных значений с переданными
        assert response['email'] == random_user_data['email']
        assert response['fullName'] == random_user_data['fullName']
        assert response['roles'] == random_user_data['roles']

        # Assert: сервер установил ожидаемые значения для сервисных полей
        assert response['verified'] is True
        assert response['banned'] is False

    @pytest.mark.smoke
    def test_register_and_login_user(self, unauthenticated_api, random_user_data):
        """Регистрация и последующий логин"""
        login_data = {
            'email': random_user_data['email'],
            'password': random_user_data['password']
        }
        # Arrange: создаем юзера и авторизуем его
        response_register = unauthenticated_api.auth_api.register_user(random_user_data).json()
        response_login = unauthenticated_api.auth_api.login_user(login_data).json()

        # Assert: проверка ответов от сервера на поля (соответствие структуре ответов)
        expected_keys_user = ('id', 'email', 'fullName', 'roles', 'verified', 'createdAt', 'banned')
        for key in expected_keys_user:
            assert key in response_register, f"При попытке создать юзера в ответе отсутствует ключ '{key}'"

        expected_keys_login = ('accessToken', 'expiresIn', 'user')
        for foreign_key in expected_keys_login:
            assert foreign_key in expected_keys_login, \
                f"При попытке авторизоваться сервер не сгенерировал поле токенов '{foreign_key}'"
            if foreign_key is dict and foreign_key == 'user':
                for nested_key in expected_keys_user:
                    assert nested_key in response_register, f"Сервер в поле 'user' не добавил ключ '{nested_key}'"

        # Assert: Основные поля (соответствие зарегистрированным)
        assert response_register['id'] == response_login['user']['id']
        assert response_register['email'] == response_login['user']['email']
        assert response_register['fullName'] == response_login['user']['fullName']
        assert response_register['roles'] == response_login['user']['roles']

    @pytest.mark.smoke
    def test_register_user_fast_response(self, unauthenticated_api, random_user_data):
        """Регистрация должна отвечать быстрее 0.7 секунды"""
        # Arrange: создаем юзера и авторизуем его
        response = unauthenticated_api.auth_api.register_user(random_user_data, timeout=0.7).json()
        # Assert: дополнительно проверяем поля 'email' и 'fullName'
        assert response['email'] == random_user_data['email']
        assert response['fullName'] == random_user_data['fullName']


class TestsAuthNegative:
    @pytest.mark.smoke
    def test_get_user_info_forbidden_for_user(self, common_user):
        """Проверка, что обычный USER не имеет доступа к эндпоинту GET /user/idOrEmail (403)"""
        # Arrange: запрос от лица авторизованного common_user
        response = common_user.api.user_api.get_user(
            common_user.id,
            expected_status=403
        ).json()
        # Assert: Проверка тела ответа об ошибке
        assert response['message'] == "Forbidden resource"