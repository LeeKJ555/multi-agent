from multi_agent_app.nodes.memory_nodes import UserProfile, create_memory_node, load_memory_node


class _StoredValue:
    def __init__(self, value):
        self.value = value


class FakeStore:
    def __init__(self):
        self._data = {}

    def get(self, namespace, key):
        value = self._data.get((tuple(namespace), key))
        if value is None:
            return None
        return _StoredValue(value)

    def put(self, namespace, key, value):
        self._data[(tuple(namespace), key)] = value


class FakeProfileRepository:
    def __init__(
        self,
        preferences=None,
        fail_read=False,
        fail_write=False,
        get_after_write_preferences=None,
    ):
        self.preferences = preferences
        self.fail_read = fail_read
        self.fail_write = fail_write
        self.get_after_write_preferences = get_after_write_preferences
        self._written = False
        self.writes = []

    def get_music_preferences(self, customer_id: str):
        if self.fail_read:
            raise RuntimeError("read failed")
        if self._written and self.get_after_write_preferences is not None:
            return self.get_after_write_preferences
        return self.preferences

    def upsert_music_preferences(self, customer_id: str, music_preferences: list[str]) -> None:
        if self.fail_write:
            raise RuntimeError("write failed")
        self._written = True
        self.writes.append((customer_id, list(music_preferences)))


class FakeStructuredLLM:
    def __init__(self, response):
        self._response = response

    def invoke(self, _messages):
        return self._response


class FakeLLM:
    def __init__(self, response):
        self._response = response

    def with_structured_output(self, _schema, method="function_calling"):
        assert method == "function_calling"
        return FakeStructuredLLM(self._response)


def test_load_memory_node_reads_profile_repository_first():
    store = FakeStore()
    repository = FakeProfileRepository(preferences=["Rock", "Jazz"])

    state = {"customer_id": "10", "messages": []}
    result = load_memory_node(state, config={}, store=store, profile_repository=repository)

    assert result["loaded_memory"] == "Music Preferences: Rock, Jazz"


def test_load_memory_node_falls_back_to_store_on_repository_failure():
    store = FakeStore()
    store.put(("memory_profile", "10"), "user_memory", {"memory": UserProfile(customer_id="10", music_preferences=["Blues"])})
    repository = FakeProfileRepository(fail_read=True)

    state = {"customer_id": "10", "messages": []}
    result = load_memory_node(state, config={}, store=store, profile_repository=repository)

    assert result["loaded_memory"] == "Music Preferences: Blues"


def test_load_memory_node_falls_back_to_store_on_missing_repository_profile():
    store = FakeStore()
    store.put(("memory_profile", "10"), "user_memory", {"memory": UserProfile(customer_id="10", music_preferences=["Blues"])})
    repository = FakeProfileRepository(preferences=None)

    state = {"customer_id": "10", "messages": []}
    result = load_memory_node(state, config={}, store=store, profile_repository=repository)

    assert result["loaded_memory"] == "Music Preferences: Blues"


def test_create_memory_node_writes_normalized_preferences_to_repository_and_store():
    updated_profile = UserProfile(
        customer_id="10",
        music_preferences=[" Rock ", "rock", "Jazz", ""],
    )
    llm = FakeLLM(updated_profile)
    repository = FakeProfileRepository()
    store = FakeStore()
    store.put(("memory_profile", "10"), "user_memory", {"memory": UserProfile(customer_id="10", music_preferences=["Pop"])})

    node = create_memory_node(llm, profile_repository=repository)
    state = {"customer_id": "10", "messages": ["hello"]}
    result = node(state, config={}, store=store)

    assert result == {}
    assert repository.writes == [("10", ["Rock", "Jazz"])]
    stored = store.get(("memory_profile", "10"), "user_memory").value
    assert stored["memory"].music_preferences == ["Rock", "Jazz"]


def test_create_memory_node_survives_repository_write_failure():
    updated_profile = UserProfile(customer_id="10", music_preferences=["Metal"])
    llm = FakeLLM(updated_profile)
    repository = FakeProfileRepository(fail_write=True)
    store = FakeStore()

    node = create_memory_node(llm, profile_repository=repository)
    state = {"customer_id": "10", "messages": ["hello"]}
    node(state, config={}, store=store)

    stored = store.get(("memory_profile", "10"), "user_memory").value
    assert stored["memory"].music_preferences == ["Metal"]


def test_create_memory_node_syncs_store_from_repository_after_write():
    updated_profile = UserProfile(customer_id="10", music_preferences=["Rock"])
    llm = FakeLLM(updated_profile)
    repository = FakeProfileRepository(get_after_write_preferences=["Pop", "Rock"])
    store = FakeStore()

    node = create_memory_node(llm, profile_repository=repository)
    state = {"customer_id": "10", "messages": ["hello"]}
    node(state, config={}, store=store)

    stored = store.get(("memory_profile", "10"), "user_memory").value
    assert stored["memory"].music_preferences == ["Pop", "Rock"]
