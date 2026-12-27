import http
import inspect
import logging
import unittest
from unittest.mock import Mock

from flask import Flask

from openbrokerapi import errors
from openbrokerapi.api import get_blueprint
from openbrokerapi.catalog import ServicePlan
from openbrokerapi.router import Router
from openbrokerapi.service_broker import (
    Binding,
    BindState,
    DeprovisionDetails,
    DeprovisionServiceSpec,
    LastOperation,
    OperationState,
    ProvisionedServiceSpec,
    ProvisionState,
    Service,
    UnbindDetails,
    UnbindSpec,
    UpdateServiceSpec,
)
from tests import BrokerTestCase

# 2.13 is the oldest supported version; behaviour must be valid there and in 2.17
VERSIONS = ["2.13", "2.17"]
BODY = {"service_id": "service-guid-here", "plan_id": "plan-guid-here"}
PROVISION_BODY = {**BODY, "organization_guid": "org-guid-here", "space_guid": "space-guid-here"}
QUERY = "service_id=service-guid-here&plan_id=plan-guid-here"
INSTANCE = "/v2/service_instances/i1"
BINDING = INSTANCE + "/service_bindings/b1"


# errors that can describe a failed update or deprovision, so the usability flags can reach the error body
FLAG_ERRORS = {
    errors.ServiceException,
    errors.ErrInvalidParameters,
    errors.ErrPlanChangeNotSupported,
    errors.ErrBadRequest,
    errors.ErrAsyncRequired,
    errors.ErrConcurrentInstanceAccess,
    errors.ErrPlanQuotaExceeded,
    errors.ErrServiceQuotaExceeded,
    errors.ErrMaintenanceInfoConflict,
}


class ErrorKwargsTest(unittest.TestCase):
    def test_only_errors_that_can_reach_update_or_deprovision_accept_usability_flags(self):
        for name, cls in inspect.getmembers(errors, inspect.isclass):
            if not issubclass(cls, errors.ServiceException):
                continue
            args = ("msg",) if cls is errors.ErrInvalidParameters else ()
            with self.subTest(name):
                if cls in FLAG_ERRORS:
                    e = cls(*args, instance_usable=False, update_repeatable=False)
                    self.assertFalse(e.instance_usable)
                    self.assertFalse(e.update_repeatable)
                else:
                    # the flags could never be sent; fail loudly instead of dropping them
                    with self.assertRaises(TypeError):
                        cls(*args, instance_usable=False)
                    self.assertIsNone(cls(*args).instance_usable)
                if cls is not errors.ServiceException:
                    self.assertTrue(str(cls(*args)))

    def test_not_found_errors_are_does_not_exist_errors(self):
        self.assertIsInstance(errors.ErrInstanceNotFound(), errors.ErrInstanceDoesNotExist)
        self.assertIsInstance(errors.ErrBindingNotFound(), errors.ErrBindingDoesNotExist)
        self.assertEqual("Instance not found", str(errors.ErrInstanceNotFound()))
        self.assertEqual("Binding not found", str(errors.ErrBindingNotFound()))


