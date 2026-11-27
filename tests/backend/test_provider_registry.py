import threading

import pytest

from llm.provider_registry import (
    ProviderDescriptor,
    ProviderRegistry,
    UnknownProviderError,
)


def _make_factories(calls: list) -> dict:
    gemini = ProviderDescriptor(name="gemini", label="Gemini")
    perplexity = ProviderDescriptor(name="perplexity", label="Perplexity")

    def gemini_factory(temperature: float):
        calls.append(("gemini", temperature))
        return ("gemini-instance", temperature)

    def perplexity_factory(temperature: float):
        calls.append(("perplexity", temperature))
        return ("perplexity-instance", temperature)

    return {
        "perplexity": (perplexity, perplexity_factory),
        "gemini": (gemini, gemini_factory),
    }


def test_resolve_calls_factory_with_temperature():
    calls = []
    registry = ProviderRegistry(_make_factories(calls))

    instance = registry.resolve("gemini", 0.7)

    assert calls == [("gemini", 0.7)]
    assert instance == ("gemini-instance", 0.7)


def test_resolve_caches_per_name_and_temperature():
    calls = []
    registry = ProviderRegistry(_make_factories(calls))

    first = registry.resolve("gemini", 0.2)
    second = registry.resolve("gemini", 0.2)
    warmer = registry.resolve("gemini", 0.7)
    other = registry.resolve("perplexity", 0.2)

    assert first is second
    assert first is not warmer
    assert other == ("perplexity-instance", 0.2)
    assert calls == [("gemini", 0.2), ("gemini", 0.7), ("perplexity", 0.2)]


def test_resolve_unknown_name_lists_valid_names():
    registry = ProviderRegistry(_make_factories([]))

    with pytest.raises(UnknownProviderError) as excinfo:
        registry.resolve("nope", 0.5)

    message = str(excinfo.value)
    assert "nope" in message
    assert "gemini" in message
    assert "perplexity" in message


def test_descriptors_sorted_by_name():
    registry = ProviderRegistry(_make_factories([]))

    descriptors = registry.descriptors()

    assert descriptors == (
        ProviderDescriptor(name="gemini", label="Gemini"),
        ProviderDescriptor(name="perplexity", label="Perplexity"),
    )


def test_resolve_from_many_threads_creates_instance_once():
    calls = []
    registry = ProviderRegistry(_make_factories(calls))
    barrier = threading.Barrier(8)
    results = []

    def resolve():
        barrier.wait()
        results.append(registry.resolve("gemini", 0.2))

    threads = [threading.Thread(target=resolve) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert calls == [("gemini", 0.2)]
    assert all(result is results[0] for result in results)
