import pickle

import pytest
import requests
import responses

from mollie.api.client import Client
from mollie.api.error import NotFoundError, ResponseError


def test_pickle_response_error():
    error = ResponseError(
        {"detail": "some-detail", "status": "test-status", "field": "test-field"},
        idempotency_key="test-idempotency-key",
    )
    pickled = pickle.dumps(error)
    unpickled = pickle.loads(pickled)

    assert isinstance(unpickled, ResponseError)
    assert str(unpickled) == "some-detail"
    assert unpickled.status == "test-status"
    assert unpickled.field == "test-field"
    assert unpickled.idempotency_key == "test-idempotency-key"
    assert unpickled.response is None


@responses.activate
def test_response_error_exposes_http_response_headers():
    client = Client()
    client.set_api_key("test_test")
    responses.add(
        responses.POST,
        "https://api.mollie.com/v2/payments",
        json={"status": 429, "title": "Too Many Requests", "detail": "You have sent too many requests."},
        status=429,
        content_type="application/hal+json",
        headers={"Retry-After": "5"},
    )

    with pytest.raises(ResponseError) as excinfo:
        client.payments.create(
            data={
                "amount": {"value": "100.00", "currency": "EUR"},
                "description": "Order #99",
                "redirectUrl": "https://www.example.org/payment/completed",
            }
        )

    exc = excinfo.value
    assert exc.status == 429
    assert exc.response is not None
    assert exc.response.status_code == 429
    assert exc.response.headers["Retry-After"] == "5"


def test_response_error_factory_forwards_response_to_subclasses():
    http_response = requests.Response()
    http_response.status_code = 404
    http_response.headers["X-Request-Id"] = "req_123"

    err = ResponseError.factory(
        {"status": 404, "detail": "Not found"},
        idempotency_key="idem_1",
        response=http_response,
    )

    assert isinstance(err, NotFoundError)
    assert err.response is http_response
    assert err.response.headers["X-Request-Id"] == "req_123"
