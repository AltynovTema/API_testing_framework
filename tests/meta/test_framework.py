import pytest
from requests import exceptions

class TestsMeta:
    @pytest.mark.meta
    def test_register_timeout(self, unauthenticated_api, random_user_data):
        """Проверка на целостность цепочки передачи параметров (**kwargs) timeout=0.001"""
        with pytest.raises(exceptions.ConnectTimeout):
            unauthenticated_api.auth_api.register_user(random_user_data, timeout=0.001)

    @pytest.mark.meta
    def test_no_unused_fixtures(self, all_defined_fixtures, all_used_fixtures):
        """
        Проверяем, что в корневом conftest.py нет 'мертвых' (неиспользуемых) фикстур.
        Это помогает поддерживать чистоту фреймворка.
        """
        # Вычитаем из всех объявленных фикстур те, которые где-либо используются
        unused_fixtures = all_defined_fixtures - all_used_fixtures

        # Если список не пустой — тест падает с подробным сообщением
        assert not unused_fixtures, (
            f"\nНайдены неиспользуемые фикстуры в conftest.py:\n"
            f"{', '.join(unused_fixtures)}\n"
            f"Удалите их или используйте в тестах."
        )