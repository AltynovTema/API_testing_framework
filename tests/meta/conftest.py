import ast
import os
import pytest


def _extract_fixtures_from_file(filepath: str) -> set:
    """Парсит файл и возвращает имена всех @pytest.fixture."""
    with open(filepath, "r", encoding="utf-8") as f:
        tree = ast.parse(f.read())

    fixtures = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            for decorator in node.decorator_list:
                if isinstance(decorator, ast.Attribute) and decorator.attr == 'fixture':
                    fixtures.add(node.name)
                elif isinstance(decorator, ast.Call) and getattr(decorator.func, 'attr', '') == 'fixture':
                    fixtures.add(node.name)
    return fixtures


def _extract_args_from_file(filepath: str) -> set:
    """Парсит файл и возвращает имена всех аргументов функций."""
    with open(filepath, "r", encoding="utf-8") as f:
        tree = ast.parse(f.read())

    args = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            for arg in node.args.args:
                if arg.arg not in ('meta', 'cls'):
                    args.add(arg.arg)
    return args


@pytest.fixture(scope="session")
def project_paths():
    """Возвращает пути до корневого conftest.py и папки tests."""
    # Поднимаемся от tests/meta/conftest.py до корня проекта (3 уровня вверх)
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return {
        "conftest": os.path.join(base_dir, "conftest.py"),
        "tests_dir": os.path.join(base_dir, "tests")
    }


@pytest.fixture(scope="session")
def all_defined_fixtures(project_paths):
    """Возвращает множество всех фикстур, объявленных в корневом conftest.py."""
    return _extract_fixtures_from_file(project_paths["conftest"])


@pytest.fixture(scope="session")
def all_used_fixtures(project_paths):
    """Возвращает множество всех аргументов, используемых в тестах и корневом conftest."""
    used = set()

    # 1. Добавляем аргументы из корневого conftest.py (зависимости фикстур)
    used.update(_extract_args_from_file(project_paths["conftest"]))

    # 2. Проходим по всем тестовым файлам
    for root, _, files in os.walk(project_paths["tests_dir"]):
        for file in files:
            if file.endswith(".py"):
                filepath = os.path.join(root, file)
                used.update(_extract_args_from_file(filepath))

    return used