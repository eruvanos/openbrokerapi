Changelog
=========

**unreleased**
  - The README is written in Markdown, because PyPI currently shows reStructuredText descriptions as plain text

**4.9.0**
  - Deprovision and unbind no longer reject a `plan_id` that is not (or no longer) in the catalog
  - `ErrInvalidParameters` returns 400 on all endpoints (previously 500 on bind, unbind and deprovision)
  - `ErrPlanQuotaExceeded`, `ErrServiceQuotaExceeded` and `ErrInstanceLimitMet` return 422 (previously 500)
  - **Behaviour change:** `ErrPlanChangeNotSupported` returns 422 instead of 400, as required by the spec
    (it still subclasses `ErrInvalidParameters`)
  - Binding `last_operation`: `ErrBindingDoesNotExist` returns 410, new `ErrBindingNotFound` returns 404
    (previously 500)
  - Router (`serve_multiple`): fix `last_operation` always failing, route `last_binding_operation`,
    `get_instance` and `get_binding`, and pass `async_allowed` through to bind/unbind
    (**behaviour change:** sub-brokers previously always received `async_allowed=False`)
  - Instance `last_operation`: new `ErrInstanceNotFound` returns 404;
    **behaviour change:** the 410 body for `ErrInstanceDoesNotExist` is now `{}` instead of
    `{"state": "succeeded", "description": ""}`
  - Add `MaintenanceInfo` model; `ProvisionDetails`, `UpdateDetails` and `PreviousValues` expose the request's
    `maintenance_info` (`None` if not sent)
  - New `ErrMaintenanceInfoConflict` returns 422 with error code `MaintenanceInfoConflict`
  - Add `ServiceInstanceMetadata` (`labels`, `attributes`); provision, update and get-instance responses include
    `metadata` when set, and get-instance also includes `maintenance_info`
  - `instance_usable` and `update_repeatable` can be set on `LastOperation`, and as keyword arguments on
    `ServiceException` and the subclasses that can describe a failed update or deprovision (`ErrInvalidParameters`,
    `ErrPlanChangeNotSupported`, `ErrBadRequest`, `ErrAsyncRequired`, `ErrConcurrentInstanceAccess`,
    `ErrPlanQuotaExceeded`, `ErrServiceQuotaExceeded`, `ErrMaintenanceInfoConflict`); error bodies only include
    them for update (both) and deprovision (`instance_usable`)
  - Echo the `X-Broker-API-Request-Identity` header on all broker API responses when the platform sends it
  - A non-numeric `X-Broker-API-Version` header returns 400 instead of 500
  - `serve_multiple` uses the optional `service_id` query hint of fetch instance/binding to pick the broker directly
  - Explicit catalog parameters: `Service.allow_context_updates` and `ServicePlan.plan_updateable`,
    `maximum_polling_duration` and `maintenance_info` (previously only via `**kwargs`)
  - `ErrInstanceNotFound`/`ErrBindingNotFound` subclass `ErrInstanceDoesNotExist`/`ErrBindingDoesNotExist`:
    404 on get instance/binding and 410 on deprovision/unbind (previously 500), and `serve_multiple` treats them
    as "not mine" when searching sub-brokers
  - `serve_multiple`: an unknown `service_id` on provision, update, bind, unbind or deprovision returns 400
    (previously 500)
  - A request `maintenance_info` without `version` is accepted (`version` is `None`) instead of returning 400
  - Empty `description` (and `error`) strings are left out of `last_operation` and error responses
    (OSB 2.13/2.14 require non-empty strings if present)
  - Log a warning when a broker returns an asynchronous result although the request lacked
    `accepts_incomplete=true` (the spec requires `422 AsyncRequired`)
  - Security: debug logs no longer contain credentials or request bodies; the values of the `Authorization`,
    `Proxy-Authorization` and `Cookie` headers are redacted and only the body size is logged
  - Security: basic authentication compares credentials in constant time, and `BrokerCredentials` with a `None`
    username or password never match
  - Security: debug logging no longer reads the request body, which buffered it before authentication (the body
    size is still logged as part of the `Content-Length` header)
  - Security: `serve_multiple` escapes control characters when logging an unknown `service_id`

**4.8.0**
  - Drop support for EOL Python 3.8, 3.9 and 3.10 (requires Python 3.11+)
  - Add support for Python 3.14
  - Update dependencies
  - Replace black with ruff format

**4.7.3**
  - API `bind`` and `unbind`` methods with `AsyncRequired` error handling
  - Update dependencies
  - Migrate project setup to `uv`

**4.7.2**
  - Lost to ci/cd

**4.7.1**
  - Update depenendcies
  - Read settings values during check, instead of import time
    Use `import openbrokerapi.settings; openbrokerapi.settings.DISABLE_SPACE_ORG_GUID_CHECK = True`
    to disable the check for space_guid and organization_guid, or use the environment variable
    `DISABLE_SPACE_ORG_GUID_CHECK=True`

**4.7.0**
  - Update to latest dependencies (incl Flask >=3)


**4.6.0**
  - Update dependencies

    - Removing types-urllib3 (1.26.25.14)
    - Updating charset-normalizer (3.2.0 -> 3.3.0)
    - Updating urllib3 (2.0.4 -> 2.0.6)
    - Updating zipp (3.16.2 -> 3.17.0)
    - Updating packaging (23.1 -> 23.2)
    - Updating blinker (1.6.2 -> 1.6.3)
    - Updating filelock (3.12.2 -> 3.12.4)
    - Updating platformdirs (3.10.0 -> 3.11.0)
    - Updating setuptools (68.1.2 -> 68.2.2)
    - Updating werkzeug (2.3.7 -> 3.0.0)
    - Updating identify (2.5.27 -> 2.5.30)
    - Updating pluggy (1.2.0 -> 1.3.0)
    - Updating typing-extensions (4.7.1 -> 4.8.0)
    - Updating virtualenv (20.24.3 -> 20.24.5)
    - Updating black (23.7.0 -> 23.9.1)
    - Updating mypy (1.5.1 -> 1.6.0)
    - Updating pre-commit (3.3.3 -> 3.5.0)
    - Updating pytest (7.4.0 -> 7.4.2)
    - Updating types-requests (2.31.0.2 -> 2.31.0.9)


