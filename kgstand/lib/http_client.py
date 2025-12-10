"""Blocking HTTP client with retry support."""
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


class RetriableHttpClient:
    """This class sets some sane defaults around retrying http api requests.

    Defaults set:
      1. We retry on all transient http error status codes
      2. We retry POST which is _not_ a default behavior
      3. We use exponential backoff so as not to hammer upstream

    Once you have created an instance of this class, use the session variable:
      session.get(), session.post() and so on or one could use the get/post wrappers.

    Args:
        retries: number of retries before error.
        user_timeout (int): length of time to wait before timeout error.

    Attributes:
        timeout (int): time in seconds to wait for a timeout.
        retries (Retry): requests retry class.
        adapter (HTTPAdapter): The HTTP client class.
        session (requests.Session): Session object.

    """

    def __init__(self, retries: int = 5, user_timeout: int = 5):  # noqa: D107
        self.timeout = user_timeout
        self.retries = retries = Retry(
            total=retries,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["HEAD", "GET", "OPTIONS", "POST"],
            backoff_factor=1,
        )
        self.adapter = HTTPAdapter(max_retries=retries)
        self.session = requests.Session()
        self.session.mount("https://", self.adapter)
        self.session.mount("http://", self.adapter)

    def get(self, *args, **kwargs):
        """Perform an HTTP GET request."""
        return self.session.get(*args, **kwargs)

    def post(self, *args, **kwargs):
        """Performs an HTTP POST request. Data can be sent."""
        return self.session.post(*args, **kwargs)

    def put(self, *args, **kwargs):
        """Performs an HTTP PUT request. Data can be sent."""
        return self.session.put(*args, **kwargs)
