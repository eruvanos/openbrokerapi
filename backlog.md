# Backlog: OSB API v2.17 compliance

Gaps found by checking openbrokerapi 4.8.0 against the
[Open Service Broker API spec v2.17](https://github.com/cloudfoundry/servicebroker/blob/v2.17/spec.md)
(raw: `https://raw.githubusercontent.com/cloudfoundry/servicebroker/v2.17/spec.md`).

Items are ranked by how badly they hurt compatibility with platforms:

- **Tier 1:** a platform following the spec gets a wrong status code or an endpoint that fails. All done.
- **Tier 2:** features added in spec 2.16/2.17 that brokers cannot use today. They are opt-in, so existing integrations keep working.
- **Tier 3:** optional (SHOULD/MAY) items and minor gaps.

## Notes for whoever picks up an item

- The HTTP layer is `openbrokerapi/api.py` (Flask blueprint in `get_blueprint`). Request and response models are in
  `openbrokerapi/service_broker.py` and `openbrokerapi/response.py`, catalog models in `openbrokerapi/catalog.py`, error
  classes in `openbrokerapi/errors.py`, and the multi-broker dispatcher in `openbrokerapi/router.py`.
- Responses are serialized by `helper._to_dict`, which **drops `None` values** but keeps empty strings. New optional
  response fields should default to `None`, so responses stay unchanged for brokers that don't set them.
- Request models take `**kwargs` and ignore it. Any request field the model doesn't name explicitly is **silently
  dropped** before the broker sees it.
- Keep changes backwards compatible: add optional parameters with defaults, and don't reorder or rename existing ones.
  Brokers subclass `ServiceBroker` and build these models positionally.
- Map exceptions to status codes with blueprint-level `errorhandler`s in `get_blueprint` (see the ones for
  `ErrInvalidParameters` → 400 and the quota errors → 422). Flask picks the most specific class, so a subclass handler
  wins over its parent's handler.
- Item numbers are stable. Finished items (#1–#7, #10–#12, #14–#16) were removed, so there are gaps in the numbering.
- Tests live in `tests/`. Each item lists the behaviour a test must cover. Check the result with Flask's test client
  (`app.test_client()`) and the header `X-Broker-API-Version: 2.17`.

---

## Tier 2: missing 2.16/2.17 features

### 8. Binding rotation (`predecessor_binding_id`)

- **Spec:**
  - "Binding Rotation" and "Request (Rotating a Service Binding)": the request body has `predecessor_binding_id*`
    (required). The spec table lists only that field.
  - The plan advertises `binding_rotatable: true` in the catalog. That already serializes today through
    `ServicePlan(**kwargs)`.
- **Where:** `service_broker.BindDetails` drops `predecessor_binding_id` through `**kwargs`. `api.bind()` requires
  `service_id`/`plan_id` (constructor args plus `_check_plan_id`).
- **Fix:**
  - Add `predecessor_binding_id: Optional[str] = None` to `BindDetails`.
  - Decide how to handle a rotation request that has no `service_id`/`plan_id`. The spec table suggests the platform
    may send only `predecessor_binding_id`; check the v2.17 OpenAPI/Swagger files in the spec repo to confirm.
    - If they really can be missing, make both optional when `predecessor_binding_id` is set, and skip `_check_plan_id`.
    - Note that `Router.bind` routes on `details.service_id`, so it would need another lookup strategy.
  - Add `binding_rotatable: Optional[bool] = None` as an explicit parameter of `ServicePlan` (after
    `maintenance_info`). It was left out of #16 so the catalog doesn't advertise rotation before it is supported.
- **Done when:** the broker receives `details.predecessor_binding_id`, and a rotation request that matches the spec is
  accepted.

### 9. Binding `metadata` (`expires_at`, `renew_before`) and `endpoints`

- **Spec:**
  - The Binding response (200/201) and Fetching a Service Binding response add:
    - `metadata`: a BindingMetadata object with `expires_at` and `renew_before`. Both are ISO 8601 strings in the
      pattern `yyyy-mm-ddThh:mm:ss.sZ`, and `renew_before` ≤ `expires_at`.
    - `endpoints`: a list of Endpoint objects, each with `host*`, `ports*` (non-empty list of strings such as `"443"`
      or `"9000-9010"`) and `protocol` (`tcp`|`udp`|`all`, default `tcp`).
- **Where:**
  - `service_broker.Binding` and `GetBindingSpec` (the latter drops unknown kwargs).
  - `response.BindResponse` and `GetBindingResponse`.
  - `api.bind()` and `api.get_binding()`, which copy fields one by one into the response.
- **Fix:**
  - Add `BindingMetadata` and `Endpoint` model classes next to `VolumeMount`.
  - Add optional `metadata` and `endpoints` to the four classes above, and pass them through in `api.py`.
  - Never include them in the 202 response; the spec says binding information MUST NOT be returned with 202.
  - Optionally accept `datetime` values and format them to the required pattern.
- **Done when:** bind (201/200) and get_binding responses contain `metadata` and `endpoints` when the broker sets them,
  and leave them out when it doesn't.

---

## Tier 3: optional (SHOULD/MAY) items and minor gaps

### 13. Support `Retry-After` on `last_operation`

- **Spec:** the instance and binding `last_operation` responses MAY include `Retry-After`. A duration is recommended.
- **Fix:** add an optional `retry_after: Optional[int]` (seconds) to `LastOperation`. When it's set,
  `api.last_operation()` and `api.last_binding_operation()` add the header. It must not appear in the JSON body: either
  pop it before building `LastOperationResponse`, or don't add it to that class.

### 17. Small validation gaps

- `operation` must be at most 10,000 characters (Provision, Bind, Unbind and Deprovision responses). Consider a warning
  or an error when the broker returns a longer one.
- `_check_plan_id` doesn't check that the plan belongs to the given `service_id`. A request with a valid plan of
  service A and `service_id` of service B is accepted. Return 400 when they don't match (provision/update/bind only;
  deprovision and unbind deliberately skip `_check_plan_id`, because the plan may have been removed from the catalog).

### 18. Reject asynchronous results without `accepts_incomplete=true`

- **Spec (all versions 2.13–2.17):** if the request lacks `accepts_incomplete=true` and the broker can only act
  asynchronously, it MUST return `422 AsyncRequired`. 2.13 has no asynchronous bind/unbind at all.
- **Today:** if the broker returns an async result anyway, the library sends `202` and logs a warning
  (`api._warn_if_async_not_allowed`).
- **Fix (behaviour change, next major):** turn the warning into a `422 AsyncRequired` response.

---

## Already compliant (no action needed)

- **`organization_guid`/`space_guid`:** both are still REQUIRED in 2.17, so a provision request with only a
  Kubernetes-style `context` gets 400, as the spec requires. `DISABLE_SPACE_ORG_GUID_CHECK` covers platforms that leave
  them out.
- **Auth:** a failed authentication returns 401.
- **Content type:** a wrong `Content-Type` returns 400.
- **Error codes:** `AsyncRequired`, `ConcurrencyError` and `RequiresApp` are used with 422 where the spec requires them.
- **Status codes:**
  - 409 `{}` for a conflicting provision or bind.
  - 410 for deprovisioning or unbinding something that doesn't exist.
  - 200/201/202 handling on provision and bind; 202 bind responses contain no credentials.
- **Originating identity:** the `X-Broker-API-Originating-Identity` header is parsed, and a malformed header returns
  400.
