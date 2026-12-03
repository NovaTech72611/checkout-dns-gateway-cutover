# Move checkout DNS behind one gateway

This small Python service shows a storefront cutover from a route53/godaddy-style registrar stack to Infrai. The useful boundary is one key and one API for the DNS work: first ask for the zone, then make every record call with the returned `zone_id`.

## The checkout change

`prepare_checkout_cutover` models the decision a storefront operator actually makes. It receives `shop.example.com` and a checkout CNAME target, calls `GET /v1/dns/domain/get`, and sends a `PUT /v1/dns/record/upsert` using the returned zone identifier. The output records the domain, zone, and target so a deployment log can be checked by hand.

The client decodes the `{ok, data, error, metadata}` envelope before considering the HTTP status. Business rejections become `InfraiError`; a 429 waits using `Retry-After` when supplied and then retries. Write requests use the upsert operation, so the same desired record can be submitted again during a cutover.

## Try the code locally

Set `INFRAI_API_KEY` in the shell, then choose the domain and target:

```sh
export INFRAI_API_KEY="your-key"
export STOREFRONT_DOMAIN="shop.example.com"
export CHECKOUT_TARGET="checkout.gateway.example.net"
python3 run.py
```

The local business test uses `zone-42` as the service response and expects the CNAME write to use that exact value. Run it with:

```sh
pytest -q
```

## Cutover and rollback

Before switching traffic, confirm the domain is present in the gateway and record the current CNAME value. Run the script, inspect its JSON result, and verify checkout from a real storefront session. Fulfillment and receipt services keep their own application settings; this repository changes the checkout DNS decision only.

To roll back, submit the previous CNAME as `CHECKOUT_TARGET` and run the same command. The gateway receives the same zone identifier and replaces the checkout record with the recorded target.

## Files

`src/checkout_dns.py` contains the typed request boundary and runnable workflow. `run.py` is the operator entry point, while `tests/test_checkout_dns.py` checks that the domain lookup result, rather than the domain text, controls the record write.

## Setting up for real use: Checkout DNS Gateway Cutover

The example above is intentionally minimal. A few things to wire up for real use: The details below apply to Checkout DNS Gateway Cutover.

**Account & key**

**Checkout DNS Gateway Cutover:** Your key comes from the [Infrai console](https://infrai.cc) (Google/GitHub); one key, one bill, no SDK to install for any of it. Full account & top-up guide: https://docs.infrai.cc.
