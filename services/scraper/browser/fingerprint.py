"""
Fingerprint injection for Patchright browser contexts.

Thin adapter around browserforge — generates realistic browser fingerprints
and injects them into Patchright contexts. Replaces browserforge's built-in
playwright injector (which hard-depends on the playwright package).

Uses CDP Page.addScriptToEvaluateOnNewDocument instead of Playwright's
add_init_script, which breaks Chrome DNS resolution on macOS.
"""

from typing import Optional

from browserforge.fingerprints import Fingerprint, FingerprintGenerator
from browserforge.injectors.utils import InjectFunction, only_injectable_headers
from patchright.async_api import Browser, BrowserContext, Page

# Single generator instance — thread-safe, reusable.
fingerprint_generator = FingerprintGenerator()


async def new_context_with_fingerprint(
    browser: Browser,
    fingerprint: Optional[Fingerprint] = None,
    **context_options,
) -> BrowserContext:
    """
    Create a Patchright BrowserContext with fingerprint-based options and headers.

    Sets UA, viewport, device scale factor, and HTTP headers from the fingerprint.
    The JS overrides (navigator, screen, WebGL, canvas, codecs) are NOT injected
    here — call inject_fingerprint_scripts(page) after creating each page.

    Args:
        browser: Patchright Browser instance
        fingerprint: Pre-generated fingerprint (generates one if None)
        **context_options: Additional options passed to browser.new_context()

    Returns:
        BrowserContext with fingerprint options applied
    """
    if fingerprint is None:
        fingerprint = fingerprint_generator.generate(browser="chrome", os="linux")

    # Build context options from fingerprint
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

    # Set browser-wide headers (filtered to exclude per-request headers)
    injectable_headers = only_injectable_headers(
        fingerprint.headers, browser.browser_type.name
    )
    await context.set_extra_http_headers(injectable_headers)

    # Store fingerprint on context for per-page CDP injection
    context._fingerprint = fingerprint

    return context


async def inject_fingerprint_scripts(page: Page) -> None:
    """
    Inject browserforge JS overrides into a page via CDP.

    Must be called after page creation but before navigation. Uses CDP
    Page.addScriptToEvaluateOnNewDocument which doesn't break Chrome's
    DNS resolver (unlike Playwright's add_init_script on macOS).
    """
    fingerprint = getattr(page.context, "_fingerprint", None)
    if fingerprint is None:
        return

    inject_script = str(InjectFunction(fingerprint))
    cdp = await page.context.new_cdp_session(page)
    await cdp.send("Page.addScriptToEvaluateOnNewDocument", {"source": inject_script})