class SpecCompatTest(BrokerTestCase):
    def setUp(self):
        self.broker.catalog.return_value = [
            Service(
                id="service-guid-here",
                name="",
                description="",
                bindable=True,
                plans=[ServicePlan("plan-guid-here", name="", description="")],
            )
        ]

    def headers(self, version):
        return {"Authorization": self.auth_header, "X-Broker-Api-Version": version}

    def test_flags_on_subclass_without_message_reach_update_error_body(self):
        self.broker.update.side_effect = errors.ErrMaintenanceInfoConflict(update_repeatable=False)
        r = self.client.patch(INSTANCE, json=BODY, headers=self.headers("2.17"))
        self.assertEqual(http.HTTPStatus.UNPROCESSABLE_ENTITY, r.status_code)
        self.assertEqual("MaintenanceInfoConflict", r.json["error"])
        self.assertIs(False, r.json["update_repeatable"])

    def test_not_found_errors_outside_last_operation(self):
        for version in VERSIONS:
            with self.subTest(version):
                self.broker.get_instance.side_effect = errors.ErrInstanceNotFound()
                self.broker.get_binding.side_effect = errors.ErrBindingNotFound()
                self.broker.deprovision.side_effect = errors.ErrInstanceNotFound()
                self.broker.unbind.side_effect = errors.ErrBindingNotFound()
                h = self.headers(version)
                self.assertEqual(http.HTTPStatus.NOT_FOUND, self.client.get(INSTANCE, headers=h).status_code)
                self.assertEqual(http.HTTPStatus.NOT_FOUND, self.client.get(BINDING, headers=h).status_code)
                self.assertEqual(http.HTTPStatus.GONE, self.client.delete(f"{INSTANCE}?{QUERY}", headers=h).status_code)
                self.assertEqual(http.HTTPStatus.GONE, self.client.delete(f"{BINDING}?{QUERY}", headers=h).status_code)

    def test_last_operation_still_distinguishes_not_found_and_gone(self):
        h = self.headers("2.17")
        for broker_method, url in (
            (self.broker.last_operation, INSTANCE + "/last_operation"),
            (self.broker.last_binding_operation, BINDING + "/last_operation"),
        ):
            not_found, gone = (
                (errors.ErrInstanceNotFound, errors.ErrInstanceDoesNotExist)
                if broker_method is self.broker.last_operation
                else (errors.ErrBindingNotFound, errors.ErrBindingDoesNotExist)
            )
            with self.subTest(url):
                broker_method.side_effect = not_found()
                self.assertEqual(http.HTTPStatus.NOT_FOUND, self.client.get(url, headers=h).status_code)
                broker_method.side_effect = gone()
                self.assertEqual(http.HTTPStatus.GONE, self.client.get(url, headers=h).status_code)

    def test_maintenance_info_without_version_is_accepted(self):
        self.broker.provision.return_value = ProvisionedServiceSpec()
        r = self.client.put(INSTANCE, json={**PROVISION_BODY, "maintenance_info": {}}, headers=self.headers("2.17"))
        self.assertEqual(http.HTTPStatus.CREATED, r.status_code)
        self.assertIsNone(self.broker.provision.call_args[1]["details"].maintenance_info.version)

        self.broker.update.return_value = UpdateServiceSpec(is_async=False)
        r = self.client.patch(
            INSTANCE,
            json={**BODY, "previous_values": {"maintenance_info": {"description": "x"}}},
            headers=self.headers("2.17"),
        )
        self.assertEqual(http.HTTPStatus.OK, r.status_code)
        previous = self.broker.update.call_args[1]["details"].previous_values.maintenance_info
        self.assertIsNone(previous.version)
        self.assertEqual("x", previous.description)

    def test_empty_last_operation_description_is_omitted(self):
        # 2.13/2.14: "If present, MUST be a non-empty string"
        for version in VERSIONS:
            with self.subTest(version):
                self.broker.last_operation.side_effect = None
                self.broker.last_operation.return_value = LastOperation(OperationState.IN_PROGRESS, "")
                r = self.client.get(INSTANCE + "/last_operation", headers=self.headers(version))
                self.assertEqual({"state": "in progress"}, r.json)

    def test_empty_error_description_is_omitted(self):
        self.broker.update.side_effect = errors.ErrInvalidParameters("")
        r = self.client.patch(INSTANCE, json=BODY, headers=self.headers("2.17"))
        self.assertEqual(http.HTTPStatus.BAD_REQUEST, r.status_code)
        self.assertEqual({"error": "InvalidParameters"}, r.json)

    def test_async_result_without_accepts_incomplete_logs_warning(self):
        self.broker.provision.return_value = ProvisionedServiceSpec(ProvisionState.IS_ASYNC, operation="op")
        self.broker.update.return_value = UpdateServiceSpec(is_async=True, operation="op")
        self.broker.bind.return_value = Binding(BindState.IS_ASYNC, operation="op")
        self.broker.unbind.return_value = UnbindSpec(is_async=True, operation="op")
        self.broker.deprovision.return_value = DeprovisionServiceSpec(is_async=True, operation="op")
        h = self.headers("2.17")
        calls = {
            "Provision": lambda q: self.client.put(f"{INSTANCE}?{q}", json=PROVISION_BODY, headers=h),
            "Update": lambda q: self.client.patch(f"{INSTANCE}?{q}", json=BODY, headers=h),
            "Bind": lambda q: self.client.put(f"{BINDING}?{q}", json=BODY, headers=h),
            "Unbind": lambda q: self.client.delete(f"{BINDING}?{QUERY}&{q}", headers=h),
            "Deprovision": lambda q: self.client.delete(f"{INSTANCE}?{QUERY}&{q}", headers=h),
        }
        for name, call in calls.items():
            with self.subTest(name):
                with self.assertLogs(level="WARNING") as logs:
                    self.assertEqual(http.HTTPStatus.ACCEPTED, call("accepts_incomplete=false").status_code)
                self.assertTrue(any(name in line and "accepts_incomplete" in line for line in logs.output))

                with self.assertNoLogs(level="WARNING"):
                    self.assertEqual(http.HTTPStatus.ACCEPTED, call("accepts_incomplete=true").status_code)


class RouterSpecCompatTest(unittest.TestCase):
    def setUp(self):
        self.b1 = Mock()
        self.b1.catalog.return_value = [
            Service(id="s1", name="s1", description="s1", bindable=True, plans=[ServicePlan("p1", "", "")])
        ]
        self.b2 = Mock()
        self.b2.catalog.return_value = [
            Service(id="s2", name="s2", description="s2", bindable=True, plans=[ServicePlan("p2", "", "")])
        ]
        self.router = Router(self.b1, self.b2)

    def test_unknown_service_id_is_bad_request(self):
        with self.assertRaises(errors.ErrBadRequest):
            self.router.deprovision("i1", DeprovisionDetails("gone", "gone"), False)
        with self.assertRaises(errors.ErrBadRequest):
            self.router.unbind("i1", "b1", UnbindDetails("gone", "gone"), False)

    def test_unknown_service_id_returns_400_through_api(self):
        app = Flask(__name__)
        app.register_blueprint(get_blueprint(self.router, None, logging.getLogger("test")))
        client = app.test_client()
        h = {"X-Broker-Api-Version": "2.17"}
        for url in (INSTANCE, BINDING):
            with self.subTest(url):
                r = client.delete(f"{url}?service_id=gone&plan_id=gone", headers=h)
                self.assertEqual(http.HTTPStatus.BAD_REQUEST, r.status_code)
                self.assertEqual("Service gone not found", r.json["description"])

    def test_find_resource_treats_not_found_as_not_mine(self):
        self.b1.get_instance.side_effect = errors.ErrInstanceNotFound()
        self.b2.get_instance.return_value = "instance"
        self.assertEqual("instance", self.router.get_instance("i1"))

        self.b1.get_binding.side_effect = errors.ErrBindingNotFound()
        self.b2.get_binding.return_value = "binding"
        self.assertEqual("binding", self.router.get_binding("i1", "b1"))


if __name__ == "__main__":
    unittest.main()
