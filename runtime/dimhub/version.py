"""Static identity of the DIM Hub runtime."""

APP_NAME = "DIM Hub"
RUNTIME_VERSION = "1.0.10"
AUTHOR = "DIM Studio"

GITHUB_REPO = "production-dim/dim-hub"
REPO_URL = "https://github.com/" + GITHUB_REPO
# One rolling release holds catalog.json, every package zip and the runtime zip.
CATALOG_TAG = "catalog"
DEFAULT_CATALOG_URL = "https://github.com/{}/releases/download/{}/catalog.json".format(GITHUB_REPO, CATALOG_TAG)

MACRO_CATEGORY = "DIM Hub"
MACRO_PREFIX = "DIMHub_"