**4.5.8**
  - Update dependencies (Werkzeug=2.3.7, Flask=2.3.3, ...)

**4.5.7**
  - minor improvements

**4.5.6**
  - Improve documentation for Authenticator and rename to BrokerAuthenticator. Keep old names for now.

**4.5.5**
  - Update Flask to 2.3.2: [CVE-2023-30861](https://github.com/advisories/GHSA-m2qf-hxjv-5gpq)
  - Update pytest from 7.2.1 to 7.3.1
  - Use trusted provider flow to publish to pypi

> Releases 4.5.1-4 were used to test the new GitHub workflow and are only pushed to Test-PYPI

**4.5**
  - Drop Python 3.7 support
  - Update dependencies

**v4.4**
  - Provide an option to provide a custom authentication implementing `openbrokerapi.auth.Authenticator`

**v4.3.1**
  - Pass error messages of `ErrBadRequest` to inform the platform about the issue details


**v4.3**
  - Fix [issue 211](https://github.com/eruvanos/openbrokerapi/issues/211) use keyword arguments to call broker functions from api

**v4.2**
  - ErrConcurrentInstanceAccess exception on an instance update, an instance deprovision, a binding or unbinding must return 422 not 500.
  - ErrPlanChangeNotSupported exception must return 400 not 500.
  - last_operation and last_binding_operation forward service and plan identifiers when provided

  - Update dependencies
  - Drop Python 3.6 support
  - Migrate to Poetry

**v4.1**
  - Drop Python 3.5 support
  - Fix ´bind´ in multi broker setup (#117); thx @vaxvms
  - Removing requirement to have a space_guid and an organization_guid (#116); thx @rajahaidar
  - Improve documentation; thx @vaxvms
  - Fix collections.abc deprecation; thx @tammersaleh

**v4.0.2**
  - Introduce new error to return BadRequest
  - Add **kwargs to catalog classes

**v4.0.1**
  - Add gunicorn installation

**v4.0**
  - Extract routing mechanism into a `Router` class
  - Clean `ServiceBroker` interface
  - `gevent` is now optional and can be installed by `pip install openbrokerapi[gevent]`
  - Added endpoint to get last binding operation
  - Introduce `**kwargs` into some signatures to improve backwards compatibility in the future
  - Fixed responses with status 412 don't contain body (https://github.com/pallets/werkzeug/issues/1231)
  - `ServiceBroker` provides methods to fetch instance and binding
  - Provision does not require `organization_guid` and `space_guid` parameters, if they are available in the context object

**Incompatibility**
  - Changed parameter order in `UnbindDetails`, `DeprovisionDetails`
  - Changed parameter name of `ServiceBroker.provision`
  - Removed deprecated `ServicePlanMetaData` (use `ServicePlanMetadata`)
  - Unbind now returns `UnbindSpec`
  - `ServiceBroker.bind` and `ServiceBroker.unbind` now receive `async_allowed` flag

        **Why breaking changes?**

        To catch up with the newest features of the OpenServiceBroker API some breaking changes were neccessary.
        While I was working on the new version I realised that there are a few things I really wanted to fix, which is at the end the reason, for some changes that may not be necessary but nice to have.

**v3.2**
  - Add shareable to ServiceMetaData
  - 501 to unimplemented broker actions  #41
  - Fixed: AttributeError in broker without creds #43
  - Add `ErrInvalidParameters` to respond with `400` for malformed or missing mandatory data #49
  - Support for custom Metadata fields. #47

**v3.1.x**
  - Fix typos
  - Add checks for Content-Type
  - Use `gevent` instead of `app.run`
  - Originating-Identity available (thx to #10 redorff)
  - Context dict available (thx to #10 redorff)
  - Support multiple credentials (thx to #10 redorff)
  - Service update can return dashboard_url
  - Return 400 also when body not parsable
  - Improve docs

**v2.0.0**
  - Refactor API

**v1.0.0**
  - permit to run a broker without authentication
  - Support multiple services with one broker

**v0.5.0**
  - error handling fixed for ServiceExceptions
  - support 200-OK as provision and bind responses `[issue #1]`_

    - instead of 'is_async' flag an enumeration is used

.. _[issue #1]: https://github.com/eruvanos/openbrokerapi/issues/1

**v0.4.1**
  - support Python 3.5+

**v0.4.0**
  - remove unused response classes
  - ProvisionedServiceSpec: do not require optional fields
  - DeprovisionServiceSpec: do not require optional fields
  - LastOperation: do not require optional fields
  - update to openbrokerapi 2.13 (minimal required)
  - correct some required vs non required fields

**v0.3.1**
  - fix api.serve

**v0.3**
  - use LastOperationResponse for last\_operation response
  - fix: catalog response was not convertible to json
  - fix: not required fields were still in catalog response
  - add missing tests for catalog endpoint
  - support for VolumeMounts is tested

**v0.2**
  - improve testing
  - fix: Bind and update getting dict instead of expected objects
  - support async for provision, update and deprovision
  - Handle unexpected exception with global error\_handler (responding
    with 500)
  - get\_blueprint() now expects a logger
  - add log\_utils with basic\_config()

**v0.1**
    -  initial version
    -  supported operations
    -  provision
    -  update
    -  bind
    -  unbind
    -  deprovision
