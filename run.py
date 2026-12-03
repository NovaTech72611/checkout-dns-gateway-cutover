from src.checkout_dns import InfraiDns, prepare_checkout_cutover


if __name__ == "__main__":
    import os

    print(prepare_checkout_cutover(
        InfraiDns(),
        os.environ.get("STOREFRONT_DOMAIN", "shop.example.com"),
        os.environ.get("CHECKOUT_TARGET", "checkout.gateway.example.net"),
    ))
