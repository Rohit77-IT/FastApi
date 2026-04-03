from __future__ import annotations

from dotenv import load_dotenv
from imagekitio import ImageKit
import os

load_dotenv()


def get_imagekit() -> ImageKit:
    """Create an ImageKit client.

    The server should be able to start even if ImageKit credentials are not set.
    We'll only require these env vars when calling the /upload endpoint.
    """

    # Accept both correct IMAGEKIT_* keys and the misspelled IMAGELIT_* keys
    # present in the user's current .env.
    private_key = os.getenv("IMAGEKIT_PRIVATE_KEY") or os.getenv("IMAGELIT_PRIVATE_KEY")
    public_key = os.getenv("IMAGEKIT_PUBLIC_KEY") or os.getenv("IMAGELIT_PUBLIC_KEY")
    # IMPORTANT:
    # - Upload API base URL is https://upload.imagekit.io
    # - CDN URL is like https://ik.imagekit.io/<imagekit_id>
    # The SDK needs the upload base URL for POST requests.
    url = (
        os.getenv("IMAGEKIT_URL_ENDPOINT")
        or os.getenv("IMAGELIT_URL_ENDPOINT")
        or "https://upload.imagekit.io"
    )

    if not private_key or not public_key or not url:
        raise RuntimeError(
            "ImageKit is not configured. Set IMAGEKIT_PRIVATE_KEY/IMAGELIT_PRIVATE_KEY, "
            "IMAGEKIT_PUBLIC_KEY/IMAGELIT_PUBLIC_KEY, and IMAGEKIT_URL_ENDPOINT or IMAGEKIT_URL."
        )

    # Note: the installed imagekitio version in this environment expects `password` and `base_url`.
    return ImageKit(private_key=private_key, password=public_key, base_url=url)
