import pytest


class TestsMoviesPositive:
    @pytest.mark.smoke
    @pytest.mark.regression
    def test_create_movie(self, super_admin, movie_payload):
        """
        V-POST-POS-02 
        Создание фильма со всеми полями (включая imageUrl)
        """
        # Act: создаём фильм с полным payload
        response = super_admin.api.movies_api.create_movie(movie_payload).json()

        # Assert: сервер сгенерировал id и createdAt
        assert "id" in response
        assert "createdAt" in response

        # Assert: значения полей совпадают с отправленными исходными данными
        assert response["name"] == movie_payload["name"]
        assert response["price"] == movie_payload["price"]
        assert response["description"] == movie_payload["description"]
        assert response["imageUrl"] == movie_payload["imageUrl"]
        assert response["location"] == movie_payload["location"]
        assert response["published"] == movie_payload["published"]
        assert response["genreId"] == movie_payload["genreId"]

        # Assert: rating — вычисляемое поле, для нового фильма без отзывов ожидаем 0
        assert response["rating"] == 0

    @pytest.mark.smoke
    def test_create_movie_without_image_field(self, super_admin, movie_payload):
        """
        V-POST-POS-01 
        Создание фильма с валидными обязательными полями (без imageUrl)
        """
        # Arrange: убираем необязательное поле imageUrl из валидного payload
        movie_without_image = movie_payload.copy()
        movie_without_image.pop("imageUrl", None)

        # Act: создаём фильм
        response = super_admin.api.movies_api.create_movie(movie_without_image).json()

        # Assert: сервер сгенерировал id и createdAt
        assert "id" in response
        assert "createdAt" in response

        # Assert: значения полей совпадают с отправленными исходными данными
        assert response["name"] == movie_without_image["name"]
        assert response["price"] == movie_without_image["price"]
        assert response["description"] == movie_without_image["description"]
        assert response["imageUrl"] is None
        assert response["location"] == movie_without_image["location"]
        assert response["published"] == movie_without_image["published"]
        assert response["genreId"] == movie_without_image["genreId"]

        # Assert: rating — вычисляемое поле, для нового фильма без отзывов ожидаем 0
        assert response["rating"] == 0

    @pytest.mark.smoke
    @pytest.mark.regression
    def test_get_movies_name_encoding_non_ascii(
            self,
            super_admin,
            movie_factory,
            genre_factory,
    ):
        """
        A-GET-POS-03
        Проверка кодировки поля movies[].name (не-ASCII):
        кириллица и эмодзи должны возвращаться побайтово в UTF-8.
        """
        CYRILLIC_MOVIE_NAME = "Кириллическое название"
        EMOJI_MOVIE_NAME = "Фильм с эмодзи 🎬🍿"
        genre = genre_factory()

        # Arrange: создаём два фильма с не-ASCII именами (+ published=True — ручка забагована!)
        cyrillic_movie = movie_factory(name=CYRILLIC_MOVIE_NAME, genreId=genre["id"], published=True)
        emoji_movie = movie_factory(name=EMOJI_MOVIE_NAME, genreId=genre["id"], published=True)
        assert cyrillic_movie["name"] == CYRILLIC_MOVIE_NAME
        assert emoji_movie["name"] == EMOJI_MOVIE_NAME

        expected = {
            cyrillic_movie["id"]: CYRILLIC_MOVIE_NAME,
            emoji_movie["id"]: EMOJI_MOVIE_NAME,
        }

        # Act: GET /movies с фильтром по genreId (гарантированно включает наши фильмы)
        params = {
            "genreId": genre["id"],
            "pageSize": 20,
            "page": 1,
        }
        response = super_admin.api.movies_api.get_movies(params=params)

        # Assert на заголовок Content-Type
        content_type = response.headers.get("Content-Type", "")
        assert "application/json" in content_type, content_type
        if "charset=" in content_type:
            assert "utf-8" in content_type.lower(), content_type

        response_json = response.json()

        # Assert: наши фильмы присутствуют в выдаче
        returned_by_id = {m["id"]: m["name"] for m in response_json["movies"]}
        for movies_id, expected_name in expected.items():
            assert movies_id in returned_by_id, (
                f"Фильм id={movies_id} не найден в ответе GET /movies "
                f"(вернулось {len(returned_by_id)} фильмов)"
            )
            actual_name = returned_by_id[movies_id]

            # Assert: побайтовое сравнение в UTF-8
            assert actual_name.encode("utf-8") == expected_name.encode("utf-8"), (
                f"Нарушена UTF-8 кодировка для id={movies_id}: "
                f"expected={expected_name.encode('utf-8')!r}, "
                f"actual={actual_name.encode('utf-8')!r}"
            )

            # Assert: покодпоинтовое сравнение (ловит нормализацию/суррогаты)
            assert [ord(c) for c in actual_name] == [ord(c) for c in expected_name], (
                f"Нарушены codepoints для id={movies_id}"
            )

            # Assert: точечная проверка эмодзи (codepoints > U+FFFF)
            for ch in expected_name:
                if ord(ch) > 0xFFFF:
                    assert ch in actual_name, (
                        f"Эмодзи U+{ord(ch):04X} потерян/искажён в id={movies_id}"
                    )

    @pytest.mark.smoke
    def test_get_movie_by_id_reviews_structure(
            self,
            super_admin,
            movie_payload,
            movie_factory,
            review_factory
    ):
        """
        B-GET-POS-02 
        Проверка структуры ответа относительно схемы FindOneMovieResponse:
        GET /movies/{id существующего фильма}
        """
        # Arrange: фильм + гарантированно хотя бы один отзыв на него
        movie = movie_factory(movie_payload)
        movies_id = movie["id"]
        review = review_factory(movies_id)

        # Act
        response = super_admin.api.movies_api.get_movie_by_id(movies_id).json()

        # Assert: обязательные поля верхнего уровня
        required_fields = (
            "id", "name", "price", "description", "imageUrl",
            "location", "published", "genreId", "genre",
            "createdAt", "rating", "reviews",
        )
        for field in required_fields:
            assert field in response, f"В ответе отсутствует обязательное поле '{field}'"

        # Assert: значения полей фильма совпадают с исходными данными
        assert response["id"] == movies_id
        assert response["name"] == movie_payload["name"]
        assert response["price"] == movie_payload["price"]
        assert response["description"] == movie_payload["description"]
        assert response["imageUrl"] == movie_payload["imageUrl"]
        assert response["location"] == movie_payload["location"]
        assert response["published"] == movie_payload["published"]
        assert response["genreId"] == movie_payload["genreId"]
        assert isinstance(response["genre"], dict) and "name" in response["genre"]

        # Assert: rating — вычисляемое поле; при единственном отзыве равен его рейтингу
        assert isinstance(response["rating"], (int, float)) and not isinstance(response["rating"], bool)
        assert response["rating"] == review["rating"]

        # Assert: reviews — массив ровно с одним созданным отзывом
        assert isinstance(response["reviews"], list), "reviews должен быть массивом"
        assert len(response["reviews"]) == 1, "Ожидался ровно один отзыв у фильма"

        # Assert: структура и значения отзыва совпадают с исходными данными
        actual_review = response["reviews"][0]
        for field in ("userId", "rating", "text", "createdAt", "user"):
            assert field in actual_review, f"В отзыве отсутствует поле '{field}'"
        assert actual_review["userId"] == review["userId"]
        assert actual_review["rating"] == review["rating"]
        assert actual_review["text"] == review["text"]
        assert isinstance(actual_review["createdAt"], str)
        assert isinstance(actual_review["user"], dict) and "fullName" in actual_review["user"]

    @pytest.mark.smoke
    def test_get_movie_by_id_empty_reviews(
            self,
            super_admin,
            movie_payload,
            movie_factory
    ):
        """
        B-GET-POS-04 
        Проверка пустого массива reviews:
        GET /movies/{id существующего фильма без отзывов}
        """
        # Arrange: создаем фильм без отзывов
        movie = movie_factory(movie_payload)
        movies_id = movie["id"]

        # Act
        response = super_admin.api.movies_api.get_movie_by_id(movies_id).json()

        # Assert: обязательные поля верхнего уровня
        required_fields = (
            "id", "name", "price", "description", "imageUrl",
            "location", "published", "genreId", "genre",
            "createdAt", "rating", "reviews",
        )
        for field in required_fields:
            assert field in response, f"В ответе отсутствует обязательное поле '{field}'"

        # Assert: значения полей фильма совпадают с исходными данными
        assert response["id"] == movies_id
        assert response["name"] == movie_payload["name"]
        assert response["price"] == movie_payload["price"]
        assert response["description"] == movie_payload["description"]
        assert response["imageUrl"] == movie_payload["imageUrl"]
        assert response["location"] == movie_payload["location"]
        assert response["published"] == movie_payload["published"]
        assert response["genreId"] == movie_payload["genreId"]
        assert isinstance(response["genre"], dict) and "name" in response["genre"]

        # Assert: rating — вычисляемое поле; без отзывов ожидаем 0
        assert isinstance(response["rating"], (int, float)) and not isinstance(response["rating"], bool)
        assert response["rating"] == 0

        # Assert: reviews — пустой массив, не null
        assert isinstance(response["reviews"], list), "reviews должен быть массивом"
        assert response["reviews"] == [], "reviews должен быть пустым массивом"

    @pytest.mark.smoke
    @pytest.mark.regression
    def test_filters_get_movies_without_all_fields(self, super_admin, movies_batch_factory):
        """
        A-GET-POS-01
        Проверка дефолтных значений фильтров и структуры ответа относительно схемы FindAllMoviesResponse
        при получении афиш фильмов
        """
        # Arrange: создаём 11 фильмов и передаём пустые параметры — проверяем дефолты пагинации
        movies_batch_factory(count=11)
        params = {}

        # Act: GET /movies без фильтров
        response = super_admin.api.movies_api.get_movies(params=params).json()

        # Assert: верхнеуровневая структура ответа и дефолты пагинации
        assert isinstance(response["movies"], list), "movies должен быть массивом"
        assert response["movies"], "movies не должен быть пустым"

        # Благодаря фикстуре create_eleven_movies мы гарантируем, что в базе есть хотя бы 11 фильмов
        assert response["count"] >= 11
        assert response["page"] == 1
        assert response["pageSize"] == 10
        assert response["pageCount"] >= 2

        # Assert: проверка уникальности ID на ТЕКУЩЕЙ странице
        returned_ids = [movie["id"] for movie in response["movies"]]
        assert len(returned_ids) == len(set(returned_ids)), "На странице обнаружены дубликаты ID!"

        # Assert: каждый элемент movies содержит обязательные поля корректных типов
        for movie in response["movies"]:
            assert isinstance(movie["id"], int) and not isinstance(movie["id"], bool)
            assert isinstance(movie["name"], str) and movie["name"].strip()
            assert isinstance(movie["price"], (int, float)) and not isinstance(movie["price"], bool)

            # Если проверять 0 <= price <= 1000, тест может упасть на чужих данных из базы.
            assert movie["price"] >= 0

            assert movie["description"] is None or isinstance(movie["description"], str)
            assert movie["imageUrl"] is None or isinstance(movie["imageUrl"], str)
            assert movie["location"] in ("MSK", "SPB")
            assert isinstance(movie["published"], bool)
            assert isinstance(movie["genreId"], int)
            assert isinstance(movie["genre"], dict) and "name" in movie["genre"]
            assert isinstance(movie["createdAt"], str)
            assert isinstance(movie["rating"], (int, float)) and not isinstance(movie["rating"], bool)
            assert 0 <= movie["rating"] <= 5

    @pytest.mark.smoke
    @pytest.mark.xfail(
        reason="Сервер не возвращает 'published'=False фильмы что не соответствуют контракту",
        strict=False,  # Поставили False, так как фикстура случайно генерирует и True, и False
    )
    def test_filters_get_movies_with_correct_fields(self, super_admin, filters_for_movies_n_movies_for_filters):
        """
        A-GET-POS-02
        Проверка устойчивости контракта при валидных параметрах
        """
        # Arrange: копируем фильтры из фикстуры (чтобы не менять исходный словарь)
        params = filters_for_movies_n_movies_for_filters.copy()

        # Act: GET /movies с валидными фильтрами
        response = super_admin.api.movies_api.get_movies(params=params).json()

        # Assert: верхнеуровневая структура ответа и пагинация под фильтрами
        assert isinstance(response["movies"], list), "movies должен быть массивом"
        assert response["movies"], "movies не должен быть пустым"
        assert len(response["movies"]) <= params["pageSize"], (
            f"Вернулось {len(response['movies'])} фильмов, что больше запрошенного pageSize={params['pageSize']}"
        )
        assert response["count"] >= 11
        assert response["page"] == params["page"]
        assert response["pageSize"] == params["pageSize"]
        assert response["pageCount"] >= 1

        # Assert: каждый элемент movies содержит обязательные поля корректных типов
        # и укладывается в переданные фильтры
        for movie in response["movies"]:
            assert isinstance(movie["id"], int) and not isinstance(movie["id"], bool)
            assert isinstance(movie["name"], str) and movie["name"].strip()
            assert isinstance(movie["price"], (int, float)) and not isinstance(movie["price"], bool)
            assert params["minPrice"] <= movie["price"] <= params["maxPrice"]
            assert movie["description"] is None or isinstance(movie["description"], str)
            assert movie["imageUrl"] is None or isinstance(movie["imageUrl"], str)
            assert movie["location"] == params["locations"]
            assert isinstance(movie["published"], bool)
            assert movie["published"] == params["published"]
            assert isinstance(movie["genreId"], int)
            assert movie["genreId"] == params["genreId"]
            assert isinstance(movie["genre"], dict) and "name" in movie["genre"]
            assert isinstance(movie["createdAt"], str)
            assert isinstance(movie["rating"], (int, float)) and not isinstance(movie["rating"], bool)
            assert 0 <= movie["rating"] <= 5

        # Assert: проверка порядка сортировки по createdAt (ПОСЛЕ цикла, по всему списку!)
        if len(response["movies"]) > 1:
            dates = [movie["createdAt"] for movie in response["movies"]]
            is_desc = params["createdAt"] == "desc"
            assert dates == sorted(dates, reverse=is_desc), (
                f"Нарушен порядок сортировки createdAt={params['createdAt']!r}: {dates}"
            )

    @pytest.mark.regression
    @pytest.mark.parametrize(
        "filter_keys", [
            pytest.param(['minPrice', 'maxPrice'], id='filter_by_price'),
            pytest.param(['locations'], id='filter_by_location'),

            pytest.param(['page', 'pageSize'], id='pagination_only'),
            pytest.param(['createdAt'], id='sort_by_createdAt'),
            pytest.param(['published'], marks=pytest.mark.xfail(
                             reason="Баг сервера: не возвращает 'published'=False фильмы",
                             strict=False,
                         ),
                         id='filter_by_published'
            ),
            pytest.param(['genreId'], marks=pytest.mark.xfail(
                             reason="Баг сервера: одиночный фильтр genreId возвращает пустой список для новых жанров",
                             strict=True,
                         ),
                         id='filter_by_genre'
            ),
            pytest.param(
                ['minPrice', 'maxPrice', 'locations', 'genreId', 'page', 'pageSize', 'createdAt'],
                id='all_filters_combined'
            )
        ]
    )
    def test_parametrized_filters_get_movies_with_correct_fields(
            self,
            super_admin,
            filter_keys,
            movie_filter_params
    ):
        """
        A-GET-POS-02 (Параметризированный)
        Проверка фильтрации и пагинации GET /movies по отдельным группам параметров и их комбинации.
        """
        # Arrange: берём те ключи, которые указаны в текущем прогоне filter_keys + published=True из-за бага на бэке
        all_filters = movie_filter_params.copy()
        params = {}
        for key in filter_keys:
            assert key in all_filters, f"Ключ {key!r} не создан фикстурой movie_filter_params"
            params[key] = all_filters[key]

        # Фиксируем 1-ю страницу, чтобы при pageSize >= 11 вторая страница не оказалась пустой
        if "page" in params:
            params["page"] = 1

        # Из-за известного бага на бэке подставляем published=True, если не тестируем сам published
        params.setdefault("published", True)

        # Act: чистый запрос только с выбранной группой фильтров
        response = super_admin.api.movies_api.get_movies(params=params).json()

        # Assert: базовая структура
        assert isinstance(response["movies"], list), "movies должен быть массивом"
        assert len(response["movies"]) > 0, f"По фильтрам {params} не найдено ни одного фильма"

        if "page" in params:
            assert response["page"] == params["page"]
        if "pageSize" in params:
            assert response["pageSize"] == params["pageSize"]
            assert len(response["movies"]) <= params["pageSize"]

        # Assert: проверяем каждый фильм на соответствие активным фильтрам
        for movie in response["movies"]:
            assert isinstance(movie["published"], bool)
            if "published" in params:
                assert movie["published"] == params["published"]
            if "minPrice" in params:
                assert movie["price"] >= params["minPrice"]
            if "maxPrice" in params:
                assert movie["price"] <= params["maxPrice"]
            if "locations" in params:
                assert movie["location"] == params["locations"]
            if "genreId" in params:
                assert movie["genreId"] == params["genreId"]


    @pytest.mark.smoke
    def test_movie_patch_one_field(self, super_admin, movie_payload, movie_factory, review_factory):
        """
        G-PATCH-POS-01 
        Редактирование одного поля:
        PATCH /movies/{id существующего фильма}
        """
        # Arrange:
        # а) создаём фильм и отзыв к нему (отзыв нужен, чтобы убедиться, что PATCH не ломает агрегат rating)
        movie = movie_factory(movie_payload)
        movies_id = movie["id"]
        review = review_factory(movies_id)

        # б) формируем патч только с одним изменяемым полем
        new_name = "ИМЯ ИЗМЕНЕНО"
        patch_payload = {"name": new_name}

        # Act: PATCH /movies/{id} только с одним полем
        response = super_admin.api.movies_api.update_movie(movies_id, patch_payload).json()

        # Assert: обязательные поля, которые контракт PATCH реально возвращает (без reviews)
        required_fields = (
            "id", "name", "price", "description", "imageUrl",
            "location", "published", "genreId", "genre",
            "createdAt", "rating",
        )
        for field in required_fields:
            assert field in response, f"В ответе отсутствует обязательное поле '{field}'"

        # Assert: изменилось ровно то поле, которое патчили
        assert response["id"] == movies_id
        assert response["name"] == new_name

        # Assert: остальные поля не изменились — сверяем с исходным фильмом из фабрики
        assert response["price"] == movie["price"]
        assert response["description"] == movie["description"]
        assert response["imageUrl"] == movie["imageUrl"]
        assert response["location"] == movie["location"]
        assert response["published"] == movie["published"]
        assert response["genreId"] == movie["genreId"]
        assert response["createdAt"] == movie["createdAt"]
        assert isinstance(response["genre"], dict) and "name" in response["genre"]

        # Assert: агрегат rating не сломан патчем — при единственном отзыве равен его рейтингу
        assert isinstance(response["rating"], (int, float)) and not isinstance(response["rating"], bool)
        assert response["rating"] == review["rating"]

        # Assert: отзывы не входят в контракт PATCH — проверяем их через отдельный GET
        fetched_body = super_admin.api.movies_api.get_movie_by_id(movies_id).json()
        assert isinstance(fetched_body["reviews"], list), "reviews должен быть массивом"
        assert len(fetched_body["reviews"]) == 1, "Ожидался ровно один отзыв у фильма"
        actual_review = fetched_body["reviews"][0]
        assert actual_review["userId"] == review["userId"]
        assert actual_review["rating"] == review["rating"]
        assert actual_review["text"] == review["text"]

    @pytest.mark.smoke
    def test_movie_patch_multiple_fields(self, super_admin, movie_payload, movie_factory, review_factory):
        """
        G-PATCH-POS-02 
        Редактирование нескольких полей:
        PATCH /movies/{id существующего фильма}
        """
        # Arrange:
        # а) создаём фильм и отзыв к нему (отзыв нужен, чтобы убедиться, что PATCH не ломает агрегат rating)
        movie = movie_factory(movie_payload)
        movies_id = movie["id"]
        review = review_factory(movies_id)

        # б) формируем патч сразу с несколькими валидными полями
        new_name = "ИМЯ ИЗМЕНЕНО"
        new_price = movie["price"] + 1
        new_location = "SPB" if movie["location"] == "MSK" else "MSK"
        patch_payload = {
            "name": new_name,
            "price": new_price,
            "location": new_location,
        }

        # Act: PATCH /movies/{id} с несколькими полями
        response = super_admin.api.movies_api.update_movie(movies_id, patch_payload).json()

        # Assert: обязательные поля, которые контракт PATCH реально возвращает (без reviews)
        required_fields = (
            "id", "name", "price", "description", "imageUrl",
            "location", "published", "genreId", "genre",
            "createdAt", "rating",
        )
        for field in required_fields:
            assert field in response, f"В ответе отсутствует обязательное поле '{field}'"

        # Assert: изменились ровно те поля, которые патчили
        assert response["id"] == movies_id
        assert response["name"] == new_name
        assert response["price"] == new_price
        assert response["location"] == new_location

        # Assert: остальные поля не изменились — сверяем с исходным фильмом из фабрики
        assert response["description"] == movie["description"]
        assert response["imageUrl"] == movie["imageUrl"]
        assert response["published"] == movie["published"]
        assert response["genreId"] == movie["genreId"]
        assert response["createdAt"] == movie["createdAt"]
        assert isinstance(response["genre"], dict) and "name" in response["genre"]

        # Assert: агрегат rating не сломан патчем — при единственном отзыве равен его рейтингу
        assert isinstance(response["rating"], (int, float)) and not isinstance(response["rating"], bool)
        assert response["rating"] == review["rating"]

        # Assert: отзывы не входят в контракт PATCH — проверяем их через отдельный GET
        fetched_body = super_admin.api.movies_api.get_movie_by_id(movies_id).json()
        assert isinstance(fetched_body["reviews"], list), "reviews должен быть массивом"
        assert len(fetched_body["reviews"]) == 1, "Ожидался ровно один отзыв у фильма"
        actual_review = fetched_body["reviews"][0]
        assert actual_review["userId"] == review["userId"]
        assert actual_review["rating"] == review["rating"]
        assert actual_review["text"] == review["text"]

    @pytest.mark.smoke
    def test_delete_existing_movie(self, super_admin, movie_payload, movie_factory):
        """
        D-DELETE-POS-01 
        Удаление существующего фильма:
        DELETE /movies/{id существующего фильма}
        """
        # Arrange: создаём фильм, который будем удалять
        movie = movie_factory(movie_payload)
        movies_id = movie["id"]

        # Act: DELETE /movies/{id} под ролью super_admin.api
        response = super_admin.api.movies_api.delete_movie(movies_id).json()

        # Assert: обязательные поля схемы MovieResponse в теле ответа
        required_fields = (
            "id", "name", "price", "description", "imageUrl",
            "location", "published", "genreId", "genre",
            "createdAt", "rating",
        )
        for field in required_fields:
            assert field in response, f"В ответе отсутствует обязательное поле '{field}'"

        # Assert: тело ответа описывает именно удалённый фильм — сверяем с исходными данными
        assert response["id"] == movies_id
        assert response["name"] == movie["name"]
        assert response["price"] == movie["price"]
        assert response["description"] == movie["description"]
        assert response["imageUrl"] == movie["imageUrl"]
        assert response["location"] == movie["location"]
        assert response["published"] == movie["published"]
        assert response["genreId"] == movie["genreId"]
        assert response["createdAt"] == movie["createdAt"]
        assert isinstance(response["genre"], dict) and "name" in response["genre"]
        assert isinstance(response["rating"], (int, float)) and not isinstance(response["rating"], bool)

        # Assert: фильм действительно удалён — GET /movies/{id} возвращает 404
        fetched = super_admin.api.movies_api.get_movie_by_id(movies_id, expected_status=404)


