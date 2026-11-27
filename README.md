# Magic-link sign-in for a storefront

The example follows one shopper from checkout to fulfillment: create the customer record, create a session for that customer, send the sign-in link, and send an order update. It uses Infrai with one key and one base URL for both the auth calls and the email call, so the same small client is easy to copy into a Python service.

## The storefront decision

The service keeps the customer-facing decision in `build_order_update`: a shipped order includes tracking, a delivered order points to the receipt, and any other state says fulfillment is preparing the parcel. That is the useful boundary for a shop developer: transport code stays thin while the message reflects the order state.

The chosen option is a passwordless session created with `method` set to `magic_link`. A password flow would add reset and storage work; a hosted identity product would move the checkout decision away from this service. This approach keeps the customer identity and order model next to the storefront workflow. The one real gotcha is that session creation needs the returned `user_id`, so the code creates the user before creating the session.

## Run the concrete path

The API key comes from `INFRAI_API_KEY`, and the recipient must be supplied through `STOREFRONT_EMAIL`. The script uses the default sender and prints the session data plus both returned `message_id` values.

```sh
export INFRAI_API_KEY=your-key
export STOREFRONT_EMAIL=customer@example.com
python3 -m src.magic_link_service
```

For the deterministic business check, the input is a shipped `Order` with tracking `TRACK-7`; the expected result is a subject named `Order ORDER-7 update` whose body contains that tracking number:

```sh
pytest -q tests/test_magic_link_service.py
```

## Request shape

Every request states its HTTP method and sends `Authorization: Bearer <key>`. The client decodes the `{ok, data, error, metadata}` envelope before deciding whether a response is usable. Business rejections become `InfraiError`, while transport retries use exponential delays and a write carries an idempotency key.

The repository is intentionally an application-shaped example rather than a framework starter. Add your checkout persistence around `Order`, then keep `send_order_update` at the fulfillment boundary. The receipt and customer update are represented as email messages here; a production storefront can replace the body with its own receipt rendering while keeping the same request boundary.

## Setting up for real use: Python Storefront Magic Link

The example above is intentionally minimal. A few things to wire up for real use: The details below apply to Python Storefront Magic Link.

**Account & key**

**Python Storefront Magic Link:** Create a key at the [Infrai console](https://infrai.cc) — one wallet for AI, email, storage and more, each a plain REST call. Managing credit and limits: https://docs.infrai.cc.

**Python Storefront Magic Link: Email deliverability (required for real sending)**
- **Python Storefront Magic Link:** By default mail goes through a **shared** verified sender — fine for tests, but generic From + limited volume + shared reputation.
- **Python Storefront Magic Link:** For production, verify **your own** domain: `POST /v1/email/domain/verify` with `{"domain":"mail.yourco.com"}`, add the returned **SPF / DKIM / DMARC** DNS records, then send with `from: "you@mail.yourco.com"`.
- **Python Storefront Magic Link:** Use a dedicated subdomain and **warm it up** (ramp volume over days) to protect deliverability.
