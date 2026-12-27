import base64
import io
import json
import logging
from unittest import TestCase
from uuid import uuid4

from flask import Flask
from flask.testing import FlaskClient

from openbrokerapi.api import get_blueprint
from openbrokerapi.auth import BrokerAuthenticator, BrokerCredentials
from tests.test_serve import InMemBroker


class _CustomBrokerAuthenticator(BrokerAuthenticator):
    last_token = None

    def authenticate(self):
        from flask import request

        self.last_token = request.headers["Authorization"]

        return "Hit test", 401


class AuthenticationTest(TestCase):
    def test_custom_authentication(self):
        app = Flask(__name__)

        authenticator = _CustomBrokerAuthenticator()
        auth_token = str(uuid4())

        app.register_blueprint(
            get_blueprint(
                service_broker=InMemBroker(),
                broker_credentials=None,
                logger=logging.getLogger(__name__),
                authenticator=authenticator,
            )
        )

        with app.test_client() as client:
            client: FlaskClient
            res = client.get(
                "/v2/catalog",
                headers={"X-Broker-Api-Version": "2.13", "Authorization": auth_token},
            )
            self.assertEqual(401, res.status_code)

        self.assertEqual(auth_token, authenticator.last_token)


def _basic(username: str, password: str) -> str:
    return "Basic " + base64.b64encode(f"{username}:{password}".encode("utf-8")).decode("ascii")


def _client(*credentials: BrokerCredentials) -> FlaskClient:
    app = Flask(__name__)
    app.register_blueprint(get_blueprint(InMemBroker(), list(credentials), logging.getLogger(__name__)))
    return app.test_client()


class BasicAuthenticationTest(TestCase):
    def _catalog_status(self, client: FlaskClient, authorization=None) -> int:
        headers = {"X-Broker-Api-Version": "2.13"}
        if authorization is not None:
            headers["Authorization"] = authorization
        return client.get("/v2/catalog", headers=headers).status_code

    def test_every_configured_credential_is_accepted(self):
        client = _client(BrokerCredentials("admin", "s3cret"), BrokerCredentials("jürgen", "pässwörd"))

        for username, password in (("admin", "s3cret"), ("jürgen", "pässwörd")):
            with self.subTest(username=username):
                self.assertEqual(200, self._catalog_status(client, _basic(username, password)))

    def test_anything_else_is_rejected(self):
        client = _client(BrokerCredentials("admin", "s3cret"), BrokerCredentials("jürgen", "pässwörd"))

        for name, authorization in {
            "no header": None,
            "wrong password": _basic("admin", "wrong"),
            "non-ASCII password": _basic("admin", "s3crét"),
            "password prefix": _basic("admin", "s3cre"),
            "empty password": _basic("admin", ""),
            "wrong username": _basic("root", "s3cret"),
            "mixed credentials": _basic("admin", "pässwörd"),
            "bearer": "Bearer s3cret",
            "digest": 'Digest username="admin", realm="x", nonce="x", uri="/v2/catalog", response="x"',
            "malformed basic": "Basic !",
        }.items():
            with self.subTest(name):
                self.assertEqual(401, self._catalog_status(client, authorization))

    def test_unset_credentials_never_match(self):
        client = _client(BrokerCredentials(None, None))

        for name, authorization in {"bearer": "Bearer token", "empty basic": _basic("", "")}.items():
            with self.subTest(name):
                self.assertEqual(401, self._catalog_status(client, authorization))


class RequestLoggingTest(TestCase):
    def test_debug_log_contains_no_secrets(self):
        client = _client(BrokerCredentials("admin", "s3cret"))
        authorization = _basic("admin", "s3cret")
        body = json.dumps({"parameters": {"db_password": "body-secret"}})

        with self.assertLogs("openbrokerapi.request_filter", level="DEBUG") as logs:
            client.put(
                "/v2/service_instances/abc",
                data=body,
                headers={
                    "X-Broker-Api-Version": "2.13",
                    "Authorization": authorization,
                    "Proxy-Authorization": "Basic proxy-secret",
                    "Cookie": "session=cookie-secret",
                    "Content-Type": "application/json",
                },
            )

        output = "\n".join(logs.output)
        for secret in (authorization.split()[1], "proxy-secret", "cookie-secret", "body-secret"):
            with self.subTest(secret):
                self.assertNotIn(secret, output)
        self.assertIn("Authorization:<redacted>", output)
        self.assertIn("X-Broker-Api-Version:2.13", output)
        self.assertIn(f"Content-Length:{len(body)}", output)

    def test_unauthenticated_request_body_is_not_read(self):
        client = _client(BrokerCredentials("admin", "s3cret"))
        stream = io.BytesIO(b'{"parameters": {}}')

        response = client.put(
            "/v2/service_instances/abc",
            input_stream=stream,
            content_length=len(stream.getvalue()),
            content_type="application/json",
            headers={"X-Broker-Api-Version": "2.13"},
        )

        self.assertEqual(401, response.status_code)
        self.assertEqual(0, stream.tell())
