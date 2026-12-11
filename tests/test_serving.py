import pytest

from spark_lab import serving


def reply_payload(text="done", prompt_tokens=10, completion_tokens=5):
    return {
        "choices": [{"message": {"content": text}, "finish_reason": "stop"}],
        "usage": {
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": prompt_tokens + completion_tokens,
        },
    }


def test_parse_reply_reads_first_choice_text():
    reply = serving.parse_reply(reply_payload("  hello  "), seconds=1.5)
    assert reply.text == "hello"
    assert reply.stop_reason == "stop"
    assert reply.seconds == 1.5
    assert reply.usage["total_tokens"] == 15


def test_cost_usd_applies_per_endpoint_rates():
    usage = {"prompt_tokens": 1_000_000, "completion_tokens": 500_000}
    hosted = serving.cost_usd(usage, input_rate=0.50, output_rate=2.00)
    assert hosted == 0.50 + 1.00
    selfhost = serving.cost_usd(usage, input_rate=0.0, output_rate=0.0)
    assert selfhost == 0.0


def test_retryable_status_is_limited_to_transient_failures():
    assert serving.retryable_status(429)
    assert serving.retryable_status(503)
    assert not serving.retryable_status(400)
    assert not serving.retryable_status(401)
    assert not serving.retryable_status(None)


def test_invoke_posts_request_shape_through_runner():
    calls = []

    def runner(request, *, endpoint, api_key, timeout_s):
        calls.append((request, endpoint, api_key, timeout_s))
        return 200, reply_payload()

    reply = serving.invoke(
        [{"role": "user", "content": "hello friend"}],
        endpoint="http://node:8000/v1",
        model="muse-spark-open",
        runner=runner,
    )
    request, endpoint, api_key, timeout_s = calls[0]
    assert endpoint == "http://node:8000/v1"
    assert request["model"] == "muse-spark-open"
    assert request["messages"] == [{"role": "user", "content": "hello friend"}]
    assert request["max_tokens"] == 1024
    assert api_key is None
    assert reply.text == "done"


def test_invoke_retries_transient_status_then_returns():
    attempts = []

    def runner(request, **kwargs):
        attempts.append(request)
        if len(attempts) < 3:
            return 503, {"error": "overloaded"}
        return 200, reply_payload("recovered")

    reply = serving.invoke(
        [{"role": "user", "content": "hi"}],
        max_attempts=3,
        backoff_s=0.0,
        sleep=lambda _: None,
        runner=runner,
    )
    assert reply.text == "recovered"
    assert len(attempts) == 3


def test_invoke_raises_without_retry_on_auth_error():
    def runner(request, **kwargs):
        return 401, {"error": "bad key"}

    try:
        serving.invoke([{"role": "user", "content": "hi"}], sleep=lambda _: None, runner=runner)
    except serving.SparkError as exc:
        assert exc.status == 401
        assert exc.retryable is False
    else:  # pragma: no cover
        raise AssertionError("expected SparkError")


def test_invoke_raises_retryable_after_budget():
    def runner(request, **kwargs):
        return 503, {"error": "down"}

    try:
        serving.invoke(
            [{"role": "user", "content": "hi"}],
            max_attempts=2,
            backoff_s=0.0,
            sleep=lambda _: None,
            runner=runner,
        )
    except serving.SparkError as exc:
        assert exc.retryable is True
    else:  # pragma: no cover
        raise AssertionError("expected SparkError")


def test_resolve_endpoint_defaults_to_local_v1():
    assert serving.resolve_endpoint() == serving.DEFAULT_ENDPOINT
    assert serving.resolve_model() == serving.DEFAULT_MODEL


def test_cost_usd_unknown_tokens_stay_none():
    assert serving.cost_usd({}, input_rate=0.50, output_rate=2.00) is None
    assert serving.cost_usd({"prompt_tokens": 5}, input_rate=0.50, output_rate=2.00) is None


def test_null_usage_object_stays_null_everywhere():
    reply = serving.parse_reply({"choices": [{"message": None}], "usage": None})
    assert reply.usage == {}
    row = serving.Reply(text="x", usage=None, stop_reason="stop", seconds=0.0)
    metered = serving.metered_row(row)
    assert metered["input_tokens"] is None
    assert metered["wall_s"] is None
    assert serving.cost_usd(None, input_rate=1.0, output_rate=1.0) is None


def test_local_cost_usd_from_wall_time():
    assert serving.local_cost_usd(360.0, gpu_hourly_usd=1.0) == pytest.approx(0.1)


def test_metered_row_nulls_not_zeros():
    reply = serving.parse_reply({"model": "m", "usage": {}}, seconds=1.0)
    row = serving.metered_row(reply)
    assert row["model"] == "m"
    assert row["input_tokens"] is None
    assert row["output_tokens"] is None
    assert row["tokens_per_second"] is None
    assert row["startup_s"] is None
    assert row["gpu_memory_gb"] is None
    assert row["cost_usd"] is None
    assert row["context_sha256"] is None
