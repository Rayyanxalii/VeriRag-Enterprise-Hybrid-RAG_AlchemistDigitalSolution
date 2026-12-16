# API Integration Handbook

**Owner:** Platform Engineering, Meridian Works
**Version:** 3.2
**Effective date:** 1 September 2026

This handbook explains how internal teams and approved partners connect to the Meridian Works REST API. It covers authentication, rate limits, error handling, webhooks and versioning.

## 1. Environments

There are two environments. Always finish testing in the sandbox before requesting production access.

| Environment | Base URL | Data | Uptime target |
|---|---|---|---|
| Sandbox | https://sandbox-api.meridianworks.example/v3 | Synthetic test data, reset every Sunday at 02:00 UTC | No guarantee |
| Production | https://api.meridianworks.example/v3 | Live customer data | 99.9% per month |

Production access requires a completed integration checklist (form INT-07) and approval from the Platform Engineering lead. Approval normally takes 3 business days.

## 2. Authentication

### 2.1 Access tokens

The API uses the OAuth 2.0 client credentials flow. Request a token from `/oauth/token` with your client ID and client secret. Access tokens expire after 60 minutes. Request a new token when the old one expires; the API does not issue refresh tokens.

```
POST /v3/oauth/token
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&client_id=YOUR_ID&client_secret=YOUR_SECRET
```

### 2.2 Protecting client secrets

Store client secrets in the company vault, never in source code, tickets or chat messages. Rotate every client secret at least once every 180 days. If a secret is exposed, revoke it in the developer portal immediately and report it to the Security Operations Center.

### 2.3 Scopes

Each client receives only the scopes it needs. The available scopes are `orders.read`, `orders.write`, `customers.read` and `invoices.read`. The scope `customers.read` exposes personal data and needs additional approval from the Data Protection Officer.

## 3. Rate limits

Limits apply per client ID, not per IP address.

| Plan | Requests per minute | Burst limit | Daily quota |
|---|---|---|---|
| Internal | 600 | 100 per second | Unlimited |
| Partner Standard | 120 | 20 per second | 50,000 |
| Partner Premium | 300 | 50 per second | 250,000 |

When a client exceeds its limit, the API returns HTTP 429 with the error code MW-4290 and a `Retry-After` header that contains the waiting time in seconds. Clients must wait for that time and then retry with exponential backoff, for at most 5 attempts. Clients that ignore the header repeatedly are suspended for 24 hours.

## 4. Errors

Every error response contains a `code`, a `message` and a `trace_id`. Include the `trace_id` in every support request.

| Code | HTTP status | Meaning | What to do |
|---|---|---|---|
| MW-4001 | 400 | A required field is missing or invalid | Correct the request. Do not retry unchanged |
| MW-4010 | 401 | The access token is missing or expired | Request a new token and retry once |
| MW-4031 | 403 | The client does not have the required scope | Request the scope in the developer portal |
| MW-4090 | 409 | The idempotency key was already used with different data | Generate a new idempotency key |
| MW-4290 | 429 | The rate limit was exceeded | Wait for the Retry-After time |
| MW-5030 | 503 | Planned maintenance or temporary overload | Retry with exponential backoff |

## 5. Idempotency

Send an `Idempotency-Key` header with every POST request that creates an order. The key must be a UUID version 4. The API stores each key for 48 hours and returns the original response if the same request is sent again. This prevents duplicate orders when a network connection fails.

## 6. Webhooks

### 6.1 Delivery

Webhooks inform your system about events such as `order.created` and `invoice.paid`. Your endpoint must answer with HTTP 200 within 10 seconds. If it does not, delivery is repeated up to 8 times over 24 hours. After that, the event is marked as failed and can be replayed from the developer portal for 14 days.

### 6.2 Verifying signatures

Each webhook contains the header `X-MW-Signature`, an HMAC-SHA256 hash of the raw request body, created with your webhook secret. Calculate the same hash and compare both values before processing the event. Reject events with a timestamp older than 5 minutes to prevent replay attacks.

## 7. Pagination

List endpoints use cursor pagination. The default page size is 50 records and the maximum is 200. Pass the value of `next_cursor` from the response as the `cursor` parameter of the next request. Offset pagination was removed in version 3.

## 8. Versioning and deprecation

The major version is part of the URL. Breaking changes are only released in a new major version. Meridian Works announces the end of a major version at least 12 months in advance. Version 2 is switched off on 31 March 2027.

## 9. Support

For integration questions, write to api-support@meridianworks.example. Support is available from Monday to Friday, 09:00 to 18:00 PKT. For production outages, call the on-call engineer through the incident hotline, which is available at all times.