class TestsMoviesNegative:
    @pytest.mark.smoke
    def test_create_movie_without_name_field(self, super_admin, movie_payload):
        """
        V-POST-NEG-01 
        Проверка отсутствия обязательного поля name.
        """
        # Arrange: убираем обязательное поле name из валидного payload
        movie_without_name = movie_payload.copy()
        movie_without_name.pop("name", None)

        # Act: создаём фильм без name
        super_admin.api.movies_api.create_movie(movie_without_name, expected_status=400)

    @pytest.mark.smoke
    def test_filters_movie_with_invalid_field(self, super_admin, movie_filter_params):
        """
        A-GET-NEG-01
        Проверка невалидных типов значений параметров
        """
        # Arrange: подготавливаем фильм и валидные фильтры, в которых меняем одно поле на невалидное значение
        params = movie_filter_params.copy()
        params["pageSize"] = "abc"

        # Act: GET /movies с не валидными фильтрами
        super_admin.api.movies_api.get_movies(params=params, expected_status=400)

    @pytest.mark.smoke
    def test_filters_movie_with_invalid_enum_field(self, super_admin, movie_filter_params):
        """
        A-GET-NEG-02
        Проверка невалидных значений enum-полей
        """
        # Arrange: подготавливаем фильм и валидные фильтры, в которых меняем одно поле на невалидное значение
        params = movie_filter_params.copy()
        params["locations"] = "ABC"

        # Act: GET /movies с не валидными фильтрами
        super_admin.api.movies_api.get_movies(params=params, expected_status=400)

    @pytest.mark.smoke
    @pytest.mark.regression
    def test_get_movie_with_non_existent_id(self, movie_factory, movie_payload, super_admin):
        """
        B-GET-NEG-01
        Проверка несуществующего id
        Отправить GET /movies/{id} заведомо несуществующего фильма}
        """
        # Arrange: создаём фильм, сохраняем тестовый ID и удаляем фильм
        movie = movie_factory(movie_payload)
        test_movie_id = movie["id"]
        super_admin.api.movies_api.delete_movie(test_movie_id)

        # Act: GET /movies/{id} под ролью SUPER_ADMIN что бы не дёргать лишнего
        super_admin.api.movies_api.get_movie_by_id(test_movie_id, expected_status = 404)

    @pytest.mark.smoke
    @pytest.mark.regression
    @pytest.mark.xfail(
        reason="Сервер возвращает 500 вместо 400/404 при невалидном типе id",
        strict=True
    )
    def test_get_movies_with_invalid_id(self, unauthenticated_api):
        """
        B-GET-NEG-02
        Проверка невалидного типа id
        Отправить GET /movies/abc
        """
        # Arrange: подготавливаем невалидные данные для ID
        invalid_movie_id = "abc"

        # Act: GET /movies/{id}
        unauthenticated_api.movies_api.get_movie_by_id(invalid_movie_id, expected_status=(400, 404))

    @pytest.mark.smoke
    @pytest.mark.regression
    def test_create_movie_with_invalid_enum_field(self, super_admin, movie_payload):
        """
        V-POST-NEG-02 Проверка невалидного значения enum-поля
        Шаг 1. Отправить POST /movies с location=ABC;
        """
        # Arrange: подготавливаем данные невалидного значения enum-поля
        params = movie_payload.copy()
        params["location"] = "ABC"

        # Act: POST /movies с location=ABC
        super_admin.api.movies_api.create_movie(params, expected_status=400)

    @pytest.mark.smoke
    def test_create_movie_without_superadmin_role(self, unauthenticated_api, movie_payload):
        """
        V-POST-NEG-04 
        Проверка доступа без роли SUPER_ADMIN:
        POST /movies под ролью PUBLIC (без авторизации).
        """
        # Act: POST /movies без авторизации
        unauthenticated_api.movies_api.create_movie(movie_payload, expected_status=401)

    @pytest.mark.smoke
    def test_patch_movie_with_non_existent_id(self, movie_factory, super_admin, movie_payload):
        """
        G-PATCH-NEG-01 
        Проверка несуществующего id:
        PATCH /movies/{id заведомо несуществующего фильма}.
        """
        # Arrange: создаём фильм и удаляем его, чтобы id гарантированно не существовал
        movie = movie_factory(movie_payload)
        non_existent_id = movie["id"]
        super_admin.api.movies_api.delete_movie(non_existent_id)

        # Act: PATCH /movies/{id несуществующего фильма}
        super_admin.api.movies_api.update_movie(
            non_existent_id, {"name": "Новое имя"}, expected_status=404
        )

    @pytest.mark.smoke
    def test_patch_movie_with_invalid_enum_field(self, super_admin, movie_factory, movie_payload):
        """
        G-PATCH-NEG-02 
        Проверка невалидного значения enum-поля:
        PATCH /movies/{id} с location=ABC.
        """
        # Arrange: создаём фильм, который будем патчить
        movie = movie_factory(movie_payload)
        movies_id = movie["id"]

        # Act: PATCH с невалидным location
        super_admin.api.movies_api.update_movie(
            movies_id, {"location": "ABC"}, expected_status=400
        )

    @pytest.mark.smoke
    def test_patch_movie_without_superadmin_role(self, unauthenticated_api, movie_payload, movie_factory):
        """
        G-PATCH-NEG-03 
        Проверка доступа без роли SUPER_ADMIN:
        PATCH /movies/{id} под ролью PUBLIC.
        """
        # Arrange: создаём фильм под SUPER_ADMIN, чтобы id точно существовал
        movie = movie_factory(movie_payload)
        movies_id = movie["id"]

        # Act: PATCH без авторизации
        unauthenticated_api.movies_api.update_movie(
            movies_id, {"name": "Хакерское имя"}, expected_status=(401, 403)
        )

    @pytest.mark.smoke
    def test_delete_movie_with_non_existent_id(self, movie_factory, super_admin, movie_payload):
        """
        D-DELETE-NEG-01 
        Проверка несуществующего id:
        DELETE /movies/{id заведомо несуществующего фильма}.
        """
        # Arrange: создаём фильм и удаляем, чтобы id гарантированно не существовал
        movie = movie_factory(movie_payload)
        non_existent_id = movie["id"]
        super_admin.api.movies_api.delete_movie(non_existent_id)

        # Act: повторный DELETE того же id
        super_admin.api.movies_api.delete_movie(
            non_existent_id, expected_status=404
        )

    @pytest.mark.smoke
    def test_delete_movie_without_superadmin_role(self, unauthenticated_api, movie_payload, movie_factory):
        """
        D-DELETE-NEG-02 
        Проверка доступа без роли SUPER_ADMIN:
        DELETE /movies/{id} под ролью PUBLIC.
        """
        # Arrange: создаём фильм под SUPER_ADMIN, чтобы id точно существовал
        movie = movie_factory(movie_payload)
        movies_id = movie["id"]

        # Act: DELETE без авторизации
        unauthenticated_api.movies_api.delete_movie(
            movies_id, expected_status=(401, 403)
        )

    @pytest.mark.smoke
    @pytest.mark.regression
    @pytest.mark.slow
    @pytest.mark.parametrize(
        "role_key, expected_status",
        [
            pytest.param("super_admin", 200, id="super_admin_can_delete"),
            pytest.param("admin", 403, id="admin_cannot_delete"),
            pytest.param("user", 403, id="user_cannot_delete"),
            pytest.param("unauthenticated", 401, id="unauthenticated_cannot_delete")
        ]
    )
    def test_delete_movie_role_based(
            self,
            role_key,
            expected_status,
            movie_payload,
            movie_factory,
            super_admin,
            admin_user,
            common_user,
            unauthenticated_api
    ):
        """
        D-DELETE-RB-01
        Параметризованная проверка ролевой модели удаления фильмов:
        DELETE /movies/{id} — только SUPER_ADMIN может удалять.

        Ожидаемые статусы:
          - super_admin    → 200 (OK, фильм удалён)
          - admin_user     → 403 (Forbidden)
          - common_user    → 403 (Forbidden)
          - unauthenticated → 401 (Unauthorized)
        """
        # Arrange: создаём фильм под SUPER_ADMIN, чтобы id точно существовал
        movie = movie_factory(movie_payload)
        movie_id = movie["id"]

        # Выбираем нужную роль для запроса
        seting_role = {
            "super_admin": super_admin,
            "admin": admin_user,
            "user": common_user,
            "unauthenticated": unauthenticated_api,
        }
        role_api = seting_role[role_key]

        # Act: DELETE /movies/{id} от лица выбранного актора
        if role_key == "unauthenticated":
            role_api.movies_api.delete_movie(movie_id, expected_status=expected_status)
        else:
            role_api.api.movies_api.delete_movie(movie_id, expected_status=expected_status)

        # Assert: для role_api == super_admin проверяем, что фильм реально удалён
        if role_key == "super_admin":
            # Фильм должен быть удалён — GET возвращает 404
            super_admin.api.movies_api.get_movie_by_id(movie_id, expected_status=404)
        else:
            # При 401/403 фильм должен остаться на месте
            super_admin.api.movies_api.get_movie_by_id(movie_id, expected_status=200)

    @pytest.mark.smoke
    def test_create_movie_forbidden_for_common_user(self, common_user, movie_payload):
        """
        Проверка, что обычный юзер (USER) не может создать фильм.
        Ожидаем 403 Forbidden.
        """
        # Act & Assert: пытаемся создать фильм от лица common_user
        # send_request выбросит ValueError, если статус не 403
        common_user.api.movies_api.create_movie(movie_payload, expected_status=403)


class TestsGenrePositive:
    @pytest.mark.smoke
    @pytest.mark.regression
    def test_get_genre_by_id(self, unauthenticated_api, genre_factory):
        """
        V-POST-POS-0 
        Получение жанра по ID.
        Использует фикстуру created_genre для подготовки данных.
        """
        # Arrange: создаём жанр через фабрику
        genre = genre_factory()
        genre_id = genre["id"]

        # Act: GET /genres/{id} (эндпоинт публичный)
        response = unauthenticated_api.genres_api.get_genre_id_by_id(genre_id).json()

        # Assert: вернулся именно тот жанр, который мы создали
        assert response["id"] == genre_id
        assert response["name"] == genre["name"]
