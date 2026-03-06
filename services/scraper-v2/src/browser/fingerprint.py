"""
Fingerprint injection for Patchright browser contexts.

Thin adapter around browserforge — generates realistic browser fingerprints
and injects them into Patchright contexts via CDP.
"""

from typing import Optional

from browserforge.fingerprints import Fingerprint, FingerprintGenerator
from browserforge.injectors.utils import InjectFunction, only_injectable_headers
from patchright.async_api import Browser, BrowserContext, Page

fingerprint_generator = FingerprintGenerator()


async def new_context_with_fingerprint(
    browser: Browser,
    fingerprint: Optional[Fingerprint] = None,
    **context_options,
) -> BrowserContext:
    """Create a Patchright BrowserContext with fingerprint-based options and headers."""
    if fingerprint is None:
        fingerprint = fingerprint_generator.generate(browser="chrome", os="linux")

    options = {
        "user_agent": fingerprint.navigator.userAgent,
        "color_scheme": "dark",
        "viewport": {
            "width": fingerprint.screen.width,
            "height": fingerprint.screen.height,
            **context_options.pop("viewport", {}),
        },
        "extra_http_headers": {
            "accept-language": fingerprint.headers["Accept-Language"],
            **context_options.pop("extra_http_headers", {}),
        },
        "device_scale_factor": fingerprint.screen.devicePixelRatio,
        **context_options,
    }

    context = await browser.new_context(**options)

    injectable_headers = only_injectable_headers(
        fingerprint.headers, browser.browser_type.name
    )
    await context.set_extra_http_headers(injectable_headers)

    context._fingerprint = fingerprint

    return context


async def inject_fingerprint_scripts(page: Page) -> None:
    """Inject browserforge JS overrides into a page via CDP."""
    fingerprint = getattr(page.context, "_fingerprint", None)
    if fingerprint is None:
        return

    inject_script = str(InjectFunction(fingerprint))
    cdp = await page.context.new_cdp_session(page)
    await cdp.send("Page.addScriptToEvaluateOnNewDocument", {"source": inject_script})
